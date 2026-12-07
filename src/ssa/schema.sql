-- Student Success Data Integration & Analytics System
-- SQLite schema. ALL DATA IS FICTIONAL.
-- Conventions: Banner-style identifiers (see docs/data_standards.md)
--   student_id : 'A' + 8 digits          e.g. A00012345
--   term_code  : YYYYTT (10=Spring, 20=Summer, 40=Fall)   e.g. 202640
--   course     : subject_code + course_number              e.g. MATH 1510
--   section    : (term_code, crn) with 3-digit section_number e.g. 202640 / 40123 / 002
--   dates      : ISO 8601 text (YYYY-MM-DD or YYYY-MM-DD HH:MM:SS)

-- ---------------------------------------------------------------- reference
CREATE TABLE term (
    term_code   TEXT PRIMARY KEY CHECK (term_code GLOB '[0-9][0-9][0-9][0-9][124]0'),
    term_desc   TEXT NOT NULL,
    start_date  TEXT NOT NULL,
    end_date    TEXT NOT NULL,
    CHECK (start_date < end_date)
);

CREATE TABLE grade_scale (
    letter      TEXT PRIMARY KEY,
    points      REAL NOT NULL,
    sort_order  INTEGER NOT NULL UNIQUE
);

-- Catalog course (exists independent of any term)
CREATE TABLE course (
    course_id      INTEGER PRIMARY KEY,
    subject_code   TEXT NOT NULL CHECK (subject_code = UPPER(subject_code) AND length(subject_code) BETWEEN 2 AND 4),
    course_number  TEXT NOT NULL CHECK (course_number GLOB '[0-9][0-9][0-9][0-9]'),
    title          TEXT NOT NULL,
    credit_hours   INTEGER NOT NULL CHECK (credit_hours BETWEEN 0 AND 6),
    UNIQUE (subject_code, course_number)
);

-- Course offering in a specific term (Banner CRN is unique within a term)
CREATE TABLE section (
    term_code       TEXT NOT NULL REFERENCES term(term_code),
    crn             TEXT NOT NULL CHECK (crn GLOB '[0-9][0-9][0-9][0-9][0-9]'),
    course_id       INTEGER NOT NULL REFERENCES course(course_id),
    section_number  TEXT NOT NULL CHECK (section_number GLOB '[0-9][0-9][0-9]'),
    instructor      TEXT,
    PRIMARY KEY (term_code, crn),
    UNIQUE (term_code, course_id, section_number)
);

-- ---------------------------------------------------------------- people
CREATE TABLE student (
    student_id   TEXT PRIMARY KEY CHECK (student_id GLOB 'A[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
    first_name   TEXT NOT NULL,
    last_name    TEXT NOT NULL,
    email        TEXT NOT NULL UNIQUE CHECK (email = LOWER(email)),
    class_level  TEXT NOT NULL CHECK (class_level IN ('Freshman','Sophomore','Junior','Senior')),
    major        TEXT
);

-- Fictional RFID/NFC campus card. A student may have several cards over time
-- (lost/replaced); only one should be active.
CREATE TABLE id_card (
    card_uid     TEXT PRIMARY KEY CHECK (card_uid GLOB '[0-9A-F]*' AND length(card_uid) IN (8, 14)),
    student_id   TEXT NOT NULL REFERENCES student(student_id),
    issued_date  TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','lost','revoked'))
);
CREATE UNIQUE INDEX ux_id_card_one_active ON id_card(student_id) WHERE status = 'active';

-- ---------------------------------------------------------------- academics
CREATE TABLE enrollment (
    student_id     TEXT NOT NULL REFERENCES student(student_id),
    term_code      TEXT NOT NULL,
    crn            TEXT NOT NULL,
    midterm_grade  TEXT REFERENCES grade_scale(letter),
    final_grade    TEXT REFERENCES grade_scale(letter),
    PRIMARY KEY (student_id, term_code, crn),
    FOREIGN KEY (term_code, crn) REFERENCES section(term_code, crn)
);

-- ---------------------------------------------------------------- services
CREATE TABLE tutoring_session (
    session_id        INTEGER PRIMARY KEY,
    student_id        TEXT NOT NULL REFERENCES student(student_id),
    term_code         TEXT NOT NULL REFERENCES term(term_code),
    course_id         INTEGER NOT NULL REFERENCES course(course_id),
    crn               TEXT,             -- resolved from enrollment when source lacks section
    session_date      TEXT NOT NULL,
    duration_min      INTEGER NOT NULL CHECK (duration_min BETWEEN 5 AND 240),
    modality          TEXT NOT NULL CHECK (modality IN ('in_person','online')),
    tutor_name        TEXT,
    source_system     TEXT NOT NULL CHECK (source_system IN ('WCOnline','Tutor.com')),
    source_record_id  TEXT NOT NULL,
    UNIQUE (source_system, source_record_id),
    FOREIGN KEY (term_code, crn) REFERENCES section(term_code, crn)
);

CREATE TABLE coaching_appointment (
    appt_id           INTEGER PRIMARY KEY,
    student_id        TEXT NOT NULL REFERENCES student(student_id),
    term_code         TEXT NOT NULL REFERENCES term(term_code),
    appt_date         TEXT NOT NULL,
    coach_name        TEXT,
    reason            TEXT,
    status            TEXT NOT NULL CHECK (status IN ('completed','no_show','cancelled')),
    source_system     TEXT NOT NULL DEFAULT 'EAB Navigate',
    source_record_id  TEXT NOT NULL UNIQUE
);

CREATE TABLE workshop (
    workshop_id    INTEGER PRIMARY KEY,
    term_code      TEXT NOT NULL REFERENCES term(term_code),
    title          TEXT NOT NULL,
    topic          TEXT NOT NULL,
    workshop_date  TEXT NOT NULL,
    facilitator    TEXT,
    UNIQUE (title, workshop_date)
);

CREATE TABLE workshop_attendance (
    workshop_id    INTEGER NOT NULL REFERENCES workshop(workshop_id),
    student_id     TEXT NOT NULL REFERENCES student(student_id),
    checked_in_at  TEXT NOT NULL,
    method         TEXT NOT NULL CHECK (method IN ('rfid','manual','forms')),
    PRIMARY KEY (workshop_id, student_id)   -- one check-in per student per workshop
);

-- Every simulated RFID/NFC tap, successful or not (audit trail for the kiosk)
CREATE TABLE card_scan (
    scan_id      INTEGER PRIMARY KEY,
    scanned_at   TEXT NOT NULL,
    raw_value    TEXT NOT NULL,
    card_uid     TEXT,                          -- normalized UID, NULL if unreadable
    student_id   TEXT REFERENCES student(student_id),
    workshop_id  INTEGER REFERENCES workshop(workshop_id),
    result       TEXT NOT NULL CHECK (result IN ('lookup','checked_in','duplicate','unknown_card','inactive_card','invalid_format'))
);

-- ---------------------------------------------------------------- import audit
CREATE TABLE import_batch (
    batch_id       INTEGER PRIMARY KEY,
    source_system  TEXT NOT NULL,
    file_name      TEXT NOT NULL,
    loaded_at      TEXT NOT NULL,
    rows_read      INTEGER NOT NULL,
    rows_loaded    INTEGER NOT NULL,
    rows_rejected  INTEGER NOT NULL
);

CREATE TABLE import_issue (
    issue_id   INTEGER PRIMARY KEY,
    batch_id   INTEGER NOT NULL REFERENCES import_batch(batch_id),
    row_num    INTEGER NOT NULL,           -- 1-based data row in the source file
    severity   TEXT NOT NULL CHECK (severity IN ('error','warning')),  -- error = row rejected
    raw_value  TEXT,
    issue      TEXT NOT NULL
);

-- ---------------------------------------------------------------- indexes
CREATE INDEX ix_enrollment_section   ON enrollment(term_code, crn);
CREATE INDEX ix_tutoring_student     ON tutoring_session(student_id, term_code, course_id);
CREATE INDEX ix_tutoring_course      ON tutoring_session(course_id, term_code);
CREATE INDEX ix_coaching_student     ON coaching_appointment(student_id, term_code);
CREATE INDEX ix_attendance_student   ON workshop_attendance(student_id);
CREATE INDEX ix_id_card_student      ON id_card(student_id);

-- ---------------------------------------------------------------- views
-- One row per student service contact, across all three service systems.
CREATE VIEW v_service_contact AS
    SELECT student_id, term_code, 'Tutoring' AS service_type, session_date AS contact_date,
           source_system
      FROM tutoring_session
    UNION ALL
    SELECT student_id, term_code, 'Coaching', appt_date, source_system
      FROM coaching_appointment
     WHERE status = 'completed'
    UNION ALL
    SELECT wa.student_id, w.term_code, 'Workshop', w.workshop_date, 'MS Forms / RFID'
      FROM workshop_attendance wa
      JOIN workshop w ON w.workshop_id = wa.workshop_id;

-- One row per enrollment with the number of tutoring sessions for that course
-- in that term. Pre-aggregating tutoring avoids join fan-out.
CREATE VIEW v_enrollment_tutoring AS
    SELECT e.student_id, e.term_code, c.subject_code,
           c.subject_code || ' ' || c.course_number AS course_code,
           s.section_number, st.class_level,
           e.midterm_grade, e.final_grade,
           COALESCE(t.sessions, 0) AS tutoring_sessions
      FROM enrollment e
      JOIN section s  ON s.term_code = e.term_code AND s.crn = e.crn
      JOIN course  c  ON c.course_id = s.course_id
      JOIN student st ON st.student_id = e.student_id
      LEFT JOIN (
            SELECT student_id, term_code, course_id, COUNT(*) AS sessions
              FROM tutoring_session
             GROUP BY student_id, term_code, course_id
      ) t ON t.student_id = e.student_id AND t.term_code = e.term_code AND t.course_id = s.course_id;
