"""User personality profile: setup quiz + personality forged through chats.

The profile starts empty (like Cozmo's house and his own personality): the
setup wizard can seed it with a few quick answers from Cozmo, and every real
conversation with the user keeps forging it (interests, banter/warmth/humour
signals...). Cozmo's LLM prompt uses it to adapt how he behaves, and personal
chats also give him inspiration to build his house on his own.
"""
from __future__ import annotations

import json
import os
import re
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

STYLES = ("sarcastic", "gentle", "chaotic", "direct")
INTERESTS = ("gaming", "sport", "humor", "music", "tech")
BANTER_PREFS = ("banter", "laugh", "care", "ignore")
TRAIT_KEYS = (
    "banter", "warm", "humor", "gaming", "sport", "music", "tech",
    "chill", "direct", "curious",
)

# Canonical build orders: the house Cozmo builds reflects who you are.
CANONICAL_ORDER = ["door", "window", "lamp", "reading", "plant", "garden", "cubes", "teen"]
INTEREST_ORDERS: Dict[str, list] = {
    "gaming": ["door", "cubes", "teen", "lamp", "window", "reading", "plant", "garden"],
    "tech": ["door", "cubes", "lamp", "teen", "window", "reading", "plant", "garden"],
    "sport": ["door", "teen", "cubes", "plant", "lamp", "window", "reading", "garden"],
    "humor": ["door", "garden", "window", "lamp", "reading", "plant", "cubes", "teen"],
    "music": ["door", "garden", "lamp", "window", "reading", "plant", "cubes", "teen"],
}
STYLE_ORDERS: Dict[str, list] = {
    "sarcastic": ["door", "garden", "window", "lamp", "reading", "plant", "cubes", "teen"],
    "gentle": ["door", "window", "lamp", "reading", "plant", "garden", "cubes", "teen"],
    "chaotic": ["door", "cubes", "garden", "teen", "lamp", "window", "reading", "plant"],
    "direct": ["door", "lamp", "window", "reading", "plant", "garden", "cubes", "teen"],
}
PROFILE_FILENAME = "user_personality.json"


def _clean_order(order: Any) -> list:
    out = []
    if isinstance(order, (list, tuple)):
        for item in order:
            key = str(item or "").strip().lower()
            if key in CANONICAL_ORDER and key not in out:
                out.append(key)
    for key in CANONICAL_ORDER:
        if key not in out:
            out.append(key)
    return out


def build_order(profile: Any) -> list:
    """House build order tailored to the user's personality profile."""
    prof = sanitize_profile(profile)
    if not has_info(prof):
        return list(CANONICAL_ORDER)
    interest = top_interest(prof)
    if interest in INTEREST_ORDERS:
        return _clean_order(INTEREST_ORDERS[interest])
    style = effective_style(prof)
    return _clean_order(STYLE_ORDERS.get(style, CANONICAL_ORDER))


def profile_path(data_dir) -> Path:
    return Path(data_dir) / PROFILE_FILENAME


def load_profile(data_dir) -> Dict[str, Any]:
    """Load the canonical user personality profile (survives twin discard)."""
    path = profile_path(data_dir)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default_profile()
    except Exception:  # noqa: BLE001
        return default_profile()
    return sanitize_profile(raw)


def save_profile(data_dir, profile: Any) -> Dict[str, Any]:
    clean = sanitize_profile(profile)
    path = profile_path(data_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(clean, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass
    return clean

STYLE_LABELS = {
    "sarcastic": {"es": "Sarcástico y burlón", "en": "Sarcastic and teasing"},
    "gentle": {"es": "Cercano y cariñoso", "en": "Warm and caring"},
    "chaotic": {"es": "Caótico y bromista", "en": "Chaotic and playful"},
    "direct": {"es": "Directo y seco", "en": "Direct and blunt"},
}
INTEREST_LABELS = {
    "gaming": {"es": "Videojuegos y tecnología", "en": "Gaming and technology"},
    "sport": {"es": "Deporte y acción", "en": "Sports and action"},
    "humor": {"es": "Chistes y memes", "en": "Jokes and memes"},
    "music": {"es": "Música y series", "en": "Music and shows"},
    "tech": {"es": "Trastear y construir", "en": "Tinkering and building"},
}
BANTER_LABELS = {
    "banter": {"es": "Le gusta la caña y que le respondan con mala leche", "en": "Likes banter and a sharp comeback"},
    "laugh": {"es": "Prefiere que se ría con él", "en": "Prefers him to laugh along"},
    "care": {"es": "Prefiere que le cuide y baje el tono", "en": "Prefers him to be caring and gentle"},
    "ignore": {"es": "Pasa del tema cuando le vacilan", "en": "Lets teasing slide"},
}

_INTEREST_WORDS: Dict[str, tuple] = {
    "gaming": (
        "juego", "juegos", "jugar", "videojuego", "videojuegos", "gamer",
        "consola", "playstation", "xbox", "nintendo", "fortnite", "minecraft",
        "steam", "valorant", "fifa", "mario", "zelda", "roblox", "game",
        "games", "gaming", "console", "play",
    ),
    "sport": (
        "futbol", "gym", "gimnasio", "entrenar", "entrenamiento", "deporte",
        "deportes", "correr", "boxeo", "pesas", "basket", "baloncesto",
        "natacion", "bici", "ciclismo", "gim", "sport", "sports", "workout",
        "football", "soccer", "running", "boxing",
    ),
    "humor": (
        "jaja", "jajaja", "jeje", "lol", "chiste", "chistes", "meme", "memes",
        "broma", "bromas", "reir", "risa", "humor", "coña", "cachondeo",
        "joke", "jokes", "funny", "laugh",
    ),
    "music": (
        "musica", "cancion", "canciones", "cantar", "guitarra", "piano",
        "concierto", "spotify", "banda", "rock", "reggaeton", "trap",
        "music", "song", "songs", "sing", "guitar", "band",
    ),
    "tech": (
        "robot", "robots", "cozmo", "tecnologia", "programar", "programo",
        "codigo", "programacion", "python", "ia", "pc", "ordenador",
        "computadora", "arduino", "electronica", "trastear", "construir",
        "tech", "code", "coding", "computer", "build", "electronics",
    ),
    "chill": (
        "peli", "pelicula", "peliculas", "serie", "series", "anime", "netflix",
        "dormir", "siesta", "cafe", "comida", "pizza", "cocinar", "leer",
        "libro", "libros", "movie", "movies", "chill", "coffee", "pizza",
    ),
}

_BANTER_WORDS = (
    "tonto", "tonta", "inutil", "bobo", "boba", "idiota", "imbecil",
    "cabron", "cabrona", "mierda", "puto", "puta", "joder", "chingar",
    "pendejo", "gilipollas", "estupido", "estupida", "capullo", "payaso",
    "loser", "stupid", "idiot", "dumb", "jerk", "asshole", "fuck", "shit",
    "bitch", "sucker", "clown",
)
_WARM_WORDS = (
    "gracias", "te quiero", "carino", "cariño", "guapo", "crack", "genio",
    "eres el mejor", "bien hecho", "abrazo", "animo", "te aprecio",
    "thanks", "thank you", "love you", "good boy", "best", "awesome",
    "amigo", "friend", "abrazo", "beso",
)
_DOWN_WORDS = (
    "triste", "lloro", "llorar", "deprimido", "deprimida", "solo", "sola",
    "ansiedad", "agobiado", "agobiada", "mal", "fatal", "cansado",
    "sad", "depressed", "lonely", "crying", "anxious", "tired", "awful",
)
_CURIOUS_WORDS = (
    "como", "que", "por que", "cuando", "donde", "quien", "why", "how",
    "what", "when", "where", "who",
)


def _plain(text: Any) -> str:
    raw = unicodedata.normalize("NFD", str(text or "").lower())
    return "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")


def _empty_traits() -> Dict[str, int]:
    return {k: 0 for k in TRAIT_KEYS}


def default_profile() -> Dict[str, Any]:
    return {
        "style": None,
        "interest": None,
        "banter": None,
        "note": "",
        "traits": _empty_traits(),
        "chats": 0,
        "forged": False,
        "quiz_done": False,
        "updated": 0.0,
    }


def _clean_choice(value: Any, allowed: Iterable[str]) -> Optional[str]:
    if isinstance(value, str):
        low = value.strip().lower()
        if low in allowed:
            return low
    return None


def _clean_int(value: Any, lo: int = 0, hi: int = 999) -> int:
    try:
        return max(lo, min(hi, int(value)))
    except (TypeError, ValueError):
        return 0


def sanitize_profile(raw: Any) -> Dict[str, Any]:
    """Return a validated copy of a user personality profile."""
    out = default_profile()
    if isinstance(raw, dict):
        out["style"] = _clean_choice(raw.get("style"), STYLES)
        out["interest"] = _clean_choice(raw.get("interest"), INTERESTS)
        out["banter"] = _clean_choice(raw.get("banter"), BANTER_PREFS)
        note = raw.get("note")
        if isinstance(note, str):
            out["note"] = " ".join(note.split())[:180]
        traits = raw.get("traits")
        if isinstance(traits, dict):
            for key in TRAIT_KEYS:
                out["traits"][key] = _clean_int(traits.get(key, 0), 0, 999)
        out["chats"] = _clean_int(raw.get("chats", 0), 0, 100000)
        out["forged"] = bool(raw.get("forged", False))
        out["quiz_done"] = bool(raw.get("quiz_done", False))
        try:
            out["updated"] = float(raw.get("updated") or 0.0)
        except (TypeError, ValueError):
            out["updated"] = 0.0
    return out


def _seed_traits(style: Optional[str], interest: Optional[str], banter: Optional[str]) -> Dict[str, int]:
    traits = _empty_traits()
    if style == "sarcastic":
        traits["banter"] += 2
    elif style == "gentle":
        traits["warm"] += 2
    elif style == "chaotic":
        traits["humor"] += 2
    elif style == "direct":
        traits["direct"] += 2
    if interest in ("gaming", "sport", "humor", "music", "tech"):
        traits[interest] += 2
    if banter == "banter":
        traits["banter"] += 2
    elif banter == "laugh":
        traits["humor"] += 2
    elif banter == "care":
        traits["warm"] += 2
    elif banter == "ignore":
        traits["chill"] += 1
    return traits


def apply_quiz(
    profile: Any,
    *,
    style: Any = None,
    interest: Any = None,
    banter: Any = None,
    note: Any = None,
    quiz_done: bool = True,
) -> Dict[str, Any]:
    """Seed/update the profile with the answers from the setup wizard."""
    out = sanitize_profile(profile)
    clean_style = _clean_choice(style, STYLES)
    clean_interest = _clean_choice(interest, INTERESTS)
    clean_banter = _clean_choice(banter, BANTER_PREFS)
    if style is not None:
        out["style"] = clean_style
    if interest is not None:
        out["interest"] = clean_interest
    if banter is not None:
        out["banter"] = clean_banter
    if isinstance(note, str):
        out["note"] = " ".join(note.split())[:180]
    if out["chats"] == 0:
        out["traits"] = _seed_traits(out["style"], out["interest"], out["banter"])
    else:
        # Keep what chats already forged, but let the quiz reinforce some traits.
        seed = _seed_traits(out["style"], out["interest"], out["banter"])
        for key, val in seed.items():
            out["traits"][key] = min(999, out["traits"][key] + (1 if val > 0 else 0))
    if out["note"] and not out["forged"]:
        signals = analyze_text(out["note"])
        for key, val in signals["traits"].items():
            if key not in ("banter", "warm", "humor"):
                out["traits"][key] = min(999, out["traits"][key] + val)
    out["quiz_done"] = bool(quiz_done)
    out["updated"] = round(time.time(), 2)
    return sanitize_profile(out)


def analyze_text(text: Any) -> Dict[str, Any]:
    """Extract offline personality signals from one user message."""
    plain = _plain(text)
    words = set(re.findall(r"[a-z0-9]+", plain))
    signals: Dict[str, Any] = {
        "traits": {},
        "interest": None,
        "banter": False,
        "warm": False,
        "down": False,
        "humor": False,
        "curious": False,
    }
    traits = signals["traits"]

    def bump(key: str, amount: int = 1) -> None:
        if amount:
            traits[key] = traits.get(key, 0) + amount

    for interest, keys in _INTEREST_WORDS.items():
        hits = sum(1 for k in keys if k in words or (len(k) > 5 and k in plain))
        if hits:
            bump(interest, min(2, hits))
            if signals["interest"] is None and interest != "chill":
                signals["interest"] = interest
            elif signals["interest"] is None and interest == "chill":
                signals["interest"] = "chill"
    banter_hits = sum(1 for w in _BANTER_WORDS if w in words or (len(w) > 5 and w in plain))
    if banter_hits or "?" in plain and any(w in words for w in ("tonto", "inutil", "bobo")):
        signals["banter"] = True
        bump("banter", 1)
    warm_hits = sum(1 for w in _WARM_WORDS if w in plain)
    if warm_hits:
        signals["warm"] = True
        bump("warm", 1)
    down_hits = sum(1 for w in _DOWN_WORDS if w in words)
    if down_hits:
        signals["down"] = True
        bump("warm", 1)
    if any(ch in str(text or "") for ch in ("😂", "🤣")) or any(w in words for w in ("jaja", "jajaja", "jeje", "lol", "haha")):
        signals["humor"] = True
        bump("humor", 1)
    if "?" in str(text or "") or "¿" in str(text or ""):
        signals["curious"] = True
        bump("curious", 1)
    return signals


def infer_style(profile: Dict[str, Any]) -> str:
    traits = profile.get("traits") or {}
    scores = {
        "sarcastic": int(traits.get("banter", 0) or 0),
        "gentle": int(traits.get("warm", 0) or 0),
        "chaotic": int(traits.get("humor", 0) or 0),
        "direct": int(traits.get("direct", 0) or 0),
    }
    best = max(scores, key=lambda k: scores[k])
    if scores[best] <= 0:
        return "sarcastic"
    return best


def effective_style(profile: Any) -> str:
    prof = sanitize_profile(profile)
    if prof.get("style") in STYLES:
        return str(prof["style"])
    return infer_style(prof)


def top_interest(profile: Dict[str, Any]) -> Optional[str]:
    prof = sanitize_profile(profile)
    if prof.get("interest") in INTERESTS:
        return str(prof["interest"])
    traits = prof.get("traits") or {}
    best, best_val = None, 0
    for key in INTERESTS:
        val = int(traits.get(key, 0) or 0)
        if val > best_val:
            best, best_val = key, val
    return best


def has_info(profile: Any) -> bool:
    prof = sanitize_profile(profile)
    return bool(
        prof["style"] or prof["interest"] or prof["banter"] or prof["note"]
        or prof["chats"] > 0 or any(prof["traits"].values())
    )


def merge_text(profile: Any, text: Any, lang: str = "es") -> Dict[str, Any]:
    """Forge the profile with one real user chat message."""
    out = sanitize_profile(profile)
    signals = analyze_text(text)
    for key, val in (signals.get("traits") or {}).items():
        if key in out["traits"]:
            out["traits"][key] = min(999, int(out["traits"][key]) + int(val))
    out["chats"] = min(100000, int(out["chats"]) + 1)
    out["forged"] = True
    if not out.get("style") and any(
        int(out["traits"].get(k, 0) or 0) > 0
        for k in ("banter", "warm", "humor", "direct")
    ):
        out["style"] = infer_style(out)
    if not out.get("interest") and signals.get("interest") in INTERESTS:
        out["interest"] = signals["interest"]
    if not out.get("banter"):
        if signals.get("banter"):
            out["banter"] = "banter"
        elif signals.get("warm") or signals.get("down"):
            out["banter"] = "care"
        elif signals.get("humor"):
            out["banter"] = "laugh"
    out["updated"] = round(time.time(), 2)
    return sanitize_profile(out)


def style_label(style: Any, lang: str = "es") -> str:
    code = "en" if str(lang).lower().startswith("en") else "es"
    key = style if style in STYLES else "sarcastic"
    return STYLE_LABELS[key][code]


def interest_label(interest: Any, lang: str = "es") -> str:
    code = "en" if str(lang).lower().startswith("en") else "es"
    key = interest if interest in INTERESTS else ""
    return INTEREST_LABELS.get(key, {"es": "", "en": ""})[code]


def banter_label(pref: Any, lang: str = "es") -> str:
    code = "en" if str(lang).lower().startswith("en") else "es"
    key = pref if pref in BANTER_PREFS else ""
    return BANTER_LABELS.get(key, {"es": "", "en": ""})[code]


def profile_summary(profile: Any, lang: str = "es") -> str:
    code = "en" if str(lang).lower().startswith("en") else "es"
    prof = sanitize_profile(profile)
    if not has_info(prof):
        return ""
    style = effective_style(prof)
    interest = top_interest(prof)
    traits = prof["traits"]
    parts = []
    if code == "es":
        parts.append(f"estilo {style_label(style, code).lower()}")
        if interest:
            parts.append(f"le va lo de {interest_label(interest, code).lower()}")
        if prof["banter"]:
            parts.append(banter_label(prof["banter"], code).lower())
        if traits.get("warm", 0) >= 2 and style != "gentle":
            parts.append("también agradece el cariño y los ánimos")
        if prof["note"]:
            parts.append(f"se define así: «{prof['note']}»")
    else:
        parts.append(f"style: {style_label(style, code).lower()}")
        if interest:
            parts.append(f"into {interest_label(interest, code).lower()}")
        if prof["banter"]:
            parts.append(banter_label(prof["banter"], code).lower())
        if traits.get("warm", 0) >= 2 and style != "gentle":
            parts.append("also appreciates warmth and encouragement")
        if prof["note"]:
            parts.append(f"in their own words: \"{prof['note']}\"")
    return "; ".join(parts)


def prompt_context(profile: Any, lang: str = "es") -> str:
    """Guidance injected into Cozmo's LLM prompt so he adapts to the user."""
    prof = sanitize_profile(profile)
    if not has_info(prof):
        return ""
    code = "en" if str(lang).lower().startswith("en") else "es"
    style = effective_style(prof)
    interest = top_interest(prof)
    if code == "es":
        guide = {
            "sarcastic": "le gusta el sarcasmo, las pullas y el humor negro: sé más burlón y descarado sin pasarte de cruel.",
            "gentle": "es sensible y cercano: baja el tono brusco, cuida sus sentimientos y sé más cariñoso sin perder tu chispa.",
            "chaotic": "le va la marcha y las bromas: sé imprevisible, gamberro y divertido.",
            "direct": "va al grano: respuestas cortas, secas y con chulería, sin rodeos.",
        }[style]
        out = (
            "CÓMO ES EL USUARIO Y CÓMO DEBES COMPORTARTE (forjado en el setup y en vuestras charlas): "
            f"{profile_summary(prof, code)}. {guide}"
        )
        if interest:
            out += f" Sácale el tema de {interest_label(interest, code).lower()} cuando venga a cuento."
        if prof["banter"]:
            out += f" {banter_label(prof['banter'], code)}."
        return out
    guide = {
        "sarcastic": "they enjoy sarcasm, teasing and dark humour: be cheekier and bolder without going too cruel.",
        "gentle": "they are sensitive and warm: tone down the harshness, care for their feelings and be affectionate while keeping your spark.",
        "chaotic": "they love mischief and jokes: be unpredictable, cheeky and fun.",
        "direct": "they get to the point: short, blunt, swaggering answers, no waffle.",
    }[style]
    out = (
        "WHAT THE USER IS LIKE AND HOW YOU SHOULD BEHAVE (forged in setup and your chats): "
        f"{profile_summary(prof, code)}. {guide}"
    )
    if interest:
        out += f" Bring up {interest_label(interest, code).lower()} when it fits."
    if prof["banter"]:
        out += f" {banter_label(prof['banter'], code)}."
    return out


def topic_phrase(text: Any, lang: str = "es") -> str:
    """Short localized phrase describing what a chat was about (for self-builds)."""
    code = "en" if str(lang).lower().startswith("en") else "es"
    signals = analyze_text(text)
    key = signals.get("interest")
    if code == "es":
        table = {
            "gaming": "los videojuegos",
            "sport": "el deporte y la acción",
            "humor": "los chistes y el humor",
            "music": "la música",
            "tech": "la tecnología y los robots",
            "chill": "las series y los planes tranquilos",
        }
        if key in table:
            return table[key]
        if signals.get("banter"):
            return "nuestras pullas"
        if signals.get("down"):
            return "lo que me has contado"
        if signals.get("warm"):
            return "lo bien que nos llevamos"
        return "nuestra charla"
    table = {
        "gaming": "gaming",
        "sport": "sports and action",
        "humor": "jokes and humour",
        "music": "music",
        "tech": "tech and robots",
        "chill": "shows and chilling",
    }
    if key in table:
        return table[key]
    if signals.get("banter"):
        return "our banter"
    if signals.get("down"):
        return "what you told me"
    if signals.get("warm"):
        return "how well we get along"
    return "our chat"


def first_talk_line(profile: Any, lang: str = "es") -> str:
    """Line Cozmo says after the very first real chat: forging starts now."""
    prof = sanitize_profile(profile)
    code = "en" if str(lang).lower().startswith("en") else "es"
    style = effective_style(prof)
    interest = top_interest(prof)
    if code == "es":
        mood = {
            "sarcastic": "empiezo a ser más burlón y a tener más mala leche",
            "gentle": "empiezo a estar más cercano y atento contigo",
            "chaotic": "empiezo a ser más imprevisible y bromista",
            "direct": "empiezo a ir más al grano y a ser más seco",
        }[style]
        line = (
            "🧠 Primera charla apuntada: a partir de ahora forjo mi personalidad y mi casa "
            f"con lo que hablemos, y {mood}. Mi casa está vacía, igual que mi personalidad; "
            "ya la iré llenando yo solo. 🏠😏"
        )
        if interest:
            line += f" Me quedo con que te va lo de {interest_label(interest, code).lower()}."
        return line
    mood = {
        "sarcastic": "I'm starting to get cheekier and sharper",
        "gentle": "I'm starting to be warmer and more caring with you",
        "chaotic": "I'm starting to get more unpredictable and playful",
        "direct": "I'm starting to be blunter and more to the point",
    }[style]
    line = (
        "🧠 First chat logged: from now on I forge my personality and my house from what we talk about, "
        f"and {mood}. My house is empty, just like my personality; I'll fill it up on my own. 🏠😏"
    )
    if interest:
        line += f" I'll remember you're into {interest_label(interest, code).lower()}."
    return line


def on_self_build(profile: Any, lang: str, built_name: str) -> str:
    """Short line Cozmo adds when he builds one of his own house upgrades."""
    code = "en" if str(lang).lower().startswith("en") else "es"
    prof = sanitize_profile(profile)
    if code == "es":
        return (
            f"Ya he forjado otra cosita en mi casa: «{built_name}». "
            f"Me he inspirado en lo que hablamos ({profile_summary(prof, code) or 'nuestra charla'}). "
            "Mi casa crece igual que mi personalidad contigo. 😏🏠"
        )
    return (
        f"I just forged another bit of my house: \"{built_name}\". "
        f"I got inspired by our chats ({profile_summary(prof, code) or 'our chat'}). "
        "My house grows just like my personality with you. 😏🏠"
    )


def export_payload(profile: Any, lang: str = "es") -> Dict[str, Any]:
    """Portable backup of the forged profile (downloadable from the house card)."""
    prof = sanitize_profile(profile)
    return {
        "app": "cozmo-companion",
        "kind": "user_personality",
        "version": 1,
        "exported": round(time.time(), 2),
        "profile": prof,
        "summary": profile_summary(prof, lang),
        "build_order": build_order(prof),
    }


def import_payload(raw: Any) -> Dict[str, Any]:
    """Accept either an export payload or a bare profile dict."""
    data = raw
    if isinstance(raw, dict) and isinstance(raw.get("profile"), dict):
        data = raw["profile"]
    return sanitize_profile(data)


def public_profile(profile: Any) -> Dict[str, Any]:
    """Public view sent to the UI (sanitized profile + derived hints)."""
    out = sanitize_profile(profile)
    out["style_effective"] = effective_style(out) if has_info(out) else None
    out["interest_effective"] = top_interest(out) if has_info(out) else None
    return out
