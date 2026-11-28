"""SQLite hit + license storage. Swap for Postgres by changing the connect()."""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Iterable

from config import cfg

SCHEMA = """
CREATE TABLE IF NOT EXISTS hits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER NOT NULL,
    mnemonic TEXT NOT NULL,
    address TEXT NOT NULL,
    chain TEXT NOT NULL,
    usd REAL NOT NULL,
    swept INTEGER NOT NULL DEFAULT 0,
    txid TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS hits_addr ON hits(address, chain);
CREATE TABLE IF NOT EXISTS licenses (
    key TEXT PRIMARY KEY,
    user_id INTEGER,
    created INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS cursors (
    name TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def connect(path: Path | None = None) -> sqlite3.Connection:
    p = Path(path or cfg.db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con


def add_hit(mnemonic: str, address: str, chain: str, usd: float) -> bool:
    with connect() as con:
        try:
            con.execute(
                "INSERT INTO hits (ts, mnemonic, address, chain, usd) VALUES (?,?,?,?,?)",
                (int(time.time()), mnemonic, address, chain, usd),
            )
            return True
        except sqlite3.IntegrityError:
            return False


def recent_hits(limit: int = 20) -> list[sqlite3.Row]:
    with connect() as con:
        return con.execute(
            "SELECT * FROM hits ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()


def mark_swept(address: str, chain: str, txid: str) -> None:
    with connect() as con:
        con.execute("UPDATE hits SET swept=1, txid=? WHERE address=? AND chain=?",
                    (txid, address, chain))


def get_cursor(name: str, default: str = "0") -> str:
    with connect() as con:
        row = con.execute("SELECT value FROM cursors WHERE name=?", (name,)).fetchone()
    return row["value"] if row else default


def set_cursor(name: str, value: str) -> None:
    with connect() as con:
        con.execute("INSERT INTO cursors (name, value) VALUES (?,?) "
                    "ON CONFLICT(name) DO UPDATE SET value=excluded.value", (name, value))


def seed_licenses(keys: Iterable[str]) -> None:
    with connect() as con:
        for k in keys:
            con.execute("INSERT OR IGNORE INTO licenses (key, created) VALUES (?,?)",
                        (k, int(time.time())))


def redeem(key: str, user_id: int) -> bool:
    with connect() as con:
        row = con.execute("SELECT * FROM licenses WHERE key=?", (key,)).fetchone()
        if not row or row["user_id"] not in (None, user_id):
            return False
        con.execute("UPDATE licenses SET user_id=? WHERE key=?", (user_id, key))
    return True


def licensed(user_id: int) -> bool:
    with connect() as con:
        return con.execute(
            "SELECT 1 FROM licenses WHERE user_id=? AND active=1", (user_id,)
        ).fetchone() is not None