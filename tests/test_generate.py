from collections import Counter, defaultdict

import pytest

from records.generate import DEGREE_YEARS, PASS_MARK, UNGRADED_SEMESTER, generate

SMALL = {"students": 1000, "courses": 40, "enrolments": 10_000}


@pytest.fixture(scope="module")
def university():
    return generate(seed=1, **SMALL)


def test_same_seed_gives_the_same_rows(university):
    assert generate(seed=1, **SMALL) == university


def test_different_seed_gives_different_rows(university):
    assert generate(seed=2, **SMALL).enrolments != university.enrolments


def test_row_counts_are_exact(university):
    assert [len(table) for table in university] == [1000, 40, 400, 10_000]


def test_capacity_holds_the_data_and_some_offerings_are_full(university):
    taken = Counter(e.offering_id for e in university.enrolments)
    free = [o.capacity - taken[o.id] for o in university.offerings]
    assert min(free) == 0
    assert 0.15 < free.count(0) / len(free) < 0.35


def test_some_students_never_enrolled(university):
    enrolled = {e.student_id for e in university.enrolments}
    assert 10 < len(university.students) - len(enrolled) < 60


def test_newest_semester_is_ungraded_and_a_few_older_grades_are_missing(university):
    newest = {o.id for o in university.offerings if (o.year, o.semester) == UNGRADED_SEMESTER}
    marked = [e.grade for e in university.enrolments if e.offering_id not in newest]
    assert all(e.grade is None for e in university.enrolments if e.offering_id in newest)
    assert 0.01 < marked.count(None) / len(marked) < 0.03


def test_students_enrol_only_during_their_degree(university):
    start_year = {s.id: s.start_year for s in university.students}
    year = {o.id: o.year for o in university.offerings}
    assert all(0 <= year[e.offering_id] - start_year[e.student_id] < DEGREE_YEARS for e in university.enrolments)


def test_a_course_is_repeated_only_after_failing_it(university):
    offering = {o.id: o for o in university.offerings}
    attempts = defaultdict(list)
    for e in university.enrolments:
        o = offering[e.offering_id]
        attempts[e.student_id, o.course_id].append((o.year, e.grade))
    repeated = [sorted(a, key=lambda pair: pair[0]) for a in attempts.values() if len(a) > 1]
    assert repeated
    for tries in repeated:
        assert all(grade is not None and grade < PASS_MARK for _, grade in tries[:-1])
        assert len({year for year, _ in tries}) == len(tries)


def test_enrolments_are_in_time_order(university):
    times = [e.enrolled_at for e in university.enrolments]
    assert times == sorted(times)


def test_impossible_sizes_are_refused():
    with pytest.raises(ValueError, match="Too few courses"):
        generate(students=10, courses=2, enrolments=1000)
