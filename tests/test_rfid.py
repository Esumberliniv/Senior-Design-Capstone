from ssa import rfid


def scan_count(conn):
    return conn.execute("SELECT COUNT(*) FROM card_scan").fetchone()[0]


def test_lookup_active_card_any_format(tiny_db):
    found = rfid.lookup_card(tiny_db, "aa:aa:aa:aa")
    assert found.ok and found.student["student_id"] == "A00000001"
    assert scan_count(tiny_db) == 1


def test_lookup_lost_card(tiny_db):
    found = rfid.lookup_card(tiny_db, "BB BB BB BB")
    assert found.result == "inactive_card" and found.card_status == "lost"
    logged = tiny_db.execute("SELECT student_id, result FROM card_scan").fetchone()
    assert tuple(logged) == ("A00000002", "inactive_card")          # holder recorded for audit


def test_lookup_unknown_and_malformed(tiny_db):
    assert rfid.lookup_card(tiny_db, "CCCCCCCC").result == "unknown_card"
    assert rfid.lookup_card(tiny_db, "hello").result == "invalid_format"
    results = [r[0] for r in tiny_db.execute("SELECT result FROM card_scan ORDER BY scan_id")]
    assert results == ["unknown_card", "invalid_format"]          # failures are audited too


def test_record_attendance_then_duplicate(tiny_db):
    first = rfid.record_attendance(tiny_db, "04:A1:B2:C3:D4:E5:F6", workshop_id=2)
    assert first.result == "checked_in"
    again = rfid.record_attendance(tiny_db, "04a1b2c3d4e5f6", workshop_id=2)
    assert again.result == "duplicate"
    row = tiny_db.execute("SELECT method FROM workshop_attendance WHERE workshop_id=2 AND student_id='A00000002'").fetchone()
    assert row[0] == "rfid"
    assert tiny_db.execute("SELECT COUNT(*) FROM workshop_attendance WHERE workshop_id=2").fetchone()[0] == 1


def test_lost_card_cannot_check_in(tiny_db):
    res = rfid.record_attendance(tiny_db, "BBBBBBBB", workshop_id=2)
    assert res.result == "inactive_card"
    assert tiny_db.execute("SELECT COUNT(*) FROM workshop_attendance WHERE workshop_id=2").fetchone()[0] == 0


def test_rfid_check_in_shows_in_reports(tiny_db):
    from ssa.reports import run_report
    rfid.record_attendance(tiny_db, "AAAAAAAA", workshop_id=2)
    df = run_report(tiny_db, "workshop_attendance", term="202640")
    assert df.iloc[0]["via_rfid"] == 1


def test_participation_summary(tiny_db):
    s = rfid.participation_summary(tiny_db, "A00000001")
    services = {(r["term"], r["service_type"]): r["contacts"] for r in s["services"].to_dict("records")}
    assert services == {("Spring 2026", "Tutoring"): 3, ("Spring 2026", "Coaching"): 1,
                        ("Spring 2026", "Workshop"): 1, ("Fall 2026", "Tutoring"): 1}
    assert len(s["courses"]) == 3
    assert "in progress" in set(s["courses"]["final_grade"])


def test_upcoming_workshops(tiny_db):
    df = rfid.upcoming_workshops(tiny_db, on_or_after="2026-11-27")
    assert list(df["title"]) == ["Study Skills Bootcamp", "Preparing for Finals"]
