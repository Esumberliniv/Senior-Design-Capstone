import streamlit as st

from common import conn, footer, frequency_chart, setup_page, sidebar_filters
from ssa import charts
from ssa.reports import ASSOCIATION_NOTE, run_report

setup_page("Visualizations", "📈")
st.title("Visualizations")
st.markdown("Every chart responds to the filters in the sidebar. Hover any bar or cell for exact values; "
            "each chart has a table view underneath.")

f = sidebar_filters(("term", "subject", "course", "class_level", "tutored"), key_prefix="viz_")
c = conn()


def with_table(fig, df):
    st.plotly_chart(fig, width="stretch")
    with st.expander("Table view"):
        st.dataframe(df, hide_index=True, width="stretch")


left, right = st.columns(2)
with left:
    df1 = run_report(c, "tutoring_by_course", **f)
    with_table(charts.tutoring_hours_by_course(df1), df1)
with right:
    df2 = run_report(c, "participation_by_service", **f)
    with_table(charts.participation_by_service(df2), df2)
    st.caption("Subject/course filters don't apply here: coaching and workshops aren't tied to a course.")

st.divider()
st.info(ASSOCIATION_NOTE, icon="⚠️")
left, right = st.columns(2)
with left:
    df5 = run_report(c, "grade_patterns", **f)
    with_table(charts.grade_outcomes(df5), df5)
with right:
    df6 = run_report(c, "grade_transitions", **f)
    sub = {None: "all enrollments", 1: "tutored in course", 0: "not tutored"}[f["tutored"]]
    with_table(charts.grade_transition_heatmap(df6, sub), df6)

df4 = run_report(c, "tutoring_frequency", **f)
frequency_chart(df4, key="viz_freq_view")
with st.expander("Table view"):
    st.dataframe(df4, hide_index=True, width="stretch")
footer()
