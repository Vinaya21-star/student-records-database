from records import race
from records.enrol import LOCK_OFFERING, Result

ROUNDS = 40


def test_fifty_students_and_ten_places(test_url):
    """Exactly ten succeed in every round, and everybody else is told it is full."""
    outcomes = race.run_rounds(test_url, LOCK_OFFERING, ROUNDS)
    assert len(outcomes) == ROUNDS
    for results, enrolled in outcomes:
        assert results == {Result.ENROLLED: 10, Result.FULL: 40}
        assert enrolled == race.CAPACITY


def test_the_experiment_removes_only_the_lock():
    assert LOCK_OFFERING == race.READ_OFFERING + " FOR UPDATE"
