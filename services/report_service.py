"""Patient Report Generator.

Generates a PDF report for each booking that can be sent to the hospital.
Includes: patient details, triage info, medical history, appointment details,
and pre-consultation questionnaire answers.
"""

import os
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from data.db import (
    get_booking_by_id,
    get_customer_by_phone,
    get_doctor_by_id,
    get_medical_history,
    get_triage_session,
)

REPORTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "reports")


def _ensure_reports_dir():
    os.makedirs(REPORTS_DIR, exist_ok=True)


def generate_patient_report(
    booking_id: str,
    customer_name: str,
    customer_phone: str,
    customer_email: str = "",
    date_of_birth: str = "",
    insurance_provider: str = "",
    insurance_id: str = "",
    triage_id: str | None = None,
    output_path: str | None = None,
) -> str:
    """Generate a PDF patient report and return the file path."""
    _ensure_reports_dir()

    if not output_path:
        output_path = os.path.join(REPORTS_DIR, f"{booking_id}_patient_report.pdf")

    booking = get_booking_by_id(booking_id)
    doctor = get_doctor_by_id(booking[1]) if booking else None
    triage = get_triage_session(triage_id) if triage_id else None

    # Get medical history if customer exists
    customer = get_customer_by_phone(customer_phone)
    history = get_medical_history(customer[0]) if customer else []

    doc = SimpleDocTemplate(
        output_path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm, bottomMargin=20 * mm
    )
    styles = getSampleStyleSheet()
    story = []

    # ── Custom styles ────────────────────────────────────────────
    header_style = ParagraphStyle(
        "Header", parent=styles["Title"], fontSize=20, textColor=colors.HexColor("#0D6E5B"), spaceAfter=4 * mm
    )
    section_style = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#094D40"),
        spaceBefore=6 * mm,
        spaceAfter=3 * mm,
    )
    normal = styles["Normal"]
    small = ParagraphStyle("Small", parent=normal, fontSize=9, textColor=colors.HexColor("#666666"))

    # ── Header ───────────────────────────────────────────────────
    story.append(Paragraph("CarePlus Clinic", header_style))
    story.append(Paragraph("Patient Appointment Report", styles["Heading3"]))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", small))
    story.append(Spacer(1, 4 * mm))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0D6E5B")))
    story.append(Spacer(1, 4 * mm))

    # ── Patient Details ──────────────────────────────────────────
    story.append(Paragraph("Patient Details", section_style))
    patient_data = [
        ["Name", customer_name],
        ["Phone", customer_phone],
        ["Email", customer_email or "Not provided"],
        ["Date of Birth", date_of_birth or "Not provided"],
        ["Insurance Provider", insurance_provider or "Not provided"],
        ["Insurance ID", insurance_id or "Not provided"],
    ]
    t = Table(patient_data, colWidths=[45 * mm, 120 * mm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8F5F1")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D4DDD9")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(t)

    # ── Appointment Details ──────────────────────────────────────
    if booking and doctor:
        story.append(Paragraph("Appointment Details", section_style))
        appt_data = [
            ["Booking ID", booking[0]],
            ["Doctor", doctor[1]],
            ["Speciality", doctor[2]],
            ["Date", booking[3]],
            ["Time", booking[4]],
            ["Status", booking[5]],
        ]
        t2 = Table(appt_data, colWidths=[45 * mm, 120 * mm])
        t2.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8F5F1")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D4DDD9")),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(t2)

    # ── Triage Assessment ────────────────────────────────────────
    if triage:
        story.append(Paragraph("Pre-Visit Triage Assessment", section_style))
        severity_color = {
            "emergency": colors.red,
            "urgent": colors.orange,
            "routine": colors.HexColor("#0D6E5B"),
        }
        sev = triage[4] if triage[4] else "routine"
        triage_data = [
            ["Symptoms", triage[3]],
            ["Severity", sev.upper()],
            ["Suggested Speciality", triage[5] or "N/A"],
            ["Risk Flags", triage[6] or "None"],
            ["Questionnaire", triage[7] or "Not completed"],
        ]
        t3 = Table(triage_data, colWidths=[45 * mm, 120 * mm])
        t3.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E8F5F1")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 10),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D4DDD9")),
                    ("PADDING", (0, 0), (-1, -1), 6),
                    ("TEXTCOLOR", (1, 1), (1, 1), severity_color.get(sev, colors.black)),
                ]
            )
        )
        story.append(t3)

    # ── Medical History ──────────────────────────────────────────
    if history:
        story.append(Paragraph("Medical History", section_style))
        hist_header = ["Type", "Description", "Recorded"]
        hist_rows = [hist_header] + [[h[2].capitalize(), h[3], h[4][:10] if h[4] else ""] for h in history]
        t4 = Table(hist_rows, colWidths=[35 * mm, 95 * mm, 35 * mm])
        t4.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0D6E5B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D4DDD9")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F5F5")]),
                ]
            )
        )
        story.append(t4)

    # ── Footer ───────────────────────────────────────────────────
    story.append(Spacer(1, 10 * mm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#D4DDD9")))
    story.append(
        Paragraph(
            "This report was generated by the CarePlus Clinic AI Booking System. For questions, contact reception.",
            small,
        )
    )

    doc.build(story)
    return output_path
