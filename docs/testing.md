# Testing

Run everything with `pytest` from the project root. Last run: **2026-12-07 — 131 passed, 0 failed** (Python 3.13.11, Streamlit 1.67, pandas 3.1, Plotly 7.2, pytest 9.2).

| File | Tests | What it checks |
|---|---:|---|
| `tests/test_standardize.py` | 80 | Every normalization rule, including messy and invalid input |
| `tests/test_etl.py` | 14 | The full import pipeline over the generated source files |
| `tests/test_reports.py` | 29 | Every report against answers worked out by hand |
| `tests/test_rfid.py` | 8 | Card lookup, check-in, duplicate guard, scan audit |

## 1. Unit tests: standardization (80)

Parameterized cases for each function in `src/ssa/standardize.py`. Examples:

| Function | Sample cases (raw → expected) |
|---|---|
| `normalize_student_id` | `12345` → `A00012345`; `a12345` → `A00012345`; `12345.0` (Excel) → `A00012345`; `XYZ`, `0`, 9 digits → rejected |
| `parse_course` | `Math 1510-02` → MATH 1510 §002; `chem 1210 sec 3` → CHEM 1210 §003; `Calculus I (MATH 1510)` → MATH 1510; `Calculus I` → no code (title lookup) |
| `normalize_term` | `Fall 2026`, `FA26`, `fall2026`, `2026 Fall` → `202640`; `Summer '26` → `202620`; `Winter 2026`, `202650` → rejected |
| `term_for_date` | first and last day of a term are inside it; a July date between terms → none |
| `to_iso_date` | `10/5/26`, `2026-10-05T14:30:00Z`, `10/05/2026 2:30 PM` → `2026-10-05`; `2026-10-06T03:30:00Z` (UTC) → `2026-10-05` (campus time) |
| `to_iso_datetime` | `2026-10-05T19:30:00Z` → `2026-10-05 14:30:00` (UTC → America/Chicago) |
| `normalize_duration` | `1:15` → 75; `1.5 hrs` → 90; `45 min` → 45 |
| `normalize_card_uid` | `04:a2:3f:…` and `04 A2 3F …` → `04A23F…`; wrong length / non-hex → rejected |

## 2. Integration tests: import pipeline (14)

Runs `run_pipeline()` into a temporary database.

| Test | Verifies |
|---|---|
| `test_at_least_three_sources_loaded` | Brief requirement: ≥ 3 source systems loaded (6 are) |
| `test_foreign_keys_clean` | `PRAGMA foreign_key_check` returns nothing |
| `test_injected_bad_rows_rejected_and_logged` | All 10 kinds of deliberately bad rows are rejected with the right reason |
| `test_read_equals_loaded_plus_rejected` | No row disappears silently: read = loaded + rejected for every file |
| `test_tutoring_crn_matches_student_enrollment` | Every resolved CRN is the student's own section of that course |
| `test_tutoring_without_crn_is_flagged` | Every tutoring row without a CRN has a matching warning |
| `test_service_dates_fall_inside_their_term` | Term assignment from dates is correct |
| `test_crn_reused_across_terms` | Confirms CRNs repeat across terms (why `(term, crn)` is the key) |
| `test_in_progress_term_has_no_final_grades` | Fall 2026 has no final grades |
| `test_one_active_card_per_student` | Card constraint holds |
| `test_demo_cards_are_meaningful` | The README's active demo card belongs to a student who used tutoring, coaching, and a workshop; the lost demo card is stored as lost |
| `test_pipeline_is_repeatable` | Two runs give identical counts |
| `test_bad_rows_are_logged_not_fatal` | Rows that used to crash the import (duplicate student, unknown class level, duplicate EAB appointment, second active card) are rejected and logged; the rest loads; the appointment date (not the typed term label) decides the term |
| `test_failed_build_keeps_existing_database` | If an import fails, the existing database is untouched |

## 3. Report tests (29)

`tests/conftest.py` builds a **tiny database** (3 students, 2 courses, 4 sections, 6 tutoring sessions, 3 coaching appointments, 2 workshops) small enough to work out every report by hand. Examples of the hand-computed expectations:

- *Tutoring by course, Spring 2026*: MATH 1510 has 5 sessions, 3 tutored students, **2** enrolled students (the join must not inflate this to 5), reach 100 %, 4.25 hours.
- *Participation by service*: coaching = 2 students / 2 contacts (the no-show is excluded).
- *Multiple services*: Ana uses 3 services, Ben and Cy use 2; with "minimum 3", only Ana.
- *Tutoring frequency*: 2 enrollments with 0 sessions, 1 with 1, 1 with 2–3. Cy's tutoring in a course he isn't enrolled in is not counted against any enrollment.
- *Grade patterns*: the in-progress Fall 2026 enrollment is excluded; 1-session group averages −1.0, 2–3-session group +1.0.

Also: every report runs with no filters; unknown filter names raise an error; `None` behaves the same as no filter; filters a report doesn't use are ignored; **every report's SQL `:parameters` match its declared filters** (catches drift between the SQL and the filter list); empty workshops still appear in attendance, including when a class-level filter removes all of a workshop's attendees.

## 4. RFID tests (8)

| Test | Verifies |
|---|---|
| `test_lookup_active_card_any_format` | `aa:aa:aa:aa` finds the card stored as `AAAAAAAA`; scan logged |
| `test_lookup_lost_card` | Lost card refused; the holder is still recorded in the scan log |
| `test_lookup_unknown_and_malformed` | Unknown and malformed UIDs are refused and logged |
| `test_record_attendance_then_duplicate` | First tap checks in (`method = rfid`); second tap is a duplicate; only one attendance row |
| `test_lost_card_cannot_check_in` | No attendance row for an inactive card |
| `test_rfid_check_in_shows_in_reports` | An RFID check-in appears in the workshop attendance report |
| `test_participation_summary` | Summary counts per term and service; in-progress grades labelled |
| `test_upcoming_workshops` | Check-in picker lists the most recent past workshop plus upcoming ones |

## 5. Manual UI testing

Performed 2026-11-27 in Chromium (driven with Playwright) at 1440 px wide.

| # | Page | Steps | Expected | Result |
|---|---|---|---|---|
| 1 | Home | Open app | KPIs, data-flow diagram, fictional-data notice | Pass |
| 2 | Reports | Select *Tutoring by course*, set Term = Spring 2026 | 12 rows, chart and caption update to term 202610 | Pass |
| 3 | Reports | Expand *Show SQL* | Report SQL shown | Pass |
| 4 | Visualizations | Load with no filters | Five charts render with legends, hover tooltips, and table views | Pass |
| 5 | RFID | Look-up mode, enter `04:a1:b2:c3:d4:e5:f6` | Student recognized; services chart, courses & grades, recent contacts | Pass |
| 6 | RFID | Check-in mode, enter `04 A1 B2 C3 D4 E5 F6` | "Checked in … to Preparing for Finals" | Pass |
| 7 | RFID | Same card again as `04a1b2c3d4e5f6` | "already checked in" | Pass |
| 8 | RFID | Enter `04:DE:AD:BE:EF:00:01` | Refused: card marked LOST | Pass |
| 9 | RFID | Scan log | All four taps listed with results | Pass |
| 10 | Data Import | Click *Run import* | "Imported 5,130 rows from 11 files; 10 rejected, 6 flagged"; summary + issue tables refresh | Pass |
| 11 | Data Import | *Standardization, live* → Student ID (EAB) | Raw `903459` shown beside `A00903459` | Pass |
| 12 | Visualizations | Tutoring frequency → *Tutored enrollments only* / *All enrollments* | Tutored-only drops the 0-sessions bar and shows the 1 / 2–3 / 4+ split; caption gives the share of enrollments tutored (16%) | Pass |

### Defects found during manual testing (and fixed)

| Defect | Fix |
|---|---|
| A narrow stacked-bar label ("7%") rendered rotated | Labels forced horizontal; labels that don't fit are hidden (`uniformtext`) |
| Heatmap footnote overlapped the x-axis title | Moved to a chart subtitle |
| Student summary chart listed terms newest → oldest | Terms ordered chronologically |
| Card UID metric was truncated | Shown as a caption instead |
| Workshop check-in defaulted to a past workshop | Defaults to the next upcoming workshop |
| `use_container_width` deprecation warnings | Replaced with `width="stretch"` |
