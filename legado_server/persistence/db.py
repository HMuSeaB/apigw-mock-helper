"""SQLite 持久层：用户、书架、来源规则、书籍元信息。"""

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional


def _db_path() -> Path:
    configured = os.getenv("LEGADO_DB_PATH")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parent.parent / "legado.db"


def _connect() -> sqlite3.Connection:
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db() -> None:
    """幂等建表。"""
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                uid INTEGER PRIMARY KEY AUTOINCREMENT,
                mobile TEXT UNIQUE NOT NULL,
                nickname TEXT NOT NULL,
                password TEXT NOT NULL,
                content_refs TEXT NOT NULL,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS shelves (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uid INTEGER NOT NULL,
                book_id TEXT NOT NULL,
                source_id TEXT NOT NULL,
                book_name TEXT NOT NULL,
                book_author TEXT,
                book_pic TEXT,
                book_intro TEXT,
                book_lastchapter TEXT,
                created_at REAL NOT NULL,
                FOREIGN KEY (uid) REFERENCES users(uid) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_shelves_uid ON shelves(uid);

            CREATE TABLE IF NOT EXISTS books (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                author TEXT,
                cover TEXT,
                intro TEXT,
                lastchapter TEXT,
                category TEXT,
                updated_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS rules (
                source_id TEXT PRIMARY KEY,
                source_name TEXT NOT NULL,
                base_url TEXT NOT NULL,
                last_chapter_path TEXT,
                chapter_page_beat TEXT,
                chapter_url_rule TEXT,
                chapter_name_rule TEXT,
                chapter_text_rule TEXT,
                chapter_text_replace TEXT,
                updated_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                uid INTEGER NOT NULL,
                token TEXT NOT NULL,
                expires_at REAL NOT NULL,
                PRIMARY KEY (uid, token)
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);
            """
        )
        conn.commit()


@contextmanager
def session():
    conn = _connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


# ---------- 用户 ----------
def create_user(mobile: str, nickname: str, content_refs: str, password: str) -> int:
    with session() as conn:
        cur = conn.execute(
            "INSERT INTO users (mobile, nickname, password, content_refs, created_at) VALUES (?, ?, ?, ?, ?)",
            (mobile, nickname, password, content_refs, time.time()),
        )
        return int(cur.lastrowid)


def user_by_mobile(mobile: str) -> Optional[Dict[str, Any]]:
    with session() as conn:
        row = conn.execute("SELECT * FROM users WHERE mobile = ?", (mobile,)).fetchone()
        return dict(row) if row else None


def user_by_uid(uid: int) -> Optional[Dict[str, Any]]:
    with session() as conn:
        row = conn.execute("SELECT * FROM users WHERE uid = ?", (uid,)).fetchone()
        return dict(row) if row else None


# ---------- 书架 ----------
def add_to_shelf(uid: int, book_id: str, source_id: str, **meta) -> int:
    with session() as conn:
        cur = conn.execute(
            """INSERT INTO shelves (uid, book_id, source_id, book_name, book_author, book_pic, book_intro, book_lastchapter, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                uid, book_id, source_id,
                meta.get("book_name", ""),
                meta.get("book_author", ""),
                meta.get("book_pic", ""),
                meta.get("book_intro", ""),
                meta.get("book_lastchapter", ""),
                time.time(),
            ),
        )
        return int(cur.lastrowid)


def list_shelf(uid: int) -> List[Dict[str, Any]]:
    with session() as conn:
        rows = conn.execute(
            "SELECT * FROM shelves WHERE uid = ? ORDER BY created_at DESC", (uid,)
        ).fetchall()
        return [dict(r) for r in rows]


def remove_from_shelf(uid: int, ids: List[int]) -> int:
    if not ids:
        return 0
    placeholders = ",".join("?" * len(ids))
    with session() as conn:
        cur = conn.execute(
            f"DELETE FROM shelves WHERE uid = ? AND id IN ({placeholders})", [uid, *ids]
        )
        return cur.rowcount


# ---------- 规则 ----------
def upsert_rule(source_id: str, source_name: str, base_url: str, rules: Dict[str, str]) -> None:
    with session() as conn:
        conn.execute(
            """INSERT INTO rules (source_id, source_name, base_url, last_chapter_path,
               chapter_page_beat, chapter_url_rule, chapter_name_rule, chapter_text_rule,
               chapter_text_replace, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(source_id) DO UPDATE SET
                 source_name=excluded.source_name, base_url=excluded.base_url,
                 last_chapter_path=excluded.last_chapter_path,
                 chapter_page_beat=excluded.chapter_page_beat,
                 chapter_url_rule=excluded.chapter_url_rule,
                 chapter_name_rule=excluded.chapter_name_rule,
                 chapter_text_rule=excluded.chapter_text_rule,
                 chapter_text_replace=excluded.chapter_text_replace,
                 updated_at=excluded.updated_at""",
            (
                source_id, source_name, base_url,
                rules.get("last_chapter_path", ""),
                rules.get("chapter_page_beat", ""),
                rules.get("chapter_url_rule", ""),
                rules.get("chapter_name_rule", ""),
                rules.get("chapter_text_rule", ""),
                rules.get("chapter_text_replace", ""),
                time.time(),
            ),
        )


def get_rule(source_id: str) -> Optional[Dict[str, Any]]:
    with session() as conn:
        row = conn.execute("SELECT * FROM rules WHERE source_id = ?", (source_id,)).fetchone()
        return dict(row) if row else None


def list_rules() -> List[Dict[str, Any]]:
    with session() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM rules ORDER BY source_id").fetchall()]


# ---------- 会话 ----------
def save_session(uid: int, token: str, ttl: int = 86400 * 7) -> None:
    with session() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO sessions (uid, token, expires_at) VALUES (?, ?, ?)",
            (uid, token, time.time() + ttl),
        )


def uid_by_token(token: str) -> Optional[int]:
    with session() as conn:
        row = conn.execute(
            "SELECT uid FROM sessions WHERE token = ? AND expires_at > ?", (token, time.time())
        ).fetchone()
        return int(row["uid"]) if row else None


# ---------- 书籍 ----------
def upsert_book(book_id: str, **meta) -> None:
    with session() as conn:
        conn.execute(
            """INSERT INTO books (id, name, author, cover, intro, lastchapter, category, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
                 name=excluded.name, author=excluded.author, cover=excluded.cover,
                 intro=excluded.intro, lastchapter=excluded.lastchapter,
                 category=excluded.category, updated_at=excluded.updated_at""",
            (
                book_id, meta.get("name", ""), meta.get("author", ""),
                meta.get("cover", ""), meta.get("intro", ""),
                meta.get("lastchapter", ""), meta.get("category", ""),
                time.time(),
            ),
        )


def get_book(book_id: str) -> Optional[Dict[str, Any]]:
    with session() as conn:
        row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        return dict(row) if row else None
