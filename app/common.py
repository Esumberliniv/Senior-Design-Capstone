"""Helpers shared by every Streamlit page."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from ssa.db import DB_PATH, get_connection
from ssa.etl.run_all import build_database
from ssa import charts
from ssa.reports import filter_options

ROOT = Path(__file__).resolve().parents[1]
FICTIONAL_NOTE = ("All students, grades, appointments, and card IDs in this application are **fictional**. "
                  "No Banner, WCOnline, EAB Navigate, or Tutor.com system is accessed.")


def setup_page(title: str, icon: str = "📊") -> None:
    st.set_page_config(page_title=f"{title} · Student Success Analytics", page_icon=icon, layout="wide")


@st.cache_resource(max_entries=1)
def _connect(db_file_id: int):
    return get_connection(DB_PATH)


def conn():
    """One shared connection; builds the database on first run if it doesn't exist.

    The cache is keyed on the database file's inode. A rebuild swaps in a new file (new inode),
    so a rebuild from the command line (scripts/init_db.py) while the app is running gets a
    fresh connection instead of a "disk I/O error" from the replaced file."""
    if not DB_PATH.exists():
        build_database()
    return _connect(DB_PATH.stat().st_ino)


conn.clear = _connect.clear     # Data Import page calls conn.clear() after rebuilding


def footer() -> None:
    st.divider()
    st.caption("CCIS 493 Senior Design · Student Success Data Integration & Analytics System · " + FICTIONAL_NOTE)


def sidebar_filters(wanted: tuple[str, ...], key_prefix: str = "") -> dict:
    """Render the requested filters in the sidebar. Returns {filter: value}, where None means "All"."""
    opts = filter_options(conn())
    subject = None

    def pick(name: str, label: str, choices: dict):
        """choices maps the label shown -> the value passed to SQL."""
        return choices[st.sidebar.selectbox(label, list(choices), key=key_prefix + name)]

    def all_or(values: list) -> dict:
        return {"All": None} | {v: v for v in values}

    st.sidebar.header("Filters")
    values: dict = {}
    for name in wanted:
        if name == "term":
            values[name] = pick(name, "Term", {"All terms": None} | {desc: code for code, desc in opts["term"]})
        elif name == "subject":
            values[name] = subject = pick(name, "Subject", all_or(opts["subject"]))
        elif name == "course":
            courses = [c for c in opts["course"] if subject is None or c.startswith(subject + " ")]
            values[name] = pick(name, "Course", all_or(courses))
        elif name == "class_level":
            values[name] = pick(name, "Class level (as of Fall 2026)", all_or(opts["class_level"]))
        elif name == "service_type":
            values[name] = pick(name, "Service type", all_or(opts["service_type"]))
        elif name == "min_services":
            values[name] = st.sidebar.radio("Minimum services used", [2, 3], horizontal=True, key=key_prefix + name)
        elif name == "tutored":
            values[name] = pick(name, "Tutoring", {"All": None, "Tutored in course": 1, "Not tutored": 0})
    return values


def frequency_chart(df, key: str):
    """Tutoring-frequency chart with an "all enrollments / tutored only" switch."""
    view = st.segmented_control("Show", ["Tutored enrollments only", "All enrollments"],
                                default="Tutored enrollments only", key=key) or "Tutored enrollments only"
    st.plotly_chart(charts.tutoring_frequency(df, all_term_descs(), tutored_only=view.startswith("Tutored")),
                    width="stretch")
    if not df.empty:
        tutored = df.loc[df["pct_of_tutored"].notna(), "enrollments"].sum()
        st.caption(f"{tutored:,} of {df['enrollments'].sum():,} course enrollments "
                   f"({100 * tutored / df['enrollments'].sum():.0f}%) had at least one tutoring session.")


def all_term_descs() -> list[str]:
    return [desc for _, desc in filter_options(conn())["term"]]
