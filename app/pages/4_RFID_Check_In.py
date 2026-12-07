from datetime import date

import streamlit as st

from common import conn, footer, setup_page
from ssa import charts, rfid
from ssa.db import query_df

setup_page("RFID Check-In", "🪪")
st.title("RFID / NFC Identification")
st.markdown("A USB card reader in *keyboard mode* types the card's UID and presses **Enter**. "
            "Click the box and type or paste a UID to simulate a tap. Colons, spaces, and lowercase are accepted.")

c = conn()
mode = st.radio("Mode", ["Look up participation", "Workshop check-in"], horizontal=True)

workshop_id = None
if mode == "Workshop check-in":
    ws = rfid.upcoming_workshops(c)
    if ws.empty:
        st.warning("No workshops scheduled.")
    else:
        labels = {f"{r.workshop_date} · {r.title}": int(r.workshop_id) for r in ws.itertuples()}
        today = date.today().isoformat()
        default = next((i for i, d in enumerate(ws["workshop_date"]) if d >= today), 0)   # next upcoming
        workshop_id = labels[st.selectbox("Workshop", list(labels), index=default)]

with st.form("tap", clear_on_submit=True):
    raw = st.text_input("Card UID", placeholder="e.g. 04:A1:B2:C3:D4:E5:F6")
    tapped = st.form_submit_button("Tap card", type="primary")

with st.expander("Demo cards (fictional)"):
    demo = query_df(c, """
        SELECT c.card_uid AS uid, c.status, s.first_name || ' ' || s.last_name AS student
          FROM id_card c JOIN student s USING (student_id)
         WHERE c.card_uid IN ('04A1B2C3D4E5F6', '04DEADBEEF0001')
        UNION ALL
        SELECT * FROM (SELECT c.card_uid, c.status, s.first_name || ' ' || s.last_name
                         FROM id_card c JOIN student s USING (student_id)
                        WHERE c.status = 'active' ORDER BY c.card_uid LIMIT 3)""")
    st.dataframe(demo, hide_index=True, width="stretch")
    st.caption("Also try an unregistered UID such as `04:00:00:00:00:00:99`, or something malformed like `hello`.")

if tapped and raw.strip():
    if workshop_id is not None:
        res = rfid.record_attendance(c, raw, workshop_id)
    else:
        res = rfid.lookup_card(c, raw)
    st.session_state["last_result"] = (mode, workshop_id, res)

# Show the last tap only while the same mode and workshop are selected
last_mode, last_workshop, res = st.session_state.get("last_result", (None, None, None))
if res is not None and (last_mode, last_workshop) == (mode, workshop_id):
    show, icon = {"lookup": (st.success, "✅"), "checked_in": (st.success, "✅"), "duplicate": (st.info, "ℹ️"),
                  "inactive_card": (st.error, "⛔"), "unknown_card": (st.error, "❓"),
                  "invalid_format": (st.error, "⚠️")}[res.result]
    show(res.message, icon=icon)

    if res.student and res.result != "inactive_card":
        s = res.student
        st.subheader(f"{s['first_name']} {s['last_name']}")
        m = st.columns(3)
        m[0].metric("Student ID", s["student_id"])
        m[1].metric("Class level", s["class_level"])
        m[2].metric("Major", s["major"] or "—")
        st.caption(f"Card UID `{res.card_uid}` · {s['email']}")
        summary = rfid.participation_summary(c, s["student_id"])
        left, right = st.columns([1, 1])
        with left:
            st.plotly_chart(charts.student_services(summary["services"]), width="stretch")
            st.dataframe(summary["services"], hide_index=True, width="stretch")
        with right:
            st.markdown("**Courses & grades**")
            st.dataframe(summary["courses"], hide_index=True, width="stretch")
            st.markdown("**Most recent contacts**")
            st.dataframe(summary["recent"], hide_index=True, width="stretch")
        st.caption("Grades are shown beside service use for advising context only; they do not show that a "
                   "service caused a grade.")

st.subheader("Scan log")
st.dataframe(rfid.recent_scans(c), hide_index=True, width="stretch")
footer()
