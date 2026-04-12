"""Pre-visit triage service.

Uses Claude to:
1. Assess patient symptoms and classify urgency (emergency / urgent / routine)
2. Suggest the most appropriate medical speciality
3. Flag risk factors (age, chronic conditions, medication interactions)
4. Run a brief pre-consultation questionnaire
"""

import os
import uuid
import json
from anthropic import Anthropic
from dotenv import load_dotenv

from data.db import create_triage_session, get_medical_history
from services.doctor_service import get_specialities_list

load_dotenv()
_client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
MODEL = "claude-sonnet-4-20250514"

# Symptom-to-speciality rough mapping (used as context for LLM)
SYMPTOM_SPECIALITY_HINTS = {
    "chest pain": "Cardiologist",
    "heart": "Cardiologist",
    "skin": "Dermatologist",
    "rash": "Dermatologist",
    "bone": "Orthopedic",
    "joint": "Orthopedic",
    "fracture": "Orthopedic",
    "child": "Pediatrician",
    "baby": "Pediatrician",
    "ear": "ENT Specialist",
    "nose": "ENT Specialist",
    "throat": "ENT Specialist",
    "eye": "Ophthalmologist",
    "vision": "Ophthalmologist",
    "pregnancy": "Gynecologist",
    "menstrual": "Gynecologist",
    "headache": "Neurologist",
    "seizure": "Neurologist",
    "sugar": "Endocrinologist",
    "diabetes": "Endocrinologist",
    "thyroid": "Endocrinologist",
    "urinary": "Urologist",
    "kidney stone": "Urologist",
    "anxiety": "Psychiatrist",
    "depression": "Psychiatrist",
    "cancer": "Oncologist",
    "tumor": "Oncologist",
    "blood": "Hematologist",
    "anemia": "Hematologist",
    "surgery": "General Surgeon",
    "fever": "General Physician",
    "cold": "General Physician",
    "cough": "General Physician",
}


def assess_symptoms(symptoms: str, patient_age: str = "", medical_history: list | None = None) -> dict:
    """Use Claude to assess symptoms and return structured triage result.

    Returns dict with keys:
        severity:              'emergency' | 'urgent' | 'routine'
        suggested_speciality:  best match from available specialities
        risk_flags:            list of risk factors identified
        reasoning:             brief explanation
        questions:             follow-up questions to ask the patient
    """
    available = get_specialities_list()
    history_text = ""
    if medical_history:
        history_text = "\n".join(
            f"- {h[2]}: {h[3]}" for h in medical_history  # entry_type, description
        )

    prompt = f"""You are a medical triage assistant. Assess the following patient information and provide a structured triage.

PATIENT SYMPTOMS: {symptoms}
PATIENT AGE: {patient_age or 'Unknown'}
MEDICAL HISTORY:
{history_text or 'None provided'}

AVAILABLE SPECIALITIES AT THIS CLINIC: {', '.join(available)}

Respond with ONLY valid JSON (no markdown, no backticks):
{{
  "severity": "emergency|urgent|routine",
  "suggested_speciality": "exact name from the available list",
  "risk_flags": ["flag1", "flag2"],
  "reasoning": "1-2 sentence explanation",
  "questions": ["follow-up question 1", "follow-up question 2"]
}}

RULES:
- "emergency": symptoms suggest immediate danger (chest pain + shortness of breath, severe bleeding, stroke signs, etc.)
- "urgent": needs to be seen within 24h (high fever, severe pain, acute symptoms)
- "routine": can be scheduled normally
- Always pick a speciality from the available list
- Keep questions relevant and brief (max 3)"""

    try:
        response = _client.messages.create(
            model=MODEL,
            max_tokens=400,
            system="You are a medical triage classifier. Return only valid JSON.",
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text.strip()
        # Clean potential markdown fences
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0]
        result = json.loads(text)

        # Validate speciality
        if result.get("suggested_speciality") not in available:
            # Fall back to keyword matching
            result["suggested_speciality"] = _keyword_match(symptoms, available)

        return result

    except Exception as e:
        print(f"[TRIAGE ERROR] {e}")
        return {
            "severity": "routine",
            "suggested_speciality": _keyword_match(symptoms, available),
            "risk_flags": [],
            "reasoning": "Automated assessment unavailable. Defaulting to routine.",
            "questions": [],
        }


def _keyword_match(symptoms: str, available: list[str]) -> str:
    """Simple keyword fallback when LLM fails."""
    lower = symptoms.lower()
    for keyword, spec in SYMPTOM_SPECIALITY_HINTS.items():
        if keyword in lower and spec in available:
            return spec
    return "General Physician"


def save_triage(session_id: str, symptoms: str, triage_result: dict,
                questionnaire_answers: str = "", customer_id: str | None = None) -> str:
    """Persist triage session to DB and return triage_id."""
    triage_id = f"TRG-{uuid.uuid4().hex[:6].upper()}"
    create_triage_session(
        triage_id=triage_id,
        session_id=session_id,
        symptoms=symptoms,
        severity=triage_result.get("severity", "routine"),
        suggested_speciality=triage_result.get("suggested_speciality", ""),
        risk_flags=json.dumps(triage_result.get("risk_flags", [])),
        questionnaire_answers=questionnaire_answers,
        customer_id=customer_id,
    )
    return triage_id


PRE_CONSULTATION_QUESTIONS = [
    "Do you have any known allergies? (medications, food, environmental)",
    "Are you currently taking any medications? If yes, please list them.",
    "Do you have any chronic conditions? (diabetes, hypertension, asthma, etc.)",
    "When did your symptoms first start?",
    "On a scale of 1-10, how would you rate your discomfort?",
]
