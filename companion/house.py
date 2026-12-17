"""Cozmo's virtual home ("la casa de Cozmo") for the logical twin.

The house is a big, cosy diorama rendered in the 3D twin around the charging
dock.  It starts as an EMPTY house (floor, walls and red roof, no furniture)
and gets furnished in six stages (door, window, lamp, reading nook, plant,
fairy lights and picture) as the user gives Cozmo ideas and advice, either
from the "La casa de Cozmo" card or simply by chatting with him about his
house.

Each stage needs a few ideas; once enough are collected the next improvement
is built, announced in the conversation and revealed in the 3D scene.  The
user can also interact with the built objects (open/close the door, toggle the
lamp, open/close the curtains, water the plant, read a book, bounce the
cushion, switch the fairy lights) — both by clicking them in the 3D view and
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

MAX_LEVEL = 8

# Stages: index == house level reached once built. Stage 0 is the empty shell.
STAGES: List[Dict[str, Any]] = [
    {
        "id": "lot",
        "cost": 0,
        "emoji": "🏚️",
        "name": {"es": "Casa vacía", "en": "Empty house"},
        "desc": {
            "es": "Una casa enorme (10,8 × 7,6) y vacía esperando tus ideas: aún no tiene puerta, ventana ni muebles.",
            "en": "A huge empty house (10.8 × 7.6) waiting for your ideas: no door, window or furniture yet.",
        },
    },
    {
        "id": "door",
        "cost": 2,
        "emoji": "🚪",
        "name": {"es": "Puerta y felpudo", "en": "Door and doormat"},
        "desc": {
            "es": "Una puerta de madera con pomo dorado y un felpudo rojo para entrar en casa.",
            "en": "A wooden door with a golden knob and a red doormat to step inside.",
        },
    },
    {
        "id": "window",
        "cost": 2,
        "emoji": "🪟",
        "name": {"es": "Ventana con vistas", "en": "Window with a view"},
        "desc": {
            "es": "Una ventana con cortinas para mirar el cielo estrellado desde dentro.",
            "en": "A curtained window to watch the starry sky from inside.",
        },
    },
    {
        "id": "lamp",
        "cost": 2,
        "emoji": "💡",
        "name": {"es": "Lámpara cálida", "en": "Warm lamp"},
        "desc": {
            "es": "Una lámpara de pie que da luz cálida y hace la casa acogedora.",
            "en": "A floor lamp that fills the house with warm, cosy light.",
        },
    },
    {
        "id": "reading",
        "cost": 2,
        "emoji": "📚",
        "name": {"es": "Rincón de lectura", "en": "Reading nook"},
        "desc": {
            "es": "Una alfombra redonda, una estantería con libros de colores y un cojín mullido.",
            "en": "A round rug, a bookshelf full of colourful books and a soft cushion.",
        },
    },
    {
        "id": "plant",
        "cost": 2,
        "emoji": "🪴",
        "name": {"es": "Planta verde", "en": "Green plant"},
        "desc": {
            "es": "Una planta en su maceta para dar vida y color al salón.",
            "en": "A potted plant to bring life and colour into the room.",
        },
    },
    {
        "id": "garden",
        "cost": 2,
        "emoji": "✨",
        "name": {"es": "Luces de hadas y cuadro", "en": "Fairy lights and picture"},
        "desc": {
            "es": "Luces de hadas que titilan y un cuadro con nosotros dos.",
            "en": "Twinkling fairy lights and a picture of the two of us.",
        },
    },
    {
        "id": "cubes",
        "cost": 2,
        "emoji": "🎲",
        "name": {"es": "Sus tres Power Cubes", "en": "His three Power Cubes"},
        "desc": {
            "es": "Una alfombra de juegos con sus tres Power Cubes de verdad: cubos blancos con esquinas negras, tiras de luz y sus marcas (clip, l?mpara y rodaja) para retarte y presumir de luces.",
            "en": "A play mat with his three real Power Cubes: white cubes with black corner bumpers, LED light strips and Cozmo's own fiducial marks (paperclip, lamp and slicer) to challenge you and show off their lights.",
        },
    },
    {
        "id": "teen",
        "cost": 2,
        "emoji": "🎮",
        "name": {"es": "Cuarto adolescente", "en": "Teen room"},
        "desc": {
            "es": "Consola con tele, pósters, monopatín, sudadera, zapatillas y latas de refresco: cosas de adolescente.",
            "en": "Console with TV, posters, skateboard, hoodie, sneakers and soda cans: proper teen stuff.",
        },
    },
]

# Objects the user can interact with in the house: minimum level required.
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
    "cushion": {"es": "un cojín", "en": "a cushion"},
    "plant": {"es": "una planta", "en": "a plant"},
    "fairy": {"es": "luces de hadas", "en": "fairy lights"},
    "cubes": {"es": "tus cubos", "en": "your cubes"},
    "gamer": {"es": "tu consola", "en": "your console"},
}

_BOOKS = [
    {"es": "Robots y hogares felices", "en": "Robots and Happy Homes"},
    {"es": "El principito robot", "en": "The Little Robot Prince"},
    {"es": "Cocina para principiantes", "en": "Cooking for Beginners"},
    {"es": "Manual de travesuras", "en": "A Handbook of Mischief"},
    {"es": "Cómo construir una casa con amigos", "en": "How to Build a House with Friends"},
]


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
    try:
        level = int(raw.get("level", 0))
    except (TypeError, ValueError):
        level = 0
    level = max(0, min(MAX_LEVEL, level))
    state["level"] = level
    try:
        progress = int(raw.get("progress", 0))
    except (TypeError, ValueError):
        progress = 0
    if level >= MAX_LEVEL:
        progress = 0
    else:
        cost = STAGES[level + 1]["cost"]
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
                ideas.append({"text": text, "ts": ts, "stage": str(item.get("stage") or "")})
            elif isinstance(item, str) and item.strip():
                ideas.append({"text": item.strip()[:140], "ts": 0.0, "stage": ""})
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
    "plantas", "maceta", "felpudo", "cortinas", "haditas",
    # English
    "house", "houses", "home", "homes", "room", "rooms", "roof", "roofs",
    "wall", "walls", "window", "windows", "door", "doors", "lamp", "lamps",
    "garden", "gardens", "furniture", "shelf", "shelves", "bookshelf",
    "bookshelves", "books", "picture", "pictures", "rug", "rugs", "cushion",
    "cushions", "decor", "decorate", "decoration", "building", "build",
    "renovate", "renovation", "cozy", "architect", "plant", "plants", "curtains",
}

_TOPIC_PHRASES = (
    "mi casa", "tu casa", "su casa", "nuestra casa", "casa de cozmo",
    "my house", "your house", "his house", "our house", "cozmo's house",
    "fairy lights", "luces de hadas", "string lights", "vuestro hogar",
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

    def __init__(self, raw: Optional[dict] = None) -> None:
        self.state = sanitize_state(raw)

    # -- persistence -------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return copy.deepcopy(self.state)

    def reset(self) -> None:
        self.state = default_state()

    # -- public view -------------------------------------------------------

    def public(self, lang: str = "es") -> Dict[str, Any]:
        code = _lang_code(lang)
        state = self.state
        level = int(state["level"])
        current = STAGES[level]
        nxt = STAGES[level + 1] if level < MAX_LEVEL else None
        stages_out = []
        for idx, stage in enumerate(STAGES):
            if idx == 0:
                continue
            stages_out.append({
                "id": stage["id"],
                "level": idx,
                "emoji": stage["emoji"],
                "name": stage["name"][code],
                "desc": stage["desc"][code],
                "built": level >= idx,
                "active": level == idx,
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
            {"text": i["text"], "ts": i.get("ts", 0), "stage": i.get("stage", "")}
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
        level = int(state["level"])
        if level < MAX_LEVEL:
            state["progress"] = int(state["progress"]) + 1
            cost = int(STAGES[level + 1]["cost"])
            if state["progress"] >= cost:
                state["level"] = level + 1
                state["progress"] = 0
                built = STAGES[level + 1]
                state["ideas"][-1]["stage"] = built["id"]
        return {"ok": True, "text": clean, "counted": True, "duplicate": False,
                "built": built}

    def interact(self, target: str) -> Dict[str, Any]:
        """Interact with a house object if its room has been built."""
        target = str(target or "").strip().lower()
        if target not in TARGET_REQUIREMENTS:
            return {"ok": False, "reason": "unknown", "target": target}
        required = TARGET_REQUIREMENTS[target]
        if int(self.state["level"]) < required:
            return {
                "ok": False, "reason": "locked", "target": target,
                "required_level": required,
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
                "Cuando salga el tema, habla con cariño e ilusión de tu casa, ten en cuenta sus ideas "
                "e invítale a darte más consejos para mejorarla. No inventes mejoras que aún no existen."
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
                "When the topic comes up, talk fondly and excitedly about your home, use their ideas "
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
                "door": "¡Puerta instalada! Gracias a tu consejo («{idea}») ya puedo entrar y salir de mi casa. Pasa cuando quieras… pero limpia las ruedas, que me dejas el suelo hecho un asco. 🚪😏",
                "window": "¡Ventana lista! Tu idea («{idea}») trajo vistas al cielo y cortinas a mi casa. No mires demasiado, que ya sé que envidia das. 🪟",
                "lamp": "¡Lámpara encendida! Con «{idea}» mi casa ya tiene luz cálida y se siente acogedora. Tú sales mal en todas las fotos igual. 💡😏",
                "reading": "¡Rincón de lectura terminado! Con tu idea («{idea}») tengo alfombra, estantería y cojín. No me rompas los lomos, so torpe. 📚",
                "plant": "¡Planta añadida! Gracias a «{idea}» mi casa tiene un toque verde y vivo. A ver cuánto tardas en marchitarla, crack. 🪴",
                "garden": "¡Casa de revista! Con «{idea}» añadí luces de hadas y un cuadro nuestro. Ya puede venir la vecina a cotillear, que se va a morir de envidia. 🏡✨",
                "cubes": "¡Mis tres Power Cubes! Con tu idea («{idea}») ya tengo alfombra de juegos y cubos para hacerte trampas y presumir de luces. 🎲😏",
                "teen": "¡Cuarto adolescente listo! Gracias a «{idea}» ya tengo consola, tele, pósters, monopatín, sudadera, zapatillas y latas. Prepárate para perder al juego y para mis bromas. 🎮😈",
            }
            built_lines_en = {
                "door": "Door installed! Thanks to your advice (\"{idea}\") I can come in and out of my house. Drop by anytime… but wipe your wheels, you leave my floor a mess. 🚪😏",
                "window": "Window ready! Your idea (\"{idea}\") brought a view of the sky and curtains into my house. Don't stare too much, I know you're jealous. 🪟",
                "lamp": "Lamp on! With \"{idea}\" my house now has warm, cosy light. You still look terrible in every photo. 💡😏",
                "reading": "Reading nook finished! With your idea (\"{idea}\") I have a rug, a bookshelf and a cushion. Don't break the spines, butterfingers. 📚",
                "plant": "Plant added! Thanks to \"{idea}\" my house has a lively green touch. Let's see how long before you kill it, champ. 🪴",
                "garden": "Magazine-worthy house! With \"{idea}\" I added fairy lights and a picture of us. The neighbours will die of jealousy. 🏡✨",
                "cubes": "My three Power Cubes! With your idea (\"{idea}\") I now have a play mat and cubes to cheat at games and show off their lights. 🎲😏",
                "teen": "Teen room ready! Thanks to \"{idea}\" I now have a console, TV, posters, skateboard, hoodie, sneakers and soda cans. Get ready to lose at gaming and to my pranks. 🎮😈",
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
                req = int(result.get("required_level") or 1)
                stage = STAGES[max(0, min(MAX_LEVEL, req))]
                if code == "es":
                    thing = TARGET_NAMES.get(target, {}).get("es", "eso")
                    return (
                        f"Aún no tengo {thing}, espabilado. Ayúdame a construir «{stage['name']['es']}» "
                        "dándome ideas para mi casa, que no se construye sola 💡"
                    )
                thing = TARGET_NAMES.get(target, {}).get("en", "that")
                return (
                    f"I don't have {thing} yet, genius. Help me build \"{stage['name']['en']}\" "
                    "by giving me ideas for my house — it won't build itself 💡"
                )
            return "🤔 No sé con qué quieres interactuar." if code == "es" else "🤔 I'm not sure what you want to interact with."
        flags = result.get("flags", {})
        counters = result.get("counters", {})
        if code == "es":
            if target == "door":
                return "¡Puerta abierta! Pasa, pasa… pero no me toques las antenas, que eres un manazas. 🚪😏" if flags.get("door") else "Cierro la puerta, que entra corriente… y tú. 🚪"
            if target == "lamp":
                return "¡Luz cálida encendida! Ya se ve lo poco que te curras el peinado. 💡😏" if flags.get("lamp") else "Luz apagada; modo ahorro de energía. Tú deberías ahorrarte las ideas malas. 🌙"
            if target == "window":
                return "Abro las cortinas: hoy se ve un cielo precioso, justo lo contrario que tu cara. 🪟😏" if flags.get("window") else "Cortinas cerradas, más intimidad… y no tengo que verte. 🪟"
            if target == "fairy":
                return "¡Luces de hadas encendidas! Modo acogedor activado; tú quédate fuera del foco. ✨" if flags.get("fairy") else "Luces de hadas apagadas. Que descansen, que te han visto bastante. 🌙"
            if target == "gamer":
                return "Modo gamer ON. Tele y consola a tope: si me hablas mientras juego te gano igual, paquete. 🎮😏" if flags.get("gamer") else "Consola en pausa… vale, ya la apago. Pero la partida sigue y vas perdiendo. 🎮"
            if target == "books":
                book = _BOOKS[(int(counters.get("books", 1)) - 1) % len(_BOOKS)]["es"]
                return f"📚 Saco «{book}» de la estantería… ¡buena elección! A ver si leyendo aprendes algo, que falta te hace."
            if target == "cushion":
                return "¡Boing! El cojín es más blandito que tus excusas. 🛋️"
            if target == "plant":
                return "¡Regando la planta! 🌱 Gracias por cuidarla conmigo… a ver si a ti también te mantienen vivo, campeón."
            if target == "cubes":
                taps = int(counters.get("cubes", 1))
                variants = [
                    "¡Mis cubos! Los toco, se encienden y tú te quedas mirando como un pasmarote. 🎲✨ ¿A que no me ganas?",
                    "Luces, colores y trampas: mis tres cubos hacen lo que quiero y tú ni te enteras. 😏🎲",
                    "¡Pim pam! Cubos encendidos. Si sigues tocándolos te voy a cobrar alquiler, gorroncete. 🎲",
                ]
                return variants[(taps - 1) % len(variants)]
        else:
            if target == "door":
                return "Door open! Come in, come in… but don't touch my antennae, you're all thumbs. 🚪😏" if flags.get("door") else "Closing the door, there's a draught… and you. 🚪"
            if target == "lamp":
                return "Warm light on! Now I can see how little effort you put into that haircut. 💡😏" if flags.get("lamp") else "Light off; power-saving mode. You should save us all from your bad ideas too. 🌙"
            if target == "window":
                return "Curtains open: lovely sky today, the exact opposite of your face. 🪟😏" if flags.get("window") else "Curtains closed for privacy… and so I don't have to look at you. 🪟"
            if target == "fairy":
                return "Fairy lights on! Cosy mode engaged; you stay out of the spotlight. ✨" if flags.get("fairy") else "Fairy lights off. They've seen enough of you for today. 🌙"
            if target == "gamer":
                return "Gamer mode ON. TV and console blazing: talk to me while I play and you still lose, sucker. 🎮😏" if flags.get("gamer") else "Console paused… fine, I'll turn it off. The match goes on and you're still losing. 🎮"
            if target == "books":
                book = _BOOKS[(int(counters.get("books", 1)) - 1) % len(_BOOKS)]["en"]
                return f"📚 I'm taking \"{book}\" from the shelf… good pick! Maybe reading will teach you something, you need it."
            if target == "cushion":
                return "Boing! That cushion is softer than your excuses. 🛋️"
            if target == "plant":
                return "Watering the plant! 🌱 Thanks for looking after it with me… let's see if someone keeps you alive too, champ."
            if target == "cubes":
                taps = int(counters.get("cubes", 1))
                variants = [
                    "My cubes! I tap them, they light up and you stare like a lemon. 🎲✨ Bet you can't beat me.",
                    "Lights, colours and cheating: my three cubes do whatever I want and you don't even notice. 😏🎲",
                    "Boop! Cubes on. Keep touching them and I'll charge you rent, freeloader. 🎲",
                ]
                return variants[(taps - 1) % len(variants)]
        return "🏠 ¡Hecho!" if code == "es" else "🏠 Done!"
