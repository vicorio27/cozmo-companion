"""Local text embeddings for semantic RAG (no GPU, no heavy downloads).

Two backends, picked automatically:

1. **Ollama embedding model** when available/configured: any model whose name
   looks like an embedding model (``bge-m3``, ``nomic-embed-text``,
   ``multilingual-e5-small``…) installed in Ollama, or set explicitly with
   ``COZMO_EMBED_MODEL`` (e.g. ``ollama pull nomic-embed-text`` then
   ``COZMO_EMBED_MODEL=nomic-embed-text``).
2. **Offline hashing embedder** fallback: token + character n-gram vectors
   hashed into a fixed 384-dim space with L2 normalisation. Zero setup, works
   offline, captures lexical/morphological similarity (perro/perrito, café/
   cafeteria) so retrieval already works without downloading anything.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import unicodedata
import urllib.error
import urllib.request
from typing import List, Optional

log = logging.getLogger("companion.embeddings")

try:
    import numpy as np

    HAS_NUMPY = True
except ImportError:  # pragma: no cover - numpy ships with opencv in practice
    np = None  # type: ignore
    HAS_NUMPY = False

HASH_DIM = 384
_EMBED_NAME_HINTS = (
    "embed", "bge", "e5", "nomic", "minilm", "snowflake", "jina", "gte",
)


def _fold(text: str) -> str:
    raw = unicodedata.normalize("NFKD", (text or "").lower())
    raw = "".join(ch for ch in raw if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", raw)).strip()


def hash_embed(text: str, dim: int = HASH_DIM):
    """Deterministic offline vector from word + character n-grams."""
    if not HAS_NUMPY:
        return []
    vec = np.zeros(dim, dtype=np.float32)
    folded = _fold(text)
    if not folded:
        return vec
    tokens = folded.split()
    features: List[tuple] = []
    for tok in tokens:
        features.append((f"w:{tok}", 1.0))
    joined = " " + folded + " "
    for n in (3, 4):
        for i in range(0, max(0, len(joined) - n + 1)):
            gram = joined[i:i + n]
            if " " in gram.strip() or gram.strip():
                features.append((f"g{n}:{gram}", 0.35 if n == 3 else 0.25))
    # Word bigrams give a tiny phrase-similarity boost ("mi perro" vs "el perro").
    for a, b in zip(tokens, tokens[1:]):
        features.append((f"b:{a}_{b}", 0.6))
    for feat, weight in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if digest[4] & 1 else -1.0
        vec[idx] += sign * float(weight)
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec


def normalize_vec(vec) -> List[float]:
    if not HAS_NUMPY:
        return []
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0:
        arr = arr / norm
    return arr.tolist()


def to_blob(vec) -> bytes:
    if not HAS_NUMPY or vec is None:
        return b""
    return np.asarray(vec, dtype=np.float32).tobytes()


def from_blob(blob: bytes, dim: int):
    if not HAS_NUMPY or not blob or not dim:
        return None
    try:
        arr = np.frombuffer(blob, dtype=np.float32)
        if int(arr.shape[0]) != int(dim):
            return None
        return arr
    except Exception:  # noqa: BLE001
        return None


def cosine(a, b) -> float:
    if not HAS_NUMPY or a is None or b is None:
        return 0.0
    try:
        va = np.asarray(a, dtype=np.float32)
        vb = np.asarray(b, dtype=np.float32)
        if va.shape != vb.shape or va.size == 0:
            return 0.0
        na = float(np.linalg.norm(va))
        nb = float(np.linalg.norm(vb))
        if na <= 0 or nb <= 0:
            return 0.0
        return float(np.dot(va, vb) / (na * nb))
    except Exception:  # noqa: BLE001
        return 0.0


class Embedder:
    """Embedding provider with Ollama auto-detection and offline fallback."""

    def __init__(self, ollama_url: Optional[str] = None, model: Optional[str] = None) -> None:
        self.ollama_url = (
            ollama_url
            or os.environ.get("COZMO_EMBED_URL")
            or "http://localhost:11434"
        ).rstrip("/")
        env_model = model or os.environ.get("COZMO_EMBED_MODEL") or ""
        env_model = env_model.strip()
        self._force_hash = env_model.lower() in ("off", "none", "hash", "local")
        self._explicit_model = (
            None
            if not env_model or env_model.lower() in ("auto", "off", "none", "hash", "local")
            else env_model
        )
        self._ollama_model: Optional[str] = None
        self._detected = False
        self._ollama_failed = False
        self.backend = "hash"
        self.model = f"local-hash-{HASH_DIM}"
        self.dim = HASH_DIM

    def info(self) -> dict:
        return {"backend": self.backend, "model": self.model, "dim": self.dim}

    def probe(self) -> bool:
        """True when an Ollama embedding model is configured/detected."""
        self._detect()
        return bool(self._ollama_model) and not self._ollama_failed

    def _detect(self) -> None:
        if self._detected:
            return
        self._detected = True
        if self._force_hash or self._ollama_failed:
            return
        if self._explicit_model:
            self._ollama_model = self._explicit_model
            return
        try:
            with urllib.request.urlopen(self.ollama_url + "/api/tags", timeout=0.35) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            names = [str(m.get("name") or "") for m in data.get("models", [])]
            for name in names:
                low = name.lower()
                if any(hint in low for hint in _EMBED_NAME_HINTS):
                    self._ollama_model = name
                    break
        except Exception:  # noqa: BLE001 - Ollama optional
            pass

    def _embed_ollama(self, text: str, model: str):
        payload = json.dumps({"model": model, "input": text}).encode("utf-8")
        req = urllib.request.Request(
            self.ollama_url + "/api/embed",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            arr = data.get("embeddings")
            if arr:
                return normalize_vec(arr[0])
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
        # Older Ollama builds expose /api/embeddings with a single prompt.
        payload = json.dumps({"model": model, "prompt": text}).encode("utf-8")
        req = urllib.request.Request(
            self.ollama_url + "/api/embeddings",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return normalize_vec(data.get("embedding") or [])

    def embed(self, text: str):
        if not HAS_NUMPY:
            return []
        self._detect()
        if self._ollama_model and not self._ollama_failed:
            try:
                vec = self._embed_ollama(text, self._ollama_model)
                if vec:
                    self.backend = "ollama"
                    self.model = self._ollama_model
                    self.dim = len(vec)
                    return vec
            except Exception as e:  # noqa: BLE001
                log.warning(
                    "Embedding model %s failed (%s); falling back to offline hashing",
                    self._ollama_model, e,
                )
                self._ollama_failed = True
                self._ollama_model = None
        self.backend = "hash"
        self.model = f"local-hash-{HASH_DIM}"
        self.dim = HASH_DIM
        return hash_embed(text, HASH_DIM).tolist()
