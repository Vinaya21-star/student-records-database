"""The queries against a tiny university, with answers worked out by hand."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from records import build, queries
from records.generate import Course, Enrolment, Offering, Student, University

ANA, BEN, CAT, DAN, EVE = 1, 2, 3, 4, 5  # Eve never enrols
WHEN = datetime(2023, 8, 20, tzinfo=UTC)

COURSES = [
    Course(1, "CS101", "Programming", 10),
    Course(2, "CS102", "Databases", 5),
    Course(3, "MA101", "Algebra", 5),
]
OFFERINGS = [
    Offering(1, 1, 2023, 1, 4),  # CS101, full
    Offering(2, 2, 2023, 1, 10),  # CS102
    Offering(3, 1, 2024, 1, 10),  # CS101
    Offering(4, 3, 2024, 1, 2),  # MA101, full
    Offering(5, 3, 2025, 1, 7),  # MA101, nobody yet
]
GRADES = [
    (ANA, 1, 80), (BEN, 1, 30), (CAT, 1, 80), (DAN, 1, 60),
    (ANA, 2, 50), (BEN, 2, None),
    (BEN, 3, 45),  # Ben takes CS101 again
    (ANA, 4, None), (DAN, 4, None),
]  # fmt: skip


@pytest.fixture
def small(conn):
    names = ["Ana", "Ben", "Cat", "Dan", "Eve"]
    students = [Student(i, name, f"{name}@example.org", 2023) for i, name in enumerate(names, start=1)]
    enrolments = [Enrolment(student, offering, grade, WHEN) for student, offering, grade in GRADES]
    build.load(conn, University(students, COURSES, OFFERINGS, enrolments))
    return conn


def test_every_query_file_is_registered():
    assert sorted(queries.PARAMETERS) == sorted(path.stem for path in queries.QUERY_DIR.glob("*.sql"))


def test_student_courses(small):
    rows = queries.run(small, "01_student_courses", student_id=ANA).fetchall()
    assert rows == [
        ("CS101", "Programming", 2023, 1, 80),
        ("CS102", "Databases", 2023, 1, 50),
        ("MA101", "Algebra", 2024, 1, None),
    ]


def test_student_courses_is_empty_for_a_student_without_any(small):
    assert queries.run(small, "01_student_courses", student_id=EVE).fetchall() == []


def test_offering_sizes_include_empty_offerings(small):
    rows = queries.run(small, "02_offering_sizes").fetchall()
    assert [(row[0], row[-1]) for row in rows] == [(1, 4), (2, 2), (3, 1), (4, 2), (5, 0)]


def test_free_places_leaves_out_full_offerings(small):
    assert queries.run(small, "03_free_places", year=2023, semester=1).fetchall() == [(2, "CS102", 10, 8)]
    assert queries.run(small, "03_free_places", year=2024, semester=1).fetchall() == [(3, "CS101", 10, 9)]


def test_free_places_counts_an_offering_nobody_chose(small):
    assert queries.run(small, "03_free_places", year=2025, semester=1).fetchall() == [(5, "MA101", 7, 7)]


def test_course_averages_skip_missing_grades(small):
    rows = queries.run(small, "04a_course_averages").fetchall()
    assert [(row[0], row[2], row[3]) for row in rows] == [
        ("CS101", 59, 5),  # (80 + 30 + 80 + 60 + 45) / 5
        ("CS102", 50, 1),
        ("MA101", None, 0),
    ]


def test_weighted_average_skips_the_credits_of_missing_grades(small):
    rows = queries.run(small, "04b_student_averages").fetchall()
    assert rows == [
        (ANA, Decimal("70.00"), 15),  # (80*10 + 50*5) / 15; MA101 has no grade, so not / 20
        (BEN, Decimal("37.50"), 20),  # (30*10 + 45*10) / 20
        (CAT, Decimal("80.00"), 10),
        (DAN, Decimal("60.00"), 10),
    ]


def test_student_with_no_grades_has_no_average(small):
    small.execute("UPDATE enrolments SET grade = NULL WHERE student_id = %s", (ANA,))
    assert queries.run(small, "04b_student_averages").fetchone() == (ANA, None, 0)


def test_top_three_keeps_everybody_who_ties(small):
    rows = queries.run(small, "05_top_three").fetchall()
    assert rows == [
        (1, 1, ANA, 80),
        (1, 1, CAT, 80),
        (1, 3, DAN, 60),  # two students share first place, so the next place is third
        (2, 1, ANA, 50),  # Ben's missing grade is not a result
        (3, 1, BEN, 45),
    ]


def test_top_three_includes_a_tie_for_third_place(small):
    small.execute("UPDATE enrolments SET grade = 60 WHERE student_id = %s AND offering_id = 1", (BEN,))
    rows = queries.run(small, "05_top_three").fetchall()
    assert [row for row in rows if row[0] == 1] == [
        (1, 1, ANA, 80),
        (1, 1, CAT, 80),
        (1, 3, BEN, 60),
        (1, 3, DAN, 60),
    ]


def test_never_enrolled(small):
    assert queries.run(small, "06_never_enrolled").fetchall() == [(EVE, "Eve", 2023)]


def test_year_on_year_change(small):
    assert queries.run(small, "07_year_on_year").fetchall() == [
        ("CS101", 2023, Decimal("62.50"), None, None),
        ("CS101", 2024, Decimal("45.00"), Decimal("62.50"), Decimal("-17.50")),
        ("CS102", 2023, Decimal("50.00"), None, None),
    ]


def test_year_on_year_does_not_compare_across_a_gap(small):
    small.execute("UPDATE offerings SET year = 2025 WHERE id = 3")
    rows = queries.run(small, "07_year_on_year").fetchall()
    assert rows[1] == ("CS101", 2025, Decimal("45.00"), None, None)


def test_course_pairs_count_each_student_once(small):
    assert queries.run(small, "08_course_pairs").fetchall() == [
        ("CS101", "CS102", 2),  # Ana and Ben, although Ben took CS101 twice
        ("CS101", "MA101", 2),  # Ana and Dan
        ("CS102", "MA101", 1),  # Ana
    ]


def test_course_pairs_can_be_limited(small):
    assert len(queries.run(small, "08_course_pairs", pairs=1).fetchall()) == 1
