"""Clinic Assistant for CarePlus Clinic – LangGraph Agent.

Three main paths from greeting:
  📋 Book Appointment → triage → speciality → doctor → date → slot → confirm → details → done
  🔄 Reschedule / Cancel → booking ID → show appointment → modify or cancel
  ❓ Enquiry → categories → answer
"""

import os
from datetime import datetime, timedelta
from typing import TypedDict

from anthropic import Anthropic
from dotenv import load_dotenv
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt

from i18n.translations import t
from notifications.service import notify_booking_confirmed
from services.booking_service import (
    cancel_existing_booking,
    confirm_booking,
    get_available_slots,
    get_booking_details,
)
from services.calendar_service import generate_ics, google_calendar_link
from services.doctor_service import (
    generate_time_slots,
    get_all_doctors_for_speciality,
    get_specialities_list,
)
from services.escalation_service import create_human_escalation
from services.scheduling_service import (
    reschedule_appointment,
    schedule_appointment_reminders,
    schedule_follow_up,
)
from services.triage_service import assess_symptoms, save_triage

load_dotenv()

anthropic_client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
MODEL = "claude-sonnet-4-20250514"


# ── State ────────────────────────────────────────────────────────────


class BookingState(TypedDict):
    messages: list[dict]
    stage: str
    language: str
    # User intent from greeting
    user_intent: str | None
    # Triage
    symptoms: str | None
    triage_result: dict | None
    triage_id: str | None
    # Booking
    selected_speciality: str | None
    selected_doctor: dict | None
    selected_date: str | None
    selected_slot: str | None
    customer_name: str | None
    customer_phone: str | None
    customer_email: str | None
    booking_id: str | None
    available_options: list[str]
    # Calendar / notifications
    calendar_ics: str | None
    google_cal_link: str | None
    notification_results: dict | None
    # Escalation
    escalation_id: str | None
    fail_count: int


def create_initial_state() -> dict:
    return {
        "messages": [],
        "stage": "greeting",
        "language": "en",
        "user_intent": None,
        "symptoms": None,
        "triage_result": None,
        "triage_id": None,
        "selected_speciality": None,
        "selected_doctor": None,
        "selected_date": None,
        "selected_slot": None,
        "customer_name": None,
        "customer_phone": None,
        "customer_email": None,
        "booking_id": None,
        "available_options": [],
        "calendar_ics": None,
        "google_cal_link": None,
        "notification_results": None,
        "escalation_id": None,
        "fail_count": 0,
    }


# ── LLM helper ──────────────────────────────────────────────────────


def call_llm(system_prompt: str, user_prompt: str, *, max_tokens: int = 150) -> str:
    try:
        response = anthropic_client.messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        text = response.content[0].text.strip()
        print(f"[LLM] {text}")
        return text
    except Exception as e:
        print(f"[LLM ERROR] {e}")
        return ""


# ══════════════════════════════════════════════════════════════════════
#  DETERMINISTIC ROUTING (no LLM needed for main path selection)
# ══════════════════════════════════════════════════════════════════════

BOOKING_KEYWORDS = ["book", "appointment", "📋", "schedule", "see a doctor", "visit"]
RESCHEDULE_KEYWORDS = ["reschedule", "cancel", "🔄", "change", "modify", "move"]
ENQUIRY_KEYWORDS = ["enquiry", "enquire", "❓", "question", "ask", "info", "information"]


def detect_intent(user_input: str) -> str:
    """Deterministically detect user intent from greeting response."""
    lower = user_input.lower()
    for kw in RESCHEDULE_KEYWORDS:
        if kw in lower:
            return "reschedule"
    for kw in ENQUIRY_KEYWORDS:
        if kw in lower:
            return "enquiry"
    for kw in BOOKING_KEYWORDS:
        if kw in lower:
            return "book"
    # Default: if unclear, treat as booking (most common action)
    return "book"


def greeting_router(state: BookingState) -> str:
    """Route from greeting based on detected intent. Deterministic, no LLM."""
    intent = state.get("user_intent", "book")
    print(f"[ROUTE] Greeting → intent: {intent}")
    return {
        "book": "triage",
        "reschedule": "reschedule_lookup",
        "enquiry": "enquiry_menu",
    }.get(intent, "triage")


def booking_router(state: BookingState) -> str:
    """Route within the booking flow."""
    stage = state.get("stage", "")
    if stage == "triage" and state.get("triage_result"):
        return "select_speciality"
    if stage == "select_speciality" and state.get("selected_speciality"):
        return "select_doctor"
    if stage == "select_date" and state.get("selected_date"):
        return "select_slot"
    if stage == "select_slot" and state.get("selected_slot"):
        return "confirm"
    # Stay in current stage
    return stage


def confirm_router(state: BookingState) -> str:
    """Route from confirmation based on user's last message."""
    last_user = ""
    for m in reversed(state.get("messages", [])):
        if m["role"] == "user":
            last_user = m["content"].lower()
            break
    if any(w in last_user for w in ["confirm", "yes", "ok", "proceed", "go ahead"]):
        return "collect_details"
    if any(w in last_user for w in ["cancel", "no", "stop"]):
        return "cancelled"
    if any(w in last_user for w in ["change", "different", "slot", "time"]):
        return "select_slot"
    return "confirm"


# ══════════════════════════════════════════════════════════════════════
#  NODES
# ══════════════════════════════════════════════════════════════════════

# ── 1. GREETING ──────────────────────────────────────────────────────


def greeting_node(state: BookingState) -> BookingState:
    state["stage"] = "greeting"
    lang = state.get("language", "en")
    msg = t("welcome", lang)

    options = [
        t("book_appointment", lang),
        t("reschedule", lang),
        t("enquiry", lang),
    ]

    if not state["messages"] or state["messages"][-1]["role"] != "assistant":
        state["messages"].append({"role": "assistant", "content": msg, "options": options})

    user_input = interrupt({"content": msg, "available_options": options})
    state["messages"].append({"role": "user", "content": user_input})

    # Detect intent deterministically
    state["user_intent"] = detect_intent(user_input)

    return state


# ── 2. BOOKING PATH: Triage ──────────────────────────────────────────


def triage_node(state: BookingState) -> BookingState:
    state["stage"] = "triage"

    msg = "Let's find the right doctor for you. Could you describe your symptoms or reason for visiting?"
    if not state["messages"] or state["messages"][-1].get("content") != msg:
        state["messages"].append({"role": "assistant", "content": msg})

    symptoms_input = interrupt({"content": msg, "available_options": []})
    state["messages"].append({"role": "user", "content": symptoms_input})

    # Initial assessment
    triage_result = assess_symptoms(symptoms_input)
    follow_ups = triage_result.get("questions", [])
    all_answers = [symptoms_input]

    # Conversational follow-up questions
    for question in follow_ups[:3]:
        state["messages"].append({"role": "assistant", "content": question})
        answer = interrupt({"content": question, "available_options": []})
        state["messages"].append({"role": "user", "content": answer})
        all_answers.append(f"Q: {question} A: {answer}")

    # Re-assess with full context
    full_context = "\n".join(all_answers)
    state["symptoms"] = full_context

    if len(all_answers) > 1:
        triage_result = assess_symptoms(full_context)

    state["triage_result"] = triage_result
    state["triage_id"] = save_triage(
        session_id="",
        symptoms=full_context,
        triage_result=triage_result,
        questionnaire_answers="\n".join(all_answers[1:]),
    )

    # Emergency → escalate
    if triage_result.get("severity") == "emergency":
        risk_text = ", ".join(triage_result.get("risk_flags", []))
        state["messages"].append(
            {
                "role": "assistant",
                "content": (
                    f"⚠️ **This may require urgent attention.**\n\n"
                    f"{triage_result.get('reasoning', '')}\n"
                    f"Risk factors: {risk_text or 'None'}\n\n"
                    "Connecting you with reception staff. If this is a medical emergency, "
                    "please call emergency services immediately."
                ),
            }
        )
        state["stage"] = "escalated"
        return state

    # Show assessment result
    suggested = triage_result.get("suggested_speciality", "General Physician")
    severity = triage_result.get("severity", "routine")
    reasoning = triage_result.get("reasoning", "")

    state["messages"].append(
        {
            "role": "assistant",
            "content": (
                f"Based on your symptoms:\n\n"
                f"**Assessment:** {severity.capitalize()}\n"
                f"**Recommended specialist:** {suggested}\n"
                f"{f'**Note:** {reasoning}' if reasoning else ''}\n\n"
                f"You can proceed with our recommendation or choose a different specialist."
            ),
        }
    )

    return state


# ── 2b. Speciality selection ─────────────────────────────────────────


def select_speciality_node(state: BookingState) -> BookingState:
    state["stage"] = "select_speciality"
    specialities = get_specialities_list()

    # Put triage suggestion first
    suggested = (state.get("triage_result") or {}).get("suggested_speciality")
    if suggested and suggested in specialities:
        ordered = [f"⭐ {suggested} (Recommended)"] + [s for s in specialities if s != suggested]
    else:
        ordered = specialities

    msg = "Choose a specialist:"
    state["messages"].append({"role": "assistant", "content": msg, "options": ordered})

    raw = interrupt({"content": msg, "available_options": ordered})
    state["messages"].append({"role": "user", "content": raw})

    # Clean and match
    clean = raw.replace("⭐ ", "").replace(" (Recommended)", "")
    selected = None
    for spec in specialities:
        if spec.lower() in clean.lower() or clean.lower() in spec.lower():
            selected = spec
            break

    if not selected:
        # LLM extraction as fallback
        extracted = call_llm(
            "Extract medical speciality from user input.",
            f'Input: "{clean}"\nAvailable: {", ".join(specialities)}\nReturn ONLY the exact name or UNKNOWN.',
            max_tokens=30,
        )
        for spec in specialities:
            if spec.lower() in extracted.lower():
                selected = spec
                break

    if selected:
        state["selected_speciality"] = selected
    else:
        state["messages"].append(
            {"role": "assistant", "content": "Sorry, I didn't recognize that. Please choose from the list."}
        )

    return state


# ── 2c. Doctor selection ─────────────────────────────────────────────


def select_doctor_node(state: BookingState) -> BookingState:
    speciality = state["selected_speciality"]
    doctors = get_all_doctors_for_speciality(speciality)

    if not doctors:
        state["messages"].append({"role": "assistant", "content": "No doctor available for that speciality."})
        state["stage"] = "select_speciality"
        state["selected_speciality"] = None
        return state

    if len(doctors) == 1:
        doc = doctors[0]
        state["selected_doctor"] = doc
        state["messages"].append(
            {"role": "assistant", "content": f"Your {speciality} doctor is **{doc['doctor_name']}**."}
        )
    else:
        names = [d["doctor_name"] for d in doctors]
        msg = f"We have {len(doctors)} {speciality} doctors available:"
        state["messages"].append({"role": "assistant", "content": msg, "options": names})
        raw = interrupt({"content": msg, "available_options": names})
        state["messages"].append({"role": "user", "content": raw})
        chosen = next((d for d in doctors if d["doctor_name"].lower() in raw.lower()), doctors[0])
        state["selected_doctor"] = chosen

    state["stage"] = "select_date"
    return state


# ── 2d. Date selection ───────────────────────────────────────────────


def select_date_node(state: BookingState) -> BookingState:
    state["stage"] = "select_date"
    doctor = state["selected_doctor"]

    today = datetime.now().strftime("%Y-%m-%d")
    tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
    day_after = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")

    date_labels = [f"Today ({today})", f"Tomorrow ({tomorrow})", day_after]

    msg = f"{doctor['doctor_name']} – {state['selected_speciality']}. When would you like to visit?"
    state["messages"].append({"role": "assistant", "content": msg, "options": date_labels})

    raw = interrupt({"content": msg, "available_options": date_labels})
    state["messages"].append({"role": "user", "content": raw})

    if "today" in raw.lower():
        state["selected_date"] = today
    elif "tomorrow" in raw.lower():
        state["selected_date"] = tomorrow
    elif day_after in raw:
        state["selected_date"] = day_after
    else:
        # Try LLM extraction
        extracted = call_llm(
            "Extract date.",
            f'Input: "{raw}"\nToday={today}, Tomorrow={tomorrow}, DayAfter={day_after}\nReturn YYYY-MM-DD or UNKNOWN.',
            max_tokens=15,
        )
        if extracted != "UNKNOWN" and "-" in extracted:
            state["selected_date"] = extracted
        else:
            state["messages"].append(
                {"role": "assistant", "content": "I couldn't understand that date. Please try again."}
            )

    return state


# ── 2e. Slot selection ───────────────────────────────────────────────


def select_slot_node(state: BookingState) -> BookingState:
    state["stage"] = "select_slot"
    doctor = state["selected_doctor"]

    available = get_available_slots(doctor["doctor_id"], doctor["office_timing"], state.get("selected_date"))
    if not available:
        available = generate_time_slots(doctor["office_timing"])

    msg = "Pick an available time slot:"
    state["messages"].append({"role": "assistant", "content": msg, "options": available})

    raw = interrupt({"content": msg, "available_options": available})
    state["messages"].append({"role": "user", "content": raw})

    selected = next((s for s in available if s.lower() in raw.lower() or raw.lower() in s.lower()), None)
    if not selected:
        extracted = call_llm(
            "Extract time slot.",
            f'Input: "{raw}"\nAvailable: {", ".join(available)}\nReturn exact slot or UNKNOWN.',
            max_tokens=15,
        )
        selected = next((s for s in available if s.lower() in extracted.lower()), None)

    if selected:
        state["selected_slot"] = selected
    else:
        state["messages"].append({"role": "assistant", "content": "I didn't catch that. Which slot?"})

    return state


# ── 2f. Confirmation ─────────────────────────────────────────────────


def confirm_node(state: BookingState) -> BookingState:
    state["stage"] = "confirm"
    doctor = state["selected_doctor"]

    message = (
        f"**Review your appointment:**\n\n"
        f"**Doctor:** {doctor['doctor_name']}\n"
        f"**Speciality:** {doctor['speciality']}\n"
        f"**Date:** {state['selected_date']}\n"
        f"**Time:** {state['selected_slot']}\n\n"
        f"Would you like to confirm, cancel, or change the time slot?"
    )
    options = ["✅ Confirm", "❌ Cancel", "🔄 Change Slot"]
    state["messages"].append({"role": "assistant", "content": message, "options": options})

    choice = interrupt({"content": message, "available_options": options})
    state["messages"].append({"role": "user", "content": choice})
    return state


# ── 2g. Collect details ──────────────────────────────────────────────


def collect_details_node(state: BookingState) -> BookingState:
    msg_name = "Please enter your full name:"
    state["messages"].append({"role": "assistant", "content": msg_name})
    name = interrupt(msg_name)
    state["messages"].append({"role": "user", "content": name})

    msg_phone = "Please enter your phone number:"
    state["messages"].append({"role": "assistant", "content": msg_phone})
    phone = interrupt(msg_phone)
    state["messages"].append({"role": "user", "content": phone})

    msg_email = "Please enter your email (or type 'skip'):"
    state["messages"].append({"role": "assistant", "content": msg_email})
    email_input = interrupt(msg_email)
    state["messages"].append({"role": "user", "content": email_input})

    state["customer_name"] = name
    state["customer_phone"] = phone.replace(" ", "").replace("-", "")
    state["customer_email"] = "" if email_input.lower().strip() == "skip" else email_input
    state["stage"] = "completed"
    return state


# ── 2h. Completed ────────────────────────────────────────────────────


def completed_node(state: BookingState) -> BookingState:
    state["stage"] = "completed"
    doctor = state["selected_doctor"]
    slot = state["selected_slot"]
    date = state["selected_date"]
    name = state["customer_name"]
    phone = state["customer_phone"]
    email = state.get("customer_email", "")

    booking_id = confirm_booking(
        doctor_id=doctor["doctor_id"],
        customer_name=name,
        customer_phone=phone,
        time_slot=slot,
        appointment_date=date,
        customer_email=email,
        language=state.get("language", "en"),
        triage_id=state.get("triage_id"),
    )
    state["booking_id"] = booking_id

    from services.doctor_service import parse_time_slot

    time_24 = parse_time_slot(slot)
    state["calendar_ics"] = generate_ics(booking_id, doctor["doctor_name"], doctor["speciality"], date, time_24, name)
    state["google_cal_link"] = google_calendar_link(
        doctor["doctor_name"], doctor["speciality"], date, time_24, booking_id
    )

    state["notification_results"] = notify_booking_confirmed(
        booking_id, doctor["doctor_name"], doctor["speciality"], date, slot, name, phone, email
    )

    try:
        schedule_appointment_reminders(booking_id, date, time_24)
        schedule_follow_up(booking_id, "satisfaction_check", days_after=1)
    except Exception as e:
        print(f"[REMINDER ERROR] {e}")

    state["messages"].append(
        {
            "role": "assistant",
            "content": (
                f"✅ **Appointment Confirmed!**\n\n"
                f"**Booking ID:** {booking_id}\n"
                f"**Doctor:** {doctor['doctor_name']}\n"
                f"**Date:** {date}\n"
                f"**Time:** {slot}\n\n"
                f"Thank you for choosing CarePlus Clinic!"
            ),
        }
    )
    state["available_options"] = []
    return state


# ── 3. RESCHEDULE / CANCEL PATH ─────────────────────────────────────


def reschedule_lookup_node(state: BookingState) -> BookingState:
    state["stage"] = "reschedule_lookup"

    msg = "Please enter your Booking ID (e.g. BKG-A1B2C3):"
    state["messages"].append({"role": "assistant", "content": msg})

    booking_id_input = interrupt({"content": msg, "available_options": []})
    state["messages"].append({"role": "user", "content": booking_id_input})

    bid = booking_id_input.strip().upper()
    details = get_booking_details(bid)

    if not details:
        state["messages"].append(
            {
                "role": "assistant",
                "content": (
                    f"Sorry, I couldn't find booking **{bid}**. Please check the ID and try again, "
                    "or type 'menu' to go back to the main menu."
                ),
            }
        )
        # Stay in this stage to let them retry
        return state

    # Show current appointment
    from services.doctor_service import get_doctor_info_by_id

    doctor = get_doctor_info_by_id(details["doctor_id"])
    doc_name = doctor["doctor_name"] if doctor else details["doctor_id"]
    doc_spec = doctor["speciality"] if doctor else ""

    state["booking_id"] = bid
    state["selected_doctor"] = doctor

    info_msg = (
        f"**Your appointment:**\n\n"
        f"**Booking ID:** {bid}\n"
        f"**Doctor:** {doc_name}\n"
        f"**Speciality:** {doc_spec}\n"
        f"**Date:** {details['appointment_date']}\n"
        f"**Time:** {details['appointment_time']}\n"
        f"**Status:** {details['status']}\n\n"
        f"What would you like to do?"
    )
    options = ["📅 Change Date/Time", "👨‍⚕️ Change Doctor", "❌ Cancel Appointment", "⬅️ Back to Menu"]
    state["messages"].append({"role": "assistant", "content": info_msg, "options": options})

    choice = interrupt({"content": info_msg, "available_options": options})
    state["messages"].append({"role": "user", "content": choice})

    lower = choice.lower()
    if "cancel" in lower or "❌" in lower:
        # Cancel the booking
        success = cancel_existing_booking(bid)
        if success:
            state["messages"].append({"role": "assistant", "content": f"✅ Booking **{bid}** has been cancelled."})
        else:
            state["messages"].append(
                {"role": "assistant", "content": f"Could not cancel **{bid}**. It may already be cancelled."}
            )
        state["stage"] = "completed"

    elif "date" in lower or "time" in lower or "📅" in lower:
        # Reschedule: pick new date
        today = datetime.now().strftime("%Y-%m-%d")
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        day_after = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")
        date_opts = [f"Today ({today})", f"Tomorrow ({tomorrow})", day_after]

        state["messages"].append({"role": "assistant", "content": "Pick a new date:", "options": date_opts})
        date_raw = interrupt({"content": "Pick a new date:", "available_options": date_opts})
        state["messages"].append({"role": "user", "content": date_raw})

        if "today" in date_raw.lower():
            new_date = today
        elif "tomorrow" in date_raw.lower():
            new_date = tomorrow
        else:
            new_date = day_after

        # Pick new slot
        if doctor:
            available = get_available_slots(doctor["doctor_id"], doctor["office_timing"], new_date)
            if not available:
                available = generate_time_slots(doctor["office_timing"])
        else:
            available = ["9:00 AM", "10:00 AM", "11:00 AM", "12:00 PM", "1:00 PM", "2:00 PM"]

        state["messages"].append({"role": "assistant", "content": "Pick a new time:", "options": available})
        slot_raw = interrupt({"content": "Pick a new time:", "available_options": available})
        state["messages"].append({"role": "user", "content": slot_raw})

        new_slot = next((s for s in available if s.lower() in slot_raw.lower()), available[0])

        result = reschedule_appointment(bid, new_date, new_slot)
        if result["success"]:
            state["booking_id"] = result["new_booking_id"]
            state["messages"].append(
                {
                    "role": "assistant",
                    "content": (
                        f"✅ **Appointment Rescheduled!**\n\n"
                        f"**New Booking ID:** {result['new_booking_id']}\n"
                        f"**New Date:** {new_date}\n"
                        f"**New Time:** {new_slot}\n"
                        f"**Doctor:** {doc_name}"
                    ),
                }
            )
        else:
            state["messages"].append(
                {"role": "assistant", "content": f"Could not reschedule: {result.get('error', 'Unknown error')}"}
            )

        state["stage"] = "completed"

    elif "doctor" in lower or "👨" in lower:
        # Change doctor → go to speciality selection (reuse booking flow)
        state["stage"] = "select_speciality"
        state["selected_speciality"] = None
        state["selected_doctor"] = None

    else:
        # Back to menu
        state["stage"] = "completed"

    return state


# ── 4. ENQUIRY PATH ─────────────────────────────────────────────────

ENQUIRY_CATEGORIES = {
    "🏥 Administrative & Logistics": (
        "I can help with registration, scheduling, insurance/billing (NHIS, HMOs), "
        "and directions within the clinic. What would you like to know?"
    ),
    "🩺 Clinical & Specialty Services": (
        "I can provide information about available specialties, diagnostic services "
        "(X-ray, MRI, lab tests), immunizations, and specialist availability. What's your question?"
    ),
    "📋 Patient Records & Results": (
        "I can help with test results, medical reports, prescription refills, "
        "and medical certificates. Please describe what you need."
    ),
    "🚨 Emergency & Triage": (
        "If you're experiencing a medical emergency, please call emergency services immediately. "
        "I can help determine urgency or check ambulance availability. Describe your situation."
    ),
}


def enquiry_menu_node(state: BookingState) -> BookingState:
    state["stage"] = "enquiry_menu"

    categories = list(ENQUIRY_CATEGORIES.keys())
    msg = "What type of enquiry do you have? Choose a category, or just type your question directly."
    state["messages"].append({"role": "assistant", "content": msg, "options": categories})

    choice = interrupt({"content": msg, "available_options": categories})
    state["messages"].append({"role": "user", "content": choice})

    # Match category
    matched_intro = None
    for cat, intro in ENQUIRY_CATEGORIES.items():
        if cat in choice or any(w in choice.lower() for w in cat.lower().split()):
            matched_intro = intro
            break

    if matched_intro:
        state["messages"].append({"role": "assistant", "content": matched_intro})
        question = interrupt({"content": matched_intro, "available_options": []})
    else:
        # User typed a question directly
        question = choice

    state["messages"].append({"role": "user", "content": question})

    # Use Claude to answer the enquiry
    answer = call_llm(
        system_prompt=(
            "You are the Clinic Assistant for CarePlus Clinic in Lagos, Nigeria. "
            "Answer the patient's enquiry helpfully and concisely. "
            "If you don't have specific information, say so honestly and suggest "
            "they contact reception at the clinic. "
            "Available specialties: " + ", ".join(get_specialities_list()) + ". "
            "The clinic is open Monday-Saturday. "
            "We accept NHIS and major private HMOs."
        ),
        user_prompt=question,
        max_tokens=250,
    )

    if not answer:
        answer = "I'm sorry, I couldn't process that question. Please contact our reception for assistance."

    follow_up_options = ["📋 Book Appointment", "❓ Ask Another Question", "✅ Done"]
    state["messages"].append({"role": "assistant", "content": answer, "options": follow_up_options})

    next_action = interrupt({"content": answer, "available_options": follow_up_options})
    state["messages"].append({"role": "user", "content": next_action})

    lower = next_action.lower()
    if "book" in lower or "📋" in lower:
        state["user_intent"] = "book"
        state["stage"] = "triage"
    elif "another" in lower or "❓" in lower:
        state["stage"] = "enquiry_menu"  # Loop back
    else:
        state["stage"] = "completed"

    return state


# ── TERMINAL NODES ───────────────────────────────────────────────────


def cancelled_node(state: BookingState) -> BookingState:
    state["messages"].append(
        {
            "role": "assistant",
            "content": ("Session ended. Thank you for visiting CarePlus Clinic! Send 'hi' to start again."),
        }
    )
    state["available_options"] = []
    state["stage"] = "cancelled"
    return state


def escalated_node(state: BookingState) -> BookingState:
    summary = "\n".join(f"{m['role']}: {m['content']}" for m in state.get("messages", [])[-6:])
    eid = create_human_escalation(
        session_id="",
        reason="Emergency triage or patient request",
        patient_name=state.get("customer_name", ""),
        patient_phone=state.get("customer_phone", ""),
        conversation_summary=summary,
    )
    state["escalation_id"] = eid
    state["messages"].append(
        {
            "role": "assistant",
            "content": (
                f"I've alerted our reception team. A staff member will assist you shortly.\n\n"
                f"**Reference:** {eid}\n\n"
                "If this is a medical emergency, please call emergency services immediately."
            ),
        }
    )
    state["available_options"] = []
    state["stage"] = "escalated"
    return state


# ══════════════════════════════════════════════════════════════════════
#  GRAPH CONSTRUCTION
# ══════════════════════════════════════════════════════════════════════


def build_booking_graph():
    wf = StateGraph(BookingState)

    # Add all nodes
    wf.add_node("greeting", greeting_node)
    wf.add_node("triage", triage_node)
    wf.add_node("select_speciality", select_speciality_node)
    wf.add_node("select_doctor", select_doctor_node)
    wf.add_node("select_date", select_date_node)
    wf.add_node("select_slot", select_slot_node)
    wf.add_node("confirm", confirm_node)
    wf.add_node("collect_details", collect_details_node)
    wf.add_node("completed", completed_node)
    wf.add_node("reschedule_lookup", reschedule_lookup_node)
    wf.add_node("enquiry_menu", enquiry_menu_node)
    wf.add_node("cancelled", cancelled_node)
    wf.add_node("escalated", escalated_node)

    wf.set_entry_point("greeting")

    # Greeting → 3 paths (deterministic)
    wf.add_conditional_edges(
        "greeting",
        greeting_router,
        {
            "triage": "triage",
            "reschedule_lookup": "reschedule_lookup",
            "enquiry_menu": "enquiry_menu",
        },
    )

    # Booking flow
    wf.add_conditional_edges(
        "triage",
        booking_router,
        {
            "select_speciality": "select_speciality",
            "triage": "triage",
            "escalated": "escalated",
        },
    )
    wf.add_conditional_edges(
        "select_speciality",
        booking_router,
        {
            "select_doctor": "select_doctor",
            "select_speciality": "select_speciality",
        },
    )
    wf.add_edge("select_doctor", "select_date")
    wf.add_conditional_edges(
        "select_date",
        booking_router,
        {
            "select_slot": "select_slot",
            "select_date": "select_date",
        },
    )
    wf.add_conditional_edges(
        "select_slot",
        booking_router,
        {
            "confirm": "confirm",
            "select_slot": "select_slot",
        },
    )
    wf.add_conditional_edges(
        "confirm",
        confirm_router,
        {
            "collect_details": "collect_details",
            "cancelled": "cancelled",
            "select_slot": "select_slot",
            "confirm": "confirm",
        },
    )
    wf.add_edge("collect_details", "completed")

    # Reschedule can end or loop to speciality
    wf.add_conditional_edges(
        "reschedule_lookup",
        lambda s: s.get("stage", "completed"),
        {
            "completed": "completed",
            "select_speciality": "select_speciality",
            "reschedule_lookup": "reschedule_lookup",
        },
    )

    # Enquiry can loop, go to booking, or end
    wf.add_conditional_edges(
        "enquiry_menu",
        lambda s: s.get("stage", "completed"),
        {
            "completed": "completed",
            "triage": "triage",
            "enquiry_menu": "enquiry_menu",
        },
    )

    # Terminal nodes
    wf.add_edge("completed", END)
    wf.add_edge("cancelled", END)
    wf.add_edge("escalated", END)

    return wf.compile(checkpointer=MemorySaver())


booking_graph = build_booking_graph()


# ══════════════════════════════════════════════════════════════════════
#  PROCESS MESSAGE (used by FastAPI and all channels)
# ══════════════════════════════════════════════════════════════════════


def process_message(state: BookingState, user_message: str, thread_id: str = "default") -> BookingState:
    config = {"configurable": {"thread_id": thread_id}}
    current = booking_graph.get_state(config)

    if current.tasks and current.tasks[0].interrupts:
        result = booking_graph.invoke(Command(resume=user_message), config=config)
    else:
        if user_message.lower() != "hi" or state["messages"]:
            if not state["messages"] or state["messages"][-1].get("content") != user_message:
                state["messages"].append({"role": "user", "content": user_message})
        result = booking_graph.invoke(state, config=config)

    snapshot = booking_graph.get_state(config)
    if snapshot.tasks and snapshot.tasks[0].interrupts:
        iv = snapshot.tasks[0].interrupts[0].value
        if isinstance(iv, dict):
            msg_content = iv.get("content", "")
            options = iv.get("available_options", [])
        else:
            msg_content = str(iv)
            options = []

        if msg_content:
            last = result["messages"][-1].get("content", "") if result["messages"] else ""
            if last != msg_content:
                result["messages"].append({"role": "assistant", "content": msg_content, "options": options})
            else:
                result["messages"][-1]["options"] = options
        result["available_options"] = options
    else:
        result.setdefault("available_options", [])

    return result
