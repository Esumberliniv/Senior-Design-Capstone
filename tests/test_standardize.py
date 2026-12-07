import pytest

from ssa import standardize as s


@pytest.mark.parametrize("raw, expected", [
    ("12345", "A00012345"),
    ("a12345", "A00012345"),
    (" A00012345 ", "A00012345"),
    ("00012345", "A00012345"),
    (12345, "A00012345"),
    ("12345.0", "A00012345"),
    ("XYZ", None),
    ("", None),
    ("0", None),
    ("123456789", None),
    (None, None),
])
def test_normalize_student_id(raw, expected):
    assert s.normalize_student_id(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("  Ana.Rivera@Example.EDU ", "ana.rivera@example.edu"),
    ("not-an-email", None),
    (None, None),
])
def test_normalize_email(raw, expected):
    assert s.normalize_email(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("MATH 1510", ("MATH", "1510", None)),
    ("MATH1510", ("MATH", "1510", None)),
    ("math 1510", ("MATH", "1510", None)),
    ("Math 1510-02", ("MATH", "1510", "002")),
    ("MATH-1510-002", ("MATH", "1510", "002")),
    ("chem 1210 sec 3", ("CHEM", "1210", "003")),
    ("CHEM 1210 Section 01", ("CHEM", "1210", "001")),
    ("Calculus I (MATH 1510)", ("MATH", "1510", None)),
    ("Calculus I", None),
    ("", None),
])
def test_parse_course(raw, expected):
    result = s.parse_course(raw)
    assert (tuple(result) if result else None) == expected


@pytest.mark.parametrize("raw, expected", [
    ("2026-10-05", "2026-10-05"),
    ("10/05/2026", "2026-10-05"),
    ("10/5/26", "2026-10-05"),
    ("2026-10-05T14:30:00Z", "2026-10-05"),
    ("2026-10-06T03:30:00Z", "2026-10-05"),      # UTC after midnight = evening before, campus time
    ("2026-10-05T14:30:00.123-05:00", "2026-10-05"),
    ("10/05/2026 2:30 PM", "2026-10-05"),
    ("garbage", None),
    ("nan", None),
])
def test_to_iso_date(raw, expected):
    assert s.to_iso_date(raw) == expected


def test_to_iso_datetime_keeps_time():
    assert s.to_iso_datetime("10/05/2026 2:30 PM") == "2026-10-05 14:30:00"


def test_utc_converted_to_campus_time():
    assert s.to_iso_datetime("2026-10-05T19:30:00Z") == "2026-10-05 14:30:00"   # CDT = UTC-5


def test_clean_text():
    assert s.clean_text("  Math   Lab ") == "Math Lab" and s.clean_text(None) == ""


@pytest.mark.parametrize("raw, expected", [
    ("202640", "202640"),
    ("Fall 2026", "202640"),
    ("FA26", "202640"),
    ("fall2026", "202640"),
    ("2026 Fall", "202640"),
    ("Spring 2026", "202610"),
    ("SP26", "202610"),
    ("Summer '26", "202620"),
    ("Winter 2026", None),
    ("202650", None),
])
def test_normalize_term(raw, expected):
    assert s.normalize_term(raw) == expected


def test_term_desc():
    assert s.term_desc("202640") == "Fall 2026"


TERMS = [("202610", "2026-01-12", "2026-05-08"), ("202640", "2026-08-24", "2026-12-11")]


@pytest.mark.parametrize("raw, expected", [
    ("2026-01-12", "202610"),   # first day inclusive
    ("2026-05-08", "202610"),   # last day inclusive
    ("09/15/2026", "202640"),
    ("2026-07-01", None),       # between terms
])
def test_term_for_date(raw, expected):
    assert s.term_for_date(raw, TERMS) == expected


@pytest.mark.parametrize("raw, expected", [
    ("In Person", "in_person"), ("F2F", "in_person"), ("Online", "online"),
    ("Zoom", "online"), ("e-Tutoring", "online"), ("carrier pigeon", None),
])
def test_normalize_modality(raw, expected):
    assert s.normalize_modality(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("Completed", "completed"), ("Showed", "completed"), ("No Show", "no_show"),
    ("no-show", "no_show"), ("Canceled", "cancelled"), ("Rescheduled", None),
])
def test_normalize_appt_status(raw, expected):
    assert s.normalize_appt_status(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("60", 60), ("45 min", 45), ("1:15", 75), ("1.5 hrs", 90), (30.0, 30), ("", None), ("abc", None),
])
def test_normalize_duration(raw, expected):
    assert s.normalize_duration(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("b+", "B+"), (" A ", "A"), ("C -", "C-"), ("E", None), (None, None),
])
def test_normalize_grade(raw, expected):
    assert s.normalize_grade(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("04:a2:3f:1b:9c:5e:80", "04A23F1B9C5E80"),
    ("04 A2 3F 1B 9C 5E 80", "04A23F1B9C5E80"),
    ("de-ad-be-ef", "DEADBEEF"),
    ("04A23F", None),          # wrong length
    ("ZZ:ZZ:ZZ:ZZ", None),     # not hex
])
def test_normalize_card_uid(raw, expected):
    assert s.normalize_card_uid(raw) == expected
