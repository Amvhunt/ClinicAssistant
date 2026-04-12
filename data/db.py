"""SQLite database – expanded schema for the full patient journey.

Tables
──────
doctors          Clinic doctors and their schedules
customers        Patients (name, phone, email, DOB, language, insurance)
medical_history  Past conditions, allergies, medications per customer
triage_sessions  Pre-visit symptom assessments
bookings         Appointments (with reschedule tracking)
waitlist         Patients waiting for a cancelled slot
reminders        Scheduled SMS / email / WhatsApp reminders
follow_ups       Post-visit follow-up tasks
escalations      Cases handed off to a human receptionist
notifications    Outbound notification log
"""

import os
import sqlite3
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "clinic.db")


def get_connection():
    return sqlite3.connect(DB_PATH)


def _add_column_if_missing(cursor, table: str, column: str, col_type: str):
    """Add a column to a table if it doesn't already exist (SQLite migration)."""
    cursor.execute(f"PRAGMA table_info({table})")
    existing = [row[1] for row in cursor.fetchall()]
    if column not in existing:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
        print(f"[MIGRATE] Added column '{column}' to '{table}'")


def init_db():
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS doctors (
            doctor_id TEXT PRIMARY KEY,
            doctor_name TEXT NOT NULL,
            speciality TEXT NOT NULL,
            office_timing TEXT NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT DEFAULT '',
            date_of_birth TEXT DEFAULT '',
            language TEXT DEFAULT 'en',
            insurance_provider TEXT DEFAULT '',
            insurance_id TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── Auto-migrate: add missing columns to existing customers table ──
    _add_column_if_missing(c, "customers", "date_of_birth", "TEXT DEFAULT ''")
    _add_column_if_missing(c, "customers", "insurance_provider", "TEXT DEFAULT ''")
    _add_column_if_missing(c, "customers", "insurance_id", "TEXT DEFAULT ''")
    _add_column_if_missing(c, "customers", "created_at", "TEXT DEFAULT CURRENT_TIMESTAMP")

    # ── Auto-migrate: add missing columns to existing bookings table ──
    # (do this after bookings CREATE below)

    c.execute("""
        CREATE TABLE IF NOT EXISTS medical_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id TEXT NOT NULL,
            entry_type TEXT NOT NULL,
            description TEXT NOT NULL,
            recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS triage_sessions (
            triage_id TEXT PRIMARY KEY,
            customer_id TEXT,
            session_id TEXT NOT NULL,
            symptoms TEXT NOT NULL,
            severity TEXT DEFAULT 'routine',
            suggested_speciality TEXT DEFAULT '',
            risk_flags TEXT DEFAULT '',
            questionnaire_answers TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            booking_id TEXT PRIMARY KEY,
            doctor_id TEXT NOT NULL,
            customer_id TEXT NOT NULL,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Confirmed',
            triage_id TEXT,
            rescheduled_from TEXT,
            reschedule_count INTEGER DEFAULT 0,
            notes TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (doctor_id) REFERENCES doctors (doctor_id),
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
        )
    """)

    _add_column_if_missing(c, "bookings", "triage_id", "TEXT")
    _add_column_if_missing(c, "bookings", "rescheduled_from", "TEXT")
    _add_column_if_missing(c, "bookings", "reschedule_count", "INTEGER DEFAULT 0")
    _add_column_if_missing(c, "bookings", "notes", "TEXT DEFAULT ''")
    _add_column_if_missing(c, "bookings", "created_at", "TEXT DEFAULT CURRENT_TIMESTAMP")

    c.execute("""
        CREATE TABLE IF NOT EXISTS waitlist (
            waitlist_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            doctor_id TEXT NOT NULL,
            preferred_date TEXT NOT NULL,
            preferred_time TEXT DEFAULT '',
            status TEXT DEFAULT 'waiting',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            notified_at TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
            FOREIGN KEY (doctor_id) REFERENCES doctors (doctor_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            reminder_id TEXT PRIMARY KEY,
            booking_id TEXT NOT NULL,
            remind_at TEXT NOT NULL,
            channel TEXT NOT NULL,
            status TEXT DEFAULT 'scheduled',
            sent_at TEXT,
            FOREIGN KEY (booking_id) REFERENCES bookings (booking_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS follow_ups (
            follow_up_id TEXT PRIMARY KEY,
            booking_id TEXT NOT NULL,
            follow_up_type TEXT NOT NULL,
            scheduled_date TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            notes TEXT DEFAULT '',
            FOREIGN KEY (booking_id) REFERENCES bookings (booking_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS escalations (
            escalation_id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            reason TEXT NOT NULL,
            patient_name TEXT DEFAULT '',
            patient_phone TEXT DEFAULT '',
            conversation_summary TEXT DEFAULT '',
            status TEXT DEFAULT 'open',
            assigned_to TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            resolved_at TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            notification_id TEXT PRIMARY KEY,
            booking_id TEXT NOT NULL,
            channel TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            sent_at TEXT,
            message TEXT,
            FOREIGN KEY (booking_id) REFERENCES bookings (booking_id)
        )
    """)

    # ── Seed doctors ─────────────────────────────────────────────────
    doctors = [
        ("DOC-001", "Dr. Olumide Adeyemi", "General Physician", "08:00-14:00"),
        ("DOC-002", "Dr. Chinedu Okeke", "Orthopedic", "09:00-13:00"),
        ("DOC-003", "Dr. Amina Abubakar", "Pediatrician", "10:00-15:00"),
        ("DOC-004", "Dr. Yetunde Balogun", "Dermatologist", "11:00-16:00"),
        ("DOC-005", "Dr. Emeka Nwosu", "ENT Specialist", "12:00-17:00"),
        ("DOC-006", "Dr. Funmilayo Bello", "Ophthalmologist", "08:30-14:30"),
        ("DOC-007", "Dr. Ibrahim Danjuma", "Cardiologist", "09:00-15:00"),
        ("DOC-008", "Dr. Nneka Eze", "Gynecologist", "08:00-16:00"),
        ("DOC-009", "Dr. Babatunde Sowande", "Neurologist", "10:00-14:00"),
        ("DOC-010", "Dr. Osasumwen Igbinedion", "General Surgeon", "07:00-13:00"),
        ("DOC-011", "Dr. Zainab Idris", "Endocrinologist", "11:00-15:00"),
        ("DOC-012", "Dr. Tunde Ajayi", "Urologist", "12:00-18:00"),
        ("DOC-013", "Dr. Amarachi Udoka", "Psychiatrist", "09:00-14:00"),
        ("DOC-014", "Dr. Kelechi Iheanacho", "Radiologist", "10:00-16:00"),
        ("DOC-015", "Dr. Aisha Mohammed", "Hematologist", "08:00-13:00"),
        ("DOC-016", "Dr. Segun Odunsi", "Oncologist", "13:00-18:00"),
        ("DOC-017", "Dr. Blessing Efosa", "General Physician", "09:00-15:00"),
        ("DOC-018", "Dr. Yakubu Gowon", "Anesthesiologist", "07:30-12:30"),
    ]
    for d in doctors:
        c.execute("INSERT OR IGNORE INTO doctors VALUES (?,?,?,?)", d)

    conn.commit()
    conn.close()


# ══════════════════════════════════════════════════════════════════════
#  QUERY FUNCTIONS
# ══════════════════════════════════════════════════════════════════════

# ── Doctors ──────────────────────────────────────────────────────────


def get_all_doctors():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM doctors")
    rows = c.fetchall()
    conn.close()
    return rows


def get_doctor_by_speciality(speciality):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM doctors WHERE LOWER(speciality)=LOWER(?)", (speciality,))
    r = c.fetchone()
    conn.close()
    return r


def get_doctors_by_speciality(speciality):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM doctors WHERE LOWER(speciality)=LOWER(?)", (speciality,))
    rows = c.fetchall()
    conn.close()
    return rows


def get_doctor_by_id(doctor_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM doctors WHERE doctor_id=?", (doctor_id,))
    r = c.fetchone()
    conn.close()
    return r


# ── Customers ────────────────────────────────────────────────────────


def create_customer(
    customer_id, name, phone, email="", language="en", date_of_birth="", insurance_provider="", insurance_id=""
):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO customers (customer_id,name,phone,email,language,date_of_birth,insurance_provider,insurance_id) VALUES (?,?,?,?,?,?,?,?)",
        (customer_id, name, phone, email, language, date_of_birth, insurance_provider, insurance_id),
    )
    conn.commit()
    conn.close()


def get_customer_by_phone(phone):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM customers WHERE phone=?", (phone,))
    r = c.fetchone()
    conn.close()
    return r


def update_customer(customer_id, **fields):
    conn = get_connection()
    c = conn.cursor()
    for k, v in fields.items():
        c.execute(f"UPDATE customers SET {k}=? WHERE customer_id=?", (v, customer_id))
    conn.commit()
    conn.close()


# ── Medical history ──────────────────────────────────────────────────


def add_medical_history(customer_id, entry_type, description):
    """entry_type: 'condition' | 'allergy' | 'medication' | 'surgery'"""
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO medical_history (customer_id,entry_type,description) VALUES (?,?,?)",
        (customer_id, entry_type, description),
    )
    conn.commit()
    conn.close()


def get_medical_history(customer_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM medical_history WHERE customer_id=? ORDER BY recorded_at DESC", (customer_id,))
    rows = c.fetchall()
    conn.close()
    return rows


# ── Triage ───────────────────────────────────────────────────────────


def create_triage_session(
    triage_id,
    session_id,
    symptoms,
    severity="routine",
    suggested_speciality="",
    risk_flags="",
    questionnaire_answers="",
    customer_id=None,
):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO triage_sessions VALUES (?,?,?,?,?,?,?,?,?)",
        (
            triage_id,
            customer_id,
            session_id,
            symptoms,
            severity,
            suggested_speciality,
            risk_flags,
            questionnaire_answers,
            datetime.now().isoformat(),
        ),
    )
    conn.commit()
    conn.close()


def get_triage_session(triage_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM triage_sessions WHERE triage_id=?", (triage_id,))
    r = c.fetchone()
    conn.close()
    return r


# ── Bookings ─────────────────────────────────────────────────────────


def create_booking(
    booking_id, doctor_id, customer_id, appointment_date, appointment_time, status="Confirmed", triage_id=None, notes=""
):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO bookings (booking_id,doctor_id,customer_id,appointment_date,appointment_time,status,triage_id,notes) VALUES (?,?,?,?,?,?,?,?)",
        (booking_id, doctor_id, customer_id, appointment_date, appointment_time, status, triage_id, notes),
    )
    conn.commit()
    conn.close()


def get_bookings_by_doctor_and_date(doctor_id, date_str):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "SELECT appointment_time FROM bookings WHERE doctor_id=? AND appointment_date=? AND status='Confirmed'",
        (doctor_id, date_str),
    )
    rows = c.fetchall()
    conn.close()
    return [r[0] for r in rows]


def get_booking_by_id(booking_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM bookings WHERE booking_id=?", (booking_id,))
    r = c.fetchone()
    conn.close()
    return r


def cancel_booking(booking_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("UPDATE bookings SET status='Cancelled' WHERE booking_id=?", (booking_id,))
    conn.commit()
    conn.close()


def reschedule_booking(old_booking_id, new_booking_id, doctor_id, customer_id, new_date, new_time, triage_id=None):
    conn = get_connection()
    c = conn.cursor()
    # Get old reschedule count
    c.execute("SELECT reschedule_count FROM bookings WHERE booking_id=?", (old_booking_id,))
    row = c.fetchone()
    count = (row[0] if row else 0) + 1
    # Cancel old
    c.execute("UPDATE bookings SET status='Rescheduled' WHERE booking_id=?", (old_booking_id,))
    # Create new
    c.execute(
        "INSERT INTO bookings (booking_id,doctor_id,customer_id,appointment_date,appointment_time,status,triage_id,rescheduled_from,reschedule_count) VALUES (?,?,?,?,?,?,?,?,?)",
        (new_booking_id, doctor_id, customer_id, new_date, new_time, "Confirmed", triage_id, old_booking_id, count),
    )
    conn.commit()
    conn.close()
    return count


def get_bookings_by_customer(customer_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM bookings WHERE customer_id=? ORDER BY appointment_date DESC", (customer_id,))
    rows = c.fetchall()
    conn.close()
    return rows


# ── Waitlist ─────────────────────────────────────────────────────────


def add_to_waitlist(waitlist_id, customer_id, doctor_id, preferred_date, preferred_time=""):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO waitlist VALUES (?,?,?,?,?,?,?,?)",
        (
            waitlist_id,
            customer_id,
            doctor_id,
            preferred_date,
            preferred_time,
            "waiting",
            datetime.now().isoformat(),
            None,
        ),
    )
    conn.commit()
    conn.close()


def get_waitlist_for_doctor_date(doctor_id, date_str):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "SELECT * FROM waitlist WHERE doctor_id=? AND preferred_date=? AND status='waiting' ORDER BY created_at",
        (doctor_id, date_str),
    )
    rows = c.fetchall()
    conn.close()
    return rows


def update_waitlist_status(waitlist_id, status):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE waitlist SET status=?, notified_at=? WHERE waitlist_id=?",
        (status, datetime.now().isoformat(), waitlist_id),
    )
    conn.commit()
    conn.close()


# ── Reminders ────────────────────────────────────────────────────────


def create_reminder(reminder_id, booking_id, remind_at, channel):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO reminders VALUES (?,?,?,?,?,?)", (reminder_id, booking_id, remind_at, channel, "scheduled", None)
    )
    conn.commit()
    conn.close()


def get_pending_reminders(before_time):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM reminders WHERE status='scheduled' AND remind_at<=?", (before_time,))
    rows = c.fetchall()
    conn.close()
    return rows


def mark_reminder_sent(reminder_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE reminders SET status='sent', sent_at=? WHERE reminder_id=?", (datetime.now().isoformat(), reminder_id)
    )
    conn.commit()
    conn.close()


# ── Follow-ups ───────────────────────────────────────────────────────


def create_follow_up(follow_up_id, booking_id, follow_up_type, scheduled_date, notes=""):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO follow_ups VALUES (?,?,?,?,?,?)",
        (follow_up_id, booking_id, follow_up_type, scheduled_date, "pending", notes),
    )
    conn.commit()
    conn.close()


def get_pending_follow_ups(before_date):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM follow_ups WHERE status='pending' AND scheduled_date<=?", (before_date,))
    rows = c.fetchall()
    conn.close()
    return rows


# ── Escalations ──────────────────────────────────────────────────────


def create_escalation(escalation_id, session_id, reason, patient_name="", patient_phone="", conversation_summary=""):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO escalations (escalation_id,session_id,reason,patient_name,patient_phone,conversation_summary) VALUES (?,?,?,?,?,?)",
        (escalation_id, session_id, reason, patient_name, patient_phone, conversation_summary),
    )
    conn.commit()
    conn.close()


def get_open_escalations():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM escalations WHERE status='open' ORDER BY created_at")
    rows = c.fetchall()
    conn.close()
    return rows


def resolve_escalation(escalation_id, assigned_to=""):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE escalations SET status='resolved', assigned_to=?, resolved_at=? WHERE escalation_id=?",
        (assigned_to, datetime.now().isoformat(), escalation_id),
    )
    conn.commit()
    conn.close()


# ── Notifications ────────────────────────────────────────────────────


def create_notification(notification_id, booking_id, channel, message):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO notifications VALUES (?,?,?,?,?,?)",
        (notification_id, booking_id, channel, "pending", None, message),
    )
    conn.commit()
    conn.close()


def update_notification_status(notification_id, status):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE notifications SET status=?, sent_at=? WHERE notification_id=?",
        (status, datetime.now().isoformat(), notification_id),
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    print("Initializing database...")
    init_db()
    print("Database initialized successfully.")
