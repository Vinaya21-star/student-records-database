import pytest

from records.db import connect, database_url


def test_environment_variable_wins_over_local_cluster(tmp_path):
    url_file = tmp_path / "url"
    url_file.write_text("postgresql://local\n")
    assert database_url({"DATABASE_URL": "postgresql://docker"}, url_file) == "postgresql://docker"


def test_local_cluster_is_the_default(tmp_path):
    url_file = tmp_path / "url"
    url_file.write_text("postgresql://local\n")
    assert database_url({}, url_file) == "postgresql://local"


def test_no_database_gives_a_clear_error(tmp_path):
    with pytest.raises(RuntimeError, match="make start"):
        database_url({}, tmp_path / "missing")


def test_throwaway_database_is_reachable(test_url):
    with connect(test_url) as conn:
        assert conn.info.dbname == "student_records_test"
