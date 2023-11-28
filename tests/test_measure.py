from records import build, measure, queries
from records.generate import generate


def test_measure_reports_every_run_and_the_plan_of_the_median(conn):
    build.load(conn, generate(seed=1, students=200, courses=20, enrolments=1000))
    name = "03_free_places"
    times, plan = measure.measure(conn, queries.read(name), queries.PARAMETERS[name], runs=3)
    assert len(times) == 3
    assert f"Execution Time: {measure.median(times):.3f} ms" in plan
    assert "Buffers:" in plan
