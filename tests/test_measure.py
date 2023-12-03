import pytest

from records import build, db, measure, queries
from records.generate import generate


@pytest.fixture
def filled(conn):
    build.load(conn, generate(seed=1, students=200, courses=20, enrolments=1000))
    return conn


def test_measure_reports_every_run_and_the_plan_of_the_median(filled):
    name = "03_free_places"
    times, plan = measure.measure(filled, queries.read(name), queries.PARAMETERS[name], runs=3)
    assert len(times) == 3
    assert f"Execution Time: {measure.median(times):.3f} ms" in plan
    assert "Buffers:" in plan


def test_only_the_named_indexes_are_left_in_place(filled):
    def present():
        rows = filled.execute("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")
        return {name for (name,) in rows if name.endswith("_idx")}

    measure.use_only(filled, [])
    assert present() == set()
    measure.use_only(filled, ["rejected/enrolments_student_grade_idx"])
    assert present() == {"enrolments_student_grade_idx"}
    measure.use_only(filled, db.index_names())
    assert present() == set(db.index_names())


@pytest.mark.parametrize("name", measure.COMPARISONS)
def test_all_versions_of_a_query_return_the_same_rows(filled, name):
    measure.require_same_rows(filled, name, measure.COMPARISONS[name])


def test_a_version_with_other_rows_is_refused(filled):
    versions = [
        measure.Version("before", "queries/02_offering_sizes.sql"),
        measure.Version("wrong", "queries/06_never_enrolled.sql"),
    ]
    with pytest.raises(SystemExit, match="different rows"):
        measure.require_same_rows(filled, "02_offering_sizes", versions)
