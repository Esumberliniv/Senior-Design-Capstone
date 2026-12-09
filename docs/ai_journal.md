# AI Development Journal

**Tool:** Claude Code (Anthropic, model Claude Opus 5.5), used in the terminal with file editing, test running, and a scripted browser (Playwright) for UI checks.

**How I used AI:** AI drafted plans, code, tests, and documents. I made the design decisions, reviewed the output, ran the tests and the app, and asked for changes. Each entry records what was asked, what came back, how I evaluated it, and what changed.

> ✏️ **Before submitting:** the entries below were drafted during the AI sessions to record what happened. Read each one, confirm it matches your experience, and fill in the *My reflection* lines in your own words. Add entries for any later sessions.

---

## Entry 1 — Planning from the project brief
**Date:** 2026-11-27
**Task:** Turn the project brief PDF into a build plan.
**Prompt (summary):** "Here is my project brief. Let's work on a plan to complete this."
**AI output:** A phased plan: repo layout, data standards, schema, six fictional source exports, ETL, eight reports, Streamlit pages, RFID workflow, tests, docs, and a schedule against the Dec 2 and Dec 9 milestones. It asked me four questions first (framework, prior work, hosting, which deliverables).
**My decisions:** Streamlit (faster to a working dashboard than Flask); start fresh; local development with a GitHub repo and a dev container for Codespaces; AI help with docs, ERD, journal, and the slide deck.
**Evaluation:** Checked the plan line by line against the brief's "Minimum required features," "Required recorded demonstration," and "Final submission" lists.
**Result:** Accepted.
**My reflection:** _…_

## Entry 2 — Schema design and Banner conventions
**Task:** Design the SQLite schema.
**AI output:** `src/ssa/schema.sql` with Banner-style keys: `section` keyed by `(term_code, crn)`, `course` as the catalog entry, `enrollment` holding midterm/final grades, an `id_card` table separate from `student`, an import audit (`import_batch`, `import_issue`), and two views.
**Evaluation:** Compared each table to the brief's "Database design expectations" (students, course offerings, enrollments, tutoring, coaching, workshops, attendance, outcomes). Checked that CRN alone is *not* a key: the generated data reuses CRNs across terms, and a test (`test_crn_reused_across_terms`) proves it.
**Revisions during the build:**
- Added `severity` (error / warning) to `import_issue` once it was clear some rows should load *with* a note (e.g. tutoring for a course the student isn't enrolled in) rather than be rejected.
- Added a `card_scan` table so every RFID tap, including failures, is audited.
**Result:** Accepted with revisions.
**My reflection:** _…_

## Entry 3 — Fictional data generator ✱ corrected AI output
**Task:** Generate realistic, messy, fictional exports for six systems.
**AI output:** `scripts/generate_data.py` (seeded; later moved to `src/ssa/generate_data.py`) producing Banner, card office, WCOnline, Tutor.com, EAB Navigate, and Excel/Forms files in each system's own format, with ten deliberately bad rows.
**Evaluation:** Ran a SQL check of how many enrolled students used tutoring each term and the average grades per tutoring-frequency group.
**Problem found:** The first version had about **87 % of enrolled students using tutoring every term** (240 of ~276) — not believable for a tutoring center, and it would have made the "reach" and frequency reports meaningless.
**Correction:** The tutoring-rate formula was revised twice. A first change still gave ~65 % of students with only one or two sessions each. The second made tutoring depend much more on a per-student engagement trait, giving about **55 % of students tutored with ~3.6 sessions each** and a believable long tail (a small group of heavy users).
**Also checked:** that the generator builds in *selection* (students with lower midterm grades are more likely to seek tutoring). This is deliberate so the grade-pattern report demonstrates why results are associations, not causes — documented in `docs/limitations.md`.
**Result:** Revised.
**My reflection:** _…_

## Entry 4 — Standardization functions and ETL
**Task:** Convert each source's identifiers to the canonical standard and load them.
**AI output:** `src/ssa/standardize.py` (IDs, emails, names, course codes, terms, dates, durations, statuses, card UIDs) and one loader per source in `src/ssa/etl/`.
**Evaluation:** 82 parameterized unit tests with messy inputs (e.g. `chem 1210 sec 3`, `FA26`, `12345.0` from Excel, `1:15` durations). Integration tests confirm every injected bad row is rejected with the right reason and `rows_read = rows_loaded + rows_rejected` for every file.
**Result:** Accepted; all tests pass.
**My reflection:** _…_

## Entry 5 — SQL reports and the join fan-out risk
**Task:** Write the five required reports plus three extra.
**AI output:** `src/ssa/reports.py` — parameterized SQL using `(:term IS NULL OR … = :term)` so one query serves both "All" and a specific filter value.
**Evaluation:** Built a tiny hand-checkable database (`tests/conftest.py`) and worked out the right answer for each report on paper before comparing. The key risk checked was **join fan-out**: joining enrollments to tutoring sessions multiplies rows, so a naive `COUNT(*)` would count a student with 3 sessions as 3 enrollments. The test `test_tutoring_by_course` asserts that MATH 1510 shows **2** enrolled students, not 5. The `v_enrollment_tutoring` view avoids the problem by aggregating tutoring *before* the join.
**Result:** Accepted; 19 report tests pass.
**My reflection:** _…_

## Entry 6 — Visualizations ✱ corrected AI output
**Task:** Charts for the dashboard.
**AI output:** `src/ssa/charts.py` (Plotly) with fixed colors per service type.
**Problems found and corrected:**
1. The tutoring-frequency chart colored *terms* with the same blue / orange / green used for *service types* everywhere else, so "blue" would have meant Tutoring on one chart and Fall 2025 on the next. Changed to a single-hue light-to-dark blue ramp for terms (they are ordered in time), fixed to each term so filtering never repaints a bar.
2. Visual check in the browser found a rotated "7%" label on a narrow bar segment and a heatmap footnote overlapping the axis title. Both fixed.
**Evaluation method:** Ran a palette validator for color-blind separation (the three service colors pass), then took screenshots of every page and inspected them.
**Result:** Revised.
**My reflection:** _…_

## Entry 7 — Streamlit pages ✱ corrected AI output
**Task:** Build the five pages.
**Problems found and corrected:**
- The Home page built a SQL string with an f-string containing escaped quotes inside the braces. That only parses on Python 3.12+ (the dev container is 3.12, but anyone running 3.11 would get a `SyntaxError`). Rewritten; two other Home queries that inserted values into SQL with f-strings were switched to bound `?` parameters.
- `use_container_width` produced deprecation warnings in Streamlit 1.67; replaced with `width="stretch"` and raised the minimum version in `requirements.txt`.
- The RFID check-in defaulted to a past workshop; changed to the next upcoming one.
**Result:** Revised.
**My reflection:** _…_

## Entry 8 — RFID / NFC workflow
**Task:** A meaningful fictional identification workflow.
**AI output:** `src/ssa/rfid.py` + RFID page: keyboard-wedge simulation, UID normalization, participation summary across all systems, workshop check-in with duplicate guard, lost/revoked card handling, scan audit log.
**Evaluation:** 8 tests, plus manual taps in the browser (active, duplicate, lost card).
**Revision:** Scans of a *lost* card were logged with no student attached. Changed so the card holder is recorded — useful if someone tries to use a lost card.
**Result:** Accepted with revision.
**My reflection:** _…_

## Entry 9 — Code simplification review and data realism ✱ corrected AI output
**Date:** 2026-11-27
**Task:** Review the finished code so it is straightforward to read and explain, then re-check that the fictional data looks believable.
**Prompt summary:** "Use /simplify to make sure the code is straight to the point and /review to make sure everything runs properly. Give me any feedback, including on the data."
**AI output:** Four parallel review passes (reuse, simplification, efficiency, design depth) and a list of fixes, then the refactor itself.
**What changed in the code:**
- The project is now an installable package (`pyproject.toml`, `pip install -e .`), which removed five copies of a `sys.path` workaround. The data generator moved into the package.
- One `build_database()` function replaced four slightly different "build the database" code paths (script, app start-up, Data Import page, tests).
- `ImportBatch.rows()` now owns the row loop and counts rows itself, so *read = loaded + rejected* is true by construction instead of relying on every loader to count correctly.
- WCOnline and Tutor.com share one tutoring-insert function, so both apply exactly the same matching rules and error messages.
- `run_report` binds only the filters a report declares, and a new test checks every report's SQL parameters against its filter list.
- Dead code removed (`split_name`, `course_code`, unused view columns); schema file is CREATE-only, with a generic reset.
**What changed in the data (sanity queries on the generated data):**
- Participation was too high to be believable (about 18% of students at *every* workshop, about 55% tutored). Re-tuned to about 40% tutored per term, about 13% coached, about 22% at one or more workshops, about 7 attendees per workshop.
- Students were re-taking courses they had already passed, and freshmen were in 2000-level courses. Fixed: retakes only after D/F; 2000-level courses only for sophomores and up; current freshmen appear only in Fall 2026.
- Tutor.com times ended in `Z` (UTC) but were really local times, and the import simply dropped the `Z`. Now the generator writes true UTC and the import converts to campus time, which is a better standardization example.
**Correction of AI output:** The first re-tune of the tutoring model (one Poisson draw per enrollment) produced *too many* tutored students (64%) and almost nobody with exactly one visit, which is unlike a real tutoring center where one-time visitors are the biggest group. Changed to a two-step model (does the student seek tutoring at all? then how many visits?) and re-checked the distribution.
**Code review (second AI pass, looking for bugs rather than style):** found real problems in code the AI had written earlier, all fixed with a regression test:
- A failed import emptied the live database (tables were dropped before the import's transaction started). Now the database is built in a separate file and swapped in only on success.
- One duplicate or out-of-range row (e.g. class level `SR`, a second active ID card) crashed the whole import instead of being logged. Now every insert that breaks a database rule is rejected and logged, and the rest of the file loads.
- For EAB and the workshop schedule, the hand-typed term label could override the date. The date now decides; a disagreeing label is flagged.
- Report 7 dropped workshops (instead of showing 0) when a class-level filter removed all their attendees: the filter was in `WHERE` after a `LEFT JOIN`. Moved into the join condition.
- Smaller: the RFID page kept showing the last check-in after switching workshops; a corrected re-submission of a rejected tutoring record was wrongly called a duplicate.
**Result:** Revised.
**My reflection:** _…_

## Entry 10 — Final check, GitHub repo, ERD image, and slide deck ✱ corrected AI output
**Date:** 2026-12-07
**Task:** Check the project against the brief, make the first commit and a GitHub repository, and build the narrated PowerPoint using real screenshots of the app.
**Prompt summary:** "Look over the program to ensure that everything has been completed", then "make the first commit and create the GitHub repo. Build the PowerPoint… include screenshots from the program."
**AI output:** A requirement-by-requirement audit (all code requirements met; missing: commits, ERD image, deck, my reflections); a private GitHub repo with the first commit; 22 app screenshots taken with a scripted browser; `scripts/make_erd.py` and `docs/erd.png`; a 15-slide deck with speaker notes and a demo script.
**Problem found:** In the screenshots, the RFID demo card from the README (`04:A1:B2:C3:D4:E5:F6`) belonged to a student with **no enrollments and no service contacts**, so the participation summary was empty. The generator gave the memorable UID to whichever active card came first in the file.
**Correction:** The generator now assigns the demo UID to the first student who used tutoring, coaching, *and* a workshop (it uses no random draws, so the rest of the data is unchanged; only two card rows differ). A new test, `test_demo_cards_are_meaningful`, fails on the old data and passes on the new. Tests: 131 passed.
**Second problem found:** While re-taking a screenshot, the Home page showed `sqlite3.OperationalError: disk I/O error`. Rebuilding the database from the command line (`scripts/init_db.py`) while the app was running swapped in a new file, but the app kept its cached connection to the old, replaced one. (The in-app *Run import* button already reset the connection.) **Fix:** the cached connection is now keyed on the database file's inode, so a swapped-in file gets a fresh connection. Checked by rebuilding from the command line with the app open, then reloading: no error. *Run import* in the app still works.
**Also:** the ERD image is drawn from the database's own `PRAGMA` metadata rather than typed by hand, so it can't drift from the schema. The slide chart was rebuilt from shapes after the native chart didn't render in Keynote.
**Result:** Revised.
**My reflection:** _…_

## Entry 11 — Screen recording of the demo
**Date:** 2026-12-09
**Task:** Record the ≥5-minute demonstration for slide 6 so I can narrate over it.
**Prompt summary:** "In my PowerPoint, I have a recorded demonstration. Are you able to do that for me so I can just speak to it once I do my narration?"
**AI output:** `scripts/record_demo.py`, which follows `presentation/demo_script.md` step by step in a scripted Chrome window (visible cursor, a small corner label naming the brief item on screen) and writes `presentation/demo_recording.mp4` (5 min 46 s, no audio), plus `presentation/demo_cues.md`, a timestamped cue sheet for narration. Then, at my request, the video was embedded on the demo slide of the deck and a "Problem statement" slide was added after the title slide (who it affects, what it costs today, goal, scope). The first render showed the Goal card's text running out of its box; the card was enlarged and the wording shortened.
**Problems found while checking it:** The first run failed because this Streamlit version draws drop-down menus and radio buttons differently from what the script expected (fixed the selectors). The first full video was 6 min 36 s, which with the slides would go over 12 minutes, so the pauses were shortened. Streamlit's "Deploy" button was hidden, and the video was re-encoded to the standard color range so Keynote/QuickTime play it reliably. Frames from each section were inspected to confirm the right pages, filters, and RFID results appear.
**Result:** Accepted after revision. The deck, video, cue sheet, and recording script are submitted separately and are no longer kept in this repository.
**My reflection:** _…_

---

## How I evaluated AI output (summary for the presentation)
1. **Against the brief** — every requirement mapped to a file and a page (README table).
2. **Automated tests** — 131 tests; report expectations computed by hand *before* comparing to the SQL output.
3. **Data sanity queries** — distribution checks on the generated data (caught the 87 % tutoring rate).
4. **Visual inspection** — screenshots of every page (caught label and layout defects).
5. **Reading the code** — e.g. the f-string that would break on Python 3.11.
