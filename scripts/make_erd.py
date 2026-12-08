"""Render docs/erd.png from the live SQLite schema (needs Graphviz `dot` on PATH).

Tables, columns, primary keys and foreign keys are read with PRAGMA statements,
so the picture always matches src/ssa/schema.sql. Usage: python scripts/make_erd.py
"""
from __future__ import annotations

import shutil
import sqlite3
import subprocess
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "student_success.db"
OUT = ROOT / "docs" / "erd.png"

# table -> (group label, header colour)
GROUPS = {
    "term": ("Reference", "#5B6B7F"), "grade_scale": ("Reference", "#5B6B7F"), "course": ("Reference", "#5B6B7F"),
    "section": ("Academics", "#1F5FAF"), "enrollment": ("Academics", "#1F5FAF"), "student": ("People", "#1B2A3A"),
    "id_card": ("Identification", "#C2532B"), "card_scan": ("Identification", "#C2532B"),
    "tutoring_session": ("Services", "#1E8A62"), "coaching_appointment": ("Services", "#1E8A62"),
    "workshop": ("Services", "#1E8A62"), "workshop_attendance": ("Services", "#1E8A62"),
    "import_batch": ("Import audit", "#7A7A7A"), "import_issue": ("Import audit", "#7A7A7A"),
}


def table_node(con: sqlite3.Connection, table: str, colour: str) -> str:
    cols = con.execute(f"PRAGMA table_info({table})").fetchall()       # cid, name, type, notnull, default, pk
    fks = {r[3] for r in con.execute(f"PRAGMA foreign_key_list({table})")}
    rows = [f'<TR><TD BGCOLOR="{colour}" ALIGN="LEFT" COLSPAN="2"><FONT COLOR="white" POINT-SIZE="13">'
            f'<B>{escape(table.upper())}</B></FONT></TD></TR>']
    for _, name, typ, _, _, pk in cols:
        key = "PK" if pk else ("FK" if name in fks else "")
        name_html = f"<B>{escape(name)}</B>" if pk else escape(name)
        rows.append(f'<TR><TD ALIGN="LEFT">{name_html}</TD>'
                    f'<TD ALIGN="RIGHT"><FONT COLOR="#8A8A8A">{key or escape(typ.lower())}</FONT></TD></TR>')
    return (f'  {table} [label=<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="5" '
            f'COLOR="#C9CDD2">{"".join(rows)}</TABLE>>];')


def build_dot(con: sqlite3.Connection) -> str:
    tables = [r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    lines = ['digraph ERD {', '  graph [rankdir=TB, splines=spline, nodesep=0.45, ranksep=0.7, bgcolor="white", '
             'fontname="Helvetica", pad=0.3];',
             '  node [shape=plain, fontname="Helvetica", fontsize=11];',
             '  edge [color="#8C96A3", arrowhead=crow, arrowtail=tee, dir=both, penwidth=1.1];']
    lines += [table_node(con, t, GROUPS.get(t, ("", "#555555"))[1]) for t in tables]
    seen = set()
    for t in tables:
        for fk in con.execute(f"PRAGMA foreign_key_list({t})"):
            parent = fk[2]
            if (parent, t) not in seen:                  # composite keys list once per column
                seen.add((parent, t))
                lines.append(f"  {parent} -> {t};")
    lines.append("}")
    return "\n".join(lines)


def main() -> None:
    if not shutil.which("dot"):
        sys.exit("Graphviz `dot` not found; install it (e.g. `brew install graphviz`).")
    with sqlite3.connect(DB) as con:
        dot = build_dot(con)
    subprocess.run(["dot", "-Tpng", "-Gdpi=200", "-o", str(OUT)], input=dot.encode(), check=True)
    print("ERD written to", OUT)


if __name__ == "__main__":
    main()
