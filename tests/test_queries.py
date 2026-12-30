import sqlite3

import pytest

from wafertest import data, queries


def rows(con, info, intent, **params):
    return queries.run(con, intent, params, info)["rows"]


def test_data_is_deterministic():
    assert data.generate() == data.generate()


def test_yield_counts_every_die(con, info):
    total = sum(r["die"] for r in rows(con, info, "yield"))
    assert total == len(data.generate()[1])


def test_planted_edge_ring_is_worst_wafer(con, info):
    assert rows(con, info, "worst_wafers", limit=1)[0]["label"] == "L03 W04"
    assert rows(con, info, "pareto", lot="L03", wafer=4)[0]["label"] == "speed"


def test_pareto_sorted_and_ends_at_100(con, info):
    found = rows(con, info, "pareto")
    assert [r["fails"] for r in found] == sorted((r["fails"] for r in found), reverse=True)
    assert found[-1]["cum_pct"] == pytest.approx(100)


def test_planted_iddq_creep_is_flagged(con, info):
    flagged = [r["label"] for r in rows(con, info, "drift", param="iddq") if r["flag"]]
    assert flagged == ["L05", "L06", "L07", "L08"]
    assert not any(r["flag"] for r in rows(con, info, "drift", param="fmax"))


@pytest.mark.parametrize("sql", [
    "DELETE FROM die", "DROP TABLE die", "UPDATE die SET bin = 1",
    "INSERT INTO lots VALUES ('x','x','x','x')", "ATTACH DATABASE ':memory:' AS z",
    "PRAGMA query_only = OFF", "CREATE TEMP TABLE t (a)",
])
def test_connection_cannot_write(con, sql):
    with pytest.raises(sqlite3.DatabaseError):
        con.execute(sql)


@pytest.mark.parametrize("intent,params", [
    ("drop", {}), (["yield"], {}), ("yield", {"lot": "L01' OR '1'='1"}),
    ("yield", {"lot": ["L01"]}), ("yield", {"sql": "SELECT 1"}), ("yield", []),
    ("pareto", {"lot": "L01", "wafer": True}), ("pareto", {"wafer": 1}),
    ("drift", {"param": "vth; DROP TABLE die"}), ("worst_wafers", {"limit": 10**9}),
])
def test_allowlist_rejects(info, intent, params):
    with pytest.raises(ValueError):
        queries.validate(intent, params, info)
