"""Service layer for booking-related operations."""

import uuid
from datetime import datetime
from data.db import (
    create_customer,
    create_booking,
    get_customer_by_phone,
    get_bookings_by_doctor_and_date,
    get_booking_by_id,
    cancel_booking as db_cancel_booking,
    get_bookings_by_customer,
    update_customer,
)
from services.doctor_service import parse_time_slot


def get_or_create_customer(name: str, phone: str, email: str = "",
                           language: str = "en", date_of_birth: str = "",
                           insurance_provider: str = "", insurance_id: str = "") -> str:
    """Get existing customer or create new one. Returns customer_id."""
    customer = get_customer_by_phone(phone)
    if customer:
        # Update fields if new info provided
        updates = {}
        if email and not customer[3]:
            updates["email"] = email
        if date_of_birth and not customer[4]:
            updates["date_of_birth"] = date_of_birth
        if insurance_provider and not customer[6]:
            updates["insurance_provider"] = insurance_provider
            updates["insurance_id"] = insurance_id
        if updates:
            update_customer(customer[0], **updates)
        return customer[0]

    customer_id = f"CUST-{uuid.uuid4().hex[:6].upper()}"
    create_customer(customer_id, name, phone, email, language,
                    date_of_birth, insurance_provider, insurance_id)
    return customer_id


def get_available_slots(doctor_id: str, office_timing: str,
                        date_str: str | None = None) -> list[str]:
    from services.doctor_service import generate_time_slots

    if not date_str:
        date_str = datetime.now().strftime("%Y-%m-%d")

    all_slots = generate_time_slots(office_timing)
    booked_times = get_bookings_by_doctor_and_date(doctor_id, date_str)

    return [s for s in all_slots if parse_time_slot(s) not in booked_times]


def confirm_booking(
    doctor_id: str,
    customer_name: str,
    customer_phone: str,
    time_slot: str,
    appointment_date: str | None = None,
    customer_email: str = "",
    language: str = "en",
    triage_id: str | None = None,
    notes: str = "",
    date_of_birth: str = "",
    insurance_provider: str = "",
    insurance_id: str = "",
) -> str:
    """Confirm a booking. Returns booking_id."""
    customer_id = get_or_create_customer(
        customer_name, customer_phone, customer_email, language,
        date_of_birth, insurance_provider, insurance_id
    )
    booking_id = f"BKG-{uuid.uuid4().hex[:6].upper()}"

    if not appointment_date:
        appointment_date = datetime.now().strftime("%Y-%m-%d")
    appointment_time = parse_time_slot(time_slot)

    create_booking(booking_id, doctor_id, customer_id, appointment_date,
                   appointment_time, triage_id=triage_id, notes=notes)
    return booking_id


def cancel_existing_booking(booking_id: str) -> bool:
    booking = get_booking_by_id(booking_id)
    if booking and booking[5] == "Confirmed":
        db_cancel_booking(booking_id)
        return True
    return False


def get_booking_details(booking_id: str) -> dict | None:
    booking = get_booking_by_id(booking_id)
    if booking:
        return {
            "booking_id": booking[0],
            "doctor_id": booking[1],
            "customer_id": booking[2],
            "appointment_date": booking[3],
            "appointment_time": booking[4],
            "status": booking[5],
            "triage_id": booking[6],
            "rescheduled_from": booking[7],
            "reschedule_count": booking[8],
            "notes": booking[9],
        }
    return None


def get_customer_bookings(phone: str) -> list[dict]:
    customer = get_customer_by_phone(phone)
    if not customer:
        return []
    bookings = get_bookings_by_customer(customer[0])
    return [
        {
            "booking_id": b[0],
            "doctor_id": b[1],
            "appointment_date": b[3],
            "appointment_time": b[4],
            "status": b[5],
        }
        for b in bookings
    ]
