"""Persistent conversation memory backed by SQLite.

Stores every interaction (user messages, Cozmo replies, voice commands and
events) so Cozmo remembers past conversations across sessions. The most
recent exchanges are injected into the LLM system prompt as context.
"""
from __future__ import annotations

import json
import logging
import re
import sqlite3
import threading
import time
import unicodedata
from pathlib import Path
from typing import List, Optional, Union

from .embeddings import Embedder, cosine, from_blob, to_blob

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
CREATE TABLE IF NOT EXISTS rag_memories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          REAL NOT NULL,
    kind        TEXT NOT NULL,
    speaker     TEXT,
    person_id   TEXT,
    text        TEXT NOT NULL,
    embedding   BLOB,
    embed_model TEXT,
    dim         INTEGER,
    source_key  TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS idx_rag_kind ON rag_memories(kind);
CREATE INDEX IF NOT EXISTS idx_rag_ts ON rag_memories(ts);
CREATE TABLE IF NOT EXISTS reminders (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      REAL    NOT NULL,
    due_ts  REAL    NOT NULL,
    text    TEXT    NOT NULL,
    lang    TEXT,
    fired   INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_reminders_due ON reminders(fired, due_ts);
CREATE TABLE IF NOT EXISTS game_stats (
    game    TEXT PRIMARY KEY,
    data    TEXT NOT NULL,
    updated REAL NOT NULL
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


def _hybrid_key(text: str) -> str:
    """Canonical dedupe key: case/accent/punctuation-insensitive words."""
    raw = unicodedata.normalize("NFKD", (text or "").lower())
    raw = "".join(ch for ch in raw if not unicodedata.combining(ch))
    return " ".join(re.findall(r"[a-z0-9]+", raw))


def fuse_hybrid_hits(
    semantic_hits: List[dict],
    lexical_hits: List[dict],
    limit: int = 6,
    k: float = 10.0,
    semantic_weight: float = 0.65,
    lexical_weight: float = 0.35,
) -> List[dict]:
    """Fuse semantic and lexical retrieval lists with Reciprocal Rank Fusion.

    RRF is rank-based (``weight / (k + rank)``), so cosine scores and raw
    token-overlap scores never have to be directly comparable. Repeated
    texts across channels collapse into one hit that records both sources,
    and a small recency bonus only breaks near-ties in favour of fresh
    memories. Scores are normalised to roughly 0..1 (+ up to 0.015 recency).
    """
    if limit <= 0:
        return []
    k = max(1.0, float(k))
    sw = max(0.0, float(semantic_weight))
    lw = max(0.0, float(lexical_weight))
    if sw + lw <= 0:
        return []
    now = time.time()
    records: dict[str, dict] = {}
    order: List[str] = []

    def add(hits, source: str, weight: float, score_field: str) -> None:
        for rank, hit in enumerate(hits or [], start=1):
            if not isinstance(hit, dict):
                continue
            text = str(hit.get("text") or "").strip()
            key = _hybrid_key(text)
            if not key:
                continue
            rec = records.get(key)
            if rec is None:
                rec = {
                    "text": text,
                    "sources": [],
                    "score": 0.0,
                    "semantic_score": 0.0,
                    "lexical_score": 0.0,
                    "_rrf": 0.0,
                }
                for field in ("id", "ts", "kind", "speaker", "person_id"):
                    if hit.get(field) is not None:
                        rec[field] = hit[field]
                records[key] = rec
                order.append(key)
            else:
                for field in ("id", "ts", "kind", "speaker", "person_id"):
                    if rec.get(field) is None and hit.get(field) is not None:
                        rec[field] = hit[field]
            if source not in rec["sources"]:
                rec["sources"].append(source)
            rec["_rrf"] += weight / (k + rank)
            try:
                raw_score = float(hit.get("score") or 0.0)
            except (TypeError, ValueError):
                raw_score = 0.0
            if raw_score > float(rec.get(score_field) or 0.0):
                rec[score_field] = round(raw_score, 4)

    add(semantic_hits, "semantic", sw, "semantic_score")
    add(lexical_hits, "lexical", lw, "lexical_score")
    max_rrf = (sw + lw) / (k + 1.0)
    fused: List[dict] = []
    for key in order:
        rec = records[key]
        base = rec.pop("_rrf") / max_rrf
        recency = 0.0
        ts = rec.get("ts")
        if ts:
            age_days = max(0.0, (now - float(ts)) / 86400.0)
            recency = max(0.0, 1.0 - age_days / 90.0) * 0.015
        rec["score"] = round(max(0.0, min(1.5, base + recency)), 4)
        fused.append(rec)
    fused.sort(key=lambda r: r["score"], reverse=True)
    return fused[:limit]


class Memory:
    """Thread-safe SQLite store for interactions."""

    def __init__(self, db_path: Union[str, Path], embedder: Optional[Embedder] = None) -> None:
        self._path = Path(db_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._path), check_same_thread=False)
        self._lock = threading.Lock()
        self._embedder = embedder or Embedder(ollama_url="")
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
        self._backfill_rag_if_needed()
        log.info("Memory database at %s", self._path)

    @property
    def path(self) -> Path:
        return self._path

    def backup_to(self, dest_path) -> None:
        """Copy the whole SQLite database to ``dest_path`` (safe while open)."""
        dest = Path(dest_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dst = sqlite3.connect(str(dest))
        try:
            with self._lock:
                self._conn.backup(dst)
        finally:
            dst.close()

    def refresh_after_external_replace(self) -> None:
        """No-op hook kept for symmetry (use a new Memory instance)."""
        pass

    @property
    def embedder_info(self) -> dict:
        info = dict(self._embedder.info())
        try:
            info["count"] = self.rag_count()
        except Exception:  # noqa: BLE001
            info["count"] = 0
        return info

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
        ts = time.time()
        try:
            with self._lock:
                self._conn.execute(
                    "INSERT INTO interactions (ts, kind, text, lang, emotion, person_id) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (ts, kind, text, lang, emotion, person_id),
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not store interaction: %s", e)
            return
        if kind in (KIND_USER, KIND_COZMO):
            self._index_rag(
                "conversation", text,
                speaker="user" if kind == KIND_USER else "cozmo",
                person_id=person_id, ts=ts,
            )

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
    # Semantic RAG memory (vector index over conversations, facts, places)
    # ------------------------------------------------------------------

    def _index_rag(
        self,
        kind: str,
        text: str,
        speaker: Optional[str] = None,
        person_id: Optional[str] = None,
        source_key: Optional[str] = None,
        ts: Optional[float] = None,
    ) -> None:
        """Embed ``text`` and store it in the RAG memory table."""
        text = (text or "").strip()[:MAX_TEXT_LEN]
        if not text:
            return
        try:
            vec = self._embedder.embed(text)
            model = self._embedder.info().get("model")
            dim = len(vec) if hasattr(vec, "__len__") else 0
            blob = to_blob(vec)
        except Exception as e:  # noqa: BLE001
            log.debug("RAG embedding failed: %s", e)
            blob, model, dim = b"", None, 0
        now = float(ts or time.time())
        try:
            with self._lock:
                if source_key:
                    self._conn.execute(
                        "INSERT INTO rag_memories (ts, kind, speaker, person_id, text, "
                        "embedding, embed_model, dim, source_key) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                        "ON CONFLICT(source_key) DO UPDATE SET ts = excluded.ts, "
                        "kind = excluded.kind, speaker = excluded.speaker, "
                        "person_id = excluded.person_id, text = excluded.text, "
                        "embedding = excluded.embedding, embed_model = excluded.embed_model, "
                        "dim = excluded.dim",
                        (now, kind, speaker, person_id, text, blob, model, dim, source_key),
                    )
                else:
                    self._conn.execute(
                        "INSERT INTO rag_memories (ts, kind, speaker, person_id, text, "
                        "embedding, embed_model, dim, source_key) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)",
                        (now, kind, speaker, person_id, text, blob, model, dim),
                    )
                # Keep the conversational history bounded; places are upserted.
                self._conn.execute(
                    "DELETE FROM rag_memories WHERE kind != 'place' AND id NOT IN "
                    "(SELECT id FROM rag_memories WHERE kind != 'place' "
                    "ORDER BY id DESC LIMIT 3000)"
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not index RAG memory: %s", e)

    def _collect_backfill_items(self, limit: int = 150) -> List[dict]:
        """Items from a pre-RAG database to index once (empty if RAG exists)."""
        try:
            with self._lock:
                count = int(
                    self._conn.execute("SELECT COUNT(*) FROM rag_memories").fetchone()[0]
                )
                if count > 0:
                    return []
                rows = self._conn.execute(
                    "SELECT id, ts, kind, text, person_id FROM interactions "
                    "WHERE kind IN (?, ?) ORDER BY ts DESC LIMIT ?",
                    (KIND_USER, KIND_COZMO, limit),
                ).fetchall()
                facts = self._conn.execute(
                    "SELECT id, ts, text FROM facts ORDER BY id DESC LIMIT 50"
                ).fetchall()
                places = self._conn.execute(
                    "SELECT ts, kind, name, direction FROM places"
                ).fetchall()
        except sqlite3.Error:
            return []
        items: List[dict] = []
        for rid, ts, kind, text, pid in reversed(rows):
            items.append({
                "kind": "conversation", "text": text,
                "speaker": "user" if kind == KIND_USER else "cozmo",
                "person_id": pid, "ts": ts,
                "source_key": f"interaction:{rid}",
            })
        for fid, ts, text in reversed(facts):
            items.append({
                "kind": "fact", "text": text, "speaker": "user",
                "ts": ts, "source_key": f"fact:{fid}",
            })
        for ts, pkind, name, direction in places:
            text = f"{name} {direction or ''}".strip()
            items.append({
                "kind": "place", "text": text, "speaker": pkind, "ts": ts,
                "source_key": f"place:{pkind}:{name.lower()}",
            })
        return items

    def _store_backfill_batched(
        self,
        items: List[dict],
        batch_size: int = 16,
        stop_event=None,
    ) -> int:
        """Embed and insert backfill items in batches (Ollama-friendly)."""
        if not items:
            return 0
        total = 0
        step = max(1, min(int(batch_size or 16), 64))
        for i in range(0, len(items), step):
            if stop_event is not None and stop_event.is_set():
                break
            chunk = items[i:i + step]
            texts = [str(it.get("text") or "")[:MAX_TEXT_LEN] for it in chunk]
            try:
                vecs = self._embedder.embed_many(texts, batch_size=step)
            except Exception as e:  # noqa: BLE001
                log.warning("RAG backfill embedding failed: %s", e)
                break
            if len(vecs) != len(chunk):
                break
            info = self._embedder.info()
            model = info.get("model")
            try:
                with self._lock:
                    for it, vec in zip(chunk, vecs):
                        blob = to_blob(vec)
                        dim = len(vec) if hasattr(vec, "__len__") else 0
                        if it.get("source_key"):
                            self._conn.execute(
                                "INSERT INTO rag_memories (ts, kind, speaker, person_id, "
                                "text, embedding, embed_model, dim, source_key) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                                "ON CONFLICT(source_key) DO UPDATE SET ts = excluded.ts, "
                                "kind = excluded.kind, speaker = excluded.speaker, "
                                "person_id = excluded.person_id, text = excluded.text, "
                                "embedding = excluded.embedding, "
                                "embed_model = excluded.embed_model, dim = excluded.dim",
                                (
                                    float(it.get("ts") or time.time()), it.get("kind") or "conversation",
                                    it.get("speaker"), it.get("person_id"),
                                    str(it.get("text") or "")[:MAX_TEXT_LEN],
                                    blob, model, dim, it.get("source_key"),
                                ),
                            )
                        else:
                            self._conn.execute(
                                "INSERT INTO rag_memories (ts, kind, speaker, person_id, "
                                "text, embedding, embed_model, dim, source_key) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)",
                                (
                                    float(it.get("ts") or time.time()), it.get("kind") or "conversation",
                                    it.get("speaker"), it.get("person_id"),
                                    str(it.get("text") or "")[:MAX_TEXT_LEN],
                                    blob, model, dim,
                                ),
                            )
                    self._conn.commit()
                total += len(chunk)
            except sqlite3.Error as e:
                log.warning("RAG backfill insert failed: %s", e)
                break
        return total

    def _backfill_rag_if_needed(self) -> None:
        """Index an existing pre-RAG database once on first startup.

        With the fast offline embedder this runs synchronously during init.
        With a neural Ollama model it is deferred to the hub's background
        maintenance thread (batched embeddings) so startup is not blocked.
        """
        try:
            neural = self._embedder.probe()
        except Exception:  # noqa: BLE001
            neural = False
        if neural:
            return
        items = self._collect_backfill_items(limit=150)
        if items:
            self._store_backfill_batched(items, batch_size=32)

    def rag_maintenance_needed(self) -> bool:
        """True when a legacy backfill and/or embedding migration is pending."""
        try:
            with self._lock:
                if int(self._conn.execute(
                    "SELECT COUNT(*) FROM rag_memories"
                ).fetchone()[0]) > 0:
                    return True
                n = self._conn.execute(
                    "SELECT (SELECT COUNT(*) FROM interactions WHERE kind IN (?, ?)) "
                    "+ (SELECT COUNT(*) FROM facts) + (SELECT COUNT(*) FROM places)",
                    (KIND_USER, KIND_COZMO),
                ).fetchone()[0]
                return int(n or 0) > 0
        except sqlite3.Error:
            return False

    def startup_rag_maintenance(self, stop_event=None) -> dict:
        """Run legacy backfill (batched) + model-change reindex if needed."""
        result = {"backfilled": 0, "reindexed": 0}
        if self.rag_count() == 0:
            items = self._collect_backfill_items(limit=150)
            if items:
                result["backfilled"] = self._store_backfill_batched(
                    items, batch_size=16, stop_event=stop_event
                )
        result["reindexed"] = self.reindex_rag_if_needed(
            batch_size=16, stop_event=stop_event
        )
        return result

    def semantic_search(
        self,
        query: str,
        limit: int = 5,
        person_id: Optional[str] = None,
        min_score: float = 0.04,
    ) -> List[dict]:
        """Vector cosine search over RAG memories (conversations/facts/places)."""
        query = (query or "").strip()
        if not query:
            return []
        try:
            qvec = self._embedder.embed(query)
        except Exception as e:  # noqa: BLE001
            log.debug("Query embedding failed: %s", e)
            return []
        if not qvec:
            return []
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT id, ts, kind, speaker, person_id, text, embedding, dim, embed_model "
                    "FROM rag_memories ORDER BY ts DESC LIMIT 1500"
                ).fetchall()
        except sqlite3.Error as e:
            log.warning("Could not read RAG memories: %s", e)
            return []
        q_fold = self._fold(query)
        cur_model = self._embedder.info().get("model")
        now = time.time()
        scored = []
        for row in rows:
            rid, ts, kind, speaker, pid, text, blob, dim, row_model = row
            if person_id and pid and pid != person_id:
                continue
            if self._fold(text) == q_fold:
                continue
            vec = None
            if not cur_model or not row_model or row_model == cur_model:
                vec = from_blob(blob, dim)
            score = cosine(qvec, vec)
            # If the embeddings came from a different model/dimension, fall
            # back to a light lexical overlap so retrieval never goes silent.
            if score <= 0.0:
                q_tokens = set(self._search_tokens(query))
                if q_tokens:
                    words = set(self._search_tokens(text))
                    score = 0.5 * len(q_tokens & words) / max(1, len(q_tokens))
            if score < min_score:
                continue
            recency = max(0.0, 1.0 - (now - float(ts or 0.0)) / (90 * 86400)) * 0.05
            scored.append({
                "id": rid, "ts": ts, "kind": kind, "speaker": speaker,
                "person_id": pid, "text": text, "score": round(score + recency, 3),
            })
        scored.sort(key=lambda r: r["score"], reverse=True)
        return scored[:limit]

    def lexical_rag_search(
        self,
        query: str,
        limit: int = 8,
        person_id: Optional[str] = None,
    ) -> List[dict]:
        """Keyword search over the RAG rows (facts, places, conversations)."""
        tokens = self._search_tokens(query)
        if not tokens:
            return []
        q_fold = self._fold(query)
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT id, ts, kind, speaker, person_id, text "
                    "FROM rag_memories ORDER BY ts DESC LIMIT 1500"
                ).fetchall()
        except sqlite3.Error as e:
            log.warning("Could not search RAG memories lexically: %s", e)
            return []
        now = time.time()
        weights = {"fact": 1.3, "place": 1.15, "conversation": 1.0}
        ranked = []
        for rid, ts, kind, speaker, pid, text in rows:
            if person_id and pid and pid != person_id:
                continue
            folded = self._fold(text)
            if not folded or folded == q_fold:
                continue
            words = set(self._search_tokens(text))
            hits = sum(1 for t in tokens if t in words)
            if not hits:
                continue
            recency = max(0.0, 1.0 - (now - float(ts or 0.0)) / (90 * 86400)) * 0.15
            score = hits * weights.get(kind, 1.0) + recency
            ranked.append({
                "id": rid, "ts": ts, "kind": kind, "speaker": speaker,
                "person_id": pid, "text": text, "score": round(score, 3),
            })
        ranked.sort(key=lambda r: r["score"], reverse=True)
        return ranked[:limit]

    def hybrid_search(
        self,
        query: str,
        limit: int = 6,
        person_id: Optional[str] = None,
    ) -> List[dict]:
        """Hybrid semantic + lexical RAG retrieval fused with RRF.

        Semantic candidates come from the vector RAG index; lexical
        candidates come from recent interactions plus the RAG rows
        themselves (so facts and places compete lexically too). The two
        channels are fused by rank (65 % semantic / 35 % lexical) instead of
        concatenating one list after the other, and duplicates collapse.
        """
        query = (query or "").strip()
        if not query or limit <= 0:
            return []
        pool = max(12, int(limit) * 2)
        try:
            sem_hits = self.semantic_search(
                query, limit=pool, person_id=person_id, min_score=0.03
            )
        except Exception as e:  # noqa: BLE001
            log.debug("Hybrid semantic retrieval failed: %s", e)
            sem_hits = []
        try:
            lex_ctx = self.search(query, limit=pool, person_id=person_id)
        except Exception as e:  # noqa: BLE001
            log.debug("Hybrid lexical interaction retrieval failed: %s", e)
            lex_ctx = []
        try:
            lex_rag = self.lexical_rag_search(query, limit=pool, person_id=person_id)
        except Exception as e:  # noqa: BLE001
            log.debug("Hybrid lexical RAG retrieval failed: %s", e)
            lex_rag = []
        # Merge both lexical pools, keeping the best raw score per text.
        lex_hits: List[dict] = []
        by_key: dict[str, int] = {}
        for hit in list(lex_ctx) + list(lex_rag):
            if not isinstance(hit, dict):
                continue
            text = str(hit.get("text") or "").strip()
            key = _hybrid_key(text)
            if not key:
                continue
            pos = by_key.get(key)
            if pos is None:
                by_key[key] = len(lex_hits)
                lex_hits.append(dict(hit, text=text))
            else:
                current = lex_hits[pos]
                if current.get("id") is None and hit.get("id") is not None:
                    current["id"] = hit.get("id")
                if float(hit.get("score") or 0.0) > float(current.get("score") or 0.0):
                    current["score"] = hit.get("score")
        lex_hits.sort(key=lambda r: float(r.get("score") or 0.0), reverse=True)
        return fuse_hybrid_hits(sem_hits, lex_hits[:pool], limit=limit)

    def rag_embedding_models(self) -> List[str]:
        """Distinct embedding model tags currently stored in RAG memories."""
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT DISTINCT COALESCE(embed_model, '') FROM rag_memories"
                ).fetchall()
            return [str(r[0]) for r in rows if r and r[0]]
        except sqlite3.Error:
            return []

    def rag_entries(
        self,
        limit: int = 120,
        kind: Optional[str] = None,
        query: Optional[str] = None,
    ) -> List[dict]:
        """RAG memory rows for the UI (optionally filtered or semantically searched)."""
        if query and query.strip():
            hits = self.semantic_search(query, limit=limit, min_score=0.03)
            if kind:
                hits = [h for h in hits if h.get("kind") == kind]
            return [
                {
                    "id": h.get("id"), "ts": h["ts"],
                    "time": time.strftime("%Y-%m-%d %H:%M", time.localtime(h["ts"] or 0)),
                    "kind": h["kind"], "speaker": h.get("speaker"),
                    "person_id": h.get("person_id"), "text": h["text"],
                    "score": h.get("score"),
                }
                for h in hits
            ]
        try:
            with self._lock:
                if kind:
                    rows = self._conn.execute(
                        "SELECT id, ts, kind, speaker, person_id, text, embed_model, dim "
                        "FROM rag_memories WHERE kind = ? ORDER BY ts DESC LIMIT ?",
                        (kind, limit),
                    ).fetchall()
                else:
                    rows = self._conn.execute(
                        "SELECT id, ts, kind, speaker, person_id, text, embed_model, dim "
                        "FROM rag_memories ORDER BY ts DESC LIMIT ?",
                        (limit,),
                    ).fetchall()
        except sqlite3.Error as e:
            log.warning("Could not list RAG memories: %s", e)
            return []
        return [
            {
                "id": r[0], "ts": r[1],
                "time": time.strftime("%Y-%m-%d %H:%M", time.localtime(r[1] or 0)),
                "kind": r[2], "speaker": r[3], "person_id": r[4], "text": r[5],
                "embed_model": r[6], "dim": r[7],
            }
            for r in rows
        ]

    def reindex_rag_if_needed(
        self,
        force: bool = False,
        batch_size: int = 16,
        stop_event=None,
    ) -> int:
        """Re-embed stored RAG memories after switching embedding backend/model.

        Safe to run in a background thread: vectors are computed outside the
        SQLite lock and rows are updated in small committed batches. Returns
        the number of memories re-embedded.
        """
        if self.rag_count() == 0:
            return 0
        try:
            # Force backend detection and learn the actual model/dim in use.
            self._embedder.embed("__probe__")
            info = self._embedder.info()
            cur_model = info.get("model")
            cur_dim = int(info.get("dim") or 0)
        except Exception as e:  # noqa: BLE001
            log.warning("RAG reindex probe failed: %s", e)
            return 0
        if not cur_model or not cur_dim:
            return 0
        try:
            with self._lock:
                if force:
                    rows = self._conn.execute(
                        "SELECT id, text FROM rag_memories ORDER BY id"
                    ).fetchall()
                else:
                    rows = self._conn.execute(
                        "SELECT id, text FROM rag_memories WHERE embedding IS NULL "
                        "OR embed_model IS NOT ? OR dim IS NOT ? OR length(embedding) != ? "
                        "ORDER BY id",
                        (cur_model, cur_dim, cur_dim * 4),
                    ).fetchall()
        except sqlite3.Error as e:
            log.warning("Could not scan RAG memories for reindex: %s", e)
            return 0
        if not rows:
            return 0
        log.info(
            "Re-indexing %d RAG memories with %s (%dd)",
            len(rows), cur_model, cur_dim,
        )
        migrated = 0
        step = max(1, min(int(batch_size or 16), 64))
        for i in range(0, len(rows), step):
            if stop_event is not None and stop_event.is_set():
                break
            chunk = rows[i:i + step]
            texts = [str(r[1] or "") for r in chunk]
            try:
                vecs = self._embedder.embed_many(texts, batch_size=step)
            except Exception as e:  # noqa: BLE001
                log.warning("RAG reindex batch failed: %s", e)
                break
            info = self._embedder.info()
            cur_model = info.get("model") or cur_model
            cur_dim = int(info.get("dim") or cur_dim)
            if len(vecs) != len(chunk):
                log.warning("RAG reindex batch size mismatch; stopping")
                break
            try:
                with self._lock:
                    for (rid, _text), vec in zip(chunk, vecs):
                        dim_now = len(vec) if hasattr(vec, "__len__") else cur_dim
                        self._conn.execute(
                            "UPDATE rag_memories SET embedding = ?, embed_model = ?, "
                            "dim = ? WHERE id = ?",
                            (to_blob(vec), cur_model, dim_now, rid),
                        )
                    self._conn.commit()
                migrated += len(chunk)
            except sqlite3.Error as e:
                log.warning("Could not update RAG embeddings: %s", e)
                break
        return migrated

    def rag_counts(self) -> dict:
        counts = {"all": 0, "conversation": 0, "fact": 0, "place": 0}
        try:
            with self._lock:
                for kind, n in self._conn.execute(
                    "SELECT kind, COUNT(*) FROM rag_memories GROUP BY kind"
                ).fetchall():
                    if kind in counts:
                        counts[kind] = int(n)
                    counts["all"] += int(n)
        except sqlite3.Error:
            pass
        return counts

    def rag_count(self) -> int:
        try:
            with self._lock:
                return int(
                    self._conn.execute("SELECT COUNT(*) FROM rag_memories").fetchone()[0]
                )
        except sqlite3.Error:
            return 0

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
            ts = time.time()
            with self._lock:
                self._conn.execute(
                    "INSERT INTO places (kind, name, direction, x, y, angle_deg, ts) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(kind, name) DO UPDATE SET "
                    "direction = excluded.direction, x = excluded.x, y = excluded.y, "
                    "angle_deg = excluded.angle_deg, ts = excluded.ts",
                    (kind, name, direction, x, y, angle_deg, ts),
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not remember place: %s", e)
            return
        text = f"{kind}: {name} {direction or ''}".strip()
        self._index_rag(
            "place", text, speaker=kind,
            source_key=f"place:{kind}:{name.lower()}", ts=ts,
        )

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

    @classmethod
    def _fact_key(cls, text: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", cls._fold(text)).strip()

    def add_fact(self, text: str, lang: Optional[str] = None) -> Optional[dict]:
        text = (text or "").strip()[:300]
        if not text:
            return None
        ts = time.time()
        key = self._fact_key(text)
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT id, text, lang FROM facts"
                ).fetchall()
                for rid, existing_text, existing_lang in rows:
                    if key and self._fact_key(existing_text) == key:
                        # Same fact (case/accent/punctuation-insensitive): refresh it.
                        self._conn.execute(
                            "UPDATE facts SET ts = ? WHERE id = ?", (ts, rid)
                        )
                        self._conn.commit()
                        return {
                            "id": rid, "ts": ts, "text": existing_text,
                            "lang": existing_lang or lang,
                        }
                cur = self._conn.execute(
                    "INSERT INTO facts (ts, text, lang) VALUES (?, ?, ?)",
                    (ts, text, lang),
                )
                self._conn.commit()
                rowid = cur.lastrowid
        except sqlite3.Error as e:
            log.warning("Could not store fact: %s", e)
            return None
        self._index_rag(
            "fact", text, speaker="user",
            source_key=f"fact:{rowid}", ts=ts,
        )
        return {"id": rowid, "ts": ts, "text": text, "lang": lang}

    def forget_fact(self, query: str) -> Optional[str]:
        """Delete a remembered fact (and its RAG entry) matching ``query``."""
        key = self._fact_key(query or "")
        if not key:
            return None
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT id, text FROM facts ORDER BY id DESC"
                ).fetchall()
                target = None
                for rid, text in rows:
                    if self._fact_key(text) == key:
                        target = (rid, text)
                        break
                if target is None:
                    for rid, text in rows:
                        fkey = self._fact_key(text)
                        if key in fkey or fkey in key:
                            target = (rid, text)
                            break
                if target is None:
                    return None
                rid, text = target
                self._conn.execute("DELETE FROM facts WHERE id = ?", (rid,))
                self._conn.execute(
                    "DELETE FROM rag_memories WHERE source_key = ?", (f"fact:{rid}",)
                )
                self._conn.commit()
                return text
        except sqlite3.Error as e:
            log.warning("Could not forget fact: %s", e)
            return None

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
    # Best-friend stats & reminders
    # ------------------------------------------------------------------

    def relationship_stats(self) -> dict:
        """Summary of the friendship: days together, chats, facts, places."""
        now = time.time()
        try:
            with self._lock:
                first_row = self._conn.execute(
                    "SELECT MIN(ts) FROM interactions WHERE kind IN (?, ?)",
                    (KIND_USER, KIND_COZMO),
                ).fetchone()
                first_ts = first_row[0] if first_row else None
                user_msgs = int(self._conn.execute(
                    "SELECT COUNT(*) FROM interactions WHERE kind = ?", (KIND_USER,)
                ).fetchone()[0])
                cozmo_msgs = int(self._conn.execute(
                    "SELECT COUNT(*) FROM interactions WHERE kind = ?", (KIND_COZMO,)
                ).fetchone()[0])
                last_row = self._conn.execute(
                    "SELECT MAX(ts) FROM interactions WHERE kind IN (?, ?)",
                    (KIND_USER, KIND_COZMO),
                ).fetchone()
                last_ts = last_row[0] if last_row else None
                facts_n = int(self._conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0])
                places_n = int(self._conn.execute("SELECT COUNT(*) FROM places").fetchone()[0])
                people_n = int(self._conn.execute("SELECT COUNT(*) FROM persons").fetchone()[0])
                pending_n = int(self._conn.execute(
                    "SELECT COUNT(*) FROM reminders WHERE fired = 0"
                ).fetchone()[0])
                topic_row = self._conn.execute(
                    "SELECT last_topic FROM persons "
                    "WHERE last_topic IS NOT NULL AND TRIM(last_topic) != '' "
                    "ORDER BY COALESCE(last_seen, created) DESC LIMIT 1"
                ).fetchone()
                last_topic = topic_row[0] if topic_row else None
                if not last_topic:
                    msg_row = self._conn.execute(
                        "SELECT text FROM interactions WHERE kind = ? "
                        "ORDER BY id DESC LIMIT 1",
                        (KIND_USER,),
                    ).fetchone()
                    if msg_row and msg_row[0]:
                        last_topic = str(msg_row[0]).strip()[:80]
        except sqlite3.Error as e:
            log.warning("Could not compute relationship stats: %s", e)
            first_ts = last_ts = last_topic = None
            user_msgs = cozmo_msgs = facts_n = places_n = people_n = pending_n = 0
        days = max(1, int((now - float(first_ts)) // 86400) + 1) if first_ts else 1
        hours_since = (
            round(max(0.0, now - float(last_ts)) / 3600.0, 1) if last_ts else None
        )
        return {
            "days_together": days,
            "user_messages": user_msgs,
            "cozmo_messages": cozmo_msgs,
            "facts": facts_n,
            "places": places_n,
            "people": people_n,
            "pending_reminders": pending_n,
            "last_topic": last_topic,
            "hours_since_last": hours_since,
            "first_ts": first_ts,
            "last_ts": last_ts,
        }

    def add_reminder(
        self, text: str, due_ts: float, lang: Optional[str] = None
    ) -> Optional[dict]:
        text = (text or "").strip()[:300]
        if not text:
            return None
        now = time.time()
        try:
            with self._lock:
                cur = self._conn.execute(
                    "INSERT INTO reminders (ts, due_ts, text, lang) VALUES (?, ?, ?, ?)",
                    (now, float(due_ts), text, lang),
                )
                self._conn.commit()
                rid = cur.lastrowid
        except sqlite3.Error as e:
            log.warning("Could not save reminder: %s", e)
            return None
        return {"id": rid, "ts": now, "due_ts": float(due_ts), "text": text, "lang": lang}

    def due_reminders(self, now: Optional[float] = None) -> List[dict]:
        now = time.time() if now is None else float(now)
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT id, ts, due_ts, text, lang FROM reminders "
                    "WHERE fired = 0 AND due_ts <= ? ORDER BY due_ts ASC LIMIT 20",
                    (now,),
                ).fetchall()
        except sqlite3.Error as e:
            log.warning("Could not read due reminders: %s", e)
            return []
        return [
            {"id": r[0], "ts": r[1], "due_ts": r[2], "text": r[3], "lang": r[4]}
            for r in rows
        ]

    def mark_reminder_fired(self, reminder_id: int) -> None:
        try:
            with self._lock:
                self._conn.execute(
                    "UPDATE reminders SET fired = 1 WHERE id = ?", (int(reminder_id),)
                )
                self._conn.commit()
        except sqlite3.Error as e:
            log.warning("Could not mark reminder fired: %s", e)

    def pending_reminders(self, limit: int = 20) -> List[dict]:
        try:
            with self._lock:
                rows = self._conn.execute(
                    "SELECT id, ts, due_ts, text, lang FROM reminders "
                    "WHERE fired = 0 ORDER BY due_ts ASC LIMIT ?",
                    (int(limit),),
                ).fetchall()
        except sqlite3.Error as e:
            log.warning("Could not list reminders: %s", e)
            return []
        return [
            {"id": r[0], "ts": r[1], "due_ts": r[2], "text": r[3], "lang": r[4]}
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Game stats (blackjack, challenges) — isolated in twin sessions too
    # ------------------------------------------------------------------

    def get_game_state(self, game: str) -> dict:
        try:
            with self._lock:
                row = self._conn.execute(
                    "SELECT data FROM game_stats WHERE game = ?", (str(game),)
                ).fetchone()
            if not row:
                return {}
            data = json.loads(row[0] or "{}")
            return data if isinstance(data, dict) else {}
        except (sqlite3.Error, ValueError, TypeError) as e:
            log.warning("Could not load game state %s: %s", game, e)
            return {}

    def save_game_state(self, game: str, data: dict) -> None:
        try:
            payload = json.dumps(data or {}, ensure_ascii=False)
            with self._lock:
                self._conn.execute(
                    "INSERT INTO game_stats (game, data, updated) VALUES (?, ?, ?) "
                    "ON CONFLICT(game) DO UPDATE SET data = excluded.data, updated = excluded.updated",
                    (str(game), payload, time.time()),
                )
                self._conn.commit()
        except (sqlite3.Error, TypeError, ValueError) as e:
            log.warning("Could not save game state %s: %s", game, e)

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
            self._conn.execute("DELETE FROM reminders")
            self._conn.execute("DELETE FROM rag_memories")
            self._conn.execute("DELETE FROM game_stats")
            self._conn.commit()

    def close(self) -> None:
        try:
            with self._lock:
                self._conn.close()
        except sqlite3.Error:
            pass


def backup_database(src_path, dest_path) -> None:
    """Copy one SQLite database file over another using SQLite's backup API."""
    src = Path(src_path)
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(str(src))
    dst_conn = sqlite3.connect(str(dest))
    try:
        src_conn.backup(dst_conn)
    finally:
        src_conn.close()
        dst_conn.close()
