"""Fictional RFID/NFC identification workflow.

A USB RFID/NFC reader in "keyboard wedge" mode types the card UID and presses
Enter, so typing a UID into a text box is a faithful simulation. Every tap is
written to `card_scan` whether or not it succeeds.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from ssa import standardize as std
from ssa.db import query_df


@dataclass
class CardLookup:
    result: str                     # lookup | unknown_card | inactive_card | invalid_format
    message: str
    card_uid: str | None = None
    student: dict | None = None
    card_status: str | None = None

    @property
    def ok(self) -> bool:
        return self.result == "lookup"


def _now() -> str:
    return std.to_iso_datetime(datetime.now())


def _log(conn, raw, uid, student_id, workshop_id, result) -> None:
    with conn:
        conn.execute(
            "INSERT INTO card_scan (scanned_at, raw_value, card_uid, student_id, workshop_id, result)"
            " VALUES (?, ?, ?, ?, ?, ?)", (_now(), str(raw)[:64], uid, student_id, workshop_id, result))


def _sid(found: CardLookup) -> str | None:
    """Card holder's ID, also for lost/revoked cards (so misuse is traceable)."""
    return found.student["student_id"] if found.student else None


def _identify(conn: sqlite3.Connection, raw_uid) -> CardLookup:
    uid = std.normalize_card_uid(raw_uid)
    if uid is None:
        return CardLookup("invalid_format", "That does not look like a card UID (expected 8 or 14 hex digits).")
    row = conn.execute(
        "SELECT c.status, s.* FROM id_card c JOIN student s ON s.student_id = c.student_id WHERE c.card_uid = ?",
        (uid,)).fetchone()
    if row is None:
        return CardLookup("unknown_card", f"Card {uid} is not registered.", card_uid=uid)
    student = {k: row[k] for k in row.keys() if k != "status"}
    if row["status"] != "active":
        return CardLookup("inactive_card", f"Card {uid} is marked {row['status'].upper()}. "
                          "Ask the student for their current card or use manual check-in.",
                          card_uid=uid, student=student, card_status=row["status"])
    return CardLookup("lookup", f"Card recognized: {student['first_name']} {student['last_name']}",
                      card_uid=uid, student=student, card_status="active")


def lookup_card(conn: sqlite3.Connection, raw_uid) -> CardLookup:
    """Identify the student holding a card and log the scan."""
    found = _identify(conn, raw_uid)
    _log(conn, raw_uid, found.card_uid, _sid(found), None, found.result)
    return found


def participation_summary(conn: sqlite3.Connection, student_id: str) -> dict[str, pd.DataFrame]:
    """Everything the Office of Student Success knows about one student, across systems."""
    services = query_df(conn, """
        SELECT t.term_desc AS term, v.service_type, COUNT(*) AS contacts, MAX(v.contact_date) AS most_recent
          FROM v_service_contact v JOIN term t ON t.term_code = v.term_code
         WHERE v.student_id = :sid
         GROUP BY v.term_code, v.service_type
         ORDER BY v.term_code DESC, v.service_type""", {"sid": student_id})
    courses = query_df(conn, """
        SELECT t.term_desc AS term, v.course_code AS course, v.section_number AS section,
               v.midterm_grade, COALESCE(v.final_grade, 'in progress') AS final_grade,
               v.tutoring_sessions
          FROM v_enrollment_tutoring v JOIN term t ON t.term_code = v.term_code
         WHERE v.student_id = :sid
         ORDER BY v.term_code DESC, v.course_code""", {"sid": student_id})
    recent = query_df(conn, """
        SELECT contact_date AS date, service_type, source_system
          FROM v_service_contact WHERE student_id = :sid
         ORDER BY contact_date DESC LIMIT 10""", {"sid": student_id})
    return {"services": services, "courses": courses, "recent": recent}


def upcoming_workshops(conn: sqlite3.Connection, on_or_after: str | None = None) -> pd.DataFrame:
    """Workshops for the check-in picker: the most recent past one plus all upcoming."""
    on_or_after = on_or_after or datetime.now().strftime("%Y-%m-%d")
    return query_df(conn, """
        SELECT workshop_id, workshop_date, title, topic FROM workshop
         WHERE workshop_date >= (SELECT COALESCE(MAX(workshop_date), :d) FROM workshop WHERE workshop_date < :d)
         ORDER BY workshop_date""", {"d": on_or_after})


def record_attendance(conn: sqlite3.Connection, raw_uid, workshop_id: int) -> CardLookup:
    """Tap-to-check-in for a workshop. One check-in per student per workshop."""
    found = _identify(conn, raw_uid)
    if not found.ok:
        _log(conn, raw_uid, found.card_uid, _sid(found), workshop_id, found.result)
        return found
    sid = found.student["student_id"]
    title = conn.execute("SELECT title FROM workshop WHERE workshop_id = ?", (workshop_id,)).fetchone()
    if title is None:
        raise ValueError(f"No workshop with id {workshop_id}")
    try:
        with conn:
            conn.execute("INSERT INTO workshop_attendance VALUES (?, ?, ?, 'rfid')", (workshop_id, sid, _now()))
    except sqlite3.IntegrityError:
        _log(conn, raw_uid, found.card_uid, sid, workshop_id, "duplicate")
        found.result, found.message = "duplicate", f"{found.student['first_name']} is already checked in to {title[0]}."
        return found
    _log(conn, raw_uid, found.card_uid, sid, workshop_id, "checked_in")
    found.result, found.message = "checked_in", f"Checked in {found.student['first_name']} {found.student['last_name']} to {title[0]}."
    return found


def recent_scans(conn: sqlite3.Connection, limit: int = 15) -> pd.DataFrame:
    return query_df(conn, """
        SELECT cs.scanned_at, cs.raw_value, cs.result,
               s.first_name || ' ' || s.last_name AS student, w.title AS workshop
          FROM card_scan cs
          LEFT JOIN student s  ON s.student_id = cs.student_id
          LEFT JOIN workshop w ON w.workshop_id = cs.workshop_id
         ORDER BY cs.scan_id DESC LIMIT :n""", {"n": limit})
