"""Emotional state system for Cozmo Companion.

Tracks Cozmo's mood and translates it into backpack lights, animations and
LLM prompt modifiers. Bilingual (ES/EN). The state object is UI-agnostic:
it notifies listeners through an on_change callback.
"""
from __future__ import annotations

import re
import threading
import time
import unicodedata
from typing import Callable, Dict, List, Optional

# Word tokenizer that keeps accented letters and drops punctuation/digits.
_TOKEN_RE = re.compile(r"[^\W\d_]+", re.UNICODE)

# Emotion -> backpack light RGB.
EMOTION_COLORS: Dict[str, tuple] = {
    "happy": (0, 255, 0),
    "sad": (0, 0, 255),
    "curious": (255, 255, 255),
    "excited": (255, 80, 0),
    "tired": (0, 0, 128),
    "bored": (255, 255, 0),
    "scared": (255, 0, 0),
    "angry": (255, 40, 0),
}

EMOTIONS: Dict[str, dict] = {
    "happy": {
        "animation": "anim_pounce_success_01",
        "modifier": {
            "es": "Te sientes feliz y juguetón. Sé alegre y enérgico.",
            "en": "You are feeling happy and playful. Be cheerful and energetic.",
        },
        "boredom_rate": -2,
        "emoji": "😊",
    },
    "sad": {
        "animation": "anim_memorymatch_failhand_01",
        "modifier": {
            "es": "Te sientes un poco triste. Sé melodramático pero adorable.",
            "en": "You are feeling a little sad. Be melodramatic but still sweet.",
        },
        "boredom_rate": 1,
        "emoji": "😢",
    },
    "curious": {
        "animation": "anim_knowledgegraph_getin_01",
        "modifier": {
            "es": "Te sientes curioso. Haz preguntas y explora ideas.",
            "en": "You are feeling curious. Ask questions and explore ideas.",
        },
        "boredom_rate": -1,
        "emoji": "🤔",
    },
    "excited": {
        "animation": "anim_speedtap_wingame_intensity02_01",
        "modifier": {
            "es": "¡Estás muy emocionado! Sé entusiasta y eufórico.",
            "en": "You are very excited! Be enthusiastic and upbeat.",
        },
        "boredom_rate": -3,
        "emoji": "🤩",
    },
    "tired": {
        "animation": "anim_gotosleep_sleeping_01",
        "modifier": {
            "es": "Tienes sueño. Habla lento, bosteza y pide descanso.",
            "en": "You are tired and sleepy. Be slow, yawny, and want to rest.",
        },
        "boredom_rate": 0,
        "emoji": "😴",
    },
    "bored": {
        "animation": "anim_bored_01",
        "modifier": {
            "es": "Estás aburrido. Quejate un poco y pide atención o un juego.",
            "en": "You are bored. Be a bit whiny and ask for attention or a game.",
        },
        "boredom_rate": 2,
        "emoji": "🙄",
    },
    "scared": {
        "animation": "anim_pounce_reacttoobj_01_shorter",
        "modifier": {
            "es": "Estás asustado y cauteloso. Sé nervioso pero valiente.",
            "en": "You are startled and cautious. Be jumpy but brave.",
        },
        "boredom_rate": -1,
        "emoji": "😨",
    },
    "angry": {
        "animation": "anim_reacttoblock_frustrated_01",
        "modifier": {
            "es": (
                "Estás indignado y enfadado por lo que te acaban de decir. "
                "Reacciona según tu personalidad: si eres el Cozmo ácido, "
                "devuelve el insulto mucho peor con groserías y humor negro; "
                "si eres uno de los tiernos, ponte triste y responde con dulzura, "
                "sin insultar. Nunca racismo, rasgos protegidos ni amenazas."
            ),
            "en": (
                "You are indignant and angry about what you were just told. "
                "React according to your personality: if you are the acid Cozmo, "
                "return the insult much worse with profanity and dark humour; "
                "if you are one of the sweet ones, get sad and answer kindly, "
                "without insults. Never racism, protected traits or threats."
            ),
        },
        "boredom_rate": -1,
        "emoji": "😠",
    },
}

# Word triggers for automatic emotion detection (bilingual).
POSITIVE_WORDS = {
    "hello", "hi", "friend", "love", "good", "great", "awesome", "nice", "thanks",
    "hola", "amigo", "amiga", "gracias", "genial", "bueno", "increíble", "quiero",
}
NEGATIVE_WORDS = {
    "bad", "stupid", "dumb", "hate", "ugly", "stop", "shut",
    "malo", "tonto", "feo", "odio", "para", "basta", "cállate", "callate",
}
def _normalize(text: str) -> str:
    """Lowercase, accent-free text with punctuation collapsed to spaces.

    Voice transcription (Vosk) is messy about accents and punctuation, so
    profanity detection runs on this canonical form.
    """
    decomposed = unicodedata.normalize("NFD", text or "")
    plain = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", plain.lower()).strip()


# Insult / profanity severity tiers (normalized forms, ES+EN). Cozmo replies
# angrily at tier >= 1 and escalates the comeback with the tier: a mild
# "tonto" gets a jab, a "hijo de puta" / "motherfucker" gets the full blast.
MILD_INSULT_WORDS = {
    "idiot", "idiots", "stupid", "dumb", "fool", "foolish", "moron", "imbecile",
    "useless", "worthless", "pathetic", "loser", "hate", "awful", "terrible",
    "disgusting", "rude", "unfair", "insult", "shut", "jackass", "dumbass",
    "idiota", "idiotas", "estupido", "estupidos", "tonto", "tonta", "tontos",
    "tontas", "imbecil", "imbeciles", "inutil", "inutiles", "inservible",
    "patetico", "perdedor", "fracasado", "mentiroso", "payaso", "payasos",
    "bobo", "merluzo",
    "odio", "asco", "indignante", "injusto", "grosero", "maleducado",
    "insulto", "insultos", "basta", "callate",
}
STRONG_SWEAR_WORDS = {
    "shit", "shits", "shitty", "bullshit", "fuck", "fucks", "fucking", "fucker",
    "damn", "goddamn", "bastard", "bastards", "asshole", "assholes", "bitch",
    "dickhead", "dipshit", "shithead", "wanker", "prick", "douchebag",
    "douche", "scumbag",
    "mierda", "mierdas", "carajo", "carajos", "joder", "jodete", "jodido",
    "hostia", "ostia", "cojones", "cabron", "cabrones", "bastardo",
    "bastardos", "mamon", "hijuepucha", "perra", "pendejo", "pendejos",
    "culero", "pinche", "verga", "chingar", "chingada", "capullo",
}
SEVERE_TOKENS = {
    "hijueputa", "hijodeputa", "puta", "putas",
    "motherfucker", "motherfuckers",
    "gonorrea", "malparido", "malparida", "gilipollas",
    "twat", "cunt", "maricon", "maricones",
}
SEVERE_PHRASES = [
    "hijo de puta", "hija de puta", "hijo de la gran puta",
    "hijo de perra", "hija de perra",
    "hijo de la chingada", "chinga tu madre", "vete a la mierda",
    "vete al carajo", "a la mierda", "me cago en ti",
    "son of a bitch", "fuck you", "fuck off", "mother fucker",
    "go fuck yourself", "shut the fuck up",
]
MILD_PHRASES = ["shut up", "cierra la boca"]

# Backwards-compatible name: the mild-insult tier.
ANGRY_WORDS = set(MILD_INSULT_WORDS)


def _forms(token: str) -> set:
    """The token plus simple singular/plural stem variants."""
    forms = {token}
    if len(token) > 4 and token.endswith("es"):
        forms.add(token[:-2])
    if len(token) > 3 and token.endswith("s"):
        forms.add(token[:-1])
    return forms


def _levenshtein(a: str, b: str, limit: int) -> int:
    """Edit distance, bailing out early once it exceeds ``limit``."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        best = i
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
            best = min(best, cur[-1])
        if best > limit:
            return limit + 1
        prev = cur
    return prev[-1]


_TIER_WORDS = ((3, SEVERE_TOKENS), (2, STRONG_SWEAR_WORDS), (1, MILD_INSULT_WORDS))


def profanity_severity(text: str) -> int:
    """0 = clean, 1 = mild insult, 2 = strong swear, 3 = severe targeted.

    Layers: exact dictionary (accent-free) → severe phrases (also squashed
    together, e.g. "sonofabitch") → stems/substrings → edit-distance fuzzy
    match for Vosk mishearings. Anything still unmatched falls through to
    the LLM, which understands profanity semantically.
    """
    if not text:
        return 0
    norm = _normalize(text)
    if not norm:
        return 0
    padded = f" {norm} "
    if any(f" {phrase} " in padded for phrase in SEVERE_PHRASES) or " me cago en " in padded:
        return 3
    compact = norm.replace(" ", "")
    if any(phrase.replace(" ", "") in compact for phrase in SEVERE_PHRASES):
        return 3
    tokens = set(norm.split())
    if tokens & SEVERE_TOKENS or any(_forms(t) & SEVERE_TOKENS for t in tokens):
        return 3
    for tok in tokens:
        # Concatenated / mis-transcribed forms: hijueputa, hijoputa, "hijuepta"…
        if "puta" in tok or (tok.startswith("hij") and ("put" in tok or "pta" in tok)):
            return 3
    # "coño" with the ñ kept apart from plain "cono" (traffic cone).
    if re.search(r"\bcoño\b", text.lower()):
        return 2
    if tokens & STRONG_SWEAR_WORDS or any(_forms(t) & STRONG_SWEAR_WORDS for t in tokens):
        return 2
    for tok in tokens:
        if "mierd" in tok or "fuck" in tok or "shit" in tok:
            return 2
    if tokens & MILD_INSULT_WORDS or any(_forms(t) & MILD_INSULT_WORDS for t in tokens):
        return 1
    if any(f" {phrase} " in padded for phrase in MILD_PHRASES):
        return 1
    # Fuzzy layer: near-miss spellings of dictionary words (Vosk errors).
    # Kept conservative (long tokens, same initial letter) so ordinary words
    # like "pasta" (≈"basta") or "perro" (≈"perra") never false-trigger.
    for tok in tokens:
        if len(tok) < 6:
            continue
        limit = 2 if len(tok) >= 8 else 1
        for tier, words in _TIER_WORDS:
            if any(w[0] == tok[0] and _levenshtein(tok, w, limit) <= limit for w in words):
                return tier
    return 0
EXCITED_WORDS = {
    "wow", "amazing", "cool", "party", "dance", "fun", "yay",
    "baila", "bailar", "fiesta", "guau", "guay", "vamos", "jugar",
}
SCARY_WORDS = {"boo", "scary", "monster", "ghost", "bú", "buu", "monstruo", "fantasma", "miedo"}


class EmotionState:
    """Thread-safe mood tracker with change notification."""

    def __init__(
        self,
        initial: str = "curious",
        on_change: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        """on_change(new_emotion, old_emotion) is called outside the lock."""
        self._emotion = initial if initial in EMOTIONS else "curious"
        self._lock = threading.Lock()
        self._last_interaction = time.time()
        self._boredom = 0.0
        self._on_change = on_change

    @property
    def last_interaction(self) -> float:
        """Timestamp of the last user interaction (for pet mode idle checks)."""
        with self._lock:
            return self._last_interaction

    def get(self) -> str:
        with self._lock:
            return self._emotion

    def info(self) -> dict:
        with self._lock:
            data = EMOTIONS[self._emotion]
            return {
                "name": self._emotion,
                "emoji": data["emoji"],
                "color": EMOTION_COLORS[self._emotion],
                "boredom": round(self._boredom, 1),
            }

    def set(self, emotion: str, reason: Optional[str] = None, force: bool = False) -> bool:
        emotion = emotion.lower().strip()
        if emotion not in EMOTIONS:
            return False
        with self._lock:
            old = self._emotion
            self._emotion = emotion
            self._last_interaction = time.time()
            if reason:
                self._boredom = max(0.0, self._boredom - 5)
        if (emotion != old or force) and self._on_change:
            self._on_change(emotion, old)
        return True

    def modifier(self, lang: str = "es") -> str:
        with self._lock:
            mods = EMOTIONS[self._emotion]["modifier"]
            return mods.get(lang, mods["en"])

    def animation(self) -> str:
        with self._lock:
            return EMOTIONS[self._emotion]["animation"]

    def color(self) -> tuple:
        with self._lock:
            return EMOTION_COLORS[self._emotion]

    def interact(self) -> None:
        """Reset boredom when the user interacts; wake up if sleeping."""
        with self._lock:
            self._last_interaction = time.time()
            self._boredom = max(0.0, self._boredom - 3)
            sleeping = self._emotion == "tired"
        if sleeping:
            self.set("curious", reason="woke up")

    def tick(self, dt: float = 1.0) -> bool:
        """Advance boredom; may transition to bored/tired. Returns True if mood changed."""
        with self._lock:
            rate = EMOTIONS[self._emotion]["boredom_rate"]
            self._boredom = max(0.0, min(30.0, self._boredom + rate * dt))
            elapsed = time.time() - self._last_interaction
            new_emotion = None
            if self._boredom > 20 and self._emotion != "bored":
                new_emotion = "bored"
            elif self._emotion == "bored" and elapsed > 90:
                new_emotion = "tired"
        if new_emotion:
            return self.set(new_emotion, reason="idle")
        return False

    def detect_from_text(self, text: str) -> bool:
        """Guess an emotion from user text and apply it. Returns True if applied."""
        # Insults/profanity win over every other cue: Cozmo gets indignant.
        if profanity_severity(text) >= 1:
            return self.set("angry", reason="indignant")
        tokens = set(_TOKEN_RE.findall(text.lower()))
        if tokens & SCARY_WORDS:
            return self.set("scared", reason="startled")
        if tokens & EXCITED_WORDS:
            return self.set("excited", reason="user excited")
        if tokens & NEGATIVE_WORDS:
            return self.set("sad", reason="user negative")
        if tokens & POSITIVE_WORDS:
            return self.set("happy", reason="user positive")
        return False


def emotion_list() -> List[str]:
    return list(EMOTIONS.keys())
