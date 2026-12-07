"""Student Success Data Integration & Analytics System: home page.

Run:  streamlit run app/Home.py
"""
import streamlit as st

from common import FICTIONAL_NOTE, conn, footer, setup_page
from ssa.db import scalar

setup_page("Home", "🎓")

st.title("Student Success Data Integration & Analytics")
st.markdown("Office of Student Success · tutoring, coaching, workshops, and academic outcomes in one place.")
st.info(FICTIONAL_NOTE, icon="ℹ️")

c = conn()

current = c.execute("SELECT term_code, term_desc FROM term ORDER BY term_code DESC LIMIT 1").fetchone()
st.subheader("At a glance")
st.caption("All terms loaded")
k = st.columns(6)
k[0].metric("Students", f"{scalar(c, 'SELECT COUNT(*) FROM student'):,}")
k[1].metric("Course enrollments", f"{scalar(c, 'SELECT COUNT(*) FROM enrollment'):,}")
k[2].metric("Tutoring sessions", f"{scalar(c, 'SELECT COUNT(*) FROM tutoring_session'):,}")
completed = scalar(c, "SELECT COUNT(*) FROM coaching_appointment WHERE status = 'completed'")
k[3].metric("Coaching visits", f"{completed:,}")
k[4].metric("Workshop check-ins", f"{scalar(c, 'SELECT COUNT(*) FROM workshop_attendance'):,}")
k[5].metric("Source files imported", scalar(c, "SELECT COUNT(*) FROM import_batch"))

if current:
    served = scalar(c, "SELECT COUNT(DISTINCT student_id) FROM v_service_contact WHERE term_code = ?", (current[0],))
    enrolled = scalar(c, "SELECT COUNT(DISTINCT student_id) FROM enrollment WHERE term_code = ?", (current[0],))
    st.caption(f"Current term: **{current[1]}** — {served} of {enrolled} enrolled students "
               f"({100 * served / max(enrolled, 1):.0f}%) used at least one service so far.")

st.subheader("How the data flows")
st.graphviz_chart("""
digraph {
  rankdir=LR; bgcolor="transparent";
  node [shape=box style="rounded,filled" fillcolor="#f0efec" color="#c3c2b7" fontname="Helvetica" fontsize=11];
  edge [color="#898781"];
  subgraph cluster_src { label="Fictional source exports"; fontname="Helvetica"; color="#e1e0d9";
    banner [label="Banner\\nterms, courses, sections,\\nstudents, grades"];
    card [label="Card office\\nRFID/NFC UIDs"];
    wco [label="WCOnline\\ntutoring appts"];
    tcom [label="Tutor.com\\nonline sessions"];
    eab [label="EAB Navigate\\ncoaching"];
    forms [label="Excel + MS Forms\\nworkshops, sign-ins"];
  }
  std [label="Standardize\\nIDs · terms · courses\\ndates · statuses" fillcolor="#cde2fb" color="#2a78d6"];
  db [label="SQLite\\nstudent_success.db" shape=cylinder fillcolor="#cde2fb" color="#2a78d6"];
  log [label="Import log\\nrejected / flagged rows"];
  ui [label="Reports · Charts\\nRFID check-in" fillcolor="#cde2fb" color="#2a78d6"];
  {banner card wco tcom eab forms} -> std -> db -> ui;
  std -> log;
}
""")

st.subheader("Pages")
st.markdown("""
| Page | What it does |
|---|---|
| **Data Import** | Rebuild the database from the six source exports; see every rejected or flagged row and how values were standardized. |
| **Reports** | Pick any of 8 SQL reports, filter by term / subject / course / class level / service, view the SQL, download CSV. |
| **Visualizations** | Dashboard of five filter-aware charts with table views. |
| **RFID Check-In** | Tap (type) a fictional card UID to pull a student's participation summary or check them in to a workshop. |
| **Data Standards** | The identifier and data-entry conventions this system enforces. |
""")
footer()
