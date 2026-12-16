"""Persistent conversation memory backed by SQLite.

Stores every interaction (user messages, Cozmo replies, voice commands and
events) so Cozmo remembers past conversations across sessions. The most
recent exchanges are injected into the LLM system prompt as context.
"""
from __future__ import annotations

import logging
import re
import sqlite3
import threading
import time
import unicodedata
from pathlib import Path
from typing import List, Optional, Union

log = logging.getLogger("companion.memory")

SCHEMA = """
CREATE TABLE IF NOT EXISTS interactions (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      REAL    NOT NULL,
    kind    TEXT    NOT NULL,
    text    TEXT    NOT NULL,
    lang    TEXT,
    emotion TEXT
);
CREATE INDEX IF NOT EXISTS idx_interactions_ts ON interactions(ts);
CREATE TABLE IF NOT EXISTS persons (
    face_id    TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    tone       TEXT NOT NULL DEFAULT 'neutral',
    last_topic TEXT,
    meet_count INTEGER NOT NULL DEFAULT 0,
    last_seen  REAL,
    created    REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS places (
    kind       TEXT NOT NULL,
    name       TEXT NOT NULL,
    direction  TEXT,
    x          REAL,
    y          REAL,
    angle_deg  REAL,
    ts         REAL NOT NULL,
    PRIMARY KEY (kind, name)
);
CREATE TABLE IF NOT EXISTS pet_activity (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    ts   REAL NOT NULL,
    kind TEXT NOT NULL DEFAULT 'action',
    text TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS facts (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    ts   REAL NOT NULL,
    text TEXT NOT NULL,
    lang TEXT
);
"""

# Kinds stored in the table.
KIND_USER = "user"
KIND_COZMO = "cozmo"
KIND_COMMAND = "command"
KIND_EVENT = "event"

MAX_TEXT_LEN = 500

_JUNK_TOPICS = {
    "no", "si", "sí", "yes", "ok", "vale", "bien", "mal", "hola",
    "gracias", "claro", "aja", "ajá", "bueno", "nada", "one", "two",
}


def clean_topic(topic: Optional[str]) -> Optional[str]:
    """Normalize a conversation topic; junk answers become ``None``.

    The last user utterance used to be stored verbatim, so a bare "no"
    (answering a yes/no question) became the person's "last topic" and
    polluted later greetings. Bare acknowledgements are not topics.
    """
    cleaned = (topic or "").strip().strip("¿¡.!?\"«»")
    if len(cleaned) < 4 or cleaned.lower() in _JUNK_TOPICS:
        return None
    # Hallucinated other-language stopword soup (the wrong Vosk model
    # inventing fluent nonsense) is not a topic either.
    _en_soup = {"the", "you", "what", "but", "and", "think", "know", "come", "now", "guess", "are", "this", "that"}
    _toks = [t.strip("¿¡.!?\"«»,") for t in cleaned.lower().split()]
    if sum(1 for t in _toks if t in _en_soup) >= 4:
        return None
    return cleaned[:200]


class Memory:
    """Thread-safe SQLite store for interactions."""

    def __init__(self, db_path: Union[str, Path]) -> None:
        self._path = Path(db_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._path), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            # Migration: per-person tagging for databases created before v1.3.2.
            cols = {
                row[1]
                for row in self._conn.execute("PRAGMA table_info(interactions)").fetchall()
            }
            if "person_id" not in cols:
                self._conn.execute(
                    "ALTER TABLE interactions ADD COLUMN person_id TEXT"
                )
                self._conn.commit()
        log.info("Memory database at %s", self._path)

    @property
    def path(self) -> Path:
        return self._path

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    def add(
        self,
        kind: str,
        text: str,
        lang: Optional[str] = None,
        emotion: Optional[str] = None,
        person_id: Optional[str] = None,
    ) -> None:
        """Store an interaction. Silently ignores empty text."""
        text = (text or "").strip()[:MAX_TEXT_LEN]
        if not text:
            return
        try:
            with self._lock:
                self._conn.execute(
                    "INSERT INTO interactions (ts, kind, text, lang, emotion, person_id) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (time.time(), kind, text, lang, emotion, person_id),
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not store interaction: %s", e)

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    def recent(self, limit: int = 20, kinds: Optional[tuple] = None) -> List[dict]:
        """Return the newest interactions in chronological order."""
        with self._lock:
            if kinds:
                placeholders = ",".join("?" for _ in kinds)
                rows = self._conn.execute(
                    f"SELECT ts, kind, text, lang, emotion, person_id FROM interactions "
                    f"WHERE kind IN ({placeholders}) ORDER BY ts DESC LIMIT ?",
                    (*kinds, limit),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT ts, kind, text, lang, emotion, person_id FROM interactions "
                    "ORDER BY ts DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [
            {"ts": r[0], "kind": r[1], "text": r[2], "lang": r[3], "emotion": r[4], "person_id": r[5]}
            for r in reversed(rows)
        ]

    @staticmethod
    def _fold(text: str) -> str:
        raw = unicodedata.normalize("NFKD", (text or "").lower())
        raw = "".join(ch for ch in raw if not unicodedata.combining(ch))
        return re.sub(r"\s+", " ", raw).strip()

    @classmethod
    def _search_tokens(cls, text: str) -> List[str]:
        stop = {
            "que", "con", "por", "para", "como", "una", "uno", "unos", "unas",
            "los", "las", "del", "esta", "este", "eso", "esa", "pero", "mas",
            "muy", "sin", "sobre", "entre", "cuando", "donde", "porque", "hola",
            "the", "and", "you", "your", "that", "this", "with", "for", "have",
            "what", "about", "remember", "know", "you", "are", "was", "were",
            "from", "they", "them", "there", "here", "just", "like", "into",
        }
        words = re.findall(r"[a-z0-9]+", cls._fold(text))
        return [w for w in words if len(w) >= 3 and w not in stop]

    def search(
        self,
        query: str,
        limit: int = 5,
        person_id: Optional[str] = None,
    ) -> List[dict]:
        """Lightweight lexical RAG: past exchanges relevant to ``query``.

        Ranks stored user/cozmo/event memories by keyword overlap + a small
        recency bonus. Cheap enough to run on every chat turn without a GPU
        or an embedding model.
        """
        tokens = self._search_tokens(query)
        if not tokens:
            return []
        q_fold = self._fold(query)
        try:
            with self._lock:
                if person_id:
                    rows = self._conn.execute(
                        "SELECT ts, kind, text, person_id FROM interactions "
                        "WHERE kind IN (?, ?, ?) AND (person_id = ? OR person_id IS NULL) "
                        "ORDER BY ts DESC LIMIT 400",
                        (KIND_USER, KIND_COZMO, KIND_EVENT, person_id),
                    ).fetchall()
                else:
                    rows = self._conn.execute(
                        "SELECT ts, kind, text, person_id FROM interactions "
                        "WHERE kind IN (?, ?, ?) ORDER BY ts DESC LIMIT 400",
                        (KIND_USER, KIND_COZMO, KIND_EVENT),
                    ).fetchall()
        except sqlite3.Error as e:
            log.warning("Could not search memories: %s", e)
            return []
        now = time.time()
        ranked = []
        weights = {KIND_USER: 1.0, KIND_COZMO: 0.55, KIND_EVENT: 0.4}
        for ts, kind, text, pid in rows:
            folded = self._fold(text)
            if not folded or folded == q_fold:
                continue
            words = set(self._search_tokens(text))
            hits = sum(1 for t in tokens if t in words)
            if not hits:
                continue
            recency = max(0.0, 1.0 - (now - float(ts or 0.0)) / (90 * 86400)) * 0.2
            score = hits * weights.get(kind, 0.5) + recency
            ranked.append({
                "ts": ts, "kind": kind, "text": text, "person_id": pid,
                "score": round(score, 3),
            })
        ranked.sort(key=lambda r: r["score"], reverse=True)
        return ranked[:limit]

    def conversation_context(self, turns: int = 6) -> str:
        """Format the last user/cozmo exchanges for the LLM system prompt."""
        rows = self.recent(limit=turns * 2, kinds=(KIND_USER, KIND_COZMO))
        lines = []
        for row in rows:
            speaker = "Human" if row["kind"] == KIND_USER else "Cozmo"
            lines.append(f"{speaker}: {row['text']}")
        return "\n".join(lines)

    def conversation_messages(
        self, turns: int = 6, person_id: Optional[str] = None
    ) -> List[dict]:
        """Last user/cozmo exchanges as Ollama chat messages (role/content).

        With ``person_id`` only that person's exchanges are returned; if they
        have none yet, falls back to the global history so the LLM still has
        context for the first chat.
        """
        if person_id:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT ts, kind, text, lang, emotion, person_id FROM interactions "
                    "WHERE kind IN (?, ?) AND person_id = ? ORDER BY ts DESC LIMIT ?",
                    (KIND_USER, KIND_COZMO, person_id, turns * 2),
                ).fetchall()
            if rows:
                return [
                    {
                        "role": "user" if r[1] == KIND_USER else "assistant",
                        "content": r[2],
                    }
                    for r in reversed(rows)
                ]
        rows = self.recent(limit=turns * 2, kinds=(KIND_USER, KIND_COZMO))
        return [
            {
                "role": "user" if row["kind"] == KIND_USER else "assistant",
                "content": row["text"],
            }
            for row in rows
        ]

    # ------------------------------------------------------------------
    # People (per-person memory, fed by face enrollment)
    # ------------------------------------------------------------------

    @staticmethod
    def _person_dict(row) -> Optional[dict]:
        if not row:
            return None
        return {
            "face_id": row[0],
            "name": row[1],
            "tone": row[2] or "neutral",
            "last_topic": row[3],
            "meet_count": row[4] or 0,
            "last_seen": row[5],
            "created": row[6],
        }

    def upsert_person(self, face_id: str, name: str) -> Optional[dict]:
        """Create or rename a known person."""
        now = time.time()
        try:
            with self._lock:
                self._conn.execute(
                    "INSERT INTO persons (face_id, name, created) VALUES (?, ?, ?) "
                    "ON CONFLICT(face_id) DO UPDATE SET name = excluded.name",
                    (face_id, name, now),
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not upsert person: %s", e)
            return None
        return self.get_person(face_id)

    def get_person(self, face_id: str) -> Optional[dict]:
        try:
            with self._lock:
                row = self._conn.execute(
                    "SELECT face_id, name, tone, last_topic, meet_count, last_seen, created "
                    "FROM persons WHERE face_id = ?",
                    (face_id,),
                ).fetchone()
        except sqlite3.Error as e:
            log.warning("Could not read person: %s", e)
            return None
        return self._person_dict(row)

    def diary(self, limit: int = 30) -> List[dict]:
        """Newest-first life log across all kinds (for the UI diary card)."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT ts, kind, text, person_id FROM interactions ORDER BY ts DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {"ts": r[0], "kind": r[1], "text": r[2], "person_id": r[3]}
            for r in rows
        ]

    def people(self) -> List[dict]:
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT face_id, name, tone, last_topic, meet_count, last_seen, created "
                    "FROM persons ORDER BY COALESCE(last_seen, created) DESC"
                ).fetchall()
        except sqlite3.Error as e:
            log.warning("Could not list people: %s", e)
            return []
        return [self._person_dict(r) for r in rows if r]

    def record_meeting(self, face_id: str, topic: Optional[str] = None) -> None:
        try:
            with self._lock:
                self._conn.execute(
                    "UPDATE persons SET meet_count = meet_count + 1, last_seen = ?, "
                    "last_topic = COALESCE(?, last_topic) WHERE face_id = ?",
                    (time.time(), clean_topic(topic), face_id),
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not record meeting: %s", e)

    def set_person_tone(
        self, face_id: str, tone: str, topic: Optional[str] = None
    ) -> None:
        """Store how the last conversation with this person went."""
        try:
            with self._lock:
                self._conn.execute(
                    "UPDATE persons SET tone = ?, last_seen = ?, "
                    "last_topic = COALESCE(?, last_topic) WHERE face_id = ?",
                    (
                        tone,
                        time.time(),
                        clean_topic(topic),
                        face_id,
                    ),
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not set person tone: %s", e)

    def delete_person(self, face_id: str) -> None:
        try:
            with self._lock:
                self._conn.execute("DELETE FROM persons WHERE face_id = ?", (face_id,))
                self._conn.execute(
                    "UPDATE interactions SET person_id = NULL WHERE person_id = ?",
                    (face_id,),
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not delete person: %s", e)

    # ------------------------------------------------------------------
    # Places memory (where objects / people were last seen)
    # ------------------------------------------------------------------

    @staticmethod
    def _place_dict(row) -> dict:
        return {
            "kind": row[0],
            "name": row[1],
            "direction": row[2],
            "x": row[3],
            "y": row[4],
            "angle_deg": row[5],
            "ts": row[6],
        }

    def remember_place(
        self,
        kind: str,
        name: str,
        direction: Optional[str] = None,
        x: Optional[float] = None,
        y: Optional[float] = None,
        angle_deg: Optional[float] = None,
    ) -> None:
        """Store the latest place where an object (or person) was seen."""
        kind = (kind or "").strip().lower()
        name = (name or "").strip()
        if not kind or not name:
            return
        try:
            with self._lock:
                self._conn.execute(
                    "INSERT INTO places (kind, name, direction, x, y, angle_deg, ts) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(kind, name) DO UPDATE SET "
                    "direction = excluded.direction, x = excluded.x, y = excluded.y, "
                    "angle_deg = excluded.angle_deg, ts = excluded.ts",
                    (kind, name, direction, x, y, angle_deg, time.time()),
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not remember place: %s", e)

    def last_place(self, kind: str, name: str) -> Optional[dict]:
        try:
            with self._lock:
                row = self._conn.execute(
                    "SELECT kind, name, direction, x, y, angle_deg, ts "
                    "FROM places WHERE kind = ? AND lower(name) = lower(?)",
                    (kind, name),
                ).fetchone()
        except sqlite3.Error as e:
            log.warning("Could not read place: %s", e)
            return None
        return self._place_dict(row) if row else None

    def places(self, limit: int = 20) -> List[dict]:
        """Newest-first remembered places."""
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT kind, name, direction, x, y, angle_deg, ts "
                    "FROM places ORDER BY ts DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        except sqlite3.Error as e:
            log.warning("Could not list places: %s", e)
            return []
        return [self._place_dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Pet activity history (what the autonomous pet saw / did)
    # ------------------------------------------------------------------

    def add_activity(self, text: str, kind: str = "action") -> None:
        text = (text or "").strip()[:300]
        if not text:
            return
        try:
            with self._lock:
                self._conn.execute(
                    "INSERT INTO pet_activity (ts, kind, text) VALUES (?, ?, ?)",
                    (time.time(), kind, text),
                )
                self._conn.execute(
                    "DELETE FROM pet_activity WHERE id NOT IN "
                    "(SELECT id FROM pet_activity ORDER BY id DESC LIMIT 300)"
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not store pet activity: %s", e)

    def activity(self, limit: int = 50) -> List[dict]:
        """Newest-first pet activity entries."""
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT ts, kind, text FROM pet_activity ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        except sqlite3.Error as e:
            log.warning("Could not read pet activity: %s", e)
            return []
        return [
            {"ts": r[0], "time": time.strftime("%H:%M:%S", time.localtime(r[0])),
             "kind": r[1], "text": r[2]}
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Explicit long-term facts ("recuerda que ...")
    # ------------------------------------------------------------------

    def add_fact(self, text: str, lang: Optional[str] = None) -> Optional[dict]:
        text = (text or "").strip()[:300]
        if not text:
            return None
        ts = time.time()
        try:
            with self._lock:
                cur = self._conn.execute(
                    "INSERT INTO facts (ts, text, lang) VALUES (?, ?, ?)",
                    (ts, text, lang),
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not store fact: %s", e)
            return None
        return {"id": cur.lastrowid, "ts": ts, "text": text, "lang": lang}

    def facts(self, limit: int = 30) -> List[dict]:
        """Newest-first explicitly remembered facts."""
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT id, ts, text, lang FROM facts ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        except sqlite3.Error as e:
            log.warning("Could not read facts: %s", e)
            return []
        return [
            {"id": r[0], "ts": r[1], "text": r[2], "lang": r[3]}
            for r in rows
        ]

    def count(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM interactions").fetchone()[0])

    # ------------------------------------------------------------------
    # Maintenance
    # ------------------------------------------------------------------

    def clear(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM interactions")
            self._conn.execute("DELETE FROM persons")
            self._conn.execute("DELETE FROM places")
            self._conn.execute("DELETE FROM pet_activity")
            self._conn.execute("DELETE FROM facts")
            self._conn.commit()

    def close(self) -> None:
        try:
            with self._lock:
                self._conn.close()
        except sqlite3.Error:
            pass
