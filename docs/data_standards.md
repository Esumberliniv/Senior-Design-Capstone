# Data Standards & Data-Entry Conventions

> All data in this project is **fictional**. Field names imitate the *shape* of real campus exports; no real system was accessed.

## 1. Why standards are needed

The Office of Student Success records the same student, course, and term in five different systems, and each system writes them differently:

| Concept | Banner | WCOnline | Tutor.com | EAB Navigate | MS Forms / Excel |
|---|---|---|---|---|---|
| Student | `SPRIDEN_ID` = `A00374731` | `Client Email` | `student_email` (any case) | `Student ID` = `374731` (unpadded) | `Email` (any case) |
| Course | `SUBJ_CODE` + `CRSE_NUMB` | free text: `Math 1510-02`, `STAT2010 Sec 1` | `subject`: `Calculus I` or `MATH 1510` | — | — |
| Section | `CRN` + `SEQ_NUMB` | sometimes in course text | never | — | — |
| Term | `TERM_CODE` = `202640` | inferred from date | inferred from date | `Fall 2026`, `202640`, `FA26` | `Term` column / date |
| Date | ISO `2026-10-05` | `10/05/2026` | `2026-10-05T14:30:00Z` | `2026-10-05 14:30` | Excel date-time |
| Duration | — | `60 min` or `1:00` | `45` (minutes) | — | — |
| Modality / status | — | `In Person`, `F2F`, `Online`, `Zoom` | always online | `Completed`, `Showed`, `No Show`, `Canceled` | — |

Without a shared key, staff must hand-match rows in Excel. This system standardizes every value to one canonical form on import (`src/ssa/standardize.py`), and rejects (and logs) anything it cannot match.

## 2. Canonical identifiers

| Identifier | Canonical form | Rule | Example raw → canonical |
|---|---|---|---|
| **Student ID** | `A` + 8 digits | Banner ID is the one stable key. Strip whitespace, drop a leading `A`, left-pad digits to 8, re-add `A`. | `374731` → `A00374731` |
| **Email** | lower-case, trimmed | Used only to *find* the Banner ID; never stored as the key on service records. | `Sam.Rossi@Students.Example.EDU` → `sam.rossi@students.example.edu` |
| **Term code** | `YYYYTT` | `10` Spring, `20` Summer, `40` Fall (fictional institution convention). Text labels are converted; dates are mapped to the term whose start–end range contains them. | `FA26` → `202640` |
| **Catalog course** | `SUBJ NNNN` | Subject = 2–4 upper-case letters, number = 4 digits. Course titles are matched only on an exact catalog title. | `math1510` → `MATH 1510` |
| **Section** | `(term_code, CRN)`; section number 3 digits | CRN is unique only *within* a term — this data reuses CRNs between Fall 2025 and Fall 2026 on purpose. | `Math 1510-02` → section `002` |
| **Card UID** | upper-case hex, no separators, 8 or 14 digits | Separators and case are removed. A student may have several cards; at most one is `active`. | `04:a1:b2:c3:d4:e5:f6` → `04A1B2C3D4E5F6` |

### Catalog course vs. section vs. term (Banner convention)

- **Course** (`course` table) — a catalog entry that exists regardless of term: *MATH 1510 Calculus I, 4 credits*.
- **Term** (`term` table) — an academic period: *202640 Fall 2026, Aug 24 – Dec 11*.
- **Section** (`section` table) — one offering of a course in one term, identified by **CRN**: *202640 / CRN 40117 / MATH 1510 section 002, Dr. Diaz*.
- **Enrollment** ties a student to a section and carries the midterm and final grades.

Tutoring is recorded against the **course** (`course_id`) and the **term**. The section (`crn`) is filled in from the student's own enrollment, because tutoring systems rarely know the section. If the student isn't enrolled in that course that term (for example, getting help with a course they plan to take), the session is kept with no CRN and flagged as a warning.

## 3. Other value standards

| Field | Canonical values | Accepted variants (examples) |
|---|---|---|
| Dates | `YYYY-MM-DD` | `10/05/2026`, `10/5/26`, `2026-10-05T14:30:00Z`, Excel dates |
| Date-times | `YYYY-MM-DD HH:MM:SS`, campus local time (America/Chicago) | `10/05/2026 2:30 PM`; UTC times such as Tutor.com's `2026-10-06T01:30:00Z` are converted to campus time (→ `2026-10-05 20:30:00`), so a late-evening session keeps its local date |
| Duration | integer minutes, 5–240 | `60 min`, `1:15`, `1.5 hrs`, `45` |
| Tutoring modality | `in_person`, `online` | `In Person`, `F2F`, `Walk-in` / `Online`, `Zoom`, `Virtual`, `Chat` |
| Coaching status | `completed`, `no_show`, `cancelled` | `Showed`, `Attended` / `No-Show`, `Missed` / `Canceled` |
| Check-in method | `forms`, `rfid`, `manual` | — |
| Letter grades | `A A- B+ B B- C+ C C- D+ D F` | case and spaces ignored (`b +` → `B+`) |
| Names | `first_name`, `last_name`, taken from Banner only | Names in service exports (`Rivera, Ana`) are never used to match students: names aren't unique, so matching uses Banner ID or email |
| Class level | `Freshman`, `Sophomore`, `Junior`, `Senior`, **as of the current term** | Banner exports today's level, so reports filtered by class level for an earlier term group students by their level now |

## 4. What happens to a row that doesn't fit

| Situation | Result | Logged as |
|---|---|---|
| Email or ID matches no Banner student | Row rejected | `error` |
| Course text matches no catalog course | Row rejected | `error` |
| Date outside every term | Row rejected | `error` |
| Duplicate record ID / duplicate sign-in | Second copy rejected | `error` |
| Unknown status or malformed card UID | Row rejected | `error` |
| Tutoring for a course the student isn't enrolled in | Loaded without CRN | `warning` |
| Term label disagrees with the date (EAB, workshop schedule) | Loaded using the term the **date** falls in | `warning` |
| Any other database rule broken (unknown class level, second active card, duplicate key) | Row rejected; the rest of the file still loads | `error` |

A failed import never empties the live database: the new database is built in a separate file and swapped in only when the whole import succeeds.

Every import writes one `import_batch` row per file (`rows_read = rows_loaded + rows_rejected`) and one `import_issue` row per problem, with the source row number and raw value, so staff can fix it at the source.

## 5. Recommended data-entry conventions for staff

1. **Collect the Banner ID** (`A` + 8 digits) on every tutoring, coaching, and workshop form. Email is a fallback, not a key.
2. **Course field = subject + number + section**, in that order: `MATH 1510-002`. Use a drop-down fed from the Banner schedule instead of free text where the system allows.
3. **Don't type the term.** Let it be derived from the appointment date, or pick the Banner term code from a list.
4. **Use the fixed status list** in EAB Navigate (Completed / No Show / Cancelled); don't invent new ones such as "Rescheduled" — cancel and book a new appointment instead.
5. **Workshop sign-in forms** should use a drop-down of scheduled workshop titles (exactly as in the schedule spreadsheet), not a free-text box.
6. **Record durations in minutes.**
7. **Report a lost card** so it is marked `lost` and a replacement is issued; the kiosk refuses inactive cards.
8. **Export in UTF-8 CSV** with a header row; don't merge cells or add totals rows in exported spreadsheets.
