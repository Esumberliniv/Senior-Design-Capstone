import pandas as pd
import streamlit as st

from common import conn, footer, setup_page
from ssa import standardize as std
from ssa.db import RAW_DIR, query_df
from ssa.etl.common import read_source
from ssa.etl.run_all import build_database
from ssa.reports import run_report

setup_page("Data Import", "📥")
st.title("Data Import & Standardization")
st.markdown("Six fictional exports are loaded **Banner first** (system of record), then every service "
            "system is matched to Banner students, courses, and terms. Rows that cannot be matched are "
            "**rejected and logged**, never silently dropped.")

c = conn()

with st.container(border=True):
    col1, col2 = st.columns([3, 1])
    col1.markdown("**Rebuild the database** from the files in `data/raw/`. This resets any RFID check-ins "
                  "recorded in the app.")
    regen = col1.checkbox("Regenerate the fictional source files first (same random seed → same data)")
    if col2.button("Run import", type="primary", width="stretch"):
        with st.spinner("Importing…"):
            summary = build_database(regenerate=regen)   # builds a new file, swaps it in on success
        conn.clear()                        # every page reconnects to the new database
        st.cache_data.clear()               # raw files may have changed
        c = conn()
        st.success(f"Imported {summary['loaded'].sum():,} rows from {len(summary)} files; "
                   f"{summary['rejected'].sum()} rejected, {summary['warnings'].sum()} flagged.")

st.subheader("Import summary")
batches = query_df(c, """SELECT source_system AS source, file_name AS file, rows_read AS "read",
                                rows_loaded AS loaded, rows_rejected AS rejected, loaded_at
                           FROM import_batch ORDER BY batch_id""")
st.dataframe(batches, hide_index=True, width="stretch")

st.subheader("Rejected and flagged rows")
sev = st.segmented_control("Severity", ["error", "warning"], selection_mode="multi", default=["error", "warning"])
issues = run_report(c, "data_quality")
st.dataframe(issues[issues["severity"].isin(sev or [])], hide_index=True, width="stretch")
st.caption("error = row not loaded · warning = row loaded, needs review. Row numbers count data rows (header excluded).")

st.subheader("Standardization, live")
st.markdown("Real values pulled from the raw exports, run through the same functions the import uses "
            "(`src/ssa/standardize.py`).")


@st.cache_data
def samples() -> dict[str, pd.DataFrame]:
    wco = read_source(RAW_DIR / "wconline_appointments.csv")
    tc = read_source(RAW_DIR / "tutorcom_sessions.csv")
    eab = read_source(RAW_DIR / "eab_navigate_appointments.csv")
    cards = read_source(RAW_DIR / "card_office_ids.csv")

    def pick(series, n=6):
        vals = pd.Series(series).dropna().astype(str).drop_duplicates()
        return vals.sample(min(n, len(vals)), random_state=1).tolist()

    def course(v):
        ref = std.parse_course(v)
        if not ref:
            return "—  (matched by catalog title)"
        section = f", section {ref.section_number}" if ref.section_number else ""
        return f"{ref.subject_code} {ref.course_number}{section}"

    rules = [
        ("Student ID (EAB Navigate)", pick(eab["Student ID"]), std.normalize_student_id),
        ("Email (Tutor.com)", pick(tc["student_email"]), std.normalize_email),
        ("Course (WCOnline)", pick(wco["Course"], 8), course),
        ("Subject (Tutor.com)", pick(tc["subject"]), course),
        ("Date (WCOnline)", pick(wco["Appointment Date"], 4), std.to_iso_date),
        ("Timestamp, UTC → campus time (Tutor.com)", pick(tc["start_time"], 4), std.to_iso_datetime),
        ("Length (WCOnline)", pick(wco["Length"]), std.normalize_duration),
        ("Location (WCOnline)", pick(wco["Location"]), std.normalize_modality),
        ("Status (EAB Navigate)", pick(eab["Status"]), std.normalize_appt_status),
        ("Term label (EAB Navigate)", pick(eab["Term"]), std.normalize_term),
        ("Card UID (card office)", pick(cards["Card UID"], 4), std.normalize_card_uid),
    ]
    return {name: pd.DataFrame({"raw value": vals, "standardized": [str(fn(v)) for v in vals]})
            for name, vals, fn in rules}


tabs = samples()
choice = st.selectbox("Field", list(tabs))
st.dataframe(tabs[choice], hide_index=True, width="stretch")

with st.expander("Preview a raw source file"):
    files = sorted(p.name for p in RAW_DIR.iterdir() if p.suffix in (".csv", ".xlsx"))
    f = st.selectbox("File", files)
    st.dataframe(read_source(RAW_DIR / f).head(25), hide_index=True, width="stretch")

footer()
