"""Offline tests: no LLM call, no web. Run with: python -m pytest"""
import sqlite3

import pytest

from agentic.tools import DB_PATH, ToolError, query_database


def run(sql):
    return query_database.invoke({"sql": sql})


def test_join_and_aggregation():
    rows = run("SELECT cu.name, COUNT(*) AS n FROM claims c JOIN shipments s USING (shipment_id) "
               "JOIN customers cu USING (customer_id) GROUP BY cu.name ORDER BY n DESC")
    assert "name | n" in rows[0]["text"]


def test_known_row():
    text = run("SELECT weight_kg FROM shipments WHERE tracking_number = 'TRK-1002'")[0]["text"]
    assert text.endswith("6.0")


def test_cte_is_allowed():
    assert run("WITH d AS (SELECT * FROM shipments WHERE carrier='DHL') SELECT COUNT(*) FROM d")


def test_no_rows():
    assert run("SELECT * FROM shipments WHERE tracking_number = 'NOPE'") == []


@pytest.mark.parametrize("sql", [
    "DELETE FROM claims",
    "DROP TABLE claims",
    "UPDATE claims SET status = 'accepted'",
    "SELECT 1; DROP TABLE claims",
    "WITH x AS (SELECT 1) DELETE FROM claims",
    "PRAGMA table_info(claims)",
    "ATTACH DATABASE 'other.db' AS other",
    "SELECT * FROM sqlite_master",
    "SELECT missing_column FROM claims",
    "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT MAX(i) FROM n",
])
def test_forbidden_or_broken_sql(sql):
    with pytest.raises(ToolError):
        run(sql)


def test_foreign_keys_are_valid():
    db = sqlite3.connect(DB_PATH)
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    db.close()
