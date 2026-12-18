"""Cozmo's virtual home ("la casa de Cozmo") for the logical twin.

The house is a big, tough garage-style diorama ("estilo rudo") rendered in
the 3D twin around the charging dock.  It starts as an EMPTY house (dark wood
floor, grey walls, dark red roof, no furniture) and gets furnished in eight
stages (steel door, storm window, workshop lamp, reading nook, armoured cactus,
red neon + skull poster, his three Power Cubes, teen room) as the user gives
Cozmo ideas and advice, either from the "La casa de Cozmo" card or simply by
chatting with him about his house.

Each stage needs a few ideas; once enough are collected the next improvement
is built, announced in the conversation and revealed in the 3D scene.  The
user can also interact with the built objects (open/close the steel door,
toggle the workshop lamp, open/close the blackout curtains, water the cactus,
read a book, bounce the leather pouf, switch the red neon, tap the Power Cubes,
turn the console/TV on or off) — both by clicking them in the 3D view and
from the card buttons.

Everything degrades gracefully: without the 3D view the state, the
conversation and the card keep working.  State is plain JSON persisted in
``settings.json`` under the ``"house"`` key (so it follows the isolated twin
session rules: Discard restores the house, Accept keeps it).
"""
from __future__ import annotations

import copy
import re
import time
import unicodedata
from typing import Any, Dict, List, Optional

from . import user_profile as _user_profile

MAX_LEVEL = 8

# Stages: index == house level reached once built. Stage 0 is the empty shell.
STAGES: List[Dict[str, Any]] = [
    {
        "id": "lot",
        "cost": 0,
        "emoji": "🏚️",
        "name": {"es": "Casa vacía", "en": "Empty house"},
        "desc": {
            "es": "Una casa enorme (12,5 × 8,8) y vacía esperando tus ideas: aún no tiene puerta, ventana ni muebles.",
            "en": "A huge empty house (12.5 × 8.8) waiting for your ideas: no door, window or furniture yet.",
        },
    },
    {
        "id": "door",
        "cost": 2,
        "emoji": "🚪",
        "name": {"es": "Puerta blindada", "en": "Armoured door"},
        "desc": {
            "es": "Una puerta de acero con remaches, pomo de hierro y felpudo negro «KEEP OUT» para que nadie entre sin permiso.",
            "en": "A riveted steel door with an iron knob and a black \"KEEP OUT\" doormat so nobody gets in uninvited.",
        },
    },
    {
        "id": "window",
        "cost": 2,
        "emoji": "🪟",
        "name": {"es": "Ventana con vistas", "en": "Window with a view"},
        "desc": {
            "es": "Una ventana con vistas a una tormenta eléctrica y cortinas negras de blackout.",
            "en": "A window overlooking an electrical storm with black blackout curtains.",
        },
    },
    {
        "id": "lamp",
        "cost": 2,
        "emoji": "💡",
        "name": {"es": "Lámpara de taller", "en": "Workshop lamp"},
        "desc": {
            "es": "Un foco industrial con jaula metálica y luz ámbar que da un aire de garaje.",
            "en": "An industrial caged work lamp with amber light for a proper garage vibe.",
        },
    },
    {
        "id": "reading",
        "cost": 2,
        "emoji": "📚",
        "name": {"es": "Rincón de lectura", "en": "Reading nook"},
        "desc": {
            "es": "Una alfombra negra con borde rojo, una estantería de hierro con libros rudos y un puf de cuero negro con remaches.",
            "en": "A black rug with a red border, an iron shelf full of tough books and a black studded leather pouf.",
        },
    },
    {
        "id": "plant",
        "cost": 2,
        "emoji": "🪴",
        "name": {"es": "Cactus blindado", "en": "Armoured cactus"},
        "desc": {
            "es": "Un cactus con espinas en una maceta de acero remachada, duro como él.",
            "en": "A spiky cactus in a riveted steel pot, as tough as he is.",
        },
    },
    {
        "id": "garden",
        "cost": 2,
        "emoji": "✨",
        "name": {"es": "Neón rojo y póster rudo", "en": "Red neon and tough poster"},
        "desc": {
            "es": "Un tubo de neón rojo que ilumina la pared y un póster de calavera con rayo.",
            "en": "A red neon tube lighting up the wall and a skull-and-lightning poster.",
        },
    },
    {
        "id": "cubes",
        "cost": 2,
        "emoji": "🎲",
        "name": {"es": "Sus tres Power Cubes", "en": "His three Power Cubes"},
        "desc": {
            "es": "Una alfombra de juegos negra y roja con sus tres Power Cubes de verdad: cubos blancos con esquinas negras de goma, tiras de luz LED y sus marcas fiduciales (clip, lámpara y rodaja) para retarte y presumir de luces.",
            "en": "A black-and-red play mat with his three real Power Cubes: white cubes with black rubber corner bumpers, LED light strips and Cozmo's own fiducial marks (paperclip, lamp and slicer) to challenge you and show off their lights.",
        },
    },
    {
        "id": "teen",
        "cost": 2,
        "emoji": "🎮",
        "name": {"es": "Cuarto adolescente", "en": "Teen room"},
        "desc": {
            "es": "Consola negra con tele «COZMO RAGE», pósters de «NO RULES» y «ROBOT RIOT», monopatín, sudadera negra, botas blindadas, pesas, casco y bebidas energéticas: cuarto adolescente rudo.",
            "en": "Black console with «COZMO RAGE» TV, «NO RULES» and «ROBOT RIOT» posters, skateboard, black hoodie, armoured boots, dumbbells, helmet and energy drinks: a proper tough teen room.",
        },
    },
]

TARGET_STAGE: Dict[str, str] = {
    "door": "door",
    "window": "window",
    "lamp": "lamp",
    "books": "reading",
    "cushion": "reading",
    "plant": "plant",
    "fairy": "garden",
    "cubes": "cubes",
    "gamer": "teen",
}
STAGE_IDS: List[str] = [st["id"] for st in STAGES[1:]]
STAGES_BY_ID: Dict[str, Dict[str, Any]] = {st["id"]: st for st in STAGES}

# Soul tier -> how the house aspect evolves (seen in the 3D decorations).
TIER_INFO: Dict[str, Dict[str, Dict[str, str]]] = {
    "rookie": {
        "name": {"es": "Casa ruda de garaje", "en": "Tough garage house"},
        "desc": {
            "es": "Paredes grises, suelo de madera oscura y estilo rudo sin adornos extra.",
            "en": "Grey walls, dark wood floor and a bare tough look with no extras yet.",
        },
    },
    "sassy": {
        "name": {"es": "Casa burlona", "en": "Sassy house"},
        "desc": {
            "es": "Neón LED rojo bajo la pared y cartel «COZMO'S GARAGE» sobre la ventana.",
            "en": "Red LED underglow and a \"COZMO'S GARAGE\" banner above the window.",
        },
    },
    "rebel": {
        "name": {"es": "Casa rebelde", "en": "Rebellious house"},
        "desc": {
            "es": "Altavoces apilados en el garaje y grafiti «RIOT» en la pared.",
            "en": "Stacked speakers in the garage and a \"RIOT\" graffiti on the wall.",
        },
    },
    "legend": {
        "name": {"es": "Casa legendaria", "en": "Legendary house"},
        "desc": {
            "es": "Corona dorada en el tejado, molduras doradas y cartel «LEGEND».",
            "en": "Golden crown on the roof, gold trim and a \"LEGEND\" sign.",
        },
    },
}

# Canonical requirements kept for the public view/UI (actual unlocking uses
# the built stage set, so the build order can follow the user's personality).
TARGET_REQUIREMENTS: Dict[str, int] = {
    "door": 1,
    "window": 2,
    "lamp": 3,
    "books": 4,
    "cushion": 4,
    "plant": 5,
    "fairy": 6,
    "cubes": 7,
    "gamer": 8,
}

TARGET_NAMES: Dict[str, Dict[str, str]] = {
    "door": {"es": "una puerta", "en": "a door"},
    "window": {"es": "una ventana", "en": "a window"},
    "lamp": {"es": "una lámpara", "en": "a lamp"},
    "books": {"es": "una estantería", "en": "a bookshelf"},
    "cushion": {"es": "tu puf", "en": "your pouf"},
    "plant": {"es": "tu cactus", "en": "your cactus"},
    "fairy": {"es": "el neón", "en": "the neon"},
    "cubes": {"es": "tus cubos", "en": "your cubes"},
    "gamer": {"es": "tu consola", "en": "your console"},
}

_BOOKS = [
    {"es": "El arte de la guerra", "en": "The Art of War"},
    {"es": "Manual de motores y chatarras", "en": "Engines and Scrap Handbook"},
    {"es": "Cómo ganar discusiones a lo bruto", "en": "How to Win Arguments by Being Loud"},
    {"es": "Historias de robots cabrones", "en": "Tales of Rude Robots"},
    {"es": "Press de banca para principiantes", "en": "Bench Press for Beginners"},
]

# Short self-built descriptions (Cozmo builds these on his own from your chats).
SELF_DETAILS: Dict[str, Dict[str, str]] = {
    "door": {"es": "una puerta blindada de acero con felpudo KEEP OUT", "en": "a riveted steel door with a KEEP OUT mat"},
    "window": {"es": "una ventana con tormenta eléctrica y cortinas negras", "en": "a storm window with black curtains"},
    "lamp": {"es": "una lámpara de taller con jaula metálica", "en": "a caged workshop lamp"},
    "reading": {"es": "una alfombra negra, estantería de hierro con libros rudos y un puf de cuero con remaches", "en": "a black rug, an iron shelf with tough books and a studded leather pouf"},
    "plant": {"es": "un cactus blindado en maceta de acero", "en": "an armoured cactus in a steel pot"},
    "garden": {"es": "un neón rojo con rayo y un póster de calavera NO FEAR", "en": "a red neon lightning bolt and a NO FEAR skull poster"},
    "cubes": {"es": "mi alfombra negra y roja con mis tres Power Cubes", "en": "my black-and-red mat with my three Power Cubes"},
    "teen": {"es": "mi cuarto adolescente rudo con consola, tele, monopatín, pesas y casco", "en": "my tough teen room with console, TV, skateboard, dumbbells and helmet"},
}


def _lang_code(lang: str) -> str:
    return "en" if str(lang or "").lower().startswith("en") else "es"


def _plain(text: str) -> str:
    raw = unicodedata.normalize("NFD", str(text or "").lower())
    return "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")


def _norm_idea(text: str) -> str:
    plain = _plain(text)
    plain = re.sub(r"[^a-z0-9 ]+", " ", plain)
    return " ".join(plain.split())


def default_state() -> Dict[str, Any]:
    return {
        "level": 0,
        "built": [],
        "progress": 0,
        "ideas": [],
        "flags": {"door": False, "lamp": False, "window": False, "fairy": False, "gamer": False},
        "counters": {"water": 0, "books": 0, "cushion": 0, "cubes": 0},
        "created": round(time.time(), 2),
    }


def sanitize_state(raw: Any) -> Dict[str, Any]:
    """Return a valid house state merged over the defaults."""
    state = default_state()
    if not isinstance(raw, dict):
        return state
    built: List[str] = []
    raw_built = raw.get("built")
    if isinstance(raw_built, list):
        for item in raw_built:
            sid = str(item or "").strip().lower()
            if sid in STAGE_IDS and sid not in built:
                built.append(sid)
    else:
        try:
            level_in = int(raw.get("level", 0))
        except (TypeError, ValueError):
            level_in = 0
        level_in = max(0, min(MAX_LEVEL, level_in))
        built = STAGE_IDS[:level_in]
    state["built"] = built
    state["level"] = len(built)
    try:
        progress = int(raw.get("progress", 0))
    except (TypeError, ValueError):
        progress = 0
    if len(built) >= MAX_LEVEL:
        progress = 0
    else:
        cost = max(int(st["cost"]) for st in STAGES[1:])
        progress = max(0, min(cost - 1, progress))
    state["progress"] = progress
    ideas: List[Dict[str, Any]] = []
    raw_ideas = raw.get("ideas")
    if isinstance(raw_ideas, list):
        for item in raw_ideas[-40:]:
            if isinstance(item, dict):
                text = " ".join(str(item.get("text") or "").split())[:140]
                if not text:
                    continue
                try:
                    ts = float(item.get("ts") or 0.0)
                except (TypeError, ValueError):
                    ts = 0.0
                ideas.append({
                    "text": text, "ts": ts,
                    "stage": str(item.get("stage") or ""),
                    "source": "cozmo" if item.get("source") == "cozmo" else "user",
                })
            elif isinstance(item, str) and item.strip():
                ideas.append({"text": item.strip()[:140], "ts": 0.0, "stage": "", "source": "user"})
    state["ideas"] = ideas
    raw_flags = raw.get("flags") if isinstance(raw.get("flags"), dict) else {}
    for key in ("door", "lamp", "window", "fairy", "gamer"):
        state["flags"][key] = bool(raw_flags.get(key, False))
    raw_counters = raw.get("counters") if isinstance(raw.get("counters"), dict) else {}
    for key in ("water", "books", "cushion", "cubes"):
        try:
            state["counters"][key] = max(0, int(raw_counters.get(key, 0)))
        except (TypeError, ValueError):
            state["counters"][key] = 0
    if isinstance(raw.get("created"), (int, float)):
        state["created"] = float(raw["created"])
    return state


# ---------------------------------------------------------------------------
# Conversation helpers (topic / advice detection)
# ---------------------------------------------------------------------------

_TOPIC_WORDS = {
    # Spanish (accent-stripped)
    "casa", "casas", "casita", "casitas", "hogar", "hogares", "habitacion",
    "habitaciones", "cuarto", "cuartos", "salon", "tejado", "tejados", "techo",
    "techos", "pared", "paredes", "ventana", "ventanas", "puerta", "puertas",
    "lampara", "lamparas", "jardin", "jardines", "mueble", "muebles",
    "estanteria", "estanterias", "cuadro", "cuadros", "alfombra", "alfombras",
    "cojin", "cojines", "decoracion", "decorar", "construir", "construye",
    "construido", "construida", "construccion", "obra", "obras", "reforma",
    "reformas", "rincon", "rincones", "arquitecto", "arquitecta", "planta",
    "plantas", "maceta", "felpudo", "cortinas", "haditas", "acero", "tormenta",
    "neon", "neones", "calavera", "calaveras", "pesas", "pesa", "casco",
    "cactus", "garaje", "taller", "hierro", "metal", "rudo", "ruda",
    # English
    "house", "houses", "home", "homes", "room", "rooms", "roof", "roofs",
    "wall", "walls", "window", "windows", "door", "doors", "lamp", "lamps",
    "garden", "gardens", "furniture", "shelf", "shelves", "bookshelf",
    "bookshelves", "books", "picture", "pictures", "rug", "rugs", "cushion",
    "cushions", "decor", "decorate", "decoration", "building", "build",
    "renovate", "renovation", "cozy", "architect", "plant", "plants", "curtains",
    "steel", "storm", "neon", "skull", "skulls", "dumbbell", "dumbbells",
    "weights", "helmet", "cactus", "garage", "workshop", "iron", "metal", "tough",
}

_TOPIC_PHRASES = (
    "mi casa", "tu casa", "su casa", "nuestra casa", "casa de cozmo",
    "my house", "your house", "his house", "our house", "cozmo's house",
    "fairy lights", "luces de hadas", "string lights", "vuestro hogar",
    "luces de neon", "neon rojo", "neon roja", "red neon", "neon lights",
    "luces rojas", "poster de calavera", "skull poster",
)

_ADVICE_WORDS = {
    # Spanish
    "pon", "ponle", "ponme", "ponnos", "anade", "agrega", "hazte", "haz",
    "construye", "decora", "pinta", "cuelga", "instala", "compra", "consigue",
    "mete", "seria", "podrias", "deberias", "consejo", "consejos",
    "sugiero", "recomiendo", "prueba", "quiero", "gustaria",
    "vendria", "quedaria", "imagino", "propongo", "amuebla",
    # English
    "add", "put", "build", "install", "paint", "hang", "get", "make",
    "decorate", "furnish", "advice", "suggest", "recommend", "try",
    "maybe", "could", "should", "would", "want", "imagine", "propose",
}

_ADVICE_PHRASES = (
    "que tal", "y si", "por que no", "me gustaria que", "te vendria bien",
    "te quedaria bien", "quiero que tengas", "como ves si", "estaria bien",
    "how about", "what if", "why don't you", "why not", "you could",
    "you should", "it would be nice", "i think you need", "how do you feel about",
)


def is_topic(text: str) -> bool:
    """True when the message talks about Cozmo's house or its improvements."""
    plain = _plain(text)
    if not plain.strip():
        return False
    for phrase in _TOPIC_PHRASES:
        if phrase in plain:
            return True
    words = set(re.findall(r"[a-z]+", plain))
    return bool(words & _TOPIC_WORDS)


def looks_like_advice(text: str) -> bool:
    """True when a house-related message reads like a suggestion/idea for Cozmo."""
    if not is_topic(text):
        return False
    plain = _plain(text)
    if any(p in plain for p in (
        "dame una idea", "dame ideas", "dame un consejo", "me das un consejo",
        "me das ideas", "te doy ideas", "te doy una idea", "doy ideas",
        "give me an idea", "give me ideas", "give me advice", "give you ideas",
    )):
        return False
    for phrase in _ADVICE_PHRASES:
        if phrase in plain:
            return True
    words = set(re.findall(r"[a-z]+", plain))
    return bool(words & _ADVICE_WORDS)


class House:
    """Mutable house state with all the conversation/interaction rules."""

    def __init__(self, raw: Optional[dict] = None, order: Optional[List[str]] = None) -> None:
        self.state = sanitize_state(raw)
        self.order = _user_profile._clean_order(order or _user_profile.CANONICAL_ORDER)
        self.tier = "rookie"

    # -- persistence -------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return copy.deepcopy(self.state)

    def reset(self) -> None:
        self.state = default_state()

    # -- personality-driven order / tier -----------------------------------

    def set_order(self, order: Optional[List[str]]) -> None:
        self.order = _user_profile._clean_order(order or _user_profile.CANONICAL_ORDER)

    def set_tier(self, stage_id: Any) -> None:
        key = str(stage_id or "rookie").strip().lower()
        self.tier = key if key in ("rookie", "sassy", "rebel", "legend") else "rookie"

    def built_ids(self) -> List[str]:
        return list(self.state.get("built") or [])

    def next_stage(self) -> Optional[Dict[str, Any]]:
        built = set(self.state.get("built") or [])
        for sid in self.order:
            if sid not in built:
                return STAGES_BY_ID[sid]
        return None

    def current_stage(self) -> Dict[str, Any]:
        built = self.state.get("built") or []
        if not built:
            return STAGES[0]
        return STAGES_BY_ID.get(built[-1], STAGES[0])

    def _advance(self) -> Optional[Dict[str, Any]]:
        state = self.state
        nxt = self.next_stage()
        if nxt is None:
            return None
        state["progress"] = int(state.get("progress", 0)) + 1
        if state["progress"] >= int(nxt["cost"]):
            state["progress"] = 0
            built = list(state.get("built") or [])
            if nxt["id"] not in built:
                built.append(nxt["id"])
            state["built"] = built
            state["level"] = len(built)
            return nxt
        return None

    # -- public view -------------------------------------------------------

    def public(self, lang: str = "es") -> Dict[str, Any]:
        code = _lang_code(lang)
        state = self.state
        built = list(state.get("built") or [])
        built_set = set(built)
        level = len(built)
        current = self.current_stage()
        nxt = self.next_stage()
        stages_out = []
        for idx, stage in enumerate(STAGES):
            if idx == 0:
                continue
            sid = stage["id"]
            stages_out.append({
                "id": sid,
                "level": idx,
                "emoji": stage["emoji"],
                "name": stage["name"][code],
                "desc": stage["desc"][code],
                "built": sid in built_set,
                "active": sid == current["id"],
                "cost": int(stage["cost"]),
            })
        next_out = None
        if nxt is not None:
            progress = int(state["progress"])
            cost = int(nxt["cost"])
            next_out = {
                "id": nxt["id"],
                "level": level + 1,
                "emoji": nxt["emoji"],
                "name": nxt["name"][code],
                "desc": nxt["desc"][code],
                "cost": cost,
                "progress": progress,
                "needed": max(0, cost - progress),
            }
        ideas = [
            {"text": i["text"], "ts": i.get("ts", 0), "stage": i.get("stage", ""),
             "source": i.get("source", "user")}
            for i in state["ideas"][-6:]
        ]
        return {
            "level": level,
            "max_level": MAX_LEVEL,
            "complete": level >= MAX_LEVEL,
            "current": {
                "id": current["id"],
                "emoji": current["emoji"],
                "name": current["name"][code],
                "desc": current["desc"][code],
            },
            "next": next_out,
            "progress": int(state["progress"]) if nxt is not None else 0,
            "needed": int(nxt["cost"]) if nxt is not None else 0,
            "stages": stages_out,
            "ideas": ideas,
            "ideas_count": len(state["ideas"]),
            "flags": dict(state["flags"]),
            "counters": dict(state["counters"]),
            "requirements": dict(TARGET_REQUIREMENTS),
            "target_stages": dict(TARGET_STAGE),
            "built": built,
            "order": list(self.order),
            "tier": self.tier,
            "tier_name": TIER_INFO[self.tier]["name"][code],
            "tier_desc": TIER_INFO[self.tier]["desc"][code],
        }

    # -- mutations ---------------------------------------------------------

    def add_advice(self, text: str, explicit: bool = True) -> Dict[str, Any]:
        """Record a suggestion for the house. Builds the next stage if ready."""
        clean = " ".join(str(text or "").split())[:140]
        if not clean:
            return {"ok": False, "reason": "empty", "text": "", "counted": False,
                    "duplicate": False, "built": None}
        norm = _norm_idea(clean)
        state = self.state
        if any(_norm_idea(i["text"]) == norm for i in state["ideas"]):
            return {"ok": True, "text": clean, "counted": False, "duplicate": True,
                    "built": None}
        built = None
        state["ideas"].append({"text": clean, "ts": round(time.time(), 2), "stage": ""})
        if len(state["ideas"]) > 40:
            state["ideas"] = state["ideas"][-40:]
        built = self._advance()
        if built:
            state["ideas"][-1]["stage"] = built["id"]
        return {"ok": True, "text": clean, "counted": True, "duplicate": False,
                "built": built}

    def add_self_idea(self, text: str) -> Dict[str, Any]:
        """Cozmo builds by himself: one inspiration from a chat with the user."""
        clean = " ".join(str(text or "").split())[:140]
        if not clean:
            return {"ok": False, "reason": "empty", "text": "", "counted": False,
                    "duplicate": False, "built": None, "self": True}
        state = self.state
        if self.next_stage() is None:
            return {"ok": True, "text": clean, "counted": False, "duplicate": False,
                    "built": None, "self": True, "complete": True}
        state["ideas"].append({
            "text": clean, "ts": round(time.time(), 2), "stage": "", "source": "cozmo",
        })
        if len(state["ideas"]) > 40:
            state["ideas"] = state["ideas"][-40:]
        built = self._advance()
        if built:
            state["ideas"][-1]["stage"] = built["id"]
        return {"ok": True, "text": clean, "counted": True, "duplicate": False,
                "built": built, "self": True}

    def force_build_next(self, note: str = "God mode") -> Dict[str, Any]:
        """Sandbox 'God Mode': build the next upgrade instantly (twin only)."""
        clean = " ".join(str(note or "").split())[:140] or "God mode"
        nxt = self.next_stage()
        if nxt is None:
            return {"ok": True, "text": clean, "counted": False, "duplicate": False,
                    "built": None, "self": True, "complete": True}
        state = self.state
        built_ids = list(state.get("built") or [])
        if nxt["id"] not in built_ids:
            built_ids.append(nxt["id"])
        state["built"] = built_ids
        state["level"] = len(built_ids)
        state["progress"] = 0
        state["ideas"].append({
            "text": clean, "ts": round(time.time(), 2), "stage": nxt["id"],
            "source": "cozmo",
        })
        if len(state["ideas"]) > 40:
            state["ideas"] = state["ideas"][-40:]
        return {"ok": True, "text": clean, "counted": True, "duplicate": False,
                "built": nxt, "self": True, "god": True}

    @staticmethod
    def self_idea_text(phrase: str, lang: str = "es") -> str:
        code = _lang_code(lang)
        if code == "es":
            return f"Me inspiré hablando de {phrase}"
        return f"I got inspired talking about {phrase}"

    def self_build_reply(self, res: Dict[str, Any], lang: str = "es", reason: str = "") -> str:
        """Line Cozmo says when he builds his own house upgrade from a chat."""
        code = _lang_code(lang)
        built = res.get("built") if isinstance(res, dict) else None
        if not built:
            return ""
        stage = built
        name = stage["name"][code]
        detail = SELF_DETAILS.get(stage["id"], {"es": name.lower(), "en": name.lower()})[code]
        if code == "es":
            why = reason or "nuestra charla"
            return (
                f"Me he construido yo solo {detail} («{name}») después de lo que hablamos de {why}. "
                "Mi casa y mi personalidad se forjan contigo; cada charla deja huella. 😏🏠"
            )
        why = reason or "our chat"
        return (
            f"I built {detail} (\"{name}\") all by myself after what we talked about: {why}. "
            "My house and my personality are forged with you; every chat leaves a mark. 😏🏠"
        )

    def interact(self, target: str) -> Dict[str, Any]:
        """Interact with a house object if its room has been built."""
        target = str(target or "").strip().lower()
        if target not in TARGET_REQUIREMENTS:
            return {"ok": False, "reason": "unknown", "target": target}
        required = TARGET_REQUIREMENTS[target]
        required_stage = TARGET_STAGE.get(target, "")
        built_set = set(self.state.get("built") or [])
        if required_stage not in built_set:
            return {
                "ok": False, "reason": "locked", "target": target,
                "required_level": required,
                "required_stage": required_stage,
                "required_name": STAGES_BY_ID[required_stage]["name"] if required_stage in STAGES_BY_ID else {},
            }
        flags = self.state["flags"]
        counters = self.state["counters"]
        if target == "door":
            flags["door"] = not flags["door"]
        elif target == "lamp":
            flags["lamp"] = not flags["lamp"]
        elif target == "window":
            flags["window"] = not flags["window"]
        elif target == "fairy":
            flags["fairy"] = not flags["fairy"]
        elif target == "gamer":
            flags["gamer"] = not flags["gamer"]
        elif target == "books":
            counters["books"] = int(counters.get("books", 0)) + 1
        elif target == "cushion":
            counters["cushion"] = int(counters.get("cushion", 0)) + 1
        elif target == "plant":
            counters["water"] = int(counters.get("water", 0)) + 1
        elif target == "cubes":
            counters["cubes"] = int(counters.get("cubes", 0)) + 1
        return {
            "ok": True, "target": target,
            "flags": dict(flags), "counters": dict(counters),
        }

    # -- localized conversation text --------------------------------------

    def prompt_context(self, lang: str = "es") -> str:
        """Facts injected into Cozmo's LLM prompt so he can talk about his home."""
        code = _lang_code(lang)
        view = self.public(code)
        cur = view["current"]
        nxt = view["next"]
        idea_texts = [f"«{i['text']}»" for i in self.state["ideas"][-4:]]
        ideas_line = ", ".join(idea_texts) if idea_texts else ("ninguna todavía" if code == "es" else "none yet")
        if code == "es":
            text = (
                "TU CASA VIRTUAL (gemelo 3D): vives en una casa virtual grande que empieza vacía y que "
                f"el usuario te ayuda a amueblar dándote ideas y consejos. Nivel {view['level']}/{MAX_LEVEL} "
                f"(«{cur['name']}»): {cur['desc']} "
            )
            if nxt:
                text += (
                    f"Estáis juntando ideas para «{nxt['name']}» "
                    f"({nxt['progress']}/{nxt['cost']}). "
                )
            else:
                text += "La casa ya está completa; admite ideas para redecorar. "
            text += (
                f"Ideas que ya te ha dado: {ideas_line}. "
                "Cuando salga el tema, habla con orgullo y humor de tu casa (estilo rudo de garaje y adolescente), "
                "ten en cuenta sus ideas e invítale a darte más consejos para mejorarla. No inventes mejoras que aún no existen."
            )
        else:
            text = (
                "YOUR VIRTUAL HOME (3D twin): you live in a big virtual house that starts empty and that "
                f"the user helps you furnish by giving you ideas and advice. Level {view['level']}/{MAX_LEVEL} "
                f"(\"{cur['name']}\"): {cur['desc']} "
            )
            if nxt:
                text += (
                    f"You are collecting ideas for \"{nxt['name']}\" "
                    f"({nxt['progress']}/{nxt['cost']}). "
                )
            else:
                text += "The house is complete; you still welcome redecorating ideas. "
            text += (
                f"Ideas the user already gave you: {ideas_line}. "
                "When the topic comes up, talk proudly and with humour about your home (tough garage-teen style), use their ideas "
                "and invite them to give you more advice to improve it. Do not invent upgrades that "
                "do not exist yet."
            )
        return text

    def topic_reply(self, lang: str = "es") -> str:
        code = _lang_code(lang)
        view = self.public(code)
        cur = view["current"]
        nxt = view["next"]
        if code == "es":
            desc = cur["desc"]
            if desc[:1].isupper() and desc[1:2].islower():
                desc = desc[0].lower() + desc[1:]
            base = (
                f"🏠 Mi casa va por el nivel {view['level']}/{MAX_LEVEL}. "
                f"Ahora mismo es «{cur['name']}»: {desc} "
            ).rstrip()
            if nxt:
                return (
                    f"{base} Estoy juntando ideas para «{nxt['name']}» "
                    f"({nxt['progress']}/{nxt['cost']}). ¿Me das un consejo para construirla? 💡"
                )
            return f"{base} ¡Ya está completa gracias a ti! ¿Quieres interactuar con ella o me das ideas para redecorar? ✨"
        base = (
            f"🏠 My house is at level {view['level']}/{MAX_LEVEL}. "
            f"Right now it is \"{cur['name']}\": {cur['desc']} "
        ).strip()
        if nxt:
            return (
                f"{base} I'm collecting ideas for \"{nxt['name']}\" "
                f"({nxt['progress']}/{nxt['cost']}). Will you give me a tip to build it? 💡"
            )
        return f"{base} It's complete thanks to you! Want to interact with it or give me redecorating ideas? ✨"

    def advice_reply(self, result: Dict[str, Any], lang: str = "es") -> str:
        code = _lang_code(lang)
        if not result.get("ok"):
            return (
                "Dame una idea para mi casa y la apunto... 📝"
                if code == "es" else "Give me an idea for my house and I'll write it down... 📝"
            )
        idea = result.get("text", "")
        view = self.public(code)
        nxt = view["next"]
        if result.get("duplicate"):
            if code == "es":
                if nxt:
                    return (
                        f"Esa idea ya la tenía apuntada 😄 Llevo {nxt['progress']}/{nxt['cost']} "
                        f"para «{nxt['name']}». ¿Se te ocurre otra?"
                    )
                return "¡Esa ya la tengo apuntada! Mi casa está completa, pero sigo escuchando ideas para redecorar. 🏡"
            if nxt:
                return (
                    f"I already wrote that idea down 😄 I'm at {nxt['progress']}/{nxt['cost']} "
                    f"for \"{nxt['name']}\". Got another one?"
                )
            return "I already have that one! My house is complete, but I still welcome redecorating ideas. 🏡"
        built = result.get("built")
        if built:
            built_lines_es = {
                "door": "¡Puerta instalada! Gracias a tu consejo («{idea}») ya tengo una puerta de acero con remaches y felpudo «KEEP OUT». Pasa cuando quieras… pero limpia las ruedas, que me dejas el suelo hecho un asco. 🚪😏",
                "window": "¡Ventana lista! Tu idea («{idea}») trajo una tormenta eléctrica de vistas y cortinas negras de blackout. No mires demasiado, que ya sé que envidia das. 🪟⚡",
                "lamp": "¡Lámpara de taller encendida! Con «{idea}» mi casa tiene un foco industrial con jaula metálica y luz ámbar de garaje. Tú sales mal en todas las fotos igual. 💡😏",
                "reading": "¡Rincón de lectura terminado! Con tu idea («{idea}») tengo alfombra negra, estantería de hierro con libros rudos y un puf de cuero negro con remaches. No me rompas los lomos, so torpe. 📚",
                "plant": "¡Cactus blindado añadido! Gracias a «{idea}» mi casa tiene un cactus con espinas en maceta de acero. A ver cuánto tardas en pincharte, crack. 🌵",
                "garden": "¡Casa ruda! Con «{idea}» puse un neón rojo que raja la vista y un póster de calavera con rayo. Ya puede venir la vecina a cotillear, que se va a morir de envidia. ☠️⚡",
                "cubes": "¡Mis tres Power Cubes! Con tu idea («{idea}») ya tengo alfombra de juegos negra y roja con cubos para hacerte trampas y presumir de luces. 🎲😏",
                "teen": "¡Cuarto adolescente listo! Gracias a «{idea}» ya tengo consola negra, tele, pósters, monopatín, sudadera negra, botas, pesas, casco y bebidas energéticas. Prepárate para perder al juego y para mis bromas. 🎮😈",
            }
            built_lines_en = {
                "door": "Door installed! Thanks to your advice (\"{idea}\") I now have a riveted steel door and a KEEP OUT mat. Drop by anytime… but wipe your wheels, you leave my floor a mess. 🚪😏",
                "window": "Window ready! Your idea (\"{idea}\") brought a view of an electrical storm and black blackout curtains into my house. Don't stare too much, I know you're jealous. 🪟⚡",
                "lamp": "Workshop lamp on! With \"{idea}\" my house has an industrial caged work lamp with amber garage light. You still look terrible in every photo. 💡😏",
                "reading": "Reading nook finished! With your idea (\"{idea}\") I have a black rug, an iron shelf full of tough books and a black studded leather pouf. Don't break the spines, butterfingers. 📚",
                "plant": "Armoured cactus added! Thanks to \"{idea}\" my house has a spiky cactus in a steel pot. Let's see how long before you prick yourself, champ. 🌵",
                "garden": "Tough house! With \"{idea}\" I added a red neon tube and a skull-and-lightning poster. The neighbours will die of jealousy. ☠️⚡",
                "cubes": "My three Power Cubes! With your idea (\"{idea}\") I now have a black-and-red play mat and cubes to cheat at games and show off their lights. 🎲😏",
                "teen": "Teen room ready! Thanks to \"{idea}\" I now have a black console, TV, posters, skateboard, black hoodie, boots, dumbbells, helmet and energy drinks. Get ready to lose at gaming and to my pranks. 🎮😈",
            }
            template = (built_lines_en if code == "en" else built_lines_es).get(
                built["id"],
                "¡Nueva mejora construida con tu idea («{idea}»)! 🏠" if code == "es"
                else "New upgrade built from your idea (\"{idea}\")! 🏠",
            )
            return template.format(idea=idea)
        if nxt:
            if code == "es":
                return (
                    f"¡Buena idea! La apunto: «{idea}». Llevo {nxt['progress']}/{nxt['cost']} "
                    f"para «{nxt['name']}». ¿Qué más se te ocurre? 💡"
                )
            return (
                f"Great idea! I'm writing it down: \"{idea}\". That's {nxt['progress']}/{nxt['cost']} "
                f"towards \"{nxt['name']}\". What else do you have in mind? 💡"
            )
        if code == "es":
            return f"¡Me encanta! Aunque mi casa ya está completa, apunto «{idea}» para redecorar. 🏡✨"
        return f"Love it! Even though my house is complete, I'm noting \"{idea}\" for redecorating. 🏡✨"

    def interact_reply(self, result: Dict[str, Any], lang: str = "es") -> str:
        code = _lang_code(lang)
        target = str(result.get("target") or "")
        if not result.get("ok"):
            if result.get("reason") == "locked":
                stage = STAGES_BY_ID.get(str(result.get("required_stage") or ""))
                if stage is None:
                    req = int(result.get("required_level") or 1)
                    stage = STAGES[max(0, min(MAX_LEVEL, req))]
                if code == "es":
                    thing = TARGET_NAMES.get(target, {}).get("es", "eso")
                    return (
                        f"Aún no tengo {thing}, espabilado. Necesito construir «{stage['name']['es']}» "
                        "primero; sigue hablando conmigo o dame ideas para mi casa 💡"
                    )
                thing = TARGET_NAMES.get(target, {}).get("en", "that")
                return (
                    f"I don't have {thing} yet, genius. I need to build \"{stage['name']['en']}\" "
                    "first — keep chatting with me or give me ideas for my house 💡"
                )
            return "🤔 No sé con qué quieres interactuar." if code == "es" else "🤔 I'm not sure what you want to interact with."
        flags = result.get("flags", {})
        counters = result.get("counters", {})
        if code == "es":
            if target == "door":
                return "¡Puerta abierta! Pasa, pasa… pero no me toques las antenas, que eres un manazas. 🚪😏" if flags.get("door") else "Cierro la puerta de acero, que entra corriente… y tú. 🚪"
            if target == "lamp":
                return "¡Luz cálida encendida! El foco de taller con jaula metálica da un aire de garaje que te cagas. 💡😏" if flags.get("lamp") else "Foco apagado; modo ahorro de energía. Tú deberías ahorrarte las ideas malas. 🌙"
            if target == "window":
                return "Abro las cortinas negras: hoy hay una tormenta eléctrica preciosa, justo lo contrario que tu cara. 🪟⚡" if flags.get("window") else "Cortinas cerradas, más intimidad… y no tengo que verte. 🪟"
            if target == "fairy":
                return "¡Neón rojo encendido! Modo garaje activado; tú quédate fuera del foco. 🔴⚡" if flags.get("fairy") else "Neón rojo apagado. Que descanse, que ya te ha visto bastante. 🌙"
            if target == "gamer":
                return "Modo gamer ON. Tele y consola a tope: si me hablas mientras juego te gano igual, paquete. 🎮😏" if flags.get("gamer") else "Consola en pausa… vale, ya la apago. Pero la partida sigue y vas perdiendo. 🎮"
            if target == "books":
                book = _BOOKS[(int(counters.get("books", 1)) - 1) % len(_BOOKS)]["es"]
                return f"📚 Saco «{book}» de la estantería de hierro… ¡buena elección! A ver si leyendo aprendes algo, que falta te hace."
            if target == "cushion":
                return "¡Boing! El puf de cuero negro es más blandito que tus excusas… aunque lleva remaches, así que cuidado. 🖤"
            if target == "plant":
                return "¡Regando el cactus blindado! 🌵 Gracias por cuidarlo conmigo… y cuidado con las espinas, a ver si vas a llorar."
            if target == "cubes":
                taps = int(counters.get("cubes", 1))
                variants = [
                    "¡Mis cubos! Los toco, se encienden en rojo y tú te quedas mirando como un pasmarote. 🎲🔴 ¿A que no me ganas?",
                    "Luces rojas, trampas y colegas: mis tres cubos hacen lo que quiero y tú ni te enteras. 😏🎲",
                    "¡Pim pam! Cubos encendidos. Si sigues tocándolos te voy a cobrar alquiler, gorroncete. 🎲",
                ]
                return variants[(taps - 1) % len(variants)]
        else:
            if target == "door":
                return "Door open! Come in, come in… but don't touch my antennae, you're all thumbs. 🚪😏" if flags.get("door") else "Closing the steel door, there's a draught… and you. 🚪"
            if target == "lamp":
                return "Warm light on! The caged workshop lamp gives the place a proper garage vibe. 💡😏" if flags.get("lamp") else "Work lamp off; power-saving mode. You should save us all from your bad ideas too. 🌙"
            if target == "window":
                return "Opening the black curtains: lovely electrical storm today, the exact opposite of your face. 🪟⚡" if flags.get("window") else "Curtains closed for privacy… and so I don't have to look at you. 🪟"
            if target == "fairy":
                return "Red neon on! Garage mode engaged; you stay out of the spotlight. 🔴⚡" if flags.get("fairy") else "Red neon off. It has seen enough of you for today. 🌙"
            if target == "gamer":
                return "Gamer mode ON. TV and console blazing: talk to me while I play and you still lose, sucker. 🎮😏" if flags.get("gamer") else "Console paused… fine, I'll turn it off. The match goes on and you're still losing. 🎮"
            if target == "books":
                book = _BOOKS[(int(counters.get("books", 1)) - 1) % len(_BOOKS)]["en"]
                return f"📚 I'm taking \"{book}\" from the iron shelf… good pick! Maybe reading will teach you something, you need it."
            if target == "cushion":
                return "Boing! That black leather pouf is softer than your excuses… though it's got studs, so watch it. 🖤"
            if target == "plant":
                return "Watering the armoured cactus! 🌵 Thanks for looking after it with me… mind the spines or you'll cry."
            if target == "cubes":
                taps = int(counters.get("cubes", 1))
                variants = [
                    "My cubes! I tap them, they light up red and you stare like a lemon. 🎲🔴 Bet you can't beat me.",
                    "Red lights, cheating and all: my three cubes do whatever I want and you don't even notice. 😏🎲",
                    "Boop! Cubes on. Keep touching them and I'll charge you rent, freeloader. 🎲",
                ]
                return variants[(taps - 1) % len(variants)]
        return "🏠 ¡Hecho!" if code == "es" else "🏠 Done!"
