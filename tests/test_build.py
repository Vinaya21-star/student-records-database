import pytest
from psycopg import errors

from records import build, db
from records.generate import generate


@pytest.fixture(scope="module")
def university():
    return generate(seed=1, students=500, courses=20, enrolments=4000)


def test_database_holds_exactly_the_generated_rows(conn, university):
    build.load(conn, university)
    assert conn.execute(build.COUNTS).fetchone() == (500, 20, 200, 4000)
    assert conn.execute(build.OVERFILLED).fetchone() == (0,)
    stored = conn.execute(
        "SELECT student_id, offering_id, grade, enrolled_at FROM enrolments"
        " ORDER BY enrolled_at, student_id, offering_id"
    ).fetchall()
    assert stored == university.enrolments


def test_overfilled_offering_is_detected(conn, university):
    build.load(conn, university)
    conn.execute("UPDATE offerings SET capacity = 1 WHERE id = 1")
    assert conn.execute(build.OVERFILLED).fetchone() == (1,)


def test_new_rows_get_ids_after_the_loaded_ones(conn, university):
    build.load(conn, university)
    row = conn.execute(
        "INSERT INTO students (name, email, start_year) VALUES (%s, %s, %s) RETURNING id",
        ("New", "new@example.org", 2025),
    ).fetchone()
    assert row == (501,)


def test_failed_build_keeps_the_old_data(conn, university):
    build.load(conn, university)
    broken = university._replace(enrolments=[university.enrolments[0]] * 2)
    with pytest.raises(errors.UniqueViolation):
        build.load(conn, broken)
    assert conn.execute(build.COUNTS).fetchone() == (500, 20, 200, 4000)


def test_build_creates_every_index(conn, university):
    build.load(conn, university)
    rows = conn.execute("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'").fetchall()
    assert set(db.index_names()) <= {name for (name,) in rows}
