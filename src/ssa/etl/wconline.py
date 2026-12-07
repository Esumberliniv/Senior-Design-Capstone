"""WCOnline export: campus tutoring center appointments.
Identifies students by email; course is free text ('Math 1510-02', 'STAT2010 Sec 1')."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from ssa import standardize as std
from ssa.etl.common import ImportBatch, Lookups, load_tutoring

SOURCE = "WCOnline"


def load(conn: sqlite3.Connection, path: Path, lk: Lookups) -> dict:
    b = ImportBatch(conn, SOURCE, path)
    for n, r in b.rows():
        load_tutoring(b, lk, n, record_id=std.clean_text(r["Appointment ID"]), email=r["Client Email"], when=r["Appointment Date"],
                      course_text=r["Course"], minutes=std.normalize_duration(r["Length"]),
                      modality=std.normalize_modality(r["Location"]), tutor=r["Tutor"])
    return b.finish()
