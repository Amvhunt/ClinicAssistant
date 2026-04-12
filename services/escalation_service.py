"""Human escalation service.

Triggers escalation when:
- Patient explicitly asks for a human
- Triage detects emergency severity
- Bot fails to understand after N attempts
- Complex insurance / billing questions
- Patient expresses frustration
"""

import uuid
from data.db import create_escalation, get_open_escalations, resolve_escalation


ESCALATION_TRIGGERS = [
    "talk to a human",
    "speak to someone",
    "real person",
    "receptionist",
    "operator",
    "i need help",
    "this isn't working",
    "connect me",
    "human agent",
]


def should_escalate(user_message: str, severity: str = "", fail_count: int = 0) -> tuple[bool, str]:
    """Check if the conversation should be escalated to a human.

    Returns (should_escalate, reason).
    """
    lower = user_message.lower()

    # Explicit request for human
    for trigger in ESCALATION_TRIGGERS:
        if trigger in lower:
            return True, "Patient requested human assistance"

    # Emergency triage
    if severity == "emergency":
        return True, "Emergency triage – immediate human attention required"

    # Bot confusion after multiple failed attempts
    if fail_count >= 3:
        return True, "Bot unable to understand after multiple attempts"

    return False, ""


def create_human_escalation(
    session_id: str,
    reason: str,
    patient_name: str = "",
    patient_phone: str = "",
    conversation_summary: str = "",
) -> str:
    """Create an escalation record and return its ID."""
    eid = f"ESC-{uuid.uuid4().hex[:6].upper()}"
    create_escalation(eid, session_id, reason, patient_name, patient_phone, conversation_summary)
    print(f"[ESCALATION] {eid}: {reason}")
    return eid


def get_pending_escalations() -> list[dict]:
    """Get all open escalations for the reception dashboard."""
    rows = get_open_escalations()
    return [
        {
            "escalation_id": r[0],
            "session_id": r[1],
            "reason": r[2],
            "patient_name": r[3],
            "patient_phone": r[4],
            "conversation_summary": r[5],
            "status": r[6],
            "created_at": r[8],
        }
        for r in rows
    ]


def resolve(escalation_id: str, assigned_to: str = "reception") -> bool:
    """Mark an escalation as resolved."""
    resolve_escalation(escalation_id, assigned_to)
    return True
