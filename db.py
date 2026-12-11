from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import List, Optional, Tuple


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute("PRAGMA busy_timeout = 5000")
        self.conn.execute("PRAGMA journal_mode = WAL")
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock, self.conn:
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    chat_id    INTEGER NOT NULL,
                    user_id    INTEGER NOT NULL,
                    full_name  TEXT NOT NULL DEFAULT '',
                    username   TEXT,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (chat_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS aura (
                    chat_id    INTEGER NOT NULL,
                    user_id    INTEGER NOT NULL,
                    amount     INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (chat_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS events (
                    chat_id    INTEGER NOT NULL,
                    message_id INTEGER NOT NULL,
                    user_id    INTEGER NOT NULL,
                    delta      INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (chat_id, message_id)
                );

                CREATE INDEX IF NOT EXISTS idx_aura_chat_amount
                    ON aura (chat_id, amount DESC);

                CREATE TABLE IF NOT EXISTS settings (
                    key   TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    def _upsert_user_nolock(
        self,
        chat_id: int,
        user_id: int,
        full_name: str,
        username: Optional[str],
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO users (chat_id, user_id, full_name, username, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(chat_id, user_id) DO UPDATE SET
                full_name  = excluded.full_name,
                username   = excluded.username,
                updated_at = CURRENT_TIMESTAMP
            """,
            (chat_id, user_id, full_name, username),
        )

    def upsert_user(
        self,
        chat_id: int,
        user_id: int,
        full_name: str,
        username: Optional[str],
    ) -> None:
        with self._lock, self.conn:
            self._upsert_user_nolock(chat_id, user_id, full_name, username)

    def apply_event(
        self,
        chat_id: int,
        message_id: int,
        user_id: int,
        full_name: str,
        username: Optional[str],
        delta: int,
    ) -> Optional[int]:
        """Apply one GIF event. Returns new total, or None if already handled."""
        with self._lock, self.conn:
            cur = self.conn.execute(
                """
                INSERT OR IGNORE INTO events (chat_id, message_id, user_id, delta)
                VALUES (?, ?, ?, ?)
                """,
                (chat_id, message_id, user_id, delta),
            )
            if cur.rowcount == 0:
                return None

            self._upsert_user_nolock(chat_id, user_id, full_name, username)
            self.conn.execute(
                """
                INSERT INTO aura (chat_id, user_id, amount, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(chat_id, user_id) DO UPDATE SET
                    amount     = aura.amount + excluded.amount,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (chat_id, user_id, delta),
            )
            row = self.conn.execute(
                "SELECT amount FROM aura WHERE chat_id = ? AND user_id = ?",
                (chat_id, user_id),
            ).fetchone()
            return int(row[0]) if row else None

    def get_top(self, chat_id: int, limit: int = 15) -> List[Tuple[int, int, str]]:
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT a.user_id, a.amount, COALESCE(u.full_name, '')
                FROM aura AS a
                LEFT JOIN users AS u
                    ON u.chat_id = a.chat_id AND u.user_id = a.user_id
                WHERE a.chat_id = ?
                ORDER BY a.amount DESC, a.updated_at ASC, a.user_id ASC
                LIMIT ?
                """,
                (chat_id, limit),
            ).fetchall()
        return [(int(r[0]), int(r[1]), str(r[2] or "")) for r in rows]

    def get_user_stats(
        self, chat_id: int, user_id: int
    ) -> Optional[Tuple[int, int, str]]:
        """Returns (amount, rank, full_name) or None."""
        with self._lock:
            row = self.conn.execute(
                """
                SELECT a.amount, COALESCE(u.full_name, '')
                FROM aura AS a
                LEFT JOIN users AS u
                    ON u.chat_id = a.chat_id AND u.user_id = a.user_id
                WHERE a.chat_id = ? AND a.user_id = ?
                """,
                (chat_id, user_id),
            ).fetchone()
            if not row:
                return None
            amount = int(row[0])
            rank_row = self.conn.execute(
                "SELECT COUNT(*) + 1 FROM aura WHERE chat_id = ? AND amount > ?",
                (chat_id, amount),
            ).fetchone()
            rank = int(rank_row[0]) if rank_row else 1
            return amount, rank, str(row[1] or "")

    def get_chat_summary(self, chat_id: int) -> Tuple[int, int]:
        with self._lock:
            row = self.conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(amount), 0) FROM aura WHERE chat_id = ?",
                (chat_id,),
            ).fetchone()
        return (int(row[0]), int(row[1])) if row else (0, 0)

    def get_setting(self, key: str) -> Optional[str]:
        with self._lock:
            row = self.conn.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
        return str(row[0]) if row else None

    def set_setting(self, key: str, value: str) -> None:
        with self._lock, self.conn:
            self.conn.execute(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )

    def close(self) -> None:
        with self._lock:
            self.conn.close()
