"""Banner (student information system) exports: terms, catalog courses,
sections, students, enrollments + grades. Banner is the system of record for
student IDs and course/term structure; every other source is matched to it."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from ssa import standardize as std
from ssa.etl.common import ImportBatch, Lookups

SOURCE = "Banner"


def load_grade_scale(conn: sqlite3.Connection) -> None:
    conn.executemany("INSERT INTO grade_scale (letter, points, sort_order) VALUES (?, ?, ?)",
                     [(g, p, i) for i, (g, p) in enumerate(std.GRADE_POINTS.items(), start=1)])


def load_terms(conn: sqlite3.Connection, path: Path) -> dict:
    b = ImportBatch(conn, SOURCE, path)
    for n, r in b.rows():
        code = std.normalize_term(r["STVTERM_CODE"])
        start, end = std.to_iso_date(r["START_DATE"]), std.to_iso_date(r["END_DATE"])
        if not (code and start and end):
            b.error(n, r, "invalid term code or dates")
            continue
        b.insert(n, r, "INSERT INTO term VALUES (?, ?, ?, ?)", (code, r["STVTERM_DESC"] or std.term_desc(code), start, end),
                 duplicate="duplicate term code")
    return b.finish()


def load_courses(conn: sqlite3.Connection, path: Path) -> dict:
    b = ImportBatch(conn, SOURCE, path)
    for n, r in b.rows():
        ref = std.parse_course(f"{r['SUBJ_CODE']} {r['CRSE_NUMB']}")
        credits = std.clean_text(r["CREDIT_HRS"]).removesuffix(".0")
        if not ref or not r["CRSE_TITLE"] or not credits.isdigit():
            b.error(n, r, "invalid subject/course number, missing title, or bad credit hours")
            continue
        b.insert(n, r, "INSERT INTO course (subject_code, course_number, title, credit_hours) VALUES (?, ?, ?, ?)",
                 (ref.subject_code, ref.course_number, std.clean_text(r["CRSE_TITLE"]), int(credits)),
                 duplicate="duplicate catalog course")
    return b.finish()


def load_sections(conn: sqlite3.Connection, path: Path, lk: Lookups) -> dict:
    b = ImportBatch(conn, SOURCE, path)
    for n, r in b.rows():
        term = std.normalize_term(r["TERM_CODE"])
        course_id, _ = lk.course_from_text(f"{r['SUBJ_CODE']} {r['CRSE_NUMB']}")
        seq = std.format_section_number(r["SEQ_NUMB"])
        crn = std.clean_text(r["CRN"])
        if not (term in lk.term_codes and course_id and seq and crn.isdigit() and len(crn) == 5):
            b.error(n, r, "section has invalid term, course, section number, or CRN")
            continue
        b.insert(n, r, "INSERT INTO section VALUES (?, ?, ?, ?, ?)", (term, crn, course_id, seq, r["INSTRUCTOR"]),
                 duplicate="duplicate CRN in term, or section number used twice")
    return b.finish()


def load_students(conn: sqlite3.Connection, path: Path) -> dict:
    b = ImportBatch(conn, SOURCE, path)
    for n, r in b.rows():
        sid, email = std.normalize_student_id(r["SPRIDEN_ID"]), std.normalize_email(r["EMAIL"])
        level = std.clean_text(r["CLASS_LEVEL"]).title()
        if not (sid and email and r["FIRST_NAME"] and r["LAST_NAME"]):
            b.error(n, r, "missing or invalid ID, email, or name")
            continue
        if level not in std.CLASS_LEVELS:
            b.error(n, r["CLASS_LEVEL"], "unknown class level")
            continue
        b.insert(n, r, "INSERT INTO student VALUES (?, ?, ?, ?, ?, ?)",
                 (sid, std.clean_text(r["FIRST_NAME"]), std.clean_text(r["LAST_NAME"]), email, level, r["MAJOR"]),
                 duplicate="duplicate student ID or email")
    return b.finish()


def load_enrollments(conn: sqlite3.Connection, path: Path, lk: Lookups) -> dict:
    b = ImportBatch(conn, SOURCE, path)
    for n, r in b.rows():
        sid, term, crn = lk.student_from_id(r["SPRIDEN_ID"]), std.normalize_term(r["TERM_CODE"]), std.clean_text(r["CRN"])
        if not sid:
            b.error(n, r, "student ID not found in Banner student file")
            continue
        if (term, crn) not in lk.sections:
            b.error(n, r, "term/CRN does not match a section")
            continue
        grades = []
        for column in ("MIDTERM_GRADE", "FINAL_GRADE"):
            grade = std.normalize_grade(r[column])
            if r[column] and not grade:
                b.warning(n, r[column], f"unrecognized {column.lower().replace('_', ' ')}; stored as blank")
            grades.append(grade)
        b.insert(n, r, "INSERT INTO enrollment VALUES (?, ?, ?, ?, ?)", (sid, term, crn, *grades),
                 duplicate="duplicate enrollment (same student, term, CRN)")
    return b.finish()
