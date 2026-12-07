import streamlit as st

from common import ROOT, conn, footer, setup_page
from ssa.db import table_counts

setup_page("Data Standards", "📐")

doc = (ROOT / "docs" / "data_standards.md").read_text()
st.markdown(doc)

st.header("6. Database schema")
st.markdown("Entity-relationship diagram: `docs/erd.md` (Mermaid; renders on GitHub). Tables and row counts:")
st.dataframe(table_counts(conn()), hide_index=True, width="stretch")
footer()
