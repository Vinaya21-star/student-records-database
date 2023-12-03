"""Where the database is and how to connect to it."""

import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg import conninfo, sql

REPO = Path(__file__).resolve().parent.parent

# One file per index, named after the index it creates. Those in rejected/ were
# measured and are not built.
INDEX_DIR = REPO / "sql" / "indexes"

# scripts/cluster.sh writes the address of the private cluster here.
LOCAL_URL_FILE = REPO / ".pg" / "url"


def database_url(environ=os.environ, url_file=LOCAL_URL_FILE):
    """DATABASE_URL wins, so the same code runs against Docker or any server."""
    if environ.get("DATABASE_URL"):
        return environ["DATABASE_URL"]
    if url_file.exists():
        return url_file.read_text().strip()
    raise RuntimeError("No database: set DATABASE_URL or run 'make start'")


def connect(url=None, **options):
    return psycopg.connect(url or database_url(), **options)


@contextmanager
def temporary_database(name):
    """Create an empty database, yield its address, and drop it afterwards."""
    server = database_url()
    identifier = sql.Identifier(name)
    with connect(server, autocommit=True) as conn:
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(identifier))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(identifier))
    try:
        yield conninfo.make_conninfo(server, dbname=name)
    finally:
        with connect(server, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP DATABASE {}").format(identifier))


def create_schema(conn):
    """Drop our four tables if they exist, then create them empty."""
    conn.execute("DROP TABLE IF EXISTS enrolments, offerings, courses, students")
    conn.execute((REPO / "sql" / "schema.sql").read_text())


def index_names():
    return sorted(path.stem for path in INDEX_DIR.glob("*.sql"))


def create_index(conn, name):
    conn.execute((INDEX_DIR / f"{name}.sql").read_text())
