"""Calendar integration – generates .ics files and Google Calendar deep-links."""

from datetime import datetime, timedelta
from urllib.parse import quote


def generate_ics(
    booking_id: str,
    doctor_name: str,
    speciality: str,
    appointment_date: str,
    appointment_time: str,
    patient_name: str,
) -> str:
    """Return an iCalendar (.ics) string for the appointment."""
    dt_start = datetime.strptime(f"{appointment_date} {appointment_time}", "%Y-%m-%d %H:%M")
    dt_end = dt_start + timedelta(hours=1)

    fmt = "%Y%m%dT%H%M%S"
    now = datetime.utcnow().strftime(fmt) + "Z"

    return (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//CarePlus Clinic//Booking//EN\r\n"
        "BEGIN:VEVENT\r\n"
        f"UID:{booking_id}@careplus.clinic\r\n"
        f"DTSTAMP:{now}\r\n"
        f"DTSTART:{dt_start.strftime(fmt)}\r\n"
        f"DTEND:{dt_end.strftime(fmt)}\r\n"
        f"SUMMARY:Appointment with {doctor_name} ({speciality})\r\n"
        f"DESCRIPTION:Patient: {patient_name}\\nBooking ID: {booking_id}\r\n"
        "LOCATION:CarePlus Clinic\r\n"
        "STATUS:CONFIRMED\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )


def google_calendar_link(
    doctor_name: str,
    speciality: str,
    appointment_date: str,
    appointment_time: str,
    booking_id: str,
) -> str:
    """Return a Google Calendar 'Add Event' URL."""
    dt_start = datetime.strptime(f"{appointment_date} {appointment_time}", "%Y-%m-%d %H:%M")
    dt_end = dt_start + timedelta(hours=1)
    fmt = "%Y%m%dT%H%M%S"

    title = quote(f"Appointment – {doctor_name} ({speciality})")
    details = quote(f"Booking ID: {booking_id}")
    location = quote("CarePlus Clinic")

    return (
        "https://calendar.google.com/calendar/render?action=TEMPLATE"
        f"&text={title}"
        f"&dates={dt_start.strftime(fmt)}/{dt_end.strftime(fmt)}"
        f"&details={details}"
        f"&location={location}"
    )
