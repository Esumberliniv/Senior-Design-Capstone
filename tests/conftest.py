"""Shared fixtures.

`tiny_db` is a hand-built database small enough that every report's correct
answer can be worked out on paper (see the expected values in test_reports.py).
`pipeline_db` runs the real import pipeline over the generated fictional files.
"""
import sqlite3

import pytest

from ssa import generate_data
from ssa.db import RAW_DIR, create_schema, get_connection
from ssa.etl import banner
from ssa.etl.run_all import run_pipeline


@pytest.fixture
def tiny_db(tmp_path) -> sqlite3.Connection:
    conn = get_connection(tmp_path / "tiny.db")
    create_schema(conn)
    banner.load_grade_scale(conn)
    conn.executescript("""
        INSERT INTO term VALUES ('202610','Spring 2026','2026-01-12','2026-05-08'),
                                ('202640','Fall 2026','2026-08-24','2026-12-11');
        INSERT INTO course VALUES (1,'MATH','1510','Calculus I',4), (2,'ENGL','1010','Composition I',3);
        -- CRN 10101 is reused in Fall 2026 for a different course: (term, crn) is the key
        INSERT INTO section VALUES ('202610','10101',1,'001','Dr. A'), ('202610','10102',1,'002','Dr. B'),
                                   ('202610','10201',2,'001','Dr. C'), ('202640','10101',2,'001','Dr. C');
        INSERT INTO student VALUES ('A00000001','Ana','Alpha','ana@ex.edu','Freshman','Biology'),
                                   ('A00000002','Ben','Beta','ben@ex.edu','Senior','Nursing'),
                                   ('A00000003','Cy','Gamma','cy@ex.edu','Freshman','Undeclared');
        INSERT INTO enrollment VALUES
            ('A00000001','202610','10101','C','B'),   -- MATH, 3 tutoring sessions, improved
            ('A00000001','202610','10201','B','B'),   -- ENGL, 0 sessions, same
            ('A00000002','202610','10102','B','C'),   -- MATH, 1 session, declined
            ('A00000003','202610','10201','A','A'),   -- ENGL, 0 sessions, same
            ('A00000001','202640','10101','B',NULL);  -- ENGL Fall 2026, in progress
        INSERT INTO tutoring_session (student_id, term_code, course_id, crn, session_date, duration_min, modality,
                                      tutor_name, source_system, source_record_id) VALUES
            ('A00000001','202610',1,'10101','2026-02-01',60,'in_person','T','WCOnline','w1'),
            ('A00000001','202610',1,'10101','2026-02-08',60,'in_person','T','WCOnline','w2'),
            ('A00000001','202610',1,'10101','2026-03-01',30,'online','T','Tutor.com','t1'),
            ('A00000002','202610',1,'10102','2026-02-10',60,'in_person','T','WCOnline','w3'),
            ('A00000003','202610',1,NULL,'2026-02-11',45,'online','T','Tutor.com','t2'),  -- not enrolled in MATH
            ('A00000001','202640',2,'10101','2026-09-15',30,'in_person','T','WCOnline','w4');
        INSERT INTO coaching_appointment (student_id, term_code, appt_date, coach_name, reason, status,
                                          source_record_id) VALUES
            ('A00000001','202610','2026-02-02','C','Study Skills','completed','n1'),
            ('A00000001','202610','2026-02-09','C','Study Skills','no_show','n2'),
            ('A00000002','202610','2026-02-03','C','Planning','completed','n3');
        INSERT INTO workshop VALUES (1,'202610','Study Skills Bootcamp','Study Skills','2026-02-01','F'),
                                    (2,'202640','Preparing for Finals','Study Skills','2026-12-03','F');
        INSERT INTO workshop_attendance VALUES (1,'A00000001','2026-02-01 15:00:00','forms'),
                                               (1,'A00000003','2026-02-01 15:02:00','forms');
        INSERT INTO id_card VALUES ('AAAAAAAA','A00000001','2025-08-20','active'),
                                   ('BBBBBBBB','A00000002','2025-08-18','lost'),
                                   ('04A1B2C3D4E5F6','A00000002','2025-08-20','active');
    """)
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def pipeline_db(tmp_path_factory):
    if not (RAW_DIR / "banner_students.csv").exists():
        generate_data.main()
    conn = get_connection(tmp_path_factory.mktemp("etl") / "full.db")
    summary = run_pipeline(conn)
    yield conn, summary
    conn.close()
