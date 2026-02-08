from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from typing import Optional, Any, Dict, List

from app.config import DB_PATH, ensure_data_dirs
from db.schema import SCHEMA_SQL


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _rand_salt(n: int = 16) -> str:
    return os.urandom(n).hex()


def _hash_password(password: str, salt_hex: str) -> str:
    salt = bytes.fromhex(salt_hex)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return dk.hex()


@dataclass
class ItemRecord:
    item_code: str
    owner_user_id: str
    category: str
    dhash_hex: str
    hsv_hist: Dict[str, Any]
    photo_path: Optional[str]
    status: str
    created_at: str
    removed_at: Optional[str]


class Repo:
    def __init__(self, db_path: str | None = None) -> None:
        ensure_data_dirs()
        self.db_path = str(db_path or DB_PATH)
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.executescript(SCHEMA_SQL)

    # ---------------- users ----------------
    def upsert_user(self, user_id: str, password: str) -> None:
        salt = _rand_salt()
        ph = _hash_password(password, salt)
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO users(user_id, password_salt, password_hash, created_at)
                VALUES(?,?,?,?)
                ON CONFLICT(user_id) DO UPDATE SET
                  password_salt=excluded.password_salt,
                  password_hash=excluded.password_hash
                """,
                (user_id, salt, ph, _now()),
            )

    def verify_user(self, user_id: str, password: str) -> bool:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT password_salt, password_hash FROM users WHERE user_id=?",
                (user_id,),
            ).fetchone()
        if not row:
            return False
        salt = row["password_salt"]
        expected = row["password_hash"]
        return _hash_password(password, salt) == expected

    # ---------------- items ----------------
    def create_item(
        self,
        item_code: str,
        owner_user_id: str,
        category: str,
        dhash_hex: str,
        hsv_hist: Dict[str, Any],
        photo_path: Optional[str],
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO items(item_code, owner_user_id, category, dhash_hex, hsv_hist_json, photo_path, status, created_at)
                VALUES(?,?,?,?,?,?,?,?)
                """,
                (item_code, owner_user_id, category, dhash_hex, json.dumps(hsv_hist), photo_path, "stored", _now()),
            )

    def get_item(self, item_code: str) -> Optional[ItemRecord]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM items WHERE item_code=?", (item_code,)).fetchone()
        if not row:
            return None
        return ItemRecord(
            item_code=row["item_code"],
            owner_user_id=row["owner_user_id"],
            category=row["category"],
            dhash_hex=row["dhash_hex"],
            hsv_hist=json.loads(row["hsv_hist_json"]),
            photo_path=row["photo_path"],
            status=row["status"],
            created_at=row["created_at"],
            removed_at=row["removed_at"],
        )

    def mark_removed(self, item_code: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE items SET status='removed', removed_at=? WHERE item_code=?",
                (_now(), item_code),
            )

    # ---------------- events & alerts ----------------
    def add_event(
        self,
        type_: str,
        item_code: str | None = None,
        actor_user_id: str | None = None,
        meta: Dict[str, Any] | None = None,
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO events(type, ts, item_code, actor_user_id, meta_json) VALUES(?,?,?,?,?)",
                (type_, _now(), item_code, actor_user_id, json.dumps(meta or {})),
            )

    def add_alert(
        self,
        reason: str,
        item_code: str | None,
        owner_user_id: str | None,
        actor_user_id: str | None,
        meta: Dict[str, Any] | None = None,
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO alerts(ts, reason, item_code, owner_user_id, actor_user_id, meta_json) VALUES(?,?,?,?,?,?)",
                (_now(), reason, item_code, owner_user_id, actor_user_id, json.dumps(meta or {})),
            )

    def list_alerts(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM alerts ORDER BY alert_id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
