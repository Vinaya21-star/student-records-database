"""Run the numbered queries in sql/queries/.

    python -m records.queries        the first rows of every query
    python -m records.queries 04     only the queries whose name starts with 04
"""

import sys

from records import db

QUERY_DIR = db.REPO / "sql" / "queries"

# Example values. They always travel separately from the SQL text, as
# parameters, so a value can never be read as SQL.
PARAMETERS = {
    "01_student_courses": {"student_id": 2},
    "02_offering_sizes": {},
    "03_free_places": {"year": 2025, "semester": 2},
    "04a_course_averages": {},
    "04b_student_averages": {},
    "05_top_three": {},
    "06_never_enrolled": {},
    "07_year_on_year": {},
    "08_course_pairs": {"pairs": 20},
}


def read(name):
    return (QUERY_DIR / f"{name}.sql").read_text()


def run(conn, name, **parameters):
    """Run one query, using the example values for anything not given."""
    return conn.execute(read(name), PARAMETERS[name] | parameters)


def main():
    prefix = sys.argv[1] if len(sys.argv) > 1 else ""
    with db.connect() as conn:
        for name in PARAMETERS:
            if not name.startswith(prefix):
                continue
            cursor = run(conn, name)
            print(f"\n{name} {PARAMETERS[name] or ''}: {cursor.rowcount:,} rows")
            print("  " + " | ".join(column.name for column in cursor.description))
            for row in cursor.fetchmany(5):
                print("  " + " | ".join(str(value) for value in row))


if __name__ == "__main__":
    main()
