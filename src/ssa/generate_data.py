"""Generate FICTIONAL source-system exports for the Student Success project.

Every name, ID, email, card UID, and grade produced here is invented. Each file
imitates the *shape* of a real campus export (column names, date formats,
identifier styles) so the import has realistic standardization work to do.
A handful of deliberately bad rows are added so the import log has something
to report.

Run:  python -m ssa.generate_data      (seeded: same output every run)
"""
from __future__ import annotations

import math
import random
from datetime import UTC, date, datetime, timedelta
from typing import NamedTuple

import pandas as pd

from ssa.db import RAW_DIR
from ssa.standardize import CAMPUS_TZ, CLASS_LEVELS, GRADE_POINTS

SEED = 493
TODAY = date(2026, 11, 27)          # "data pulled" date: Fall 2026 is in progress
N_STUDENTS = 300
DOMAIN = "students.example.edu"     # reserved example domain: never a real inbox
DEMO_ACTIVE_CARD = "04:A1:B2:C3:D4:E5:F6"
DEMO_LOST_CARD = "04:DE:AD:BE:EF:00:01"


class Term(NamedTuple):
    code: str
    desc: str
    start: date
    end: date
    academic_year: int      # fall year of the academic year (Fall 2025 + Spring 2026 = 2025)


class Course(NamedTuple):
    subject: str
    number: str
    title: str
    credits: int
    difficulty: float       # 0 (easy) .. 0.6 (hard): lowers grades, raises tutoring
    sections: int


TERMS = [
    Term("202540", "Fall 2025", date(2025, 8, 25), date(2025, 12, 12), 2025),
    Term("202610", "Spring 2026", date(2026, 1, 12), date(2026, 5, 8), 2025),
    Term("202640", "Fall 2026", date(2026, 8, 24), date(2026, 12, 11), 2026),
]
CURRENT_YEAR = TERMS[-1].academic_year

COURSES = [
    Course("MATH", "1110", "College Algebra", 3, 0.35, 3),
    Course("MATH", "1510", "Calculus I", 4, 0.60, 2),
    Course("STAT", "2010", "Introductory Statistics", 3, 0.30, 2),
    Course("CHEM", "1210", "General Chemistry I", 4, 0.55, 2),
    Course("BIOL", "1610", "Principles of Biology I", 4, 0.35, 2),
    Course("PHYS", "2010", "General Physics I", 4, 0.55, 1),
    Course("ENGL", "1010", "Composition I", 3, 0.05, 3),
    Course("ACCT", "2010", "Principles of Financial Accounting", 3, 0.40, 2),
    Course("ECON", "2020", "Principles of Microeconomics", 3, 0.30, 1),
    Course("CCIS", "1510", "Introduction to Programming", 3, 0.45, 2),
    Course("CCIS", "2310", "Data Structures", 3, 0.50, 1),
    Course("PSYC", "1010", "Introduction to Psychology", 3, 0.00, 2),
]
SCIENCE = {"MATH", "STAT", "CHEM", "BIOL", "PHYS"}

FIRST = ["Ana", "Ben", "Carla", "Dev", "Elena", "Femi", "Grace", "Hiro", "Isla", "Jamal", "Kira", "Luis",
         "Maya", "Noah", "Omar", "Priya", "Quinn", "Rosa", "Sam", "Tara", "Uma", "Victor", "Wen", "Xavier",
         "Yara", "Zane", "Alex", "Bianca", "Caleb", "Dana", "Eli", "Fatima", "Gabe", "Hana", "Ivan", "Jade",
         "Kofi", "Lena", "Marco", "Nia", "Owen", "Paige", "Reza", "Sofia", "Theo", "Val", "Will", "Zoe"]
LAST = ["Abbott", "Banerjee", "Castillo", "Dawson", "Ekwueme", "Fischer", "Garcia", "Huang", "Ibrahim",
        "Jensen", "Kowalski", "Lopez", "Mbeki", "Nakamura", "Okafor", "Patel", "Quintero", "Rossi",
        "Silva", "Takahashi", "Underwood", "Vasquez", "Whitfield", "Xu", "Yilmaz", "Zimmerman", "Alvarez",
        "Brennan", "Chowdhury", "Delgado", "Ellison", "Fontaine", "Gutierrez", "Holloway", "Iverson",
        "Jovanovic", "Kim", "Lindqvist", "Moreau", "Nguyen", "Ortega", "Petrov", "Reyes", "Sato"]
MAJORS = ["Computer Information Systems", "Biology", "Business Administration", "Nursing", "Psychology",
          "Mechanical Engineering", "Accounting", "Undeclared", "Chemistry", "Mathematics", "English"]
INSTRUCTORS = ["Dr. Adler", "Dr. Bose", "Prof. Carver", "Dr. Diaz", "Prof. Eng", "Dr. Farouk", "Prof. Gill",
               "Dr. Hale", "Prof. Iqbal", "Dr. Juarez", "Prof. Kline", "Dr. Lam"]
TUTORS = ["J. Park", "M. Osei", "R. Tran", "K. Mills", "A. Novak", "S. Bauer", "L. Haddad", "T. Cole"]
COACHES = ["Coach Rivers", "Coach Mendez", "Coach Albright", "Coach Yoon"]
REASONS = ["Academic Planning", "Time Management", "Study Skills", "Probation Check-in",
           "Financial Aid Referral", "Major Exploration"]
WORKSHOPS = [  # title, topic, days after term start
    ("Study Skills Bootcamp", "Study Skills", 10),
    ("Intro to Library Research", "Study Skills", 17),
    ("Note-Taking That Works", "Study Skills", 24),
    ("Financial Literacy 101", "Financial", 31),
    ("Time Management for Midterms", "Study Skills", 38),
    ("Test Anxiety Strategies", "Wellness", 45),
    ("Resume & Major Exploration", "Career", 60),
    ("Preparing for Finals", "Study Skills", 101),
]


# ----------------------------------------------------------------------------- helpers
def letter_for(points: float) -> str:
    """Nearest letter grade for a grade-point value."""
    points = max(0.0, min(4.0, points))
    return min(GRADE_POINTS, key=lambda g: abs(GRADE_POINTS[g] - points))


def poisson(rng: random.Random, lam: float) -> int:
    """Random count with average `lam` (Knuth's method): how many tutoring visits a student makes."""
    limit, k, p = math.exp(-lam), 0, rng.random()
    while p > limit:
        k += 1
        p *= rng.random()
    return k


def weekday_on_or_before(d: date) -> date:
    while d.weekday() >= 5:             # Saturday/Sunday -> Friday
        d -= timedelta(days=1)
    return d


def school_day(rng: random.Random, start: date, end: date) -> date:
    """Random weekday between start and end."""
    return weekday_on_or_before(start + timedelta(days=rng.randint(0, (end - start).days)))


def card_uid(rng: random.Random) -> str:
    """7-byte NFC UID written the way the card office exports it: '04:ba:12:...'."""
    return ":".join(["04"] + [f"{rng.randint(0, 255):02x}" for _ in range(6)])


def level_in(student: dict, term: Term) -> int | None:
    """Class level index (0 = Freshman) during `term`, or None if not yet enrolled.
    Banner reports the *current* level; earlier years are one level lower."""
    idx = CLASS_LEVELS.index(student["CLASS_LEVEL"]) - (CURRENT_YEAR - term.academic_year)
    return idx if idx >= 0 else None


# ----------------------------------------------------------------------------- Banner
def make_sections(rng: random.Random) -> list[dict]:
    rows = []
    for term in TERMS:
        # CRNs restart every term (fall terms reuse 4xxxx), so a CRN alone is NOT unique:
        # this is why the schema keys sections by (term_code, crn).
        crn = 40101 if term.code.endswith("40") else 10101
        offerings = [(c, seq) for c in COURSES for seq in range(1, c.sections + 1)]
        rng.shuffle(offerings)          # different course/CRN pairs in Fall 2025 vs Fall 2026
        for course, seq in offerings:
            rows.append({"TERM_CODE": term.code, "CRN": str(crn), "SUBJ_CODE": course.subject,
                         "CRSE_NUMB": course.number, "SEQ_NUMB": f"{seq:03d}", "INSTRUCTOR": rng.choice(INSTRUCTORS)})
            crn += rng.randint(1, 7)
    return rows


def make_students(rng: random.Random) -> list[dict]:
    students, ids, emails = [], set(), set()
    while len(students) < N_STUDENTS:
        sid = rng.randint(10000, 999999)
        if sid in ids:
            continue
        ids.add(sid)
        first, last = rng.choice(FIRST), rng.choice(LAST)
        email, k = f"{first}.{last}@{DOMAIN}".lower(), 2
        while email in emails:
            email, k = f"{first}.{last}{k}@{DOMAIN}".lower(), k + 1
        emails.add(email)
        students.append({
            "SPRIDEN_ID": f"A{sid:08d}", "FIRST_NAME": first, "LAST_NAME": last, "EMAIL": email,
            "CLASS_LEVEL": rng.choices(CLASS_LEVELS, weights=[30, 26, 23, 21])[0], "MAJOR": rng.choice(MAJORS),
            # hidden traits that drive plausible patterns; not exported
            "_ability": rng.gauss(0, 1), "_engagement": rng.gauss(0, 1),
        })
    return students


def make_cards(rng: random.Random, students: list[dict]) -> list[dict]:
    cards = []
    for st in students:
        if rng.random() < 0.06:         # this student lost a card and was issued a new one
            cards.append({"Card UID": card_uid(rng), "Banner ID": st["SPRIDEN_ID"], "Issued": "08/18/2025", "Card Status": "LOST"})
        cards.append({"Card UID": card_uid(rng), "Banner ID": st["SPRIDEN_ID"], "Issued": "08/20/2025", "Card Status": "ACTIVE"})
    # memorable UID for the lost-card demo (listed in the README); the active demo card is set in main()
    next(c for c in cards if c["Card Status"] == "LOST")["Card UID"] = DEMO_LOST_CARD
    cards.append({"Card UID": "04:ZZ:00:11", "Banner ID": students[1]["SPRIDEN_ID"],    # DIRTY: malformed UID
                  "Issued": "08/20/2025", "Card Status": "ACTIVE"})
    return cards


# ----------------------------------------------------------------------------- enrollments + tutoring
def make_enrollments_and_tutoring(rng, students, sections):
    """Enroll students term by term, assign grades, and generate tutoring visits.
    Returns (enrollments, wconline_rows, tutorcom_rows, enrolled_by_term)."""
    section_choices: dict[tuple, list] = {}
    for s in sections:
        section_choices.setdefault((s["TERM_CODE"], s["SUBJ_CODE"], s["CRSE_NUMB"]), []).append((s["CRN"], s["SEQ_NUMB"]))
    enrollments, wco, tcom = [], [], []
    enrolled_by_term: dict[str, list[dict]] = {t.code: [] for t in TERMS}
    passed: dict[str, set] = {st["SPRIDEN_ID"]: set() for st in students}
    taking: set[tuple] = set()          # (student, term, course)
    wco_id, tcom_id = 880000, 0

    for term in TERMS:
        in_progress = term.end > TODAY
        last_service_day = min(term.end - timedelta(days=5), TODAY - timedelta(days=7))
        for st in students:
            level = level_in(st, term)
            if level is None or rng.random() < 0.06:          # not enrolled yet / sitting out a term
                continue
            enrolled_by_term[term.code].append(st)
            eligible = [c for c in COURSES
                        if c not in passed[st["SPRIDEN_ID"]]
                        and (c.number < "2000" or level >= 1)]  # 2000-level courses: sophomores and up
            for course in rng.sample(eligible, min(len(eligible), rng.choice([3, 4, 4, 5]))):
                crn, seq = rng.choice(section_choices[(term.code, course.subject, course.number)])
                taking.add((st["SPRIDEN_ID"], term.code, course))
                mid_pts = 3.15 + 0.6 * st["_ability"] - 1.0 * course.difficulty + rng.gauss(0, 0.45)
                # Step 1: does the student seek tutoring in this course? More likely if they are
                # engaged, the course is hard, or the midterm went badly. (This selection effect
                # is why grade patterns are associations, not causes.)
                seek_chance = 0.045 * math.exp(0.8 * st["_engagement"] + 0.9 * max(0.0, 2.8 - mid_pts)
                                              + 1.2 * course.difficulty)
                # Step 2: if so, how many visits? Engaged students come back more often.
                visits = 0
                if rng.random() < min(0.9, seek_chance):
                    visits = min(14, 1 + poisson(rng, 0.3 + 1.8 * max(0.0, st["_engagement"])))
                fin_pts = mid_pts + 0.08 * min(visits, 6) - 0.08 + rng.gauss(0, 0.35)
                final = None if in_progress else letter_for(fin_pts)
                if final and GRADE_POINTS[final] >= GRADE_POINTS["C-"]:
                    passed[st["SPRIDEN_ID"]].add(course)
                enrollments.append({"SPRIDEN_ID": st["SPRIDEN_ID"], "TERM_CODE": term.code, "CRN": crn,
                                    "MIDTERM_GRADE": letter_for(mid_pts), "FINAL_GRADE": final})

                for _ in range(visits):
                    day = school_day(rng, term.start + timedelta(days=14), last_service_day)
                    if rng.random() < 0.68:                   # WCOnline (campus tutoring center)
                        wco_id += rng.randint(1, 3)
                        wco.append(wconline_row(rng, wco_id, st, term, course, seq, day))
                    else:                                     # Tutor.com (online vendor)
                        tcom_id += 1
                        tcom.append(tutorcom_row(rng, f"TC-{term.code}-{tcom_id:06d}", st, course, day))

    # Online tutoring in a course the student isn't enrolled in (kept, flagged as a warning)
    physics = COURSES[5]
    candidates = [s for s in enrolled_by_term["202640"] if (s["SPRIDEN_ID"], "202640", physics) not in taking]
    for st in rng.sample(candidates, 6):
        tcom_id += 1
        tcom.append(tutorcom_row(rng, f"TC-202640-{tcom_id:06d}", st, physics, date(2026, 10, 20)))
    return enrollments, wco, tcom, enrolled_by_term


def wconline_row(rng, appt_id, st, term, course, seq, day) -> dict:
    # Staff type the course however they like
    course_text = rng.choices([f"{course.subject} {course.number}-{seq[1:]}", f"{course.subject.title()} {course.number}",
                               f"{course.subject}{course.number} Sec {int(seq)}", f"{course.subject}{course.number}"],
                              weights=[40, 30, 15, 15])[0]
    minutes = rng.choice([30, 45, 60, 60, 60, 90])
    return {
        "Appointment ID": appt_id,
        "Client Name": f"{st['LAST_NAME']}, {st['FIRST_NAME']}",
        "Client Email": st["EMAIL"],
        "Schedule": f"{term.desc} - {'Math & Science Lab' if course.subject in SCIENCE else 'Learning Commons'}",
        "Course": course_text,
        "Appointment Date": day.strftime("%m/%d/%Y"),
        "Start Time": f"{rng.randint(9, 19)}:{rng.choice(['00', '30'])}",
        "Length": f"{minutes} min" if rng.random() < 0.7 else f"{minutes // 60}:{minutes % 60:02d}",
        "Tutor": rng.choice(TUTORS),
        "Location": rng.choices(["In Person", "Online", "F2F", "Zoom"], weights=[60, 25, 10, 5])[0],
    }


def tutorcom_row(rng, session_id, st, course, day) -> dict:
    # Sessions run 8 am - midnight campus time; the vendor exports them in UTC ("Z")
    local = datetime(day.year, day.month, day.day, rng.randint(8, 23), rng.randint(0, 59), tzinfo=CAMPUS_TZ)
    email_case = rng.choices([str.lower, str.upper, str.title], weights=[60, 20, 20])[0]
    return {
        "session_id": session_id,
        "student_email": email_case(st["EMAIL"]),
        "subject": course.title if rng.random() < 0.6 else f"{course.subject} {course.number}",
        "start_time": local.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "session_minutes": rng.choice([15, 20, 25, 30, 40, 45, 60]),
        "tutor_id": f"T-{rng.randint(10000, 99999)}",
    }


# ----------------------------------------------------------------------------- EAB Navigate
STATUS_VARIANTS = {"completed": ["Completed", "Showed", "completed"], "no_show": ["No Show", "No-Show"],
                   "cancelled": ["Cancelled", "Canceled"]}


def make_coaching(rng, enrolled_by_term) -> list[dict]:
    rows, appt = [], 5100
    for term in TERMS:
        last_day = min(term.end - timedelta(days=5), TODAY - timedelta(days=3))
        for st in enrolled_by_term[term.code]:
            chance = 0.10 + 0.10 * (st["_engagement"] > 0.5) + 0.10 * (level_in(st, term) == 0)  # freshmen
            if rng.random() > chance:
                continue
            for _ in range(rng.choice([1, 1, 2, 2, 3])):
                appt += 1
                day = school_day(rng, term.start + timedelta(days=7), last_day)
                status = rng.choices(list(STATUS_VARIANTS), weights=[78, 12, 10])[0]
                rows.append({
                    "Appointment ID": f"NAV-{appt}",
                    # EAB stores the number without the A and leading zeros (most of the time)
                    "Student ID": st["SPRIDEN_ID"][1:].lstrip("0") if rng.random() < 0.8 else st["SPRIDEN_ID"],
                    "Student Name": f"{st['FIRST_NAME']} {st['LAST_NAME']}",
                    "Appointment Date": f"{day.isoformat()} {rng.randint(9, 16):02d}:{rng.choice(['00', '30'])}",
                    "Organizer": rng.choice(COACHES),
                    "Reason": rng.choice(REASONS),
                    "Status": rng.choice(STATUS_VARIANTS[status]),
                    # EAB term labels vary: "Fall 2026", "202640", "FA26"
                    "Term": rng.choice([term.desc, term.desc, term.code, term.desc[:2].upper() + term.code[2:4]]),
                })
    rows.append({**rows[2], "Appointment ID": "NAV-99901", "Student ID": "N/A"})        # DIRTY: missing ID
    rows.append({**rows[3], "Appointment ID": "NAV-99902", "Status": "Rescheduled"})   # DIRTY: unknown status
    return rows


# ----------------------------------------------------------------------------- Excel schedule + MS Forms
def make_workshops(rng, enrolled_by_term) -> tuple[list[dict], list[dict]]:
    schedule, signins = [], []
    for term in TERMS:
        for title, topic, offset in WORKSHOPS:
            day = weekday_on_or_before(term.start + timedelta(days=offset))
            schedule.append({"Workshop": title, "Topic": topic, "Date": day, "Term": term.desc,
                             "Facilitator": rng.choice(COACHES + ["Library Staff", "Career Services"])})
            if day >= TODAY:
                continue                    # upcoming: no sign-ins yet (use RFID check-in in the app)
            for st in enrolled_by_term[term.code]:
                if rng.random() < 0.02 + 0.045 * (st["_engagement"] > 0.5):
                    t = datetime(day.year, day.month, day.day, 15, rng.randint(0, 20), rng.randint(0, 59))
                    signins.append({"ID": len(signins) + 1, "Start time": t,
                                    "Completion time": t + timedelta(seconds=rng.randint(20, 90)),
                                    "Email": st["EMAIL"] if rng.random() < 0.85 else st["EMAIL"].upper(),
                                    "Name": f"{st['FIRST_NAME']} {st['LAST_NAME']}",
                                    "Which workshop are you attending?": title})
    n = len(signins)
    signins.append({**signins[7], "ID": n + 1, "Start time": signins[7]["Start time"] + timedelta(minutes=2)})  # DIRTY: double submit
    signins.append({**signins[9], "ID": n + 2, "Which workshop are you attending?": "Pizza Social"})           # DIRTY: not a workshop
    return schedule, signins


# ----------------------------------------------------------------------------- demo card
def assign_demo_card(cards, students, wco, tcom, coaching, signins) -> None:
    """Give the memorable active demo UID to the first student who used tutoring, coaching, and
    a workshop, so the RFID participation summary has something to show. Uses no random draws."""
    tutored = {r["Client Email"].lower() for r in wco} | {r["student_email"].lower() for r in tcom}
    coached = {r["Student ID"] for r in coaching}
    attended = {r["Email"].lower() for r in signins}
    demo = next(st for st in students
                if st["EMAIL"] in tutored and st["EMAIL"] in attended
                and ({st["SPRIDEN_ID"], st["SPRIDEN_ID"][1:].lstrip("0")} & coached))
    next(c for c in cards if c["Banner ID"] == demo["SPRIDEN_ID"] and c["Card Status"] == "ACTIVE")["Card UID"] = DEMO_ACTIVE_CARD


# ----------------------------------------------------------------------------- main
def main() -> None:
    rng = random.Random(SEED)
    sections = make_sections(rng)
    students = make_students(rng)
    cards = make_cards(rng, students)
    enrollments, wco, tcom, enrolled_by_term = make_enrollments_and_tutoring(rng, students, sections)

    wco.append(dict(wco[5]))                                                        # DIRTY: duplicate appointment ID
    wco.append({**wco[10], "Appointment ID": 999001, "Client Email": "visitor@gmail.example",
                "Client Name": "Guest, Walk-In"})                                   # DIRTY: not a Banner student
    wco.append({**wco[11], "Appointment ID": 999002, "Course": "Study Group"})      # DIRTY: no course code
    tcom.append({**tcom[3], "session_id": "TC-DIRTY-1", "subject": "Underwater Basket Weaving"})  # DIRTY: unknown course
    tcom.append({**tcom[4], "session_id": "TC-DIRTY-2", "start_time": "2026-07-04T15:00:00Z"})    # DIRTY: between terms

    coaching = make_coaching(rng, enrolled_by_term)
    schedule, signins = make_workshops(rng, enrolled_by_term)
    assign_demo_card(cards, students, wco, tcom, coaching, signins)

    files = {
        "banner_terms.csv": [{"STVTERM_CODE": t.code, "STVTERM_DESC": t.desc, "START_DATE": t.start.isoformat(),
                              "END_DATE": t.end.isoformat()} for t in TERMS],
        "banner_courses.csv": [{"SUBJ_CODE": c.subject, "CRSE_NUMB": c.number, "CRSE_TITLE": c.title,
                                "CREDIT_HRS": c.credits} for c in COURSES],
        "banner_sections.csv": sections,
        "banner_students.csv": [{k: v for k, v in s.items() if not k.startswith("_")} for s in students],
        "banner_enrollments_grades.csv": enrollments,
        "card_office_ids.csv": cards,
        "wconline_appointments.csv": wco,
        "tutorcom_sessions.csv": tcom,
        "eab_navigate_appointments.csv": coaching,
        "workshop_schedule.xlsx": schedule,
        "forms_workshop_signin.xlsx": signins,
    }
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print("FICTIONAL data written to", RAW_DIR)
    for name, rows in files.items():
        df = pd.DataFrame(rows)
        df.to_excel(RAW_DIR / name, index=False) if name.endswith(".xlsx") else df.to_csv(RAW_DIR / name, index=False)
        print(f"  {name:<34} {len(df):>6} rows")


if __name__ == "__main__":
    main()
