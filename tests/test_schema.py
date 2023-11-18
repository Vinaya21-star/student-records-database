"""Each constraint rejects a bad row, whatever program sends it."""

import pytest
from psycopg import errors

STUDENT = "INSERT INTO students (name, email, start_year) VALUES (%s, %s, %s)"
COURSE = "INSERT INTO courses (code, title, credits) VALUES (%s, %s, %s)"
OFFERING = "INSERT INTO offerings (course_id, year, semester, capacity) VALUES (%s, %s, %s, %s)"
ENROLMENT = "INSERT INTO enrolments (student_id, offering_id, grade) VALUES (%s, %s, %s)"


@pytest.fixture
def good_rows(conn):
    """One valid row per table. Each gets id 1, because the tables are new."""
    conn.execute(STUDENT, ("Ada", "ada@example.org", 2024))
    conn.execute(COURSE, ("CS101", "Programming", 10))
    conn.execute(OFFERING, (1, 2024, 1, 30))
    conn.execute(ENROLMENT, (1, 1, 72.5))
    return conn


@pytest.mark.parametrize(
    "statement, row, error, constraint",
    [
        (STUDENT, (None, "b@example.org", 2024), errors.NotNullViolation, "name"),
        (STUDENT, ("Bo", None, 2024), errors.NotNullViolation, "email"),
        (STUDENT, ("Bo", "b@example.org", None), errors.NotNullViolation, "start_year"),
        (STUDENT, ("Bo", "ada@example.org", 2024), errors.UniqueViolation, "students_email_key"),
        (STUDENT, ("Bo", "b@example.org", 1999), errors.CheckViolation, "students_start_year_check"),
        (STUDENT, ("Bo", "b@example.org", 2101), errors.CheckViolation, "students_start_year_check"),
        (COURSE, (None, "Algorithms", 10), errors.NotNullViolation, "code"),
        (COURSE, ("CS102", None, 10), errors.NotNullViolation, "title"),
        (COURSE, ("CS102", "Algorithms", None), errors.NotNullViolation, "credits"),
        (COURSE, ("CS101", "Algorithms", 10), errors.UniqueViolation, "courses_code_key"),
        (COURSE, ("CS102", "Algorithms", 0), errors.CheckViolation, "courses_credits_check"),
        (OFFERING, (None, 2025, 1, 30), errors.NotNullViolation, "course_id"),
        (OFFERING, (1, None, 1, 30), errors.NotNullViolation, "year"),
        (OFFERING, (1, 2025, None, 30), errors.NotNullViolation, "semester"),
        (OFFERING, (1, 2025, 1, None), errors.NotNullViolation, "capacity"),
        (OFFERING, (99, 2025, 1, 30), errors.ForeignKeyViolation, "offerings_course_id_fkey"),
        (OFFERING, (1, 2025, 3, 30), errors.CheckViolation, "offerings_semester_check"),
        (OFFERING, (1, 2025, 1, 0), errors.CheckViolation, "offerings_capacity_check"),
        (OFFERING, (1, 2024, 1, 30), errors.UniqueViolation, "offerings_course_id_year_semester_key"),
        (ENROLMENT, (None, 1, None), errors.NotNullViolation, "student_id"),
        (ENROLMENT, (1, None, None), errors.NotNullViolation, "offering_id"),
        (ENROLMENT, (1, 1, None), errors.UniqueViolation, "enrolments_pkey"),
        (ENROLMENT, (99, 1, None), errors.ForeignKeyViolation, "enrolments_student_id_fkey"),
        (ENROLMENT, (1, 99, None), errors.ForeignKeyViolation, "enrolments_offering_id_fkey"),
    ],
)
def test_bad_row_is_rejected(good_rows, statement, row, error, constraint):
    with pytest.raises(error) as caught:
        good_rows.execute(statement, row)
    # NOT NULL reports the column, every other constraint reports its own name.
    # Checking it proves the row failed for the reason we meant.
    assert constraint in (caught.value.diag.constraint_name, caught.value.diag.column_name)


@pytest.mark.parametrize("grade", [-0.01, 100.01])
def test_grade_out_of_range_is_rejected(good_rows, grade):
    with pytest.raises(errors.CheckViolation):
        good_rows.execute("UPDATE enrolments SET grade = %s", (grade,))


@pytest.mark.parametrize("grade", [None, 0, 100])
def test_missing_and_boundary_grades_are_accepted(good_rows, grade):
    good_rows.execute("UPDATE enrolments SET grade = %s", (grade,))
    assert good_rows.execute("SELECT grade FROM enrolments").fetchone() == (grade,)


def test_student_with_enrolments_cannot_be_deleted(good_rows):
    with pytest.raises(errors.ForeignKeyViolation):
        good_rows.execute("DELETE FROM students WHERE id = 1")


def test_enrolment_time_defaults_to_now(good_rows):
    row = good_rows.execute("SELECT now() - enrolled_at < interval '1 minute' FROM enrolments").fetchone()
    assert row == (True,)
