import psycopg
import pytest
from psycopg import conninfo, sql

from records import db

TEST_DATABASE = "student_records_test"


@pytest.fixture(scope="session")
def test_url():
    """A throwaway database, so the tests never touch the generated data."""
    server = db.database_url()
    name = sql.Identifier(TEST_DATABASE)
    with psycopg.connect(server, autocommit=True) as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(name))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(name))
    yield conninfo.make_conninfo(server, dbname=TEST_DATABASE)
    with psycopg.connect(server, autocommit=True) as conn:
        conn.execute(sql.SQL("DROP DATABASE {}").format(name))


@pytest.fixture
def conn(test_url):
    """A connection to an empty copy of the schema, rebuilt for every test."""
    with db.connect(test_url, autocommit=True) as conn:
        db.create_schema(conn)
        yield conn
