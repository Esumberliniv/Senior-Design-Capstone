"""EAB Navigate export: success-coaching appointments.
Student IDs arrive unpadded ('374731') or Banner-style ('A00374731');
term labels vary ('Fall 2026', '202640', 'FA26'); status text varies."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from ssa import standardize as std
from ssa.etl.common import ImportBatch, Lookups

SOURCE = "EAB Navigate"


def load(conn: sqlite3.Connection, path: Path, lk: Lookups) -> dict:
    b = ImportBatch(conn, SOURCE, path)
    for n, r in b.rows():
        sid = lk.student_from_id(r["Student ID"])
        appt_date = std.to_iso_date(r["Appointment Date"])
        # The date is the reliable field; the typed term label is only a fallback
        label = std.normalize_term(r["Term"])
        term = std.term_for_date(appt_date, lk.terms) or (label if label in lk.term_codes else None)
        status = std.normalize_appt_status(r["Status"])
        if not sid:
            b.error(n, r["Student ID"], "student ID invalid or not in Banner")
            continue
        if not (appt_date and term):
            b.error(n, r, "missing date or term")
            continue
        if not status:
            b.error(n, r["Status"], "unrecognized appointment status")
            continue
        rec_id = std.clean_text(r["Appointment ID"])
        if not rec_id:
            b.error(n, r, "missing appointment ID")
            continue
        if b.insert(n, rec_id,
                    "INSERT INTO coaching_appointment (student_id, term_code, appt_date, coach_name, reason, status,"
                    " source_system, source_record_id) VALUES (?,?,?,?,?,?,?,?)",
                    (sid, term, appt_date, r["Organizer"], r["Reason"], status, SOURCE, rec_id),
                    duplicate="duplicate appointment ID (first one kept)") and label and label != term:
            b.warning(n, r["Term"], f"term label disagrees with appointment date; using {term}")
    return b.finish()
