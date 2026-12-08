# Entity-Relationship Diagram

Source of truth: [`src/ssa/schema.sql`](../src/ssa/schema.sql).

![ERD](erd.png)

`erd.png` is generated from the live database by `python scripts/make_erd.py` (needs Graphviz `dot`), so it always matches the schema: table headers are coloured by area (reference, academics, people, services, identification, import audit), and each foreign key is drawn from the parent table to the crow's foot on the child table.

The Mermaid version below also renders on GitHub and in VS Code (Markdown Mermaid extension) and adds relationship labels.

```mermaid
erDiagram
    TERM ||--o{ SECTION : "offers"
    COURSE ||--o{ SECTION : "is offered as"
    SECTION ||--o{ ENROLLMENT : "has"
    STUDENT ||--o{ ENROLLMENT : "enrolls in"
    GRADE_SCALE |o--o{ ENROLLMENT : "midterm / final grade"
    STUDENT ||--o{ ID_CARD : "holds"
    STUDENT ||--o{ TUTORING_SESSION : "attends"
    COURSE ||--o{ TUTORING_SESSION : "is tutored in"
    TERM ||--o{ TUTORING_SESSION : "occurs in"
    SECTION |o--o{ TUTORING_SESSION : "resolved to (nullable)"
    STUDENT ||--o{ COACHING_APPOINTMENT : "meets coach"
    TERM ||--o{ COACHING_APPOINTMENT : "occurs in"
    TERM ||--o{ WORKSHOP : "schedules"
    WORKSHOP ||--o{ WORKSHOP_ATTENDANCE : "has"
    STUDENT ||--o{ WORKSHOP_ATTENDANCE : "attends"
    STUDENT |o--o{ CARD_SCAN : "identified by"
    WORKSHOP |o--o{ CARD_SCAN : "check-in for"
    IMPORT_BATCH ||--o{ IMPORT_ISSUE : "logs"

    TERM {
        text term_code PK "YYYYTT e.g. 202640"
        text term_desc
        text start_date
        text end_date
    }
    COURSE {
        int course_id PK
        text subject_code UK "MATH"
        text course_number UK "1510"
        text title
        int credit_hours
    }
    SECTION {
        text term_code PK, FK
        text crn PK "unique within term"
        int course_id FK
        text section_number "001"
        text instructor
    }
    STUDENT {
        text student_id PK "A00012345"
        text first_name
        text last_name
        text email UK
        text class_level
        text major
    }
    ID_CARD {
        text card_uid PK "hex, 8 or 14 digits"
        text student_id FK
        text issued_date
        text status "active / lost / revoked"
    }
    GRADE_SCALE {
        text letter PK
        real points
        int sort_order
    }
    ENROLLMENT {
        text student_id PK, FK
        text term_code PK, FK
        text crn PK, FK
        text midterm_grade FK
        text final_grade FK "NULL while term in progress"
    }
    TUTORING_SESSION {
        int session_id PK
        text student_id FK
        text term_code FK
        int course_id FK
        text crn FK "NULL if not enrolled"
        text session_date
        int duration_min
        text modality "in_person / online"
        text tutor_name
        text source_system "WCOnline / Tutor.com"
        text source_record_id "UK with source_system"
    }
    COACHING_APPOINTMENT {
        int appt_id PK
        text student_id FK
        text term_code FK
        text appt_date
        text coach_name
        text reason
        text status "completed / no_show / cancelled"
        text source_record_id UK
    }
    WORKSHOP {
        int workshop_id PK
        text term_code FK
        text title
        text topic
        text workshop_date
        text facilitator
    }
    WORKSHOP_ATTENDANCE {
        int workshop_id PK, FK
        text student_id PK, FK
        text checked_in_at
        text method "forms / rfid / manual"
    }
    CARD_SCAN {
        int scan_id PK
        text scanned_at
        text raw_value
        text card_uid
        text student_id FK
        int workshop_id FK
        text result
    }
    IMPORT_BATCH {
        int batch_id PK
        text source_system
        text file_name
        text loaded_at
        int rows_read
        int rows_loaded
        int rows_rejected
    }
    IMPORT_ISSUE {
        int issue_id PK
        int batch_id FK
        int row_num
        text severity "error / warning"
        text raw_value
        text issue
    }
```

## Design notes

- **Banner is the system of record.** `student`, `term`, `course`, `section`, and `enrollment` come only from Banner. Service records must match a Banner student or they are rejected.
- **Course vs. section vs. term.** `course` is the catalog entry; `section` is that course offered in one term, keyed by `(term_code, crn)` because CRNs repeat across terms.
- **Tutoring links to the course, not only the section.** Tutoring systems rarely know the section, so `course_id` + `term_code` are required and `crn` is filled from the student's enrollment when one exists.
- **Card UIDs are separate from students** so a lost card can be deactivated and replaced without touching the student record. A partial unique index allows only one `active` card per student.
- **Views** (not shown as entities):
  - `v_service_contact` stacks tutoring, completed coaching, and workshop attendance into one `(student, term, service_type, date)` list; it powers participation and multi-service reports.
  - `v_enrollment_tutoring` gives one row per enrollment with that student's tutoring-session count for that course and term. It **pre-aggregates** tutoring before joining, so no enrollment is counted twice.
