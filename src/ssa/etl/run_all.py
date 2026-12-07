"""Build the database: generate raw files if needed, then import them in
dependency order. Banner first (system of record), then the card office, then
every service system, which are matched to Banner students, courses, and terms.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from ssa import generate_data
from ssa.db import DB_PATH, RAW_DIR, create_schema, foreign_key_problems, get_connection
from ssa.etl import banner, card_office, eab, forms, tutorcom, wconline
from ssa.etl.common import Lookups


def run_pipeline(conn: sqlite3.Connection, raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Rebuild every table from the raw files. Returns one summary row per file.
    Bad rows are logged, not fatal. If something unexpected does fail, the loads are rolled
    back, but the tables were already recreated empty, so use build_database() for the
    live database: it builds a separate file and only swaps it in on success."""
    create_schema(conn)
    with conn:  # one transaction for all the loads
        banner.load_grade_scale(conn)
        results = [banner.load_terms(conn, raw_dir / "banner_terms.csv"),
                   banner.load_courses(conn, raw_dir / "banner_courses.csv")]
        lk = Lookups(conn)
        results.append(banner.load_sections(conn, raw_dir / "banner_sections.csv", lk))
        results.append(banner.load_students(conn, raw_dir / "banner_students.csv"))
        lk.refresh()
        results.append(banner.load_enrollments(conn, raw_dir / "banner_enrollments_grades.csv", lk))
        lk.refresh()
        results.append(card_office.load_cards(conn, raw_dir / "card_office_ids.csv", lk))
        results.append(wconline.load(conn, raw_dir / "wconline_appointments.csv", lk))
        results.append(tutorcom.load(conn, raw_dir / "tutorcom_sessions.csv", lk))
        results.append(eab.load(conn, raw_dir / "eab_navigate_appointments.csv", lk))
        results.append(forms.load_schedule(conn, raw_dir / "workshop_schedule.xlsx", lk))
        lk.refresh()
        results.append(forms.load_signins(conn, raw_dir / "forms_workshop_signin.xlsx", lk))

        problems = foreign_key_problems(conn)
        if problems:
            raise RuntimeError(f"Foreign key check failed: {problems[:5]}")
    return pd.DataFrame(results)


def build_database(db_path: Path = DB_PATH, regenerate: bool = False) -> pd.DataFrame:
    """Generate the fictional raw files if asked (or if missing), then rebuild the database.
    The new database is built in a temporary file and replaces the old one only if the whole
    import succeeds, so a failed import never leaves the app with an empty database."""
    if regenerate or not (RAW_DIR / "banner_students.csv").exists():
        generate_data.main()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = db_path.with_suffix(".building")
    tmp_path.unlink(missing_ok=True)
    conn = get_connection(tmp_path)
    try:
        summary = run_pipeline(conn)
    finally:
        conn.close()
    tmp_path.replace(db_path)          # atomic swap
    return summary
