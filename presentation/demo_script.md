# Demo script (screen recording, about 5–6 minutes)

Record this and insert it on slide 6 ("Recorded demonstration"). Each step covers one item from the brief's **Required recorded demonstration** list. The lines in quotes are suggested narration; say them in your own words.

**Before recording**

```bash
source .venv/bin/activate
python scripts/init_db.py        # fresh database, clears earlier RFID check-ins
streamlit run app/Home.py        # http://localhost:8501
```

Use a browser window about 1440 px wide, zoom 100 %, and close other tabs.

---

## 0. Home (≈ 20 s)
- Open **Home**. Point at the fictional-data notice, the six KPI numbers, and the data-flow diagram.
- "Six fictional exports go through one standardize step into one SQLite database. Everything here is fictional."

## 1. Load the datasets and explain standardization (≈ 1 min 15 s) · *brief: load three datasets, explain standardization*
- Go to **Data Import** and click **Run import**. Wait for "Imported 5,130 rows from 11 files; 10 rejected, 6 flagged".
- Scroll to the **Import summary**: "Banner loads first because it's the system of record. Then the card office, WCOnline, Tutor.com, EAB Navigate, and the Forms/Excel files are matched to it."
- Scroll to **Rejected and flagged rows**: "Rows that can't be matched aren't dropped. They're logged with the reason, like an email that isn't a Banner student or a course that isn't in the catalog."
- In **Standardization, live**, pick *Student ID (EAB Navigate)*: "EAB drops the A and the leading zeros, so 374731 becomes A00374731." Then pick a course or term field and show one more.
- Optional (≈ 15 s): open **Data Standards** and point at the table comparing how each system writes students, courses, terms, and dates.

## 2. Multi-table queries and the five reports (≈ 1 min 45 s) · *brief: multi-table queries, five reports*
- Go to **Reports**. For each of reports **1 to 5**, select it, read its one-line description, and point at the chart and table.
  1. *Tutoring by course*: "Reach is tutored students divided by enrolled students."
  2. *Participation by service type*
  3. *Students using multiple services*: switch the minimum to **3**.
  4. *Tutoring frequency*: toggle *Tutored enrollments only* / *All enrollments*.
  5. *Midterm-to-final grade patterns*: read the yellow association note aloud.
- On report 5, expand **Show SQL**: "This query joins enrollment, section, course, student, and tutoring through a view, plus the grade scale twice. Tutoring is counted before the join so nothing is double-counted."

## 3. Two visualizations, filtered (≈ 1 min) · *brief: display two visualizations and filter results*
- Go to **Visualizations**. With no filters: "MATH 1510 has the most tutoring hours overall."
- In the sidebar, set **Term = Fall 2026** and then **Class level = Freshman**. "Every chart re-runs. Among Fall 2026 freshmen, BIOL 1610 leads." Point at a second chart changing too (students served by service).
- Open one **Table view** to show the exact numbers.

## 4. Process a fictional identification value (≈ 1 min) · *brief: process a fictional identification value*
- Go to **RFID Check In** and keep **Look up participation** selected.
- Type `04:a1:b2:c3:d4:e5:f6` and press Enter. "A USB reader types the UID like a keyboard. The app normalizes it, finds Rosa Jovanovic's active card, and shows her contacts by term, her courses and grades, and her recent visits."
- Type `04:DE:AD:BE:EF:00:01` and press Enter: "A lost card is refused, but the tap is still logged."
- Switch to **Workshop check-in**, keep the default workshop, and tap `04:A1:B2:C3:D4:E5:F6` twice: "The first tap checks her in. The second is caught as a duplicate."
- Scroll to the **Scan log**: "Every tap is audited."

---

**Timing check:** 20 s + 75 s + 105 s + 60 s + 60 s ≈ 5 min 20 s. With the slides' narration (about 6 minutes) the total is about 11–12 minutes.
