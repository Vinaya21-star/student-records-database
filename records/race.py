"""Fifty students rush for the last ten places, with and without FOR UPDATE.

    python -m records.race [--rounds 500]

Uses a throwaway database and saves what happened in results/overfill.txt.
"""

import argparse
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack

from records import db
from records.enrol import COUNT_TAKEN, INSERT, LOCK_OFFERING, Result, enrol_reading_capacity_with

STUDENTS = 50
FREE_PLACES = 10
ALREADY_TAKEN = 20
CAPACITY = ALREADY_TAKEN + FREE_PLACES

# LOCK_OFFERING with FOR UPDATE taken out, and nothing else changed.
READ_OFFERING = LOCK_OFFERING.removesuffix(" FOR UPDATE")

RESULT_FILE = db.REPO / "results" / "overfill.txt"


def prepare(conn):
    """A new schema with one course. Students 1 to 50 will compete, and the
    ones after them hold the places that are already taken."""
    db.create_schema(conn)
    for index in db.index_names():
        db.create_index(conn, index)
    conn.execute("INSERT INTO courses (code, title, credits) VALUES ('CS101', 'Programming', 10)")
    conn.execute(
        "INSERT INTO students (name, email, start_year)"
        " SELECT 'Student ' || n, n || '@example.org', 2025 FROM generate_series(1, %s) AS n",
        (STUDENTS + ALREADY_TAKEN,),
    )


def add_offering(conn, year):
    """An offering with exactly ten places left."""
    with conn.transaction():
        offering_id = conn.execute(
            "INSERT INTO offerings (course_id, year, semester, capacity) VALUES (1, %s, 1, %s) RETURNING id",
            (year, CAPACITY),
        ).fetchone()[0]
        for student_id in range(STUDENTS + 1, STUDENTS + ALREADY_TAKEN + 1):
            conn.execute(INSERT, (student_id, offering_id))
    return offering_id


def rush(connections, capacity_query, offering_id):
    """Every connection enrols its own student at the same moment."""
    start = threading.Barrier(len(connections))

    def attempt(student_id, conn):
        start.wait()
        return enrol_reading_capacity_with(capacity_query, conn, student_id, offering_id)

    # One thread per connection: with fewer, the barrier would never open.
    with ThreadPoolExecutor(len(connections)) as pool:
        return Counter(pool.map(attempt, range(1, STUDENTS + 1), connections))


def run_rounds(url, capacity_query, rounds):
    """Returns one (results, students enrolled at the end) pair per round."""
    outcomes = []
    with ExitStack() as stack:
        admin = stack.enter_context(db.connect(url, autocommit=True))
        connections = [stack.enter_context(db.connect(url)) for _ in range(STUDENTS)]
        prepare(admin)
        for round_number in range(rounds):
            offering_id = add_offering(admin, year=round_number)
            results = rush(connections, capacity_query, offering_id)
            enrolled = admin.execute(COUNT_TAKEN, (offering_id,)).fetchone()[0]
            outcomes.append((results, enrolled))
    return outcomes


def describe(title, outcomes):
    accepted = Counter(results[Result.ENROLLED] for results, _ in outcomes)
    overfilled = sum(enrolled > CAPACITY for _, enrolled in outcomes)
    lines = [
        title,
        f"  rounds:            {len(outcomes)}",
        f"  overfilled rounds: {overfilled}",
        f"  students accepted for {FREE_PLACES} places -> number of rounds",
    ]
    lines += [f"    {count:3} -> {accepted[count]}" for count in sorted(accepted)]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rounds", type=int, default=500)
    rounds = parser.parse_args().rounds

    with db.temporary_database("student_records_race") as url:
        with_lock = run_rounds(url, LOCK_OFFERING, rounds)
        without_lock = run_rounds(url, READ_OFFERING, rounds)
    text = "\n\n".join(
        [
            f"{STUDENTS} connections compete for the last {FREE_PLACES} of {CAPACITY} places.",
            describe("With FOR UPDATE", with_lock),
            describe("Without FOR UPDATE", without_lock),
        ]
    )
    print(text)
    RESULT_FILE.parent.mkdir(exist_ok=True)
    RESULT_FILE.write_text(text + "\n")


if __name__ == "__main__":
    main()
