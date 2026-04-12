"""Smart scheduling service – rescheduling, waitlist, slot optimisation, reminders."""

import uuid
from datetime import datetime, timedelta

from data.db import (
    reschedule_booking,
    cancel_booking,
    get_booking_by_id,
    add_to_waitlist,
    get_waitlist_for_doctor_date,
    update_waitlist_status,
    get_bookings_by_doctor_and_date,
    create_reminder,
    create_follow_up,
)
from services.doctor_service import generate_time_slots, parse_time_slot, get_doctor_info_by_id


# ── Rescheduling ─────────────────────────────────────────────────────

def reschedule_appointment(old_booking_id: str, new_date: str, new_time_slot: str) -> dict:
    """Reschedule an existing booking to a new date/time.

    Returns dict with status and new booking ID.
    """
    old = get_booking_by_id(old_booking_id)
    if not old:
        return {"success": False, "error": "Booking not found"}
    if old[5] != "Confirmed":
        return {"success": False, "error": f"Booking is {old[5]}, cannot reschedule"}

    doctor_id = old[1]
    customer_id = old[2]
    new_time_24 = parse_time_slot(new_time_slot)

    # Check if new slot is available
    booked = get_bookings_by_doctor_and_date(doctor_id, new_date)
    if new_time_24 in booked:
        return {"success": False, "error": "That slot is already booked"}

    new_id = f"BKG-{uuid.uuid4().hex[:6].upper()}"
    count = reschedule_booking(old_booking_id, new_id, doctor_id, customer_id, new_date, new_time_24)

    # Notify waitlist for the old slot (someone might want it)
    _notify_waitlist_for_cancelled_slot(doctor_id, old[3], old[4])

    return {
        "success": True,
        "new_booking_id": new_id,
        "reschedule_count": count,
        "old_booking_id": old_booking_id,
    }


def cancel_and_notify_waitlist(booking_id: str) -> dict:
    """Cancel a booking and notify first person on waitlist for that slot."""
    booking = get_booking_by_id(booking_id)
    if not booking:
        return {"success": False, "error": "Booking not found"}

    cancel_booking(booking_id)
    notified = _notify_waitlist_for_cancelled_slot(booking[1], booking[3], booking[4])

    return {"success": True, "cancelled": booking_id, "waitlist_notified": notified}


def _notify_waitlist_for_cancelled_slot(doctor_id: str, date: str, time: str) -> str | None:
    """Check waitlist and notify first waiting patient. Returns waitlist_id or None."""
    waiters = get_waitlist_for_doctor_date(doctor_id, date)
    if not waiters:
        return None

    first = waiters[0]
    update_waitlist_status(first[0], "notified")
    # In production: send SMS/WhatsApp/email to the patient
    print(f"[WAITLIST] Notified {first[1]} about freed slot on {date} at {time}")
    return first[0]


# ── Waitlist ─────────────────────────────────────────────────────────

def join_waitlist(customer_id: str, doctor_id: str, preferred_date: str,
                  preferred_time: str = "") -> str:
    """Add a patient to the waitlist. Returns waitlist_id."""
    wid = f"WL-{uuid.uuid4().hex[:6].upper()}"
    add_to_waitlist(wid, customer_id, doctor_id, preferred_date, preferred_time)
    return wid


# ── Slot optimisation ────────────────────────────────────────────────

def find_next_available(doctor_id: str, office_timing: str,
                        start_date: str | None = None, days_ahead: int = 7) -> list[dict]:
    """Find the next available slots across multiple days.

    Returns list of {date, slots: [available time slots]}.
    """
    if not start_date:
        start_date = datetime.now().strftime("%Y-%m-%d")

    base = datetime.strptime(start_date, "%Y-%m-%d")
    results = []

    for offset in range(days_ahead):
        day = (base + timedelta(days=offset)).strftime("%Y-%m-%d")
        all_slots = generate_time_slots(office_timing)
        booked = get_bookings_by_doctor_and_date(doctor_id, day)

        available = [s for s in all_slots if parse_time_slot(s) not in booked]
        if available:
            results.append({"date": day, "slots": available})

    return results


def suggest_alternative_slots(doctor_id: str, office_timing: str,
                              preferred_date: str) -> list[dict]:
    """When preferred date is full, suggest alternatives nearby."""
    return find_next_available(doctor_id, office_timing, preferred_date, days_ahead=5)


# ── Reminders ────────────────────────────────────────────────────────

def schedule_appointment_reminders(booking_id: str, appointment_date: str,
                                   appointment_time: str, channels: list[str] | None = None) -> list[str]:
    """Schedule reminders: 24h before, 2h before, and 30min before."""
    if channels is None:
        channels = ["sms", "whatsapp"]

    dt = datetime.strptime(f"{appointment_date} {appointment_time}", "%Y-%m-%d %H:%M")
    offsets = [
        ("24h_before", timedelta(hours=24)),
        ("2h_before", timedelta(hours=2)),
        ("30min_before", timedelta(minutes=30)),
    ]

    reminder_ids = []
    for label, delta in offsets:
        remind_at = (dt - delta).isoformat()
        for channel in channels:
            rid = f"REM-{uuid.uuid4().hex[:6].upper()}"
            create_reminder(rid, booking_id, remind_at, channel)
            reminder_ids.append(rid)

    return reminder_ids


# ── Follow-ups ───────────────────────────────────────────────────────

def schedule_follow_up(booking_id: str, follow_up_type: str = "satisfaction_check",
                       days_after: int = 1, notes: str = "") -> str:
    """Schedule a post-visit follow-up.

    follow_up_type: 'satisfaction_check' | 'medication_adherence' | 'lab_results' | 'rebooking'
    """
    booking = get_booking_by_id(booking_id)
    if not booking:
        return ""

    appt_date = datetime.strptime(booking[3], "%Y-%m-%d")
    follow_date = (appt_date + timedelta(days=days_after)).strftime("%Y-%m-%d")

    fid = f"FU-{uuid.uuid4().hex[:6].upper()}"
    create_follow_up(fid, booking_id, follow_up_type, follow_date, notes)
    return fid
