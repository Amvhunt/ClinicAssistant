"""Tests for the service layer – run with `pytest` or `uv run pytest`."""

import pytest

from data.db import init_db
from i18n.translations import get_supported_languages, t
from notifications.service import notify_booking_confirmed
from services.booking_service import (
    cancel_existing_booking,
    confirm_booking,
    get_available_slots,
    get_booking_details,
    get_or_create_customer,
)
from services.calendar_service import generate_ics, google_calendar_link
from services.doctor_service import (
    generate_time_slots,
    get_all_doctors_for_speciality,
    get_doctor_info,
    get_doctor_info_by_id,
    get_specialities_list,
    parse_time_slot,
)

# ── Fixtures ─────────────────────────────────────────────────────────


@pytest.fixture(autouse=True, scope="session")
def setup_db():
    """Initialise the database once for the whole test session."""
    init_db()


# ── Doctor service ───────────────────────────────────────────────────


class TestDoctorService:
    def test_specialities_not_empty(self):
        specs = get_specialities_list()
        assert len(specs) > 0

    def test_specialities_are_unique(self):
        specs = get_specialities_list()
        assert len(specs) == len(set(specs))

    def test_get_doctor_info_valid(self):
        doc = get_doctor_info("General Physician")
        assert doc is not None
        assert doc["speciality"] == "General Physician"
        assert "doctor_id" in doc

    def test_get_doctor_info_invalid(self):
        assert get_doctor_info("Alien Medicine") is None

    def test_get_all_doctors_for_speciality(self):
        docs = get_all_doctors_for_speciality("General Physician")
        assert len(docs) >= 2  # DOC-001 and DOC-017

    def test_get_doctor_by_id(self):
        doc = get_doctor_info_by_id("DOC-001")
        assert doc is not None
        assert doc["doctor_name"] == "Dr. Olumide Adeyemi"

    def test_generate_time_slots(self):
        slots = generate_time_slots("11:00-16:00")
        assert slots == ["11:00 AM", "12:00 PM", "1:00 PM", "2:00 PM", "3:00 PM"]

    def test_generate_time_slots_morning(self):
        slots = generate_time_slots("08:00-12:00")
        assert slots == ["8:00 AM", "9:00 AM", "10:00 AM", "11:00 AM"]

    @pytest.mark.parametrize(
        "slot_str, expected",
        [
            ("1:00 PM", "13:00"),
            ("12:00 PM", "12:00"),
            ("8:00 AM", "08:00"),
            ("12:00 AM", "00:00"),
            ("11:00 AM", "11:00"),
        ],
    )
    def test_parse_time_slot(self, slot_str, expected):
        assert parse_time_slot(slot_str) == expected


# ── Booking service ──────────────────────────────────────────────────


class TestBookingService:
    def test_confirm_booking(self):
        bid = confirm_booking(
            doctor_id="DOC-001",
            customer_name="Test User",
            customer_phone="08099990001",
            time_slot="10:00 AM",
        )
        assert bid.startswith("BKG-")

    def test_booking_details(self):
        bid = confirm_booking(
            doctor_id="DOC-002",
            customer_name="Detail User",
            customer_phone="08099990002",
            time_slot="11:00 AM",
            appointment_date="2026-04-10",
        )
        details = get_booking_details(bid)
        assert details is not None
        assert details["doctor_id"] == "DOC-002"
        assert details["appointment_time"] == "11:00"
        assert details["status"] == "Confirmed"

    def test_cancel_booking(self):
        bid = confirm_booking(
            doctor_id="DOC-003",
            customer_name="Cancel User",
            customer_phone="08099990003",
            time_slot="12:00 PM",
        )
        assert cancel_existing_booking(bid) is True
        details = get_booking_details(bid)
        assert details["status"] == "Cancelled"

    def test_cancel_nonexistent(self):
        assert cancel_existing_booking("BKG-DOESNOTEXIST") is False

    def test_available_slots_filters_booked(self):
        # Book a slot then verify it's excluded
        confirm_booking(
            doctor_id="DOC-004",
            customer_name="Slot Filter",
            customer_phone="08099990004",
            time_slot="2:00 PM",
            appointment_date="2026-06-01",
        )
        available = get_available_slots("DOC-004", "11:00-16:00", "2026-06-01")
        assert "2:00 PM" not in available
        assert "11:00 AM" in available

    def test_get_or_create_customer_idempotent(self):
        cid1 = get_or_create_customer("Repeat", "08099990005")
        cid2 = get_or_create_customer("Repeat", "08099990005")
        assert cid1 == cid2

    def test_confirm_booking_with_email(self):
        bid = confirm_booking(
            doctor_id="DOC-005",
            customer_name="Email User",
            customer_phone="08099990006",
            time_slot="1:00 PM",
            customer_email="test@careplus.test",
            language="yo",
        )
        assert bid.startswith("BKG-")


# ── Calendar service ─────────────────────────────────────────────────


class TestCalendarService:
    def test_ics_generation(self):
        ics = generate_ics("BKG-TEST", "Dr. Test", "General", "2026-04-10", "10:00", "Patient")
        assert "BEGIN:VCALENDAR" in ics
        assert "BEGIN:VEVENT" in ics
        assert "BKG-TEST" in ics
        assert "Dr. Test" in ics

    def test_google_calendar_link(self):
        link = google_calendar_link("Dr. Test", "General", "2026-04-10", "10:00", "BKG-TEST")
        assert link.startswith("https://calendar.google.com/calendar/render")
        assert "BKG-TEST" in link


# ── i18n ─────────────────────────────────────────────────────────────


class TestTranslations:
    def test_supported_languages(self):
        langs = get_supported_languages()
        assert "en" in langs
        assert "yo" in langs
        assert "ha" in langs
        assert len(langs) >= 7

    def test_translate_english(self):
        assert "Welcome" in t("welcome", "en")

    def test_translate_yoruba(self):
        result = t("welcome", "yo")
        assert "CarePlus" in result

    def test_translate_fallback(self):
        # Unknown language falls back to English
        result = t("welcome", "xx")
        assert "Welcome" in result

    def test_translate_missing_key(self):
        # Missing key returns the key itself
        assert t("nonexistent_key", "en") == "nonexistent_key"

    @pytest.mark.parametrize("lang", ["en", "yo", "ha", "ig", "pcm", "fr", "pt"])
    def test_all_languages_have_welcome(self, lang):
        result = t("welcome", lang)
        assert len(result) > 0
        assert "👋" in result


# ── Notifications ────────────────────────────────────────────────────


class TestNotifications:
    def test_notify_booking_confirmed(self):
        results = notify_booking_confirmed(
            booking_id="BKG-NOTIFY",
            doctor_name="Dr. Notify",
            speciality="General",
            date="2026-04-10",
            time_slot="10:00 AM",
            patient_name="Notify Patient",
            phone="08099990099",
            email="notify@test.com",
        )
        assert results["sms"] is not None
        assert results["email"] is not None
        assert results["whatsapp"] is not None

    def test_notify_without_email(self):
        results = notify_booking_confirmed(
            booking_id="BKG-NOEMAIL",
            doctor_name="Dr. NoEmail",
            speciality="General",
            date="2026-04-10",
            time_slot="11:00 AM",
            patient_name="NoEmail Patient",
            phone="08099990098",
            email="",
        )
        assert results["sms"] is not None
        assert results.get("email") is None  # Skipped
