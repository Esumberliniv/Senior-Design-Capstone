# Student Success Data Integration & Analytics System

CCIS 493 Senior Design Capstone · Fall 2026 · Client: Office of Student Success

A Streamlit + SQLite application that consolidates **fictional** exports from six campus systems (Banner, the card office, WCOnline, Tutor.com, EAB Navigate, and Excel/Microsoft Forms) into a single relational database, standardizes identifiers, and provides SQL reports, filterable visualizations, and a simulated RFID/NFC check-in workflow.

> **All data is fictional.** No real student records, grades, or campus systems are used or accessed. Emails use the reserved `example.edu` domain.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt   # also installs src/ssa as an editable package
python scripts/init_db.py          # builds data/student_success.db from data/raw/
streamlit run app/Home.py          # opens http://localhost:8501
pytest                             # 131 tests
```

**GitHub Codespaces:** open the repo in a Codespace (Code → Codespaces → Create codespace on main). The dev container installs the requirements, builds the database, and starts the app; it opens in a preview tab on port 8501 (or open it from the **Ports** tab). If you stop it, restart with `streamlit run app/Home.py`.

`python scripts/init_db.py --regen` regenerates the fictional source files first (seeded, so output is identical each run).

## What's inside

| Requirement (project brief) | Where |
|---|---|
| Data standards: consistent identifiers, Banner course/section/term conventions | [`docs/data_standards.md`](docs/data_standards.md), `src/ssa/standardize.py`, **Data Standards** page |
| Import ≥ 3 fictional datasets with stable student IDs | 11 files from 6 systems in `data/raw/`; loaders in `src/ssa/etl/`; **Data Import** page |
| ≥ 5 SQL reports | 8 reports in `src/ssa/reports.py`; **Reports** page (each shows its SQL) |
| Dashboard: report selection, filtering, ≥ 2 visualizations | **Reports** page (8 reports, 7 charts) and **Visualizations** page (5 charts, shared filters) |
| Fictional RFID/NFC identification | `src/ssa/rfid.py`; **RFID Check-In** page |
| Schema / init scripts, ERD | `src/ssa/schema.sql`, `scripts/init_db.py`, [`docs/erd.png`](docs/erd.png) (from `scripts/make_erd.py`), [`docs/erd.md`](docs/erd.md) |
| Testing | `tests/` (pytest), [`docs/testing.md`](docs/testing.md) |
| Limitations | [`docs/limitations.md`](docs/limitations.md) |
| AI Development Journal | [`docs/ai_journal.md`](docs/ai_journal.md) |
| Narrated presentation | [`presentation/Student_Success_Capstone.pptx`](presentation/Student_Success_Capstone.pptx) (speaker notes hold the narration), [`presentation/demo_script.md`](presentation/demo_script.md) |

## Project layout

```
app/                     Streamlit UI (Home.py + pages/)
src/ssa/
  schema.sql             tables, constraints, indexes, views
  db.py                  connection helpers (foreign keys ON)
  standardize.py         pure normalization functions (IDs, terms, courses, dates, UIDs…)
  etl/                   one loader per source system + run_all.py pipeline
  reports.py             SQL report registry with named-parameter filters
  charts.py              Plotly figures
  rfid.py                card lookup, participation summary, check-in, scan log
  generate_data.py       creates the fictional source exports (seed 493)
scripts/
  init_db.py             schema + import → data/student_success.db
  make_erd.py            renders docs/erd.png from the live schema (needs Graphviz)
data/raw/                fictional source files (CSV / XLSX)
tests/                   unit, integration, report, and RFID tests
docs/                    standards, ERD, testing, limitations, AI journal, app screenshots
presentation/            slide deck, demo script, artwork
```

## Source systems (all fictional)

| File | Imitates | Identifies students by |
|---|---|---|
| `banner_terms.csv`, `banner_courses.csv`, `banner_sections.csv`, `banner_students.csv`, `banner_enrollments_grades.csv` | Banner (system of record) | Banner ID `A00012345` |
| `card_office_ids.csv` | Campus card office | Banner ID + card UID |
| `wconline_appointments.csv` | WCOnline tutoring center | email |
| `tutorcom_sessions.csv` | Tutor.com online tutoring | email (mixed case); times in UTC |
| `eab_navigate_appointments.csv` | EAB Navigate coaching | unpadded ID `374731` |
| `workshop_schedule.xlsx`, `forms_workshop_signin.xlsx` | Office Excel schedule + Microsoft Forms | email |

A few deliberately bad rows (unknown email, duplicate ID, unknown course, malformed card UID, etc.) are included so the import log has something to show.

## Reports

1. **Tutoring by course** – sessions, students, hours, and reach (% of enrolled students tutored) per course and term
2. **Participation by service type** – unique students and contacts for tutoring, coaching, and workshops
3. **Students using multiple services** – students with ≥ 2 (or 3) distinct service types
4. **Tutoring frequency** – course enrollments with 0 / 1 / 2–3 / 4+ sessions (chart can switch to *tutored enrollments only*, since most enrollments have 0)
5. **Midterm-to-final grade patterns** – grade change by tutoring frequency (association, not causation)
6. Midterm → final grade transitions (heatmap)
7. Workshop attendance (by check-in method)
8. Import data quality

Filters: term, subject, course, class level, service type, minimum services, tutored / not tutored. Class level is the student's level **as of Fall 2026** (Banner reports the current level), so filtering an earlier term by "Senior" means students who are seniors now.

## RFID / NFC demo

USB RFID readers usually act as a keyboard: they type the card UID and press Enter. The **RFID Check-In** page simulates this with a text box.

| Card UID | Result |
|---|---|
| `04:A1:B2:C3:D4:E5:F6` | active card → participation summary / workshop check-in |
| `04:DE:AD:BE:EF:00:01` | **lost** card → refused, scan logged |
| `04:00:00:00:00:00:99` | unregistered card |
| `hello` | invalid format |

Tap the same active card twice for one workshop to see the duplicate check-in guard. Every tap is written to the `card_scan` table.

## Notes for development

- Streamlit reloads pages in `app/` on save, but changes in `src/ssa/` need a server restart (Ctrl-C, run again).
- Re-running the import (Data Import page or `init_db.py`) rebuilds the database and clears RFID check-ins.
