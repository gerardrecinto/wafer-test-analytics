import pytest

from wafertest import db, queries


@pytest.fixture(scope="session")
def path(tmp_path_factory):
    p = tmp_path_factory.mktemp("db") / "wafer.db"
    db.build(p)
    return p


@pytest.fixture(scope="session")
def con(path):
    return db.connect_readonly(path)


@pytest.fixture(scope="session")
def info(con):
    return queries.meta(con)
