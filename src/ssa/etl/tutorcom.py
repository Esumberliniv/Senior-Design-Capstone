"""Tutor.com vendor export: online sessions. Identifies students by email
(any casing); 'subject' is either a course code or a catalog title;
'start_time' is UTC and is converted to campus time."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from ssa import standardize as std
from ssa.etl.common import ImportBatch, Lookups, load_tutoring

SOURCE = "Tutor.com"


def load(conn: sqlite3.Connection, path: Path, lk: Lookups) -> dict:
    b = ImportBatch(conn, SOURCE, path)
    for n, r in b.rows():
        load_tutoring(b, lk, n, record_id=std.clean_text(r["session_id"]), email=r["student_email"], when=r["start_time"],
                      course_text=r["subject"], minutes=std.normalize_duration(r["session_minutes"]),
                      modality="online", tutor=r["tutor_id"])
    return b.finish()
