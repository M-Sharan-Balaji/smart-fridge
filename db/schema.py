from __future__ import annotations

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  user_id TEXT PRIMARY KEY,
  password_salt TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS items (
  item_code TEXT PRIMARY KEY,
  owner_user_id TEXT NOT NULL,
  category TEXT NOT NULL,
  dhash_hex TEXT NOT NULL,
  hsv_hist_json TEXT NOT NULL,
  photo_path TEXT,
  status TEXT NOT NULL, -- "stored" | "removed"
  created_at TEXT NOT NULL,
  removed_at TEXT,
  FOREIGN KEY(owner_user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS events (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT,
  type TEXT NOT NULL,
  ts TEXT NOT NULL,
  item_code TEXT,
  actor_user_id TEXT,
  meta_json TEXT
);

CREATE TABLE IF NOT EXISTS alerts (
  alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  reason TEXT NOT NULL,
  item_code TEXT,
  owner_user_id TEXT,
  actor_user_id TEXT,
  meta_json TEXT,
  resolved INTEGER NOT NULL DEFAULT 0
);
"""
