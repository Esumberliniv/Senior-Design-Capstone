"""Integration tests: run the real pipeline over the generated fictional exports."""
from ssa.db import foreign_key_problems, scalar
from ssa.etl.run_all import run_pipeline


def test_at_least_three_sources_loaded(pipeline_db):
    _, summary = pipeline_db
    assert summary["source_system"].nunique() >= 3
    assert (summary["loaded"] > 0).all()


def test_foreign_keys_clean(pipeline_db):
    conn, _ = pipeline_db
    assert foreign_key_problems(conn) == []


def test_injected_bad_rows_rejected_and_logged(pipeline_db):
    conn, _ = pipeline_db
    errors = {(r[0], r[1]) for r in conn.execute(
        "SELECT b.file_name, i.issue FROM import_issue i JOIN import_batch b USING(batch_id) WHERE severity='error'")}
    expected = {
        ("card_office_ids.csv", "card UID is not 8 or 14 hex digits"),
        ("wconline_appointments.csv", "duplicate record ID (first one kept)"),
        ("wconline_appointments.csv", "email does not match a Banner student"),
        ("wconline_appointments.csv", "course not recognized in Banner catalog"),
        ("tutorcom_sessions.csv", "course not recognized in Banner catalog"),
        ("tutorcom_sessions.csv", "date is invalid or outside every term"),
        ("eab_navigate_appointments.csv", "student ID invalid or not in Banner"),
        ("eab_navigate_appointments.csv", "unrecognized appointment status"),
        ("forms_workshop_signin.xlsx", "duplicate sign-in for same workshop (first one kept)"),
        ("forms_workshop_signin.xlsx", "no scheduled workshop with this title on this date"),
    }
    assert expected <= errors


def test_read_equals_loaded_plus_rejected(pipeline_db):
    _, summary = pipeline_db
    assert (summary["read"] == summary["loaded"] + summary["rejected"]).all()


def test_tutoring_crn_matches_student_enrollment(pipeline_db):
    conn, _ = pipeline_db
    mismatched = scalar(conn, """
        SELECT COUNT(*) FROM tutoring_session t
         WHERE t.crn IS NOT NULL AND NOT EXISTS (
               SELECT 1 FROM enrollment e JOIN section s ON s.term_code = e.term_code AND s.crn = e.crn
                WHERE e.student_id = t.student_id AND e.term_code = t.term_code
                  AND e.crn = t.crn AND s.course_id = t.course_id)""")
    assert mismatched == 0


def test_tutoring_without_crn_is_flagged(pipeline_db):
    conn, _ = pipeline_db
    no_crn = scalar(conn, "SELECT COUNT(*) FROM tutoring_session WHERE crn IS NULL")
    warnings = scalar(conn, "SELECT COUNT(*) FROM import_issue WHERE issue LIKE 'student not enrolled%'")
    assert no_crn == warnings > 0


def test_service_dates_fall_inside_their_term(pipeline_db):
    conn, _ = pipeline_db
    assert scalar(conn, """SELECT COUNT(*) FROM tutoring_session t JOIN term USING(term_code)
                           WHERE t.session_date NOT BETWEEN start_date AND end_date""") == 0


def test_crn_reused_across_terms(pipeline_db):
    """Banner reuses CRNs between terms, which is why sections are keyed by (term, crn)."""
    conn, _ = pipeline_db
    assert scalar(conn, "SELECT COUNT(*) FROM (SELECT crn FROM section GROUP BY crn HAVING COUNT(*) > 1)") > 0


def test_in_progress_term_has_no_final_grades(pipeline_db):
    conn, _ = pipeline_db
    assert scalar(conn, "SELECT COUNT(*) FROM enrollment WHERE term_code='202640' AND final_grade IS NOT NULL") == 0


def test_one_active_card_per_student(pipeline_db):
    conn, _ = pipeline_db
    assert scalar(conn, "SELECT MAX(n) FROM (SELECT COUNT(*) n FROM id_card WHERE status='active' GROUP BY student_id)") == 1


def test_demo_cards_are_meaningful(pipeline_db):
    """The README's demo cards must show something: the active card belongs to a student who used
    tutoring, coaching and a workshop; the lost card is stored as lost."""
    conn, _ = pipeline_db
    active = conn.execute("SELECT student_id, status FROM id_card WHERE card_uid = '04A1B2C3D4E5F6'").fetchone()
    assert active is not None and active[1] == "active"
    services = scalar(conn, "SELECT COUNT(DISTINCT service_type) FROM v_service_contact WHERE student_id = ?", (active[0],))
    assert services == 3
    assert scalar(conn, "SELECT status FROM id_card WHERE card_uid = '04DEADBEEF0001'") == "lost"


def test_pipeline_is_repeatable(tmp_path, pipeline_db):
    conn, first = pipeline_db
    from ssa.db import get_connection
    other = get_connection(tmp_path / "again.db")
    second = run_pipeline(other)
    assert first[["read", "loaded", "rejected"]].equals(second[["read", "loaded", "rejected"]])
    other.close()


# ----------------------------------------------------------------------------- robustness (code review fixes)
def _messy_copy(tmp_path):
    """Copy the raw files and append rows that used to crash the import."""
    import shutil

    import pandas as pd

    from ssa.db import RAW_DIR
    raw = tmp_path / "raw"
    shutil.copytree(RAW_DIR, raw)

    def append(name, rows):
        df = pd.read_csv(raw / name, dtype=str, keep_default_na=False)
        pd.concat([df, pd.DataFrame(rows)]).to_csv(raw / name, index=False)

    students = pd.read_csv(raw / "banner_students.csv", dtype=str)
    eab = pd.read_csv(raw / "eab_navigate_appointments.csv", dtype=str, keep_default_na=False)
    append("banner_students.csv", [
        {**students.iloc[0].to_dict(), "SPRIDEN_ID": "A09999998", "EMAIL": "new.one@students.example.edu",
         "CLASS_LEVEL": "senior"},                                   # lower case: accepted as Senior
        {**students.iloc[0].to_dict(), "SPRIDEN_ID": "A09999999", "EMAIL": "new.two@students.example.edu",
         "CLASS_LEVEL": "SR"},                                       # unknown level: rejected
        students.iloc[1].to_dict(),                                  # duplicate student: rejected
    ])
    append("eab_navigate_appointments.csv", [
        eab.iloc[0].to_dict(),                                       # duplicate appointment: rejected
        {**eab.iloc[0].to_dict(), "Appointment ID": "NAV-77777",
         "Appointment Date": "2026-09-15 10:00", "Term": "SP26"},    # label disagrees with date
    ])
    append("card_office_ids.csv", [{"Card UID": "04:11:22:33:44:55:66", "Banner ID": students.iloc[2]["SPRIDEN_ID"],
                                    "Issued": "09/01/2026", "Card Status": "ACTIVE"}])   # second active card
    return raw


def test_bad_rows_are_logged_not_fatal(tmp_path):
    from ssa.db import get_connection
    conn = get_connection(tmp_path / "messy.db")
    summary = run_pipeline(conn, _messy_copy(tmp_path))
    assert (summary["read"] == summary["loaded"] + summary["rejected"]).all()
    issues = {r[0] for r in conn.execute("SELECT issue FROM import_issue")}
    assert "unknown class level" in issues
    assert "duplicate student ID or email" in issues
    assert "duplicate appointment ID (first one kept)" in issues
    assert "duplicate card UID, or a second ACTIVE card for this student" in issues
    assert scalar(conn, "SELECT class_level FROM student WHERE student_id='A09999998'") == "Senior"
    # the appointment date decides the term, not the typed label
    assert scalar(conn, "SELECT term_code FROM coaching_appointment WHERE source_record_id='NAV-77777'") == "202640"
    conn.close()


def test_failed_build_keeps_existing_database(tmp_path, monkeypatch):
    from ssa.db import get_connection
    from ssa.etl import run_all
    db = tmp_path / "live.db"
    run_all.build_database(db)
    before = scalar(get_connection(db), "SELECT COUNT(*) FROM student")

    def boom(conn, raw_dir=None):
        raise RuntimeError("simulated failure")
    monkeypatch.setattr(run_all, "run_pipeline", boom)
    try:
        run_all.build_database(db)
    except RuntimeError:
        pass
    assert scalar(get_connection(db), "SELECT COUNT(*) FROM student") == before
