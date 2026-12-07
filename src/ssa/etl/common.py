"""Shared ETL plumbing: reading raw files, import audit logging, ID lookups."""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

from ssa import standardize as std


def read_source(path: Path) -> pd.DataFrame:
    """Read a CSV/XLSX export with every value as raw text (or datetime for
    Excel date cells). Keeping text avoids pandas silently turning '00123'
    into 123 before we can standardize it."""
    if path.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(path, dtype=object)
    else:
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df.columns = [str(c).strip() for c in df.columns]
    return df.astype(object).where(pd.notna(df), None)


class ImportBatch:
    """Audit log for one source file.

    Loop with `for n, row in batch.rows(path)`. A row that calls `error()` is
    rejected (the loader then `continue`s); every other row counts as loaded.
    So rows_read = rows_loaded + rows_rejected always holds.
    """

    def __init__(self, conn: sqlite3.Connection, source_system: str, path: Path):
        self.conn, self.source_system, self.path = conn, source_system, path
        self.rows_read = 0
        self.issues: list[tuple[int, str, str | None, str]] = []   # (row, severity, raw value, issue)

    def rows(self):
        """Yield (row_number, row_dict); row 1 is the first data row (header excluded)."""
        for n, row in enumerate(read_source(self.path).to_dict("records"), start=1):
            self.rows_read = n
            yield n, row

    def error(self, row_num: int, raw_value, issue: str) -> None:
        """Row is rejected (not loaded)."""
        self.issues.append((row_num, "error", _short(raw_value), issue))

    def warning(self, row_num: int, raw_value, issue: str) -> None:
        """Row is loaded, but something about it needs a human look."""
        self.issues.append((row_num, "warning", _short(raw_value), issue))

    def insert(self, row_num: int, raw_value, sql: str, params: tuple, duplicate: str = "duplicate record") -> bool:
        """Insert one row. If the database refuses it (duplicate key, CHECK rule), the row is
        rejected and logged instead of stopping the whole import. Returns True if inserted."""
        try:
            self.conn.execute(sql, params)
            return True
        except sqlite3.IntegrityError as exc:
            message = duplicate if str(exc).startswith("UNIQUE") else f"rejected by database rule: {exc}"
            self.error(row_num, raw_value, message)
            return False

    @property
    def rows_rejected(self) -> int:
        return sum(1 for _, severity, *_ in self.issues if severity == "error")

    @property
    def rows_loaded(self) -> int:
        return self.rows_read - self.rows_rejected

    def finish(self) -> dict:
        cur = self.conn.execute(
            "INSERT INTO import_batch (source_system, file_name, loaded_at, rows_read, rows_loaded, rows_rejected)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (self.source_system, self.path.name, std.to_iso_datetime(datetime.now()),
             self.rows_read, self.rows_loaded, self.rows_rejected),
        )
        self.conn.executemany(
            "INSERT INTO import_issue (batch_id, row_num, severity, raw_value, issue) VALUES (?, ?, ?, ?, ?)",
            [(cur.lastrowid, *issue) for issue in self.issues],
        )
        return {"source_system": self.source_system, "file": self.path.name, "read": self.rows_read,
                "loaded": self.rows_loaded, "rejected": self.rows_rejected,
                "warnings": sum(1 for i in self.issues if i[1] == "warning")}


def _short(value, limit: int = 200) -> str | None:
    if value is None:
        return None
    return (value if isinstance(value, str) else repr(value))[:limit]


class Lookups:
    """In-memory crosswalks built from what is already loaded. Banner is the
    system of record: service systems are matched *to* Banner, never the other
    way around. Call refresh() after each load stage."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.refresh()

    def refresh(self) -> None:
        c = self.conn
        self.student_ids = {r[0] for r in c.execute("SELECT student_id FROM student")}
        self.email_to_id = dict(c.execute("SELECT email, student_id FROM student").fetchall())
        self.terms = [tuple(r) for r in c.execute("SELECT term_code, start_date, end_date FROM term ORDER BY start_date")]
        self.term_codes = {t[0] for t in self.terms}
        self.course_by_code = {(r[0], r[1]): r[2] for r in c.execute("SELECT subject_code, course_number, course_id FROM course")}
        self.course_by_title = {r[0].lower(): r[1] for r in c.execute("SELECT title, course_id FROM course")}
        self.sections = {(r[0], r[1]) for r in c.execute("SELECT term_code, crn FROM section")}
        self.section_crn = {(r[0], r[1], r[2]): r[3] for r in c.execute(
            "SELECT term_code, course_id, section_number, crn FROM section")}
        self.enrolled_crn = {(r[0], r[1], r[2]): r[3] for r in c.execute(
            "SELECT e.student_id, e.term_code, s.course_id, e.crn FROM enrollment e "
            "JOIN section s ON s.term_code = e.term_code AND s.crn = e.crn")}
        self.workshop_by_title_date = {(r[0].lower(), r[1]): r[2] for r in c.execute(
            "SELECT title, workshop_date, workshop_id FROM workshop")}

    # -- students
    def student_from_email(self, raw) -> str | None:
        return self.email_to_id.get(std.normalize_email(raw))

    def student_from_id(self, raw) -> str | None:
        sid = std.normalize_student_id(raw)
        return sid if sid in self.student_ids else None

    # -- courses
    def course_from_text(self, raw) -> tuple[int | None, str | None]:
        """Return (course_id, section_number) from a code like 'Math 1510-02'
        or an exact catalog title like 'Calculus I'."""
        ref = std.parse_course(raw)
        if ref:
            return self.course_by_code.get((ref.subject_code, ref.course_number)), ref.section_number
        return self.course_by_title.get(std.clean_text(raw).lower()), None

    def resolve_crn(self, student_id: str, term_code: str, course_id: int, section_number: str | None):
        """Prefer the student's actual enrollment over whatever section the
        source named. Returns (crn or None, note or None)."""
        enrolled = self.enrolled_crn.get((student_id, term_code, course_id))
        if not enrolled:
            return None, "student not enrolled in this course this term; session kept without CRN"
        named = self.section_crn.get((term_code, course_id, section_number))
        if named and named != enrolled:
            return enrolled, f"source said section {section_number}; student is enrolled in CRN {enrolled}"
        return enrolled, None


def load_tutoring(b: ImportBatch, lk: Lookups, n: int, *, record_id, email,
                  when, course_text, minutes, modality, tutor) -> None:
    """Shared rules for WCOnline and Tutor.com rows: match student, term,
    course, and section, then insert one tutoring_session (or log why not)."""
    if not record_id:
        return b.error(n, record_id, "missing record ID")
    sid = lk.student_from_email(email)
    if not sid:
        return b.error(n, email, "email does not match a Banner student")
    session_date = std.to_iso_date(when)
    term = std.term_for_date(session_date, lk.terms)
    if not term:
        return b.error(n, when, "date is invalid or outside every term")
    course_id, section_no = lk.course_from_text(course_text)
    if not course_id:
        return b.error(n, course_text, "course not recognized in Banner catalog")
    if not (minutes and 5 <= minutes <= 240) or not modality:
        return b.error(n, f"length={minutes} location={modality}", "length missing/out of range or location unreadable")
    crn, note = lk.resolve_crn(sid, term, course_id, section_no)
    if b.insert(n, record_id,
                "INSERT INTO tutoring_session (student_id, term_code, course_id, crn, session_date, duration_min,"
                " modality, tutor_name, source_system, source_record_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (sid, term, course_id, crn, session_date, minutes, modality, tutor, b.source_system, record_id),
                duplicate="duplicate record ID (first one kept)") and note:
        b.warning(n, course_text, note)
