import streamlit as st

from common import conn, footer, frequency_chart, setup_page, sidebar_filters
from ssa import charts
from ssa.reports import REPORTS, run_report

setup_page("Reports", "📋")
st.title("Reports")

keys = list(REPORTS)
key = st.selectbox("Report", keys, format_func=lambda k: REPORTS[k].title)
report = REPORTS[key]
st.markdown(report.description)

filters = sidebar_filters(report.filters, key_prefix="rep_")
df = run_report(conn(), key, **filters)

if report.note:
    st.warning(report.note, icon="⚠️")

active = {k: v for k, v in filters.items() if v is not None}
st.caption(f"{len(df):,} rows" + (" · filters: " + ", ".join(f"{k}={v}" for k, v in active.items()) if active else ""))

chart_fn = charts.CHART_FOR_REPORT.get(key)
if key == "tutoring_frequency":
    frequency_chart(df, key="rep_freq_view")
elif chart_fn:
    st.plotly_chart(chart_fn(df), width="stretch")

st.dataframe(df, hide_index=True, width="stretch")
st.download_button("Download CSV", df.to_csv(index=False).encode(), file_name=f"{key}.csv", mime="text/csv")

with st.expander("Show SQL"):
    st.code(report.sql.strip(), language="sql")
    st.caption("Filters are bound as named parameters; a NULL parameter means *All*.")

footer()
