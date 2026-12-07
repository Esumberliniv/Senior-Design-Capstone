"""Build data/student_success.db from the fictional raw exports.

    python scripts/init_db.py            # load existing data/raw files
    python scripts/init_db.py --regen    # regenerate the fictional data first
"""
import sys
from contextlib import closing

from ssa.db import DB_PATH, get_connection, table_counts
from ssa.etl.run_all import build_database

if __name__ == "__main__":
    summary = build_database(regenerate="--regen" in sys.argv)
    print(summary.to_string(index=False), end="\n\n")
    with closing(get_connection(DB_PATH)) as conn:
        print(table_counts(conn).to_string(index=False))
    print(f"\nDatabase written to {DB_PATH}")
