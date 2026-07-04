"""SQLite cache for equity results.

Keyed on the *normalized* query (expanded combo lists, not the raw range
string), so "QQ+,AKs" and "AKs, KK-QQ, AA" hit the same cache row. Exact
enumeration results are cached forever; Monte Carlo results are cached per
trial count (they're estimates, but repeatable estimates are still useful
for a study tool — the CI is stored alongside).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from pathlib import Path

from .ranges import parse_range

_SCHEMA = """
CREATE TABLE IF NOT EXISTS equity_cache (
    key      TEXT PRIMARY KEY,
    payload  TEXT NOT NULL,
    created  TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def make_key(range_texts, board, dead, mode, trials) -> str:
    normalized = {
        "ranges": [
            [list(c) for c in parse_range(t)] for t in range_texts
        ],
        "board": sorted(board or []),
        "dead": sorted(dead or []),
        "mode": mode,
        "trials": trials if mode != "enum" else None,
    }
    blob = json.dumps(normalized, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


class EquityCache:
    def __init__(self, path: str | Path = "equity_cache.db"):
        self._path = str(path)
        self._local = threading.local()

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self._path)
            conn.execute(_SCHEMA)
            self._local.conn = conn
        return conn

    def get(self, key: str) -> dict | None:
        row = self._conn().execute(
            "SELECT payload FROM equity_cache WHERE key = ?", (key,)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, key: str, payload: dict) -> None:
        conn = self._conn()
        conn.execute(
            "INSERT OR REPLACE INTO equity_cache (key, payload) VALUES (?, ?)",
            (key, json.dumps(payload)),
        )
        conn.commit()

    def stats(self) -> dict:
        n = self._conn().execute(
            "SELECT COUNT(*) FROM equity_cache"
        ).fetchone()[0]
        return {"entries": n, "path": self._path}
