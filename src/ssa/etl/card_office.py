"""Campus card office export: fictional RFID/NFC card UIDs mapped to Banner IDs."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from ssa import standardize as std
from ssa.etl.common import ImportBatch, Lookups

SOURCE = "Card Office"
STATUS = {"ACTIVE": "active", "LOST": "lost", "REVOKED": "revoked", "DEACTIVATED": "revoked"}


def load_cards(conn: sqlite3.Connection, path: Path, lk: Lookups) -> dict:
    b = ImportBatch(conn, SOURCE, path)
    for n, r in b.rows():
        uid = std.normalize_card_uid(r["Card UID"])
        sid = lk.student_from_id(r["Banner ID"])
        status = STATUS.get(std.clean_text(r["Card Status"]).upper())
        issued = std.to_iso_date(r["Issued"])
        if not uid:
            b.error(n, r["Card UID"], "card UID is not 8 or 14 hex digits")
        elif not sid:
            b.error(n, r["Banner ID"], "Banner ID not found")
        elif not (status and issued):
            b.error(n, r, "unknown card status or bad issue date")
        else:
            b.insert(n, r["Card UID"], "INSERT INTO id_card VALUES (?, ?, ?, ?)", (uid, sid, issued, status),
                     duplicate="duplicate card UID, or a second ACTIVE card for this student")
    return b.finish()
