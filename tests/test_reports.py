"""Each report checked against answers worked out by hand from tiny_db (conftest.py)."""
import re

import pandas as pd
import pytest

from ssa.reports import REPORTS, run_report


def rows(df, key):
    return {r[key]: r for r in df.to_dict("records")}


def test_tutoring_by_course(tiny_db):
    df = run_report(tiny_db, "tutoring_by_course", term="202610")
    assert len(df) == 1
    r = df.iloc[0]
    assert r["course"] == "MATH 1510"
    assert r["sessions"] == 5
    assert r["tutored_students"] == 3           # includes Cy, who isn't enrolled in MATH
    assert r["enrolled_students"] == 2          # not inflated by the 5 tutoring rows
    assert r["reach_pct"] == 100.0              # both enrolled MATH students were tutored
    assert r["tutoring_hours"] == pytest.approx(4.25, abs=0.051)
    assert (r["wconline_sessions"], r["tutorcom_sessions"]) == (3, 2)


def test_tutoring_by_course_filters(tiny_db):
    assert len(run_report(tiny_db, "tutoring_by_course", subject="ENGL")) == 1         # Fall 2026 only
    seniors = run_report(tiny_db, "tutoring_by_course", term="202610", class_level="Senior")
    assert seniors.iloc[0]["sessions"] == 1 and seniors.iloc[0]["enrolled_students"] == 1


def test_participation_by_service(tiny_db):
    by = rows(run_report(tiny_db, "participation_by_service", term="202610"), "service_type")
    assert (by["Tutoring"]["students"], by["Tutoring"]["contacts"]) == (3, 5)
    assert (by["Coaching"]["students"], by["Coaching"]["contacts"]) == (2, 2)   # no-show excluded
    assert (by["Workshop"]["students"], by["Workshop"]["contacts"]) == (2, 2)
    assert by["Tutoring"]["pct_of_enrolled"] == 100.0
    assert by["Coaching"]["pct_of_enrolled"] == pytest.approx(66.7)


def test_participation_service_filter(tiny_db):
    df = run_report(tiny_db, "participation_by_service", service_type="Coaching")
    assert set(df["service_type"]) == {"Coaching"}


def test_multi_service_students(tiny_db):
    df = run_report(tiny_db, "multi_service_students", term="202610")
    assert dict(zip(df["student_id"], df["services_used"])) == {
        "A00000001": 3, "A00000002": 2, "A00000003": 2}
    assert df.iloc[0]["student_id"] == "A00000001"           # most services first
    only3 = run_report(tiny_db, "multi_service_students", term="202610", min_services=3)
    assert list(only3["student_id"]) == ["A00000001"]


def test_tutoring_frequency(tiny_db):
    df = run_report(tiny_db, "tutoring_frequency", term="202610")
    assert dict(zip(df["frequency"], df["enrollments"])) == {
        "0 sessions": 2, "1 session": 1, "2-3 sessions": 1}
    assert df["pct_of_term"].sum() == pytest.approx(100.0)
    # among the 2 tutored enrollments: one had 1 session, one had 2-3; the 0 bucket has no share
    by = dict(zip(df["frequency"], df["pct_of_tutored"]))
    assert by["1 session"] == 50.0 and by["2-3 sessions"] == 50.0 and pd.isna(by["0 sessions"])


def test_grade_patterns(tiny_db):
    by = rows(run_report(tiny_db, "grade_patterns"), "tutoring_frequency")
    assert set(by) == {"0 sessions", "1 session", "2-3 sessions"}     # in-progress Fall 2026 excluded
    assert by["0 sessions"]["enrollments"] == 2 and by["0 sessions"]["pct_same"] == 100.0
    assert by["1 session"]["avg_change"] == -1.0 and by["1 session"]["pct_declined"] == 100.0
    assert by["2-3 sessions"]["avg_change"] == 1.0 and by["2-3 sessions"]["pct_improved"] == 100.0


def test_grade_transitions_tutored_filter(tiny_db):
    tutored = run_report(tiny_db, "grade_transitions", tutored=1)
    assert tutored["enrollments"].sum() == 2
    untutored = run_report(tiny_db, "grade_transitions", tutored=0)
    assert untutored["enrollments"].sum() == 2


def test_workshop_attendance_includes_empty_workshops(tiny_db):
    df = run_report(tiny_db, "workshop_attendance")
    assert dict(zip(df["title"], df["attendees"])) == {"Study Skills Bootcamp": 2, "Preparing for Finals": 0}


@pytest.mark.parametrize("key", list(REPORTS))
def test_every_report_runs_with_no_filters(tiny_db, key):
    run_report(tiny_db, key)


def test_unknown_filter_rejected(tiny_db):
    with pytest.raises(ValueError):
        run_report(tiny_db, "grade_patterns", semester="202610")


def test_none_means_no_filter(tiny_db):
    a = run_report(tiny_db, "participation_by_service", term=None)
    b = run_report(tiny_db, "participation_by_service")
    assert a.equals(b)


def test_filters_a_report_does_not_use_are_ignored(tiny_db):
    a = run_report(tiny_db, "participation_by_service", term="202610", subject="MATH", tutored=1)
    b = run_report(tiny_db, "participation_by_service", term="202610")
    assert a.equals(b)


@pytest.mark.parametrize("key", list(REPORTS))
def test_report_sql_parameters_match_declared_filters(key):
    """Catches drift: a :param in the SQL with no filter (or a filter the SQL never uses)."""
    report = REPORTS[key]
    assert set(re.findall(r":(\w+)", report.sql)) == set(report.filters)


def test_workshop_class_level_filter_keeps_every_workshop(tiny_db):
    # Workshop 1's attendees are both freshmen; filtering to seniors must show it with 0, not drop it
    df = run_report(tiny_db, "workshop_attendance", class_level="Senior")
    assert len(df) == 2 and df["attendees"].tolist() == [0, 0]
