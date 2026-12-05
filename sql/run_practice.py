"""Run the SQL practice solutions against the warehouse (read-only).

uv run python sql/run_practice.py        # run all 30, report row counts and errors
uv run python sql/run_practice.py 7      # run solution 7 and show its result
"""

import re
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "warehouse.duckdb"
SOLUTIONS = ROOT / "sql" / "practice_solutions.sql"


def load_queries() -> dict[int, str]:
    # Split the file on the "-- Qnn" marker lines; each piece is one query.
    parts = re.split(r"^-- Q(\d+)\s*$", SOLUTIONS.read_text(), flags=re.M)
    return {int(num): body.strip() for num, body in zip(parts[1::2], parts[2::2], strict=True)}


def main() -> None:
    queries = load_queries()
    # read_only: practice can never change the warehouse.
    con = duckdb.connect(str(DB), read_only=True)
    if len(sys.argv) > 1:
        n = int(sys.argv[1])
        print(queries[n])
        con.sql(queries[n]).show(max_rows=60)
        return
    failed = 0
    for n, sql in sorted(queries.items()):
        try:
            rows = con.sql(sql).fetchall()
            print(f"Q{n:02d}: ok, {len(rows)} rows")
        except Exception as e:
            failed += 1
            print(f"Q{n:02d}: ERROR {type(e).__name__}: {str(e)[:200]}")
    print(f"\n{len(queries)} queries, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
