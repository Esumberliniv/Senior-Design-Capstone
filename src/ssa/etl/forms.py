"""Workshops: the staff Excel schedule (workshop catalog) and the Microsoft
Forms sign-in export (attendance). Forms responses carry only an email, a
timestamp, and the workshop *title*, so attendance is matched to a workshop by
title + date."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from ssa import standardize as std
from ssa.etl.common import ImportBatch, Lookups


def load_schedule(conn: sqlite3.Connection, path: Path, lk: Lookups) -> dict:
    b = ImportBatch(conn, "Office Excel", path)
    for n, r in b.rows():
        wdate = std.to_iso_date(r["Date"])
        label = std.normalize_term(r["Term"])
        term = std.term_for_date(wdate, lk.terms) or (label if label in lk.term_codes else None)
        title = std.clean_text(r["Workshop"])
        if not (wdate and term and title):
            b.error(n, r, "missing title, date, or valid term")
            continue
        if b.insert(n, title, "INSERT INTO workshop (term_code, title, topic, workshop_date, facilitator) VALUES (?,?,?,?,?)",
                    (term, title, r["Topic"] or "General", wdate, r["Facilitator"]),
                    duplicate="workshop listed twice on the same date") and label and label != term:
            b.warning(n, r["Term"], f"term label disagrees with workshop date; using {term}")
    return b.finish()


def load_signins(conn: sqlite3.Connection, path: Path, lk: Lookups) -> dict:
    b = ImportBatch(conn, "MS Forms", path)
    for n, r in b.rows():
        sid = lk.student_from_email(r["Email"])
        checked_in = std.to_iso_datetime(r["Start time"])
        title = r["Which workshop are you attending?"]
        wid = lk.workshop_by_title_date.get((std.clean_text(title).lower(), (checked_in or "")[:10]))
        if not sid:
            b.error(n, r["Email"], "email does not match a Banner student")
        elif not wid:
            b.error(n, title, "no scheduled workshop with this title on this date")
        else:
            b.insert(n, r["Email"], "INSERT INTO workshop_attendance VALUES (?, ?, ?, 'forms')", (wid, sid, checked_in),
                     duplicate="duplicate sign-in for same workshop (first one kept)")
    return b.finish()
