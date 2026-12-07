"""Pure functions that convert messy source values into the canonical standards.

Every function returns a canonical value, or None when the input cannot be
interpreted. Callers (the ETL loaders) record a None as an import issue rather
than guessing. See docs/data_standards.md for the rules these implement.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Iterable, NamedTuple
from zoneinfo import ZoneInfo

# Shared value lists (the schema's CHECK constraints use the same values)
CAMPUS_TZ = ZoneInfo("America/Chicago")          # fictional campus time zone
CLASS_LEVELS = ["Freshman", "Sophomore", "Junior", "Senior"]
SERVICE_TYPES = ["Tutoring", "Coaching", "Workshop"]
GRADE_POINTS = {
    "A": 4.0, "A-": 3.7, "B+": 3.3, "B": 3.0, "B-": 2.7, "C+": 2.3,
    "C": 2.0, "C-": 1.7, "D+": 1.3, "D": 1.0, "F": 0.0,
}


def clean_text(raw) -> str:
    """Collapse whitespace: '  Math   Lab ' -> 'Math Lab'. None -> ''."""
    return " ".join(str(raw if raw is not None else "").split())


# --------------------------------------------------------------------- students
_ID_RE = re.compile(r"^[Aa]?0*(\d{1,8})$")


def normalize_student_id(raw) -> str | None:
    """'12345', 'a12345', ' A00012345 ' -> 'A00012345'."""
    text = clean_text(raw).replace(" ", "").removesuffix(".0")   # Excel turns 12345 into 12345.0
    m = _ID_RE.match(text)
    if not m or int(m.group(1)) == 0:
        return None
    return "A" + m.group(1).zfill(8)


_EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")


def normalize_email(raw) -> str | None:
    """Trim and lower-case; None if it is not shaped like an email."""
    text = clean_text(raw).lower()
    return text if _EMAIL_RE.match(text) else None


# --------------------------------------------------------------------- courses
class CourseRef(NamedTuple):
    subject_code: str
    course_number: str
    section_number: str | None


_COURSE_RE = re.compile(
    r"(?<![A-Za-z])([A-Za-z]{2,4})\s*[-_ ]?\s*(\d{4})"          # subject + number
    r"(?:\s*[-./ ]\s*(?:sec(?:tion)?\.?\s*)?(\d{1,3})(?!\d))?",  # optional section
    re.IGNORECASE,
)


def parse_course(raw) -> CourseRef | None:
    """'Math 1510-02', 'MATH1510', 'chem 1210 sec 3', 'Calculus I (MATH 1510)'
    -> CourseRef('MATH', '1510', '002' | None)."""
    m = _COURSE_RE.search(clean_text(raw))
    if not m:
        return None
    subject, number, section = m.groups()
    return CourseRef(subject.upper(), number, format_section_number(section))


def format_section_number(raw) -> str | None:
    """2, '02', '002' -> '002'."""
    text = clean_text(raw)
    if not text.isdigit() or not 1 <= int(text) <= 999:
        return None
    return text.zfill(3)


# --------------------------------------------------------------------- dates
_FORMATS = (
    "%m/%d/%Y %I:%M %p", "%m/%d/%Y %I:%M:%S %p", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%m/%d/%y %H:%M",
    "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d", "%d-%b-%Y", "%b %d, %Y",
)


def parse_datetime(raw) -> datetime | None:
    """Parse a date or date-time in any supported format.
    Times with a UTC offset (e.g. '...T19:30:00Z') are converted to campus time."""
    if isinstance(raw, datetime):
        dt = raw
    elif isinstance(raw, date):
        return datetime(raw.year, raw.month, raw.day)
    else:
        text = clean_text(raw)
        try:
            dt = datetime.fromisoformat(text)             # ISO 8601, with or without offset
        except ValueError:
            for fmt in _FORMATS:
                try:
                    return datetime.strptime(text, fmt)
                except ValueError:
                    continue
            return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(CAMPUS_TZ).replace(tzinfo=None)
    return dt


def to_iso_date(raw) -> str | None:
    dt = parse_datetime(raw)
    return dt.strftime("%Y-%m-%d") if dt else None


def to_iso_datetime(raw) -> str | None:
    dt = parse_datetime(raw)
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


# --------------------------------------------------------------------- terms
SEASON_CODES = {"spring": "10", "summer": "20", "fall": "40"}
_SEASON_ALIASES = {
    "sp": "spring", "spr": "spring", "spring": "spring",
    "su": "summer", "sum": "summer", "summer": "summer",
    "fa": "fall", "fal": "fall", "fall": "fall", "autumn": "fall",
}


def normalize_term(raw) -> str | None:
    """'202640', 'Fall 2026', 'FA26', '2026 Fall', 'fall2026' -> '202640'."""
    text = clean_text(raw).lower()
    if re.fullmatch(r"\d{4}[124]0", text):
        return text
    if m := re.fullmatch(r"([a-z]+)\s*'?(\d{2}|\d{4})", text):       # season first
        season, year = m.groups()
    elif m := re.fullmatch(r"(\d{4})\s*([a-z]+)", text):              # year first
        year, season = m.groups()
    else:
        return None
    season = _SEASON_ALIASES.get(season)
    if season is None:
        return None
    if len(year) == 2:
        year = "20" + year
    return year + SEASON_CODES[season]


def term_desc(term_code: str) -> str:
    seasons = {v: k.title() for k, v in SEASON_CODES.items()}
    return f"{seasons[term_code[4:]]} {term_code[:4]}"


def term_for_date(raw_date, terms: Iterable[tuple[str, str, str]]) -> str | None:
    """Find the term whose [start_date, end_date] contains the date.
    `terms` is an iterable of (term_code, start_date, end_date) ISO strings."""
    d = to_iso_date(raw_date)
    if d is None:
        return None
    return next((code for code, start, end in terms if start <= d <= end), None)


# --------------------------------------------------------------------- enums
def _variants(table: dict[str, list[str]]) -> dict[str, str]:
    """{'in_person': ['f2f', ...]} -> {'f2f': 'in_person', ...}"""
    return {variant: canonical for canonical, variants in table.items() for variant in variants}


_MODALITY = _variants({
    "in_person": ["in person", "in-person", "inperson", "f2f", "face to face", "face-to-face", "on campus", "walk-in"],
    "online": ["online", "virtual", "zoom", "teams", "remote", "chat", "e-tutoring", "etutoring"],
})
_APPT_STATUS = _variants({
    "completed": ["completed", "complete", "showed", "attended", "checked out", "done"],
    "no_show": ["no show", "no-show", "noshow", "missed", "did not attend"],
    "cancelled": ["cancelled", "canceled", "cancel", "cancelled by student", "cancelled by staff"],
})


def normalize_modality(raw) -> str | None:
    return _MODALITY.get(clean_text(raw).lower())


def normalize_appt_status(raw) -> str | None:
    return _APPT_STATUS.get(clean_text(raw).lower())


def normalize_duration(raw) -> int | None:
    """'60', '60 min', '1:15', '1.5 hrs', 45.0 -> integer minutes."""
    text = clean_text(raw).lower()
    if m := re.fullmatch(r"(\d+):(\d{2})", text):
        return int(m.group(1)) * 60 + int(m.group(2))
    if m := re.fullmatch(r"(\d+(?:\.\d+)?)\s*(h|hr|hrs|hour|hours)", text):
        return round(float(m.group(1)) * 60)
    if m := re.fullmatch(r"(\d+(?:\.\d+)?)\s*(m|min|mins|minutes)?", text):
        return round(float(m.group(1)))
    return None


# --------------------------------------------------------------------- grades
def normalize_grade(raw) -> str | None:
    text = clean_text(raw).upper().replace(" ", "")
    return text if text in GRADE_POINTS else None


# --------------------------------------------------------------------- RFID/NFC
def normalize_card_uid(raw) -> str | None:
    """'04:a2:3f:1b:9c:5e:80', '04 A2 3F 1B 9C 5E 80', '04a23f1b9c5e80'
    -> '04A23F1B9C5E80'. Accepts 4-byte (8 hex) or 7-byte (14 hex) UIDs."""
    text = re.sub(r"[\s:\-]", "", clean_text(raw)).upper()
    if not re.fullmatch(r"[0-9A-F]+", text) or len(text) not in (8, 14):
        return None
    return text
