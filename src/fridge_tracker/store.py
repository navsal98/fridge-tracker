"""SQLite storage. One small file, no server, easy to back up."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    location TEXT NOT NULL CHECK (location IN ('fridge','freezer','pantry')),
    quantity REAL NOT NULL CHECK (quantity >= 0),
    unit TEXT NOT NULL DEFAULT 'pcs',
    price REAL,
    added_on TEXT NOT NULL,
    expires_on TEXT NOT NULL,
    expiry_source TEXT NOT NULL CHECK (expiry_source IN ('label','estimated')),
    opened INTEGER NOT NULL DEFAULT 0,
    staple INTEGER NOT NULL DEFAULT 0,
    barcode TEXT,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES items(id),
    kind TEXT NOT NULL CHECK (kind IN ('added','consumed','discarded','opened','moved')),
    quantity REAL NOT NULL DEFAULT 0,
    value REAL NOT NULL DEFAULT 0,
    happened_on TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS shopping_list (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    added_on TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_items_active ON items(active, expires_on);
"""


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        return con

    def query(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        with self._connect() as con:
            return [dict(r) for r in con.execute(sql, params).fetchall()]

    def execute(self, sql: str, params: tuple = ()) -> int:
        with self._connect() as con:
            cur = con.execute(sql, params)
            return cur.lastrowid
