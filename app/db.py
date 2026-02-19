from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

DB_PATH = Path(__file__).resolve().parent.parent / "data.sqlite3"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db() -> None:
    conn = _connect()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cache (
              key TEXT PRIMARY KEY,
              etag TEXT,
              status INTEGER NOT NULL,
              body_json TEXT NOT NULL,
              fetched_at INTEGER NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS repo_stats (
              repo TEXT PRIMARY KEY,
              computed_at INTEGER NOT NULL,
              stats_json TEXT NOT NULL
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


@dataclass
class CacheHit:
    status: int
    body: Any
    etag: Optional[str]
    fetched_at: int


def cache_get(key: str) -> Optional[CacheHit]:
    conn = _connect()
    try:
        row = conn.execute("SELECT * FROM cache WHERE key = ?", (key,)).fetchone()
        if not row:
            return None
        return CacheHit(
            status=int(row["status"]),
            body=json.loads(row["body_json"]),
            etag=row["etag"],
            fetched_at=int(row["fetched_at"]),
        )
    finally:
        conn.close()


def cache_put(key: str, *, status: int, body: Any, etag: Optional[str]) -> None:
    conn = _connect()
    try:
        conn.execute(
            """
            INSERT INTO cache(key, etag, status, body_json, fetched_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET
              etag=excluded.etag,
              status=excluded.status,
              body_json=excluded.body_json,
              fetched_at=excluded.fetched_at;
            """,
            (key, etag, int(status), json.dumps(body), int(time.time())),
        )
        conn.commit()
    finally:
        conn.close()


def repo_stats_get(repo: str) -> Optional[dict[str, Any]]:
    conn = _connect()
    try:
        row = conn.execute("SELECT * FROM repo_stats WHERE repo = ?", (repo,)).fetchone()
        if not row:
            return None
        payload = json.loads(row["stats_json"])
        payload["computed_at"] = int(row["computed_at"])
        return payload
    finally:
        conn.close()


def repo_stats_put(repo: str, stats: dict[str, Any]) -> None:
    conn = _connect()
    try:
        computed_at = int(time.time())
        payload = dict(stats)
        payload["computed_at"] = computed_at
        conn.execute(
            """
            INSERT INTO repo_stats(repo, computed_at, stats_json)
            VALUES (?, ?, ?)
            ON CONFLICT(repo) DO UPDATE SET
              computed_at=excluded.computed_at,
              stats_json=excluded.stats_json;
            """,
            (repo, computed_at, json.dumps(payload)),
        )
        conn.commit()
    finally:
        conn.close()
