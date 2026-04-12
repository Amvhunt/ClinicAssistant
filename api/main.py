"""FastAPI backend for CarePlus Clinic chatbot.

Endpoints
─────────
POST   /api/chat              Send a message, get agent response
POST   /api/session            Create a new session
GET    /api/session/{id}       Get session state
DELETE /api/session/{id}       Delete a session
GET    /api/specialities       List specialities
GET    /api/doctors             List all doctors
GET    /api/doctors/{spec}     Doctors by speciality
GET    /api/languages          Supported languages
POST   /api/language           Set language for a session
GET    /api/booking/{id}       Booking details
GET    /api/booking/{id}/ics   Download .ics calendar file
GET    /api/health             Health check
POST   /api/webhooks/whatsapp/twilio   Twilio WhatsApp webhook
GET    /api/webhooks/whatsapp/meta     Meta verification
POST   /api/webhooks/whatsapp/meta     Meta WhatsApp webhook
"""

import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from data.db import init_db
from agents.booking_agent import create_initial_state, process_message
from services.doctor_service import get_specialities_list, get_all_doctors_for_speciality
from services.booking_service import get_booking_details
from i18n.translations import get_supported_languages
from bots.whatsapp_webhook import whatsapp_router

# ── In-memory session store (swap for Redis in production) ──────────
sessions: dict[str, dict] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Clinic Assistant – CarePlus Clinic API",
    version="2.0.0",
    description="AI-powered clinic assistant: symptom triage, appointment booking, rescheduling, enquiries, and patient management",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Pydantic models ─────────────────────────────────────────────────

class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    session_id: str
    assistant_message: str
    options: list[str] = []
    stage: str
    booking_id: str | None = None
    google_cal_link: str | None = None


class SessionResponse(BaseModel):
    session_id: str
    stage: str
    language: str


class LanguageRequest(BaseModel):
    session_id: str
    language: str


# ── Routes ───────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "careplus-api"}


@app.post("/api/session", response_model=SessionResponse)
async def create_session():
    sid = str(uuid.uuid4())
    state = create_initial_state()
    sessions[sid] = state
    return SessionResponse(session_id=sid, stage=state["stage"], language=state["language"])


@app.get("/api/session/{session_id}", response_model=SessionResponse)
async def get_session(session_id: str):
    state = sessions.get(session_id)
    if not state:
        raise HTTPException(404, "Session not found")
    return SessionResponse(session_id=session_id, stage=state["stage"], language=state["language"])


@app.delete("/api/session/{session_id}")
async def delete_session(session_id: str):
    sessions.pop(session_id, None)
    return {"deleted": True}


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    state = sessions.get(req.session_id)
    if not state:
        # auto-create session
        state = create_initial_state()
        sessions[req.session_id] = state

    updated = process_message(state, req.message, thread_id=req.session_id)
    sessions[req.session_id] = updated

    last_assistant = ""
    options: list[str] = []
    for msg in reversed(updated.get("messages", [])):
        if msg["role"] == "assistant":
            last_assistant = msg["content"]
            options = msg.get("options", [])
            break

    return ChatResponse(
        session_id=req.session_id,
        assistant_message=last_assistant,
        options=options or updated.get("available_options", []),
        stage=updated.get("stage", ""),
        booking_id=updated.get("booking_id"),
        google_cal_link=updated.get("google_cal_link"),
    )


@app.post("/api/language")
async def set_language(req: LanguageRequest):
    state = sessions.get(req.session_id)
    if not state:
        raise HTTPException(404, "Session not found")
    if req.language not in get_supported_languages():
        raise HTTPException(400, f"Unsupported language: {req.language}")
    state["language"] = req.language
    return {"session_id": req.session_id, "language": req.language}


@app.get("/api/languages")
async def list_languages():
    return get_supported_languages()


@app.get("/api/specialities")
async def list_specialities():
    return get_specialities_list()


@app.get("/api/doctors")
async def list_all_doctors():
    from data.db import get_all_doctors
    rows = get_all_doctors()
    return [
        {"doctor_id": r[0], "doctor_name": r[1], "speciality": r[2], "office_timing": r[3]}
        for r in rows
    ]


@app.get("/api/doctors/{speciality}")
async def doctors_by_speciality(speciality: str):
    return get_all_doctors_for_speciality(speciality)


@app.get("/api/booking/{booking_id}")
async def booking_details(booking_id: str):
    details = get_booking_details(booking_id)
    if not details:
        raise HTTPException(404, "Booking not found")
    return details


@app.get("/api/booking/{booking_id}/ics")
async def download_ics(booking_id: str):
    """Find the session that owns this booking and return its .ics."""
    for state in sessions.values():
        if state.get("booking_id") == booking_id and state.get("calendar_ics"):
            return Response(
                content=state["calendar_ics"],
                media_type="text/calendar",
                headers={"Content-Disposition": f'attachment; filename="{booking_id}.ics"'},
            )
    raise HTTPException(404, "Calendar file not found for this booking")


# ── Triage endpoints ─────────────────────────────────────────────────

class TriageRequest(BaseModel):
    session_id: str
    symptoms: str
    patient_age: str = ""


@app.post("/api/triage")
async def run_triage(req: TriageRequest):
    from services.triage_service import assess_symptoms, save_triage
    result = assess_symptoms(req.symptoms, req.patient_age)
    triage_id = save_triage(req.session_id, req.symptoms, result)
    return {"triage_id": triage_id, **result}


# ── Rescheduling endpoints ───────────────────────────────────────────

class RescheduleRequest(BaseModel):
    booking_id: str
    new_date: str
    new_time_slot: str


@app.post("/api/booking/reschedule")
async def reschedule(req: RescheduleRequest):
    from services.scheduling_service import reschedule_appointment
    result = reschedule_appointment(req.booking_id, req.new_date, req.new_time_slot)
    if not result["success"]:
        raise HTTPException(400, result["error"])
    return result


@app.post("/api/booking/{booking_id}/cancel")
async def cancel_booking_endpoint(booking_id: str):
    from services.scheduling_service import cancel_and_notify_waitlist
    result = cancel_and_notify_waitlist(booking_id)
    if not result["success"]:
        raise HTTPException(400, result["error"])
    return result


# ── Waitlist endpoints ───────────────────────────────────────────────

class WaitlistRequest(BaseModel):
    customer_phone: str
    doctor_id: str
    preferred_date: str
    preferred_time: str = ""


@app.post("/api/waitlist")
async def add_waitlist(req: WaitlistRequest):
    from services.scheduling_service import join_waitlist
    from data.db import get_customer_by_phone
    customer = get_customer_by_phone(req.customer_phone)
    if not customer:
        raise HTTPException(404, "Customer not found")
    wid = join_waitlist(customer[0], req.doctor_id, req.preferred_date, req.preferred_time)
    return {"waitlist_id": wid, "status": "waiting"}


# ── Slot finder ──────────────────────────────────────────────────────

@app.get("/api/doctors/{doctor_id}/slots")
async def available_slots(doctor_id: str, date: str | None = None, days: int = 7):
    from services.scheduling_service import find_next_available
    from services.doctor_service import get_doctor_info_by_id
    doc = get_doctor_info_by_id(doctor_id)
    if not doc:
        raise HTTPException(404, "Doctor not found")
    return find_next_available(doctor_id, doc["office_timing"], date, days)


# ── Patient report ───────────────────────────────────────────────────

@app.get("/api/booking/{booking_id}/report")
async def download_report(booking_id: str):
    from services.report_service import generate_patient_report
    details = get_booking_details(booking_id)
    if not details:
        raise HTTPException(404, "Booking not found")

    # Find session for extra details
    extra = {}
    for state in sessions.values():
        if state.get("booking_id") == booking_id:
            extra = {
                "customer_name": state.get("customer_name", ""),
                "customer_phone": state.get("customer_phone", ""),
                "customer_email": state.get("customer_email", ""),
                "triage_id": state.get("triage_id"),
            }
            break

    path = generate_patient_report(
        booking_id=booking_id,
        customer_name=extra.get("customer_name", ""),
        customer_phone=extra.get("customer_phone", ""),
        customer_email=extra.get("customer_email", ""),
        triage_id=extra.get("triage_id"),
    )

    with open(path, "rb") as f:
        content = f.read()
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{booking_id}_report.pdf"'},
    )


# ── Escalation endpoints ────────────────────────────────────────────

class EscalationRequest(BaseModel):
    session_id: str
    reason: str
    patient_name: str = ""
    patient_phone: str = ""
    conversation_summary: str = ""


@app.post("/api/escalate")
async def escalate(req: EscalationRequest):
    from services.escalation_service import create_human_escalation
    eid = create_human_escalation(
        req.session_id, req.reason, req.patient_name,
        req.patient_phone, req.conversation_summary
    )
    return {"escalation_id": eid, "status": "open", "message": "A reception staff member will assist you shortly."}


@app.get("/api/escalations")
async def list_escalations():
    from services.escalation_service import get_pending_escalations
    return get_pending_escalations()


@app.post("/api/escalations/{escalation_id}/resolve")
async def resolve_escalation_endpoint(escalation_id: str, assigned_to: str = "reception"):
    from services.escalation_service import resolve
    resolve(escalation_id, assigned_to)
    return {"resolved": True}


# ── WhatsApp webhook routes ──────────────────────────────────────────
app.include_router(whatsapp_router)


# ── Serve React PWA build in production ──────────────────────────────
# After running `npm run build` in frontend/, the dist/ folder is served here.
# This must be the LAST mount so it doesn't shadow API routes.
# Try two locations: relative to this file, and relative to CWD.
_candidates = [
    Path(__file__).resolve().parents[1] / "frontend" / "dist",
    Path.cwd() / "frontend" / "dist",
]
FRONTEND_DIST = next((p for p in _candidates if p.is_dir()), None)

if FRONTEND_DIST:
    print(f"[STARTUP] Serving frontend from: {FRONTEND_DIST}")
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
else:
    print(f"[STARTUP] No frontend/dist found. Checked: {[str(p) for p in _candidates]}")
    print("[STARTUP] Run 'cd frontend && npm run build' to enable the PWA.")