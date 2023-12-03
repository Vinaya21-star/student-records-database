"""Compare versions of a query and save their plans under plans/.

    python -m records.measure                 every query
    python -m records.measure 05_top_three    one query

A version runs once to fill the cache, and that run is thrown away. Then it
runs RUNS times and the plan of the median run is saved. After the last version
the first one is measured again: if it is still slow, the improvement came from
the change and not from a cache that was warmer by then.
"""

import re
import sys
from typing import NamedTuple

from psycopg import sql

from records import db, queries

SQL_DIR = db.REPO / "sql"
PLAN_DIR = db.REPO / "plans"
RUNS = 9

SETTINGS = ["server_version", "shared_buffers", "work_mem", "max_parallel_workers_per_gather", "jit"]


class Version(NamedTuple):
    label: str
    query_file: str  # under sql/
    indexes: tuple[str, ...] = ()  # besides those of the constraints


# Queries that are not listed here are measured once, without extra indexes.
# sql/before/ keeps the first wording of each query that was rewritten.
COMPARISONS = {
    "02_offering_sizes": [
        Version("before", "before/02_offering_sizes.sql"),
        Version("index", "before/02_offering_sizes.sql", ("enrolments_offering_id_idx",)),
        Version("rewrite", "queries/02_offering_sizes.sql", ("enrolments_offering_id_idx",)),
    ],
    "03_free_places": [
        Version("before", "before/03_free_places.sql"),
        Version("index", "before/03_free_places.sql", ("enrolments_offering_id_idx",)),
        Version("index_only", "queries/03_free_places.sql", ("enrolments_offering_id_idx",)),
    ],
    "04b_student_averages": [
        Version("before", "queries/04b_student_averages.sql"),
        Version("index", "queries/04b_student_averages.sql", ("rejected/enrolments_student_grade_idx",)),
    ],
    "05_top_three": [
        Version("before", "before/05_top_three.sql"),
        Version("index", "before/05_top_three.sql", ("enrolments_offering_id_grade_idx",)),
        Version("index_and_rewrite", "queries/05_top_three.sql", ("enrolments_offering_id_grade_idx",)),
    ],
    "08_course_pairs": [
        Version("before", "before/08_course_pairs.sql"),
        Version("rewrite", "queries/08_course_pairs.sql"),
    ],
}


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


def use_only(conn, indexes):
    """Leave exactly these of our indexes in place, so no other one can help."""
    for path in db.INDEX_DIR.rglob("*.sql"):
        conn.execute(sql.SQL("DROP INDEX IF EXISTS {}").format(sql.Identifier(path.stem)))
    for name in indexes:
        db.create_index(conn, name)


def require_same_rows(conn, name, versions):
    """A rewrite that is fast but wrong is worth nothing."""
    texts = {(SQL_DIR / version.query_file).read_text() for version in versions}
    answers = [conn.execute(text, queries.PARAMETERS[name]).fetchall() for text in texts]
    if any(answer != answers[0] for answer in answers):
        raise SystemExit(f"{name}: the versions return different rows")


def report(conn, name, version, times, plan):
    settings = [f"{key}={conn.execute('SELECT current_setting(%s)', (key,)).fetchone()[0]}" for key in SETTINGS]
    lines = [
        f"Query:         sql/{version.query_file} {queries.PARAMETERS[name] or ''}".rstrip(),
        f"Extra indexes: {', '.join(version.indexes) or 'none'}",
        f"Median:        {median(times):.1f} ms of {len(times)} runs, after one discarded run",
        f"All runs:      {', '.join(f'{t:.1f}' for t in times)}",
        f"PostgreSQL:    {', '.join(settings)}",
        "",
        plan,
        "",
    ]
    return "\n".join(lines)


def compare(conn, name):
    versions = COMPARISONS.get(name, [Version("before", f"queries/{name}.sql")])
    require_same_rows(conn, name, versions)
    if len(versions) > 1:
        versions = [*versions, versions[0]._replace(label="before_again")]

    folder = PLAN_DIR / name
    folder.mkdir(parents=True, exist_ok=True)
    for number, version in enumerate(versions, start=1):
        use_only(conn, version.indexes)
        query = (SQL_DIR / version.query_file).read_text()
        times, plan = measure(conn, query, queries.PARAMETERS[name])
        (folder / f"{number}_{version.label}.txt").write_text(report(conn, name, version, times, plan))
        print(f"{name:22}{version.label:14}{median(times):9.1f} ms  (from {min(times):.1f} to {max(times):.1f})")


def main():
    names = sys.argv[1:] or list(queries.PARAMETERS)
    with db.connect(autocommit=True) as conn:
        try:
            for name in names:
                compare(conn, name)
        finally:
            use_only(conn, db.index_names())


if __name__ == "__main__":
    main()
