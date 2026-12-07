"""Plotly figures for the dashboard.

Color is assigned by the job it does and never by rank:
- service type (identity): fixed categorical slots, the same everywhere
- grade-transition counts (magnitude): one-hue sequential blue
- improved / same / declined (polarity): diverging blue - neutral gray - red
Every chart is paired with a table view on the page.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from ssa import standardize as std
from ssa.reports import BUCKET_ORDER

SURFACE = "#fcfcfb"
INK, INK_2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
SERIES_1 = "#2a78d6"
SERVICE_COLORS = {"Tutoring": "#2a78d6", "Coaching": "#eb6834", "Workshop": "#1baf7a"}
OUTCOME_COLORS = {"Improved": "#2a78d6", "Same": "#c3c2b7", "Declined": "#e34948"}
SEQUENTIAL_BLUE = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'


def _style(fig: go.Figure, title: str, height: int = 380) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=INK), x=0, xanchor="left"),
        font=dict(family=FONT, size=12, color=INK_2),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, height=height,
        margin=dict(l=8, r=8, t=56, b=8),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1, title_text=""),
        hoverlabel=dict(bgcolor="white", font=dict(family=FONT, color=INK)),
        bargap=0.3,
        barcornerradius=0 if fig.layout.barmode == "stack" else 4,
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, tickfont=dict(color=MUTED), title_font=dict(color=INK_2))
    fig.update_yaxes(gridcolor=GRID, gridwidth=1, zeroline=False, linecolor=AXIS,
                     tickfont=dict(color=MUTED), title_font=dict(color=INK_2))
    # 2px surface-colored gap between adjacent/stacked fills
    fig.update_traces(selector=dict(type="bar"), marker_line_color=SURFACE, marker_line_width=2)
    return fig


def empty(title: str, message: str = "No rows match these filters.") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(color=MUTED, size=14))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _style(fig, title, height=240)


def tutoring_hours_by_course(df: pd.DataFrame) -> go.Figure:
    """Report 1 -> horizontal bar, one series (no legend), sorted by magnitude."""
    title = "Tutoring hours by course"
    if df.empty:
        return empty(title)
    agg = (df.groupby(["course", "title"], as_index=False)
             .agg(tutoring_hours=("tutoring_hours", "sum"), sessions=("sessions", "sum"),
                  tutored_students=("tutored_students", "sum"))
             .sort_values("tutoring_hours"))
    fig = px.bar(agg, x="tutoring_hours", y="course", orientation="h",
                 custom_data=["title", "sessions", "tutored_students"],
                 labels={"tutoring_hours": "Tutoring hours", "course": ""})
    fig.update_traces(marker_color=SERIES_1, texttemplate="%{x:.0f}", textposition="outside",
                      textfont_color=INK_2, cliponaxis=False,
                      hovertemplate="<b>%{y}</b> %{customdata[0]}<br>%{x:.1f} hours · "
                                    "%{customdata[1]} sessions<extra></extra>")
    return _style(fig, title, height=max(300, 34 * len(agg) + 90))


def participation_by_service(df: pd.DataFrame) -> go.Figure:
    """Report 2 -> grouped bars: term on x, one bar per service (fixed colors)."""
    title = "Students served, by service and term"
    if df.empty:
        return empty(title)
    fig = px.bar(df, x="term", y="students", color="service_type", barmode="group",
                 color_discrete_map=SERVICE_COLORS,
                 category_orders={"service_type": list(SERVICE_COLORS)},
                 custom_data=["service_type", "contacts", "pct_of_enrolled"],
                 labels={"students": "Unique students", "term": "", "service_type": ""})
    fig.update_traces(texttemplate="%{y}", textposition="outside", textfont_color=INK_2, cliponaxis=False,
                      hovertemplate="<b>%{customdata[0]}</b> · %{x}<br>%{y} students "
                                    "(%{customdata[2]}% of enrolled)<br>%{customdata[1]} contacts<extra></extra>")
    return _style(fig, title)


def multi_service_combos(df: pd.DataFrame) -> go.Figure:
    """Report 3 -> how many students used each combination of services."""
    title = "Students by combination of services used"
    if df.empty:
        return empty(title)
    def combination(row) -> str:            # e.g. "Tutoring + Workshop"
        return " + ".join(s for s in SERVICE_COLORS if row[f"{s.lower()}_contacts"] > 0)

    combo = df.apply(combination, axis=1)
    agg = combo.value_counts().rename_axis("combination").reset_index(name="students").sort_values("students")
    fig = px.bar(agg, x="students", y="combination", orientation="h",
                 labels={"students": "Students", "combination": ""})
    fig.update_traces(marker_color=SERIES_1, texttemplate="%{x}", textposition="outside", textfont_color=INK_2,
                      cliponaxis=False, hovertemplate="<b>%{y}</b><br>%{x} students<extra></extra>")
    return _style(fig, title, height=max(260, 46 * len(agg) + 100))


# Terms are ordered in time, so they get an ordinal one-hue ramp (oldest light, newest dark)
# keyed to the term itself: filtering to one term never repaints it.
TERM_RAMP = ["#86b6ef", "#3987e5", "#1c5cab", "#0d366b"]


def term_colors(term_descs) -> dict[str, str]:
    codes = sorted({(std.normalize_term(t) or t, t) for t in term_descs})
    return {desc: TERM_RAMP[min(i, len(TERM_RAMP) - 1)] for i, (_, desc) in enumerate(codes)}


def tutoring_frequency(df: pd.DataFrame, all_terms: list[str] | None = None,
                       tutored_only: bool = False) -> go.Figure:
    """Report 4 -> share of enrollments in each frequency bucket, one bar group per term.
    tutored_only drops the (large) 0-sessions bar so the 1 / 2-3 / 4+ split is readable."""
    if tutored_only:
        title, y, of = "Tutored enrollments: how many sessions?", "pct_of_tutored", "tutored enrollments"
        df = df[df["pct_of_tutored"].notna()]
    else:
        title, y, of = "Share of course enrollments by tutoring frequency", "pct_of_term", "enrollments"
    if df.empty:
        return empty(title)
    colors = term_colors(all_terms or df["term"].unique())
    fig = px.bar(df, x="frequency", y=y, color="term", barmode="group",
                 category_orders={"frequency": BUCKET_ORDER, "term": list(colors)},
                 color_discrete_map=colors,
                 custom_data=["term", "enrollments"],
                 labels={y: f"% of {of}", "frequency": "", "term": ""})
    fig.update_traces(hovertemplate="<b>%{x}</b> · %{customdata[0]}<br>%{y}% of " + of +
                                    " (%{customdata[1]} enrollments)<extra></extra>")
    return _style(fig, title)


def grade_outcomes(df: pd.DataFrame) -> go.Figure:
    """Report 5 -> 100% stacked bars of improved / same / declined, by tutoring frequency."""
    title = "Midterm → final grade change, by tutoring frequency"
    if df.empty:
        return empty(title, "No completed enrollments (final grades) match these filters.")
    long = df.melt(id_vars=["tutoring_frequency", "enrollments"],
                   value_vars=["pct_declined", "pct_same", "pct_improved"],
                   var_name="outcome", value_name="pct")
    long["outcome"] = long["outcome"].map({"pct_improved": "Improved", "pct_same": "Same", "pct_declined": "Declined"})
    fig = px.bar(long, y="tutoring_frequency", x="pct", color="outcome", orientation="h",
                 color_discrete_map=OUTCOME_COLORS,
                 category_orders={"outcome": ["Declined", "Same", "Improved"],
                                  "tutoring_frequency": BUCKET_ORDER[::-1]},
                 custom_data=["outcome", "enrollments"],
                 labels={"pct": "% of enrollments", "tutoring_frequency": "", "outcome": ""})
    fig.update_traces(texttemplate="%{x:.0f}%", textposition="inside", insidetextanchor="middle", textangle=0,
                      textfont_color="#ffffff",
                      hovertemplate="<b>%{y}</b> · %{customdata[0]}<br>%{x}% of %{customdata[1]} "
                                    "enrollments<extra></extra>")
    fig.update_traces(selector=dict(name="Same"), textfont_color=INK)       # dark text on the gray segment
    fig.update_layout(barmode="stack", xaxis_range=[0, 100], uniformtext=dict(minsize=10, mode="hide"))
    return _style(fig, title, height=320)


def grade_transition_heatmap(df: pd.DataFrame, subtitle: str = "") -> go.Figure:
    """Report 6 -> midterm (rows) x final (columns) counts, sequential blue."""
    title = "Midterm vs final letter grade" + (f" · {subtitle}" if subtitle else "")
    if df.empty:
        return empty(title, "No completed enrollments match these filters.")
    present = set(df["midterm_grade"]) | set(df["final_grade"])
    letters = [g for g in std.GRADE_POINTS if g in present]          # A first ... F last
    grid = df.pivot_table(index="midterm_grade", columns="final_grade", values="enrollments",
                          aggfunc="sum").reindex(index=letters, columns=letters)
    fig = go.Figure(go.Heatmap(
        z=grid.values, x=letters, y=letters, colorscale=SEQUENTIAL_BLUE, xgap=2, ygap=2,
        colorbar=dict(title=dict(text="Enrollments", font=dict(color=INK_2)), thickness=10, outlinewidth=0),
        hovertemplate="Midterm <b>%{y}</b> → Final <b>%{x}</b><br>%{z} enrollments<extra></extra>",
        hoverongaps=False))
    fig.update_yaxes(autorange="reversed", title_text="Midterm grade", showgrid=False)
    fig.update_xaxes(title_text="Final grade", side="bottom")
    fig = _style(fig, title, height=430)
    fig.update_layout(title_subtitle=dict(text="Cells right of the diagonal: final grade lower than midterm",
                                          font=dict(color=MUTED, size=11)), margin=dict(t=70))
    return fig


def workshop_attendance(df: pd.DataFrame) -> go.Figure:
    title = "Workshop attendance"
    if df.empty:
        return empty(title)
    d = df.copy()
    d["label"] = d["workshop_date"] + " · " + d["title"]
    fig = px.bar(d.iloc[::-1], x="attendees", y="label", orientation="h",
                 labels={"attendees": "Attendees", "label": ""})
    fig.update_traces(marker_color=SERVICE_COLORS["Workshop"], texttemplate="%{x}", textposition="outside",
                      textfont_color=INK_2, cliponaxis=False,
                      hovertemplate="<b>%{y}</b><br>%{x} attendees<extra></extra>")
    return _style(fig, title, height=max(300, 30 * len(d) + 90))


def student_services(df: pd.DataFrame) -> go.Figure:
    """RFID summary -> contacts per term, stacked by service."""
    title = "Contacts by term"
    if df.empty:
        return empty(title, "No service contacts on record.")
    fig = px.bar(df, x="term", y="contacts", color="service_type", color_discrete_map=SERVICE_COLORS,
                 category_orders={"service_type": list(SERVICE_COLORS),
                                  "term": list(term_colors(df["term"].unique()))},   # chronological
                 labels={"contacts": "Contacts", "term": "", "service_type": ""})
    fig.update_traces(hovertemplate="%{x}<br>%{y} contacts<extra></extra>")
    fig.update_layout(barmode="stack")
    return _style(fig, title, height=300)


CHART_FOR_REPORT = {
    "tutoring_by_course": tutoring_hours_by_course,
    "participation_by_service": participation_by_service,
    "multi_service_students": multi_service_combos,
    "tutoring_frequency": tutoring_frequency,
    "grade_patterns": grade_outcomes,
    "grade_transitions": grade_transition_heatmap,
    "workshop_attendance": workshop_attendance,
}
