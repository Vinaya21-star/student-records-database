"""Where the database is and how to connect to it."""

import os
from pathlib import Path

import psycopg

REPO = Path(__file__).resolve().parent.parent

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


def create_schema(conn):
    """Drop our four tables if they exist, then create them empty."""
    conn.execute("DROP TABLE IF EXISTS enrolments, offerings, courses, students")
    conn.execute((REPO / "sql" / "schema.sql").read_text())
