"""Time the queries and save their plans under plans/.

    python -m records.measure                 every query
    python -m records.measure 05_top_three    one query

A query runs once to fill the cache, and that run is thrown away. Then it runs
RUNS times and the plan of the median run is saved.
"""

import re
import sys

from psycopg import sql

from records import db, queries

PLAN_DIR = db.REPO / "plans"
RUNS = 9

SETTINGS = ["server_version", "shared_buffers", "work_mem", "max_parallel_workers_per_gather", "jit"]


def explain(conn, query, parameters):
    """Really run the query. Returns (milliseconds, plan text)."""
    # Only fixed text from our own files is joined here. The values are still
    # sent separately.
    statement = sql.SQL("EXPLAIN (ANALYZE, BUFFERS) ") + sql.SQL(query)
    plan = "\n".join(line for (line,) in conn.execute(statement, parameters))
    return float(re.search(r"Execution Time: ([\d.]+) ms", plan).group(1)), plan


def measure(conn, query, parameters, runs=RUNS):
    """Returns (all times in the order they ran, plan of the median run)."""
    explain(conn, query, parameters)
    results = [explain(conn, query, parameters) for _ in range(runs)]
    median_plan = sorted(results)[len(results) // 2][1]
    return [milliseconds for milliseconds, _ in results], median_plan


def median(times):
    return sorted(times)[len(times) // 2]


def save(conn, path, name, label, times, plan):
    settings = [f"{key}={conn.execute('SELECT current_setting(%s)', (key,)).fetchone()[0]}" for key in SETTINGS]
    lines = [
        f"Query:      {name} {queries.PARAMETERS[name] or ''}".rstrip(),
        f"State:      {label}",
        f"Median:     {median(times):.1f} ms of {len(times)} runs, after one discarded run",
        f"All runs:   {', '.join(f'{t:.1f}' for t in times)}",
        f"PostgreSQL: {', '.join(settings)}",
        "",
        plan,
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))


def main():
    names = sys.argv[1:] or list(queries.PARAMETERS)
    with db.connect(autocommit=True) as conn:
        for name in names:
            times, plan = measure(conn, queries.read(name), queries.PARAMETERS[name])
            save(conn, PLAN_DIR / name / "1_before.txt", name, "primary keys and unique constraints only", times, plan)
            print(f"{name:22} {median(times):9.1f} ms  (from {min(times):.1f} to {max(times):.1f})")


if __name__ == "__main__":
    main()
