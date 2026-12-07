"""SQL report registry.

Every report is plain, parameterized SQL. Filters use the pattern
`(:term IS NULL OR x.term_code = :term)` so passing None means "All".
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

import pandas as pd

from ssa import standardize as std
from ssa.db import query_df

ASSOCIATION_NOTE = (
    "These figures describe associations in fictional data. Students choose whether to use "
    "services, so differences between groups cannot be read as services causing grade changes."
)

# Tutoring-frequency bucket for one enrollment (student + course + term).
BUCKET_SQL = """CASE WHEN v.tutoring_sessions = 0 THEN '0 sessions'
                     WHEN v.tutoring_sessions = 1 THEN '1 session'
                     WHEN v.tutoring_sessions <= 3 THEN '2-3 sessions'
                     ELSE '4+ sessions' END"""
BUCKET_ORDER = ["0 sessions", "1 session", "2-3 sessions", "4+ sessions"]


@dataclass(frozen=True)
class Report:
    key: str
    title: str
    description: str
    sql: str
    filters: tuple[str, ...]
    note: str | None = None


_REPORTS: list[Report] = []     # filled below, in menu order


# 1 ---------------------------------------------------------------------------
_REPORTS.append(Report(
    key="tutoring_by_course",
    title="1. Tutoring by course",
    description="Sessions, unique students, and hours of tutoring per catalog course and term, "
                "with reach = tutored students / enrolled students.",
    filters=("term", "subject", "course", "class_level"),
    sql="""
WITH enrolled AS (            -- counted separately so the tutoring join cannot inflate it
    SELECT s.term_code, s.course_id, COUNT(DISTINCT e.student_id) AS enrolled_students
      FROM enrollment e
      JOIN section s  ON s.term_code = e.term_code AND s.crn = e.crn
      JOIN student st ON st.student_id = e.student_id
     WHERE (:class_level IS NULL OR st.class_level = :class_level)
     GROUP BY s.term_code, s.course_id
)
SELECT tm.term_desc                               AS term,
       c.subject_code || ' ' || c.course_number   AS course,
       c.title,
       COUNT(*)                                   AS sessions,
       COUNT(DISTINCT t.student_id)               AS tutored_students,
       COALESCE(en.enrolled_students, 0)          AS enrolled_students,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN t.crn IS NOT NULL THEN t.student_id END)
             / NULLIF(en.enrolled_students, 0), 1) AS reach_pct,
       ROUND(SUM(t.duration_min) / 60.0, 1)       AS tutoring_hours,
       SUM(t.source_system = 'WCOnline')          AS wconline_sessions,
       SUM(t.source_system = 'Tutor.com')         AS tutorcom_sessions
  FROM tutoring_session t
  JOIN course  c  ON c.course_id  = t.course_id
  JOIN term    tm ON tm.term_code = t.term_code
  JOIN student st ON st.student_id = t.student_id
  LEFT JOIN enrolled en ON en.term_code = t.term_code AND en.course_id = t.course_id
 WHERE (:term        IS NULL OR t.term_code = :term)
   AND (:subject     IS NULL OR c.subject_code = :subject)
   AND (:course      IS NULL OR c.subject_code || ' ' || c.course_number = :course)
   AND (:class_level IS NULL OR st.class_level = :class_level)
 GROUP BY t.term_code, c.course_id
 ORDER BY t.term_code, sessions DESC""",
))

# 2 ---------------------------------------------------------------------------
_REPORTS.append(Report(
    key="participation_by_service",
    title="2. Participation by service type",
    description="Unique students and total contacts for tutoring, coaching (completed appointments), "
                "and workshops, as a share of students enrolled that term.",
    filters=("term", "class_level", "service_type"),
    sql="""
WITH headcount AS (
    SELECT e.term_code, COUNT(DISTINCT e.student_id) AS enrolled_students
      FROM enrollment e JOIN student st ON st.student_id = e.student_id
     WHERE (:class_level IS NULL OR st.class_level = :class_level)
     GROUP BY e.term_code
)
SELECT tm.term_desc                         AS term,
       v.service_type,
       COUNT(DISTINCT v.student_id)         AS students,
       COUNT(*)                             AS contacts,
       ROUND(1.0 * COUNT(*) / COUNT(DISTINCT v.student_id), 1) AS contacts_per_student,
       ROUND(100.0 * COUNT(DISTINCT v.student_id) / h.enrolled_students, 1) AS pct_of_enrolled
  FROM v_service_contact v
  JOIN term    tm ON tm.term_code  = v.term_code
  JOIN student st ON st.student_id = v.student_id
  JOIN headcount h ON h.term_code  = v.term_code
 WHERE (:term         IS NULL OR v.term_code = :term)
   AND (:class_level  IS NULL OR st.class_level = :class_level)
   AND (:service_type IS NULL OR v.service_type = :service_type)
 GROUP BY v.term_code, v.service_type
 ORDER BY v.term_code, v.service_type""",
))

# 3 ---------------------------------------------------------------------------
_REPORTS.append(Report(
    key="multi_service_students",
    title="3. Students using multiple services",
    description="Students who used at least the chosen number of distinct service types "
                "(tutoring, coaching, workshops) in the selected term(s).",
    filters=("term", "class_level", "min_services"),
    sql="""
SELECT st.student_id,
       st.last_name || ', ' || st.first_name        AS student,
       st.class_level,
       COUNT(DISTINCT v.service_type)               AS services_used,
       SUM(v.service_type = 'Tutoring')             AS tutoring_contacts,
       SUM(v.service_type = 'Coaching')             AS coaching_contacts,
       SUM(v.service_type = 'Workshop')             AS workshop_contacts,
       COUNT(*)                                     AS total_contacts
  FROM v_service_contact v
  JOIN student st ON st.student_id = v.student_id
 WHERE (:term        IS NULL OR v.term_code = :term)
   AND (:class_level IS NULL OR st.class_level = :class_level)
 GROUP BY st.student_id
HAVING COUNT(DISTINCT v.service_type) >= COALESCE(:min_services, 2)
 ORDER BY services_used DESC, total_contacts DESC, student""",
))

# 4 ---------------------------------------------------------------------------
_REPORTS.append(Report(
    key="tutoring_frequency",
    title="4. Tutoring frequency",
    description="How many course enrollments received 0, 1, 2-3, or 4+ tutoring sessions in that course. "
                "Untutored enrollments are included, so the 0 bucket is the comparison group. "
                "pct_of_tutored is the share among tutored enrollments only (blank for 0 sessions).",
    filters=("term", "subject", "course", "class_level"),
    sql=f"""
SELECT tm.term_desc                AS term,
       {BUCKET_SQL}                AS frequency,
       COUNT(*)                    AS enrollments,
       COUNT(DISTINCT v.student_id) AS students,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY v.term_code), 1) AS pct_of_term,
       CASE WHEN MIN(v.tutoring_sessions) > 0 THEN ROUND(100.0 * COUNT(*) /
            SUM(SUM(v.tutoring_sessions > 0)) OVER (PARTITION BY v.term_code), 1) END AS pct_of_tutored
  FROM v_enrollment_tutoring v
  JOIN term tm ON tm.term_code = v.term_code
 WHERE (:term        IS NULL OR v.term_code = :term)
   AND (:subject     IS NULL OR v.subject_code = :subject)
   AND (:course      IS NULL OR v.course_code = :course)
   AND (:class_level IS NULL OR v.class_level = :class_level)
 GROUP BY v.term_code, frequency
 ORDER BY v.term_code, MIN(v.tutoring_sessions)""",
))

# 5 ---------------------------------------------------------------------------
_REPORTS.append(Report(
    key="grade_patterns",
    title="5. Midterm-to-final grade patterns",
    description="For completed enrollments (final grade posted), average midterm and final grade points "
                "and the share whose grade went up, stayed, or went down, by tutoring frequency.",
    filters=("term", "subject", "course", "class_level"),
    note=ASSOCIATION_NOTE,
    sql=f"""
SELECT {BUCKET_SQL}                                        AS tutoring_frequency,
       COUNT(*)                                            AS enrollments,
       ROUND(AVG(gm.points), 2)                            AS avg_midterm_points,
       ROUND(AVG(gf.points), 2)                            AS avg_final_points,
       ROUND(AVG(gf.points - gm.points), 2)                AS avg_change,
       ROUND(100.0 * SUM(gf.points > gm.points) / COUNT(*), 1) AS pct_improved,
       ROUND(100.0 * SUM(gf.points = gm.points) / COUNT(*), 1) AS pct_same,
       ROUND(100.0 * SUM(gf.points < gm.points) / COUNT(*), 1) AS pct_declined
  FROM v_enrollment_tutoring v
  JOIN grade_scale gm ON gm.letter = v.midterm_grade
  JOIN grade_scale gf ON gf.letter = v.final_grade        -- in-progress terms drop out here
 WHERE (:term        IS NULL OR v.term_code = :term)
   AND (:subject     IS NULL OR v.subject_code = :subject)
   AND (:course      IS NULL OR v.course_code = :course)
   AND (:class_level IS NULL OR v.class_level = :class_level)
 GROUP BY tutoring_frequency
 ORDER BY MIN(v.tutoring_sessions)""",
))

# 6 (bonus) -------------------------------------------------------------------
_REPORTS.append(Report(
    key="grade_transitions",
    title="6. Midterm → final grade transitions",
    description="Count of completed enrollments for each midterm/final letter-grade pair (powers the heatmap).",
    filters=("term", "subject", "course", "class_level", "tutored"),
    note=ASSOCIATION_NOTE,
    sql="""
SELECT v.midterm_grade, v.final_grade, COUNT(*) AS enrollments
  FROM v_enrollment_tutoring v
  JOIN grade_scale gm ON gm.letter = v.midterm_grade
  JOIN grade_scale gf ON gf.letter = v.final_grade
 WHERE (:term        IS NULL OR v.term_code = :term)
   AND (:subject     IS NULL OR v.subject_code = :subject)
   AND (:course      IS NULL OR v.course_code = :course)
   AND (:class_level IS NULL OR v.class_level = :class_level)
   AND (:tutored     IS NULL OR (v.tutoring_sessions > 0) = :tutored)
 GROUP BY v.midterm_grade, v.final_grade
 ORDER BY gm.points DESC, gf.points DESC""",
))

# 7 (bonus) -------------------------------------------------------------------
_REPORTS.append(Report(
    key="workshop_attendance",
    title="7. Workshop attendance",
    description="Attendance per workshop, with how students checked in (MS Forms, RFID card, manual).",
    filters=("term", "class_level"),
    sql="""
SELECT tm.term_desc AS term, w.workshop_date, w.title, w.topic,
       COUNT(wa.student_id)               AS attendees,
       SUM(wa.method = 'forms')           AS via_forms,
       SUM(wa.method = 'rfid')            AS via_rfid,
       SUM(wa.method = 'manual')          AS via_manual
  FROM workshop w
  JOIN term tm ON tm.term_code = w.term_code
  LEFT JOIN (workshop_attendance wa JOIN student st ON st.student_id = wa.student_id)
         ON wa.workshop_id = w.workshop_id
        AND (:class_level IS NULL OR st.class_level = :class_level)   -- filter inside the join keeps 0-attendee workshops
 WHERE (:term IS NULL OR w.term_code = :term)
 GROUP BY w.workshop_id
 ORDER BY w.workshop_date""",
))

# 8 (bonus) -------------------------------------------------------------------
_REPORTS.append(Report(
    key="data_quality",
    title="8. Import data quality",
    description="Rows rejected or flagged during the last import, by source file.",
    filters=(),
    sql="""
SELECT b.source_system, b.file_name, i.row_num, i.severity, i.issue, i.raw_value
  FROM import_issue i
  JOIN import_batch b ON b.batch_id = i.batch_id
 ORDER BY b.batch_id, i.row_num""",
))

REPORTS: dict[str, Report] = {r.key: r for r in _REPORTS}
FILTER_NAMES = {name for r in _REPORTS for name in r.filters}


def run_report(conn: sqlite3.Connection, key: str, **filters) -> pd.DataFrame:
    """Run a registered report. A filter that is None (or not given) means "All".
    Filters the report doesn't use are ignored, so a page can pass all of its filters."""
    unknown = set(filters) - FILTER_NAMES
    if unknown:
        raise ValueError(f"Unknown filter(s): {sorted(unknown)}")
    report = REPORTS[key]
    return query_df(conn, report.sql, {name: filters.get(name) for name in report.filters})


def filter_options(conn: sqlite3.Connection) -> dict[str, list]:
    """Values for the dashboard's filter drop-downs."""
    def column(sql: str) -> list:
        return [r[0] for r in conn.execute(sql)]

    return {
        "term": [tuple(r) for r in conn.execute("SELECT term_code, term_desc FROM term ORDER BY term_code DESC")],
        "subject": column("SELECT DISTINCT subject_code FROM course ORDER BY 1"),
        "course": column("SELECT subject_code || ' ' || course_number FROM course ORDER BY 1"),
        "class_level": std.CLASS_LEVELS,
        "service_type": std.SERVICE_TYPES,
    }
