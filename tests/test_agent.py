"""Tests for the LangGraph booking agent – run with `pytest` or `uv run pytest`.

NOTE: The tests marked with `@pytest.mark.llm` require a valid ANTHROPIC_API_KEY
because the agent calls Claude for routing and extraction. Skip them in CI with
`pytest -m "not llm"`.
"""

import pytest

from agents.booking_agent import create_initial_state, process_message
from data.db import init_db


@pytest.fixture(autouse=True, scope="session")
def setup_db():
    init_db()


# ── Unit tests (no LLM needed) ──────────────────────────────────────


class TestAgentState:
    def test_initial_state_shape(self):
        state = create_initial_state()
        assert state["stage"] == "greeting"
        assert state["language"] == "en"
        assert state["messages"] == []
        assert state["user_intent"] is None
        assert state["symptoms"] is None
        assert state["triage_result"] is None
        assert state["triage_id"] is None
        assert state["selected_speciality"] is None
        assert state["selected_doctor"] is None
        assert state["selected_date"] is None
        assert state["selected_slot"] is None
        assert state["customer_name"] is None
        assert state["customer_phone"] is None
        assert state["customer_email"] is None
        assert state["booking_id"] is None
        assert state["calendar_ics"] is None
        assert state["google_cal_link"] is None
        assert state["escalation_id"] is None
        assert state["fail_count"] == 0
        assert state["available_options"] == []

    def test_initial_state_is_fresh(self):
        s1 = create_initial_state()
        s2 = create_initial_state()
        # Should be independent dicts
        s1["stage"] = "completed"
        assert s2["stage"] == "greeting"


# ── Integration tests (require LLM) ─────────────────────────────────


@pytest.mark.llm
class TestAgentFlow:
    """End-to-end flow tests. These hit the Anthropic API.

    Run: uv run pytest -m llm
    Skip: uv run pytest -m "not llm"
    """

    def test_greeting(self):
        state = create_initial_state()
        state = process_message(state, "Hi", thread_id="pytest_greet")
        last = state["messages"][-1]
        assert last["role"] == "assistant"
        assert len(last["content"]) > 0

    def test_greeting_provides_options(self):
        state = create_initial_state()
        state = process_message(state, "Hi", thread_id="pytest_greet_opts")
        assert len(state.get("available_options", [])) > 0

    def test_book_intent_detected(self):
        """Clicking 'Book Appointment' should set user_intent to 'book'."""
        state = create_initial_state()
        state = process_message(state, "Hi", thread_id="pytest_book")
        state = process_message(state, "Book Appointment", thread_id="pytest_book")
        # After picking the booking option, intent is captured and the graph
        # either paused at triage or is still resolving the greeting turn.
        assert state.get("user_intent") == "book"
        assert state["stage"] in ("greeting", "triage")

    def test_enquiry_intent_detected(self):
        """Clicking 'Enquiry' should set user_intent to 'enquiry'."""
        state = create_initial_state()
        state = process_message(state, "Hi", thread_id="pytest_enquiry")
        state = process_message(state, "Enquiry", thread_id="pytest_enquiry")
        assert state.get("user_intent") == "enquiry"
        assert state["stage"] in ("greeting", "enquiry_menu")

    def test_reschedule_intent_detected(self):
        """Clicking 'Reschedule / Cancel' should set user_intent to 'reschedule'."""
        state = create_initial_state()
        state = process_message(state, "Hi", thread_id="pytest_resched")
        state = process_message(state, "Reschedule / Cancel", thread_id="pytest_resched")
        assert state.get("user_intent") == "reschedule"
        assert state["stage"] in ("greeting", "reschedule_lookup")
