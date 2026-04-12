"""Service layer for doctor-related operations."""

from data.db import get_all_doctors, get_doctor_by_speciality, get_doctors_by_speciality, get_doctor_by_id


def get_specialities_list() -> list[str]:
    """Get list of all unique specialities."""
    doctors = get_all_doctors()
    return list(dict.fromkeys([doc[2] for doc in doctors]))


def get_doctor_info(speciality: str) -> dict | None:
    """Get the first doctor matching a speciality."""
    doctor = get_doctor_by_speciality(speciality)
    if doctor:
        return {
            "doctor_id": doctor[0],
            "doctor_name": doctor[1],
            "speciality": doctor[2],
            "office_timing": doctor[3],
        }
    return None


def get_all_doctors_for_speciality(speciality: str) -> list[dict]:
    """Get ALL doctors for a given speciality."""
    rows = get_doctors_by_speciality(speciality)
    return [
        {
            "doctor_id": r[0],
            "doctor_name": r[1],
            "speciality": r[2],
            "office_timing": r[3],
        }
        for r in rows
    ]


def get_doctor_info_by_id(doctor_id: str) -> dict | None:
    """Get doctor information by ID."""
    doctor = get_doctor_by_id(doctor_id)
    if doctor:
        return {
            "doctor_id": doctor[0],
            "doctor_name": doctor[1],
            "speciality": doctor[2],
            "office_timing": doctor[3],
        }
    return None


def generate_time_slots(office_timing: str) -> list[str]:
    """Generate hourly time slots from office timing string like '11:00-16:00'."""
    start_time, end_time = office_timing.split("-")
    start_hour = int(start_time.split(":")[0])
    end_hour = int(end_time.split(":")[0])

    slots = []
    for hour in range(start_hour, end_hour):
        if hour < 12:
            suffix = "AM"
            display_hour = hour if hour > 0 else 12
        elif hour == 12:
            suffix = "PM"
            display_hour = 12
        else:
            suffix = "PM"
            display_hour = hour - 12
        slots.append(f"{display_hour}:00 {suffix}")

    return slots


def parse_time_slot(slot_str: str) -> str:
    """Parse '1:00 PM' → '13:00'."""
    time_part, suffix = slot_str.split(" ")
    hour, minute = time_part.split(":")
    hour = int(hour)

    if suffix == "PM" and hour != 12:
        hour += 12
    elif suffix == "AM" and hour == 12:
        hour = 0

    return f"{hour:02d}:{minute}"
