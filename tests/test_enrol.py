import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from psycopg import IsolationLevel

from records import db, enrol
from records.enrol import Result

ANA, BEN, CAT = 1, 2, 3
SMALL_COURSE, BIG_COURSE = 1, 2  # offering ids, with 1 place and 10 places


@pytest.fixture
def university(conn):
    for name in ("Ana", "Ben", "Cat"):
        conn.execute(
            "INSERT INTO students (name, email, start_year) VALUES (%s, %s, 2025)", (name, f"{name}@example.org")
        )
    conn.execute("INSERT INTO courses (code, title, credits) VALUES ('CS101', 'Programming', 10)")
    conn.execute("INSERT INTO offerings (course_id, year, semester, capacity) VALUES (1, 2025, 1, 1), (1, 2025, 2, 10)")
    return conn


def taken(conn, offering_id):
    return conn.execute(enrol.COUNT_TAKEN, (offering_id,)).fetchone()[0]


def test_enrols_a_student_without_a_grade(university):
    assert enrol.enrol(university, ANA, SMALL_COURSE) is Result.ENROLLED
    assert university.execute("SELECT student_id, offering_id, grade FROM enrolments").fetchall() == [(ANA, 1, None)]


def test_full_offering_refuses_the_next_student(university):
    enrol.enrol(university, ANA, SMALL_COURSE)
    assert enrol.enrol(university, BEN, SMALL_COURSE) is Result.FULL
    assert taken(university, SMALL_COURSE) == 1


def test_enrolling_twice_is_refused(university):
    enrol.enrol(university, ANA, BIG_COURSE)
    assert enrol.enrol(university, ANA, BIG_COURSE) is Result.ALREADY_ENROLLED
    assert taken(university, BIG_COURSE) == 1


def test_enrolling_twice_in_a_full_offering_reports_the_real_reason(university):
    enrol.enrol(university, ANA, SMALL_COURSE)
    assert enrol.enrol(university, ANA, SMALL_COURSE) is Result.ALREADY_ENROLLED


def test_unknown_offering(university):
    assert enrol.enrol(university, ANA, 99) is Result.NO_SUCH_OFFERING


def test_unknown_student_leaves_the_connection_usable(university):
    assert enrol.enrol(university, 99, BIG_COURSE) is Result.NO_SUCH_STUDENT
    assert enrol.enrol(university, ANA, BIG_COURSE) is Result.ENROLLED


def test_enrolment_is_committed_even_without_autocommit(university, test_url):
    with db.connect(test_url) as other:
        enrol.enrol(other, ANA, BIG_COURSE)
        assert taken(university, BIG_COURSE) == 1


def test_open_transaction_is_refused(university, test_url):
    with db.connect(test_url) as other:
        other.execute("SELECT 1")
        with pytest.raises(RuntimeError, match="no open transaction"):
            enrol.enrol(other, ANA, BIG_COURSE)


# The tests below fix the order of two transactions by hand, so they show why
# each part of enrol() is needed without depending on lucky timing.


@pytest.fixture
def two(university, test_url):
    with db.connect(test_url) as first, db.connect(test_url) as second:
        yield first, second


def while_ana_takes_the_last_place(first, second, watcher, action):
    """Start action on the second connection while the first holds the lock,
    commit the first once the second is really waiting, return action's result."""
    first.execute(enrol.LOCK_OFFERING, (SMALL_COURSE,))
    first.execute(enrol.INSERT, (ANA, SMALL_COURSE))
    with ThreadPoolExecutor(1) as pool:
        waiting = pool.submit(action)
        deadline = time.monotonic() + 10
        blocked = "SELECT cardinality(pg_blocking_pids(%s)) > 0"
        while not watcher.execute(blocked, (second.info.backend_pid,)).fetchone()[0]:
            assert time.monotonic() < deadline, "the second transaction never waited"
            time.sleep(0.005)
        first.commit()
        return waiting.result(timeout=10)


def test_enrol_waits_and_then_sees_the_place_is_gone(university, two):
    first, second = two
    result = while_ana_takes_the_last_place(
        first, second, university, lambda: enrol.enrol(second, BEN, SMALL_COURSE)
    )
    assert result is Result.FULL


def test_enrol_is_safe_on_a_repeatable_read_connection(university, two):
    first, second = two
    second.isolation_level = IsolationLevel.REPEATABLE_READ
    result = while_ana_takes_the_last_place(
        first, second, university, lambda: enrol.enrol(second, BEN, SMALL_COURSE)
    )
    assert result is Result.FULL


def test_repeatable_read_counts_too_few_even_with_the_lock(university, two):
    first, second = two
    second.isolation_level = IsolationLevel.REPEATABLE_READ
    while_ana_takes_the_last_place(
        first, second, university, lambda: second.execute(enrol.LOCK_OFFERING, (SMALL_COURSE,)).fetchone()
    )
    assert taken(second, SMALL_COURSE) == 0  # wrong: Ana has the place
    second.rollback()
    assert taken(second, SMALL_COURSE) == 1


def test_counting_in_the_locking_statement_counts_too_few(university, two):
    first, second = two
    lock_and_count = """
        SELECT o.capacity, (SELECT count(*) FROM enrolments e WHERE e.offering_id = o.id)
        FROM offerings o WHERE o.id = %s FOR UPDATE OF o"""
    row = while_ana_takes_the_last_place(
        first, second, university, lambda: second.execute(lock_and_count, (SMALL_COURSE,)).fetchone()
    )
    assert row == (1, 0)  # wrong: this statement's snapshot is older than Ana's commit
    assert taken(second, SMALL_COURSE) == 1  # a new statement gets a new snapshot


def test_without_the_lock_two_students_take_one_place(university, two):
    for conn in two:
        assert taken(conn, SMALL_COURSE) == 0  # both see a free place
    for conn, student in zip(two, (ANA, BEN)):
        conn.execute(enrol.INSERT, (student, SMALL_COURSE))
    for conn in two:
        conn.commit()
    assert taken(university, SMALL_COURSE) == 2  # one place, two students
