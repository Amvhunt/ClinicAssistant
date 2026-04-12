"""Notification service – email, SMS, and WhatsApp stubs.

In production you'd wire these to real providers (SendGrid, Twilio, etc.).
For now, each function logs the message and records it in the DB.
"""

import uuid
from data.db import create_notification, update_notification_status


def _record(booking_id: str, channel: str, message: str) -> str:
    """Persist a notification record and return its ID."""
    nid = f"NTF-{uuid.uuid4().hex[:6].upper()}"
    create_notification(nid, booking_id, channel, message)
    # In production: actually send, then update status
    update_notification_status(nid, "sent")
    return nid


def send_email_notification(booking_id: str, to_email: str, subject: str, body: str) -> str | None:
    """Send an email notification (stub)."""
    if not to_email:
        return None
    message = f"TO: {to_email}\nSUBJECT: {subject}\n\n{body}"
    print(f"[EMAIL] {message}")
    return _record(booking_id, "email", message)


def send_sms_notification(booking_id: str, phone: str, body: str) -> str | None:
    """Send an SMS notification (stub)."""
    if not phone:
        return None
    message = f"TO: {phone}\n{body}"
    print(f"[SMS] {message}")
    return _record(booking_id, "sms", message)


def send_whatsapp_notification(booking_id: str, phone: str, body: str) -> str | None:
    """Send a WhatsApp notification (stub)."""
    if not phone:
        return None
    message = f"TO: {phone}\n{body}"
    print(f"[WHATSAPP] {message}")
    return _record(booking_id, "whatsapp", message)


def notify_booking_confirmed(
    booking_id: str,
    doctor_name: str,
    speciality: str,
    date: str,
    time_slot: str,
    patient_name: str,
    phone: str,
    email: str = "",
) -> dict:
    """Send all relevant notifications for a confirmed booking."""
    body = (
        f"Hi {patient_name}, your appointment with {doctor_name} ({speciality}) "
        f"on {date} at {time_slot} is confirmed. Booking ID: {booking_id}"
    )
    results = {}
    results["sms"] = send_sms_notification(booking_id, phone, body)
    if email:
        results["email"] = send_email_notification(
            booking_id, email, "CarePlus – Appointment Confirmed", body
        )
    results["whatsapp"] = send_whatsapp_notification(booking_id, phone, body)
    return results
