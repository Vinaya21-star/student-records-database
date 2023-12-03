import pytest

from records import db


@pytest.fixture(scope="session")
def test_url():
    """A throwaway database, so the tests never touch the generated data."""
    with db.temporary_database("student_records_test") as url:
        yield url


@pytest.fixture
def conn(test_url):
    """A connection to an empty copy of the schema, rebuilt for every test."""
    with db.connect(test_url, autocommit=True) as conn:
        db.create_schema(conn)
        yield conn
