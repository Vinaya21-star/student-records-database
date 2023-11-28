"""Create the tables, fill them, and check the result.

    python -m records.build [--seed 42] [--students 100000] ...

This drops and recreates the four tables, so any earlier contents are lost.
"""

import argparse
import time

from records import db, generate

# COPY sends all rows in one stream, which is far faster than single inserts.
# It also accepts our own ids, although the columns are GENERATED ALWAYS.
COPY_STUDENTS = "COPY students (id, name, email, start_year) FROM STDIN"
COPY_COURSES = "COPY courses (id, code, title, credits) FROM STDIN"
COPY_OFFERINGS = "COPY offerings (id, course_id, year, semester, capacity) FROM STDIN"
COPY_ENROLMENTS = "COPY enrolments (student_id, offering_id, grade, enrolled_at) FROM STDIN"

# COPY with explicit ids leaves the counters at 1, so move them past the data.
RESET_ID_COUNTERS = """
SELECT setval(pg_get_serial_sequence('students', 'id'), (SELECT max(id) FROM students)),
       setval(pg_get_serial_sequence('courses', 'id'), (SELECT max(id) FROM courses)),
       setval(pg_get_serial_sequence('offerings', 'id'), (SELECT max(id) FROM offerings))
"""

COUNTS = """
SELECT (SELECT count(*) FROM students),
       (SELECT count(*) FROM courses),
       (SELECT count(*) FROM offerings),
       (SELECT count(*) FROM enrolments)
"""

# No constraint can compare a capacity with a count of rows in another table,
# so the build checks it.
OVERFILLED = """
SELECT count(*)
FROM offerings o
JOIN (SELECT offering_id, count(*) AS taken FROM enrolments GROUP BY offering_id) e ON e.offering_id = o.id
WHERE e.taken > o.capacity
"""


def copy_rows(conn, statement, rows):
    with conn.cursor().copy(statement) as copy:
        for row in rows:
            copy.write_row(row)


def load(conn, university):
    """Replace the contents of the database. conn must be in autocommit mode."""
    # One transaction: a build that fails half way leaves the old data alone.
    with conn.transaction():
        db.create_schema(conn)
        copy_rows(conn, COPY_STUDENTS, university.students)
        copy_rows(conn, COPY_COURSES, university.courses)
        copy_rows(conn, COPY_OFFERINGS, university.offerings)
        copy_rows(conn, COPY_ENROLMENTS, university.enrolments)
        conn.execute(RESET_ID_COUNTERS)
        # Building an index once over all rows beats updating it for every row.
        for index in db.index_names():
            db.create_index(conn, index)
    # ANALYZE gives the planner its statistics. VACUUM marks pages as visible
    # to everyone, without which an index-only scan must still read the table.
    # VACUUM cannot run inside a transaction.
    conn.execute("VACUUM (ANALYZE) students, courses, offerings, enrolments")


def main():
    parser = argparse.ArgumentParser(description="Create and fill the student records database.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--students", type=int, default=100_000)
    parser.add_argument("--courses", type=int, default=200, help="each course gets ten offerings")
    parser.add_argument("--enrolments", type=int, default=1_000_000)
    args = parser.parse_args()

    started = time.perf_counter()
    university = generate.generate(args.seed, args.students, args.courses, args.enrolments)
    print(f"generated in {time.perf_counter() - started:.1f} s")

    with db.connect(autocommit=True) as conn:
        started = time.perf_counter()
        load(conn, university)
        print(f"loaded in {time.perf_counter() - started:.1f} s")

        students, courses, offerings, enrolments = conn.execute(COUNTS).fetchone()
        print(f"{students:,} students, {courses:,} courses, {offerings:,} offerings, {enrolments:,} enrolments")
        overfilled = conn.execute(OVERFILLED).fetchone()[0]
        if overfilled:
            raise SystemExit(f"{overfilled} offerings hold more students than their capacity")


if __name__ == "__main__":
    main()
