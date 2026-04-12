"""Tests for the LangGraph booking agent – run with `pytest` or `uv run pytest`.

NOTE: These tests require a valid ANTHROPIC_API_KEY in .env because the agent
calls Claude for routing and extraction.  Mark them with `@pytest.mark.llm` so
you can skip them in CI with `pytest -m "not llm"`.
"""

import pytest
from data.db import init_db
from agents.booking_agent import create_initial_state, process_message, BookingState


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
    """End-to-end flow tests.  These hit the Anthropic API.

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

    def test_book_intent_advances_stage(self):
        state = create_initial_state()
        state = process_message(state, "Hi", thread_id="pytest_book")
        state = process_message(state, "I want to book an appointment", thread_id="pytest_book")
        # Should have advanced past greeting
        assert state["stage"] in ("select_speciality", "select_language")
