"""SQLite storage. Queries run on a connection that cannot write."""
import sqlite3
from pathlib import Path

from . import data

SCHEMA = """
CREATE TABLE lots (lot_id TEXT PRIMARY KEY, product TEXT, tester TEXT, start_date TEXT);
CREATE TABLE die (lot_id TEXT REFERENCES lots, wafer INTEGER, x INTEGER, y INTEGER,
                  bin INTEGER, vth REAL, iddq REAL, fmax REAL,
                  PRIMARY KEY (lot_id, wafer, x, y));
"""
_ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


def build(path):
    path = Path(path)
    path.unlink(missing_ok=True)
    lots, die = data.generate()
    con = sqlite3.connect(path)
    with con:
        con.executescript(SCHEMA)
        con.executemany("INSERT INTO lots VALUES (?,?,?,?)", lots)
        con.executemany("INSERT INTO die VALUES (?,?,?,?,?,?,?,?)", die)
    con.close()


def connect_readonly(path):
    """Read-only file handle plus an authorizer that denies all but SELECT."""
    con = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.set_authorizer(
        lambda action, *_: sqlite3.SQLITE_OK if action in _ALLOWED else sqlite3.SQLITE_DENY)
    return con
