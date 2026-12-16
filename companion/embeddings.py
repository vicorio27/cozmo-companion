"""Local text embeddings for semantic RAG (no GPU, no heavy downloads).

Two backends, picked automatically:

1. **Ollama embedding model** when available/configured: any model whose name
   looks like an embedding model (``bge-m3``, ``nomic-embed-text``,
   ``multilingual-e5-small``…) installed in Ollama, or set explicitly with
   ``COZMO_EMBED_MODEL`` (e.g. ``ollama pull nomic-embed-text`` then
   ``COZMO_EMBED_MODEL=nomic-embed-text``).
2. **Offline local embedder** fallback: token + bilingual concept + character
   n-gram vectors hashed into a fixed 384-dim space with L2 normalisation.
   Zero setup, works offline, captures lexical/morphological similarity
   (perro/perrito, café/cafeteria) and cross-language common concepts
   (perro/dog, taza/cup, café/coffee) so retrieval works without downloads.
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
HASH_MODEL = f"local-hash-concept-{HASH_DIM}"
_EMBED_NAME_HINTS = (
    "embed", "bge", "e5", "nomic", "minilm", "snowflake", "jina", "gte",
)

_HASH_STOPWORDS = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "al",
    "a", "en", "con", "sin", "por", "para", "que", "y", "o", "es", "son",
    "se", "su", "sus", "mi", "mis", "tu", "tus", "me", "te", "lo", "le",
    "nos", "ya", "muy", "mas", "pero", "como", "cuando", "donde", "porque",
    "este", "esta", "esto", "ese", "esa", "eso", "hay", "ser", "estar",
    "the", "a", "an", "of", "to", "in", "on", "at", "for", "and", "or",
    "is", "are", "was", "were", "be", "with", "without", "that", "this",
    "these", "those", "it", "its", "my", "your", "his", "her", "our",
    "their", "me", "you", "we", "they", "i", "he", "she", "do", "does",
    "did", "have", "has", "had", "there", "here", "what", "which", "who",
}

# Compact bilingual concept map for the offline embedding fallback: brings
# Spanish/English synonyms and common household/personal topics into the same
# vector space without downloading a neural embedding model.
_CONCEPT_MAP = {
    "perro": "pet_dog", "perrito": "pet_dog", "perros": "pet_dog",
    "dog": "pet_dog", "dogs": "pet_dog", "puppy": "pet_dog",
    "gato": "pet_cat", "gatito": "pet_cat", "gatos": "pet_cat",
    "cat": "pet_cat", "cats": "pet_cat", "kitten": "pet_cat",
    "mascota": "pet", "pet": "pet", "animal": "pet", "animales": "pet",
    "taza": "cup", "tazas": "cup", "cup": "cup", "mug": "cup",
    "vaso": "glass", "vasos": "glass", "glass": "glass", "copa": "glass",
    "botella": "bottle", "botellas": "bottle", "bottle": "bottle",
    "plato": "plate", "platos": "plate", "plate": "plate",
    "comida": "food", "comer": "food", "food": "food", "eat": "food",
    "almuerzo": "food", "cena": "food", "desayuno": "food", "lunch": "food",
    "dinner": "food", "breakfast": "food",
    "cafe": "coffee", "coffee": "coffee",
    "te": "tea", "tea": "tea",
    "agua": "water", "water": "water",
    "leche": "milk", "milk": "milk",
    "pan": "bread", "bread": "bread",
    "fruta": "fruit", "fruit": "fruit", "manzana": "fruit", "apple": "fruit",
    "naranja": "fruit", "orange": "fruit", "platano": "fruit", "banana": "fruit",
    "pizza": "pizza", "pasta": "pasta",
    "dulce": "dessert", "sweet": "dessert", "postre": "dessert",
    "dessert": "dessert", "pastel": "dessert", "cake": "dessert",
    "coche": "car", "coches": "car", "car": "car", "auto": "car",
    "carro": "car", "moto": "vehicle", "motorcycle": "vehicle",
    "bici": "vehicle", "bicicleta": "vehicle", "bicycle": "vehicle",
    "bike": "vehicle", "bus": "vehicle", "tren": "vehicle", "train": "vehicle",
    "casa": "home", "hogar": "home", "home": "home", "house": "home",
    "habitacion": "room", "cuarto": "room", "room": "room",
    "cocina": "kitchen", "kitchen": "kitchen",
    "bano": "bathroom", "bathroom": "bathroom",
    "cama": "bed", "bed": "bed", "dormir": "sleep", "sleep": "sleep",
    "sueno": "sleep", "dream": "sleep",
    "sofa": "sofa", "couch": "sofa", "sillon": "sofa",
    "silla": "chair", "sillas": "chair", "chair": "chair",
    "mesa": "table", "table": "table", "escritorio": "table", "desk": "table",
    "tele": "tv", "television": "tv", "tv": "tv",
    "movil": "phone", "telefono": "phone", "cellphone": "phone",
    "phone": "phone", "smartphone": "phone",
    "portatil": "laptop", "ordenador": "laptop", "computadora": "laptop",
    "computer": "laptop", "laptop": "laptop", "pc": "laptop",
    "teclado": "computer_part", "keyboard": "computer_part",
    "raton": "computer_part", "mouse": "computer_part",
    "libro": "book", "libros": "book", "book": "book",
    "leer": "read", "read": "read", "lectura": "read", "reading": "read",
    "cuaderno": "notebook", "notebook": "notebook",
    "musica": "music", "music": "music", "cancion": "music",
    "song": "music", "cantar": "sing", "sing": "sing", "song": "music",
    "pelicula": "movie", "movie": "movie", "film": "movie", "cine": "movie",
    "juego": "play", "game": "play", "jugar": "play", "play": "play",
    "juguete": "toy", "toy": "toy", "toy": "toy",
    "deporte": "sport", "sport": "sport", "futbol": "sport",
    "soccer": "sport", "baloncesto": "sport", "basketball": "sport",
    "parque": "park", "park": "park",
    "calle": "street", "street": "street",
    "tienda": "store", "shop": "store", "store": "store",
    "trabajo": "work", "trabajar": "work", "work": "work", "job": "work",
    "empleo": "work", "oficina": "work", "office": "work",
    "estudio": "school", "estudiar": "school", "study": "school",
    "universidad": "school", "college": "school", "school": "school",
    "medico": "health", "doctor": "health", "hospital": "health",
    "salud": "health", "health": "health",
    "familia": "family", "family": "family", "madre": "family",
    "mother": "family", "padre": "family", "father": "family",
    "hermano": "family", "brother": "family", "hermana": "family",
    "sister": "family", "hijo": "family", "hija": "family", "son": "family",
    "daughter": "family",
    "amigo": "friend", "amiga": "friend", "friend": "friend",
    "novio": "partner", "novia": "partner", "partner": "partner",
    "pareja": "partner", "boyfriend": "partner", "girlfriend": "partner",
    "cumpleanos": "celebration", "birthday": "celebration",
    "fiesta": "celebration", "party": "celebration",
    "navidad": "holiday", "christmas": "holiday", "vacaciones": "holiday",
    "holiday": "holiday",
    "manana": "morning", "morning": "morning",
    "tarde": "afternoon", "afternoon": "afternoon",
    "noche": "night", "night": "night", "evening": "night",
    "hoy": "day", "today": "day", "ayer": "day", "yesterday": "day",
    "lluvia": "rain", "llover": "rain", "rain": "rain",
    "sol": "sun", "sun": "sun", "soleado": "sun", "sunny": "sun",
    "frio": "cold", "cold": "cold", "calor": "hot", "hot": "hot",
    "ropa": "clothes", "clothes": "clothes", "camiseta": "clothes",
    "shirt": "clothes", "pantalon": "clothes", "pants": "clothes",
    "zapato": "clothes", "shoe": "clothes",
    "color": "color", "colores": "color",
    "gustar": "preference", "gusta": "preference", "encantar": "preference",
    "encanta": "preference", "favorito": "preference", "favorite": "preference",
    "like": "preference", "love": "preference",
    "nombre": "name", "llamar": "name", "llamo": "name", "called": "name",
    "name": "name",
    "recuerdo": "memory", "recordar": "memory", "remember": "memory",
    "memoria": "memory", "memory": "memory",
    "buscar": "search", "encontrar": "search", "find": "search",
    "search": "search",
    "ver": "look", "mirar": "look", "see": "look", "look": "look",
    "feliz": "happy", "happy": "happy", "alegre": "happy",
    "triste": "sad", "sad": "sad",
    "enfadado": "angry", "enojado": "angry", "angry": "angry",
    "cansado": "tired", "tired": "tired",
    "gracioso": "funny", "funny": "funny", "chiste": "funny", "joke": "funny",
}


def _fold(text: str) -> str:
    raw = unicodedata.normalize("NFKD", (text or "").lower())
    raw = "".join(ch for ch in raw if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", raw)).strip()


def _concept_of(token: str) -> Optional[str]:
    if token in _CONCEPT_MAP:
        return _CONCEPT_MAP[token]
    # Light plural/diminutive stemming for unknown inflections.
    for suffix in ("itos", "itas", "illo", "illa", "illos", "illas", "es", "s"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix):
            stem = token[: -len(suffix)]
            if stem in _CONCEPT_MAP:
                return _CONCEPT_MAP[stem]
    return None


def hash_embed(text: str, dim: int = HASH_DIM):
    """Deterministic offline vector: word/char n-grams + bilingual concepts."""
    if not HAS_NUMPY:
        return []
    vec = np.zeros(dim, dtype=np.float32)
    folded = _fold(text)
    if not folded:
        return vec
    tokens = [t for t in folded.split() if t not in _HASH_STOPWORDS]
    if not tokens:
        tokens = folded.split()
    features: List[tuple] = []
    for tok in tokens:
        features.append((f"w:{tok}", 1.0))
        concept = _concept_of(tok)
        if concept:
            features.append((f"c:{concept}", 1.8))
    filtered = " ".join(tokens)
    joined = " " + filtered + " "
    for n in (3, 4):
        for i in range(0, max(0, len(joined) - n + 1)):
            gram = joined[i:i + n]
            if gram.strip():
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
        if ollama_url is None:
            ollama_url = (
                os.environ.get("COZMO_EMBED_URL")
                or "http://localhost:11434"
            )
        # An explicit empty string disables Ollama auto-detection (tests /
        # offline setups) and forces the local offline embedding.
        self.ollama_url = str(ollama_url).rstrip("/")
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
        self.model = HASH_MODEL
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
        if self._force_hash or self._ollama_failed or not self.ollama_url:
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
        payload = json.dumps({"model": model, "input": text, "keep_alive": "30m"}).encode("utf-8")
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
        payload = json.dumps({"model": model, "prompt": text, "keep_alive": "30m"}).encode("utf-8")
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
        if self.ollama_url and self._ollama_model and not self._ollama_failed:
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
        self.model = HASH_MODEL
        self.dim = HASH_DIM
        return hash_embed(text, HASH_DIM).tolist()

    def _hash_vecs(self, texts: List[str]) -> List[list]:
        self.backend = "hash"
        self.model = HASH_MODEL
        self.dim = HASH_DIM
        return [hash_embed(t, HASH_DIM).tolist() for t in texts]

    def embed_many(self, texts: List[str], batch_size: int = 16) -> List[list]:
        """Embed several texts, batching Ollama /api/embed when available."""
        texts = list(texts or [])
        if not texts:
            return []
        if not HAS_NUMPY:
            return [[] for _ in texts]
        self._detect()
        if self.ollama_url and self._ollama_model and not self._ollama_failed:
            out: List[list] = []
            try:
                for start in range(0, len(texts), max(1, batch_size)):
                    chunk = texts[start:start + max(1, batch_size)]
                    payload = json.dumps({
                        "model": self._ollama_model, "input": chunk, "keep_alive": "30m",
                    }).encode("utf-8")
                    req = urllib.request.Request(
                        self.ollama_url + "/api/embed",
                        data=payload,
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    try:
                        with urllib.request.urlopen(req, timeout=120) as resp:
                            data = json.loads(resp.read().decode("utf-8"))
                        arr = data.get("embeddings") or []
                        if len(arr) != len(chunk):
                            raise RuntimeError("unexpected embeddings count")
                        out.extend(normalize_vec(v) for v in arr)
                    except urllib.error.HTTPError as e:
                        if e.code != 404:
                            raise
                        out.extend(
                            self._embed_ollama(t, self._ollama_model) for t in chunk
                        )
                if len(out) == len(texts) and out and out[0]:
                    self.backend = "ollama"
                    self.model = self._ollama_model
                    self.dim = len(out[0])
                    return out
            except Exception as e:  # noqa: BLE001
                log.warning(
                    "Embedding model %s failed (%s); falling back to offline hashing",
                    self._ollama_model, e,
                )
                self._ollama_failed = True
                self._ollama_model = None
        return self._hash_vecs(texts)
