"""Bilingual (ES/EN) natural language command parser.

Maps spoken or typed phrases to robot actions. Returns a Command or None
when the text is not a command (in which case it can be sent to the LLM).

Examples:
    "cozmo avanza 2"      -> Command("forward", seconds=2)
    "cozmo, dance"        -> Command("dance")
    "di hola mundo"       -> Command("say", text="hola mundo")
    "luces rojas"         -> Command("lights", color="red")
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

# Canonical color names -> RGB.
COLORS: Dict[str, Tuple[int, int, int]] = {
    "red": (255, 0, 0),
    "green": (0, 255, 0),
    "blue": (0, 0, 255),
    "white": (255, 255, 255),
    "yellow": (255, 255, 0),
    "purple": (128, 0, 128),
    "orange": (255, 165, 0),
    "off": (0, 0, 0),
}

COLOR_WORDS: Dict[str, str] = {
    # ES
    "rojo": "red", "roja": "red", "rojos": "red", "rojas": "red",
    "verde": "green", "verdes": "green",
    "azul": "blue", "azules": "blue",
    "blanco": "white", "blanca": "white",
    "amarillo": "yellow", "amarilla": "yellow",
    "morado": "purple", "morada": "purple", "violeta": "purple",
    "naranja": "orange", "anaranjado": "orange",
    "apagadas": "off", "apagado": "off", "apaga": "off",
    # EN
    "red": "red", "green": "green", "blue": "blue", "white": "white",
    "yellow": "yellow", "purple": "purple", "orange": "orange", "off": "off",
}

WORD_NUMBERS: Dict[str, int] = {
    "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}

# Command keywords: action -> trigger words (all lowercase, ES + EN).
KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "forward": ("adelante", "avanza", "avanzar", "recto", "forward", "ahead", "straight"),
    "backward": ("atrás", "atras", "retrocede", "retroceder", "backward", "back", "reverse"),
    "left": ("izquierda", "left"),
    "right": ("derecha", "right"),
    "dance": ("baila", "bailar", "danza", "dance", "jump", "salta"),
    "look": ("mira", "explora", "busca", "look", "explore", "search"),
    "social": (
        "mira a la gente", "mira a las personas", "mira a la gente de alrededor",
        "busca personas", "busca gente", "busca caras", "mira caras",
        "busca claras", "mira claras",
        "encuentra caras", "saluda a la gente", "saluda a las personas", "saluda",
        "observa a la gente", "juzga a la gente", "escanea la habitacion",
        "escanea la habitación", "quien hay aqui", "quién hay aquí",
        "mirar y saludar", "greet people", "find people", "scan the room",
        "look at people", "judge people", "social mode",
    ),
    "leave_charger": (
        "sal del cargador", "sácate del cargador", "sacate del cargador",
        "bájate del cargador", "bajate del cargador", "sal de la base",
        "quítate del cargador", "quitate del cargador", "leave the charger",
        "get off the charger",
    ),
    "photo": ("foto", "photo", "picture", "captura"),
    "learn_face": (
        "aprende mi cara", "memoriza mi cara", "recuerda mi cara", "guarda mi cara",
        "learn my face", "remember my face", "memorize my face", "save my face",
    ),
    "sleep": ("duerme", "dormir", "descansa", "sleep", "night", "buenas"),
    "happy": ("feliz", "alegre", "happy", "cheer"),
    "sad": ("triste", "sad"),
    "mood": ("cómo estás", "como estas", "qué tal", "que tal", "how are you", "mood", "feeling"),
    "lift_up": ("sube brazo", "brazo arriba", "levanta", "lift up", "raise lift"),
    "lift_down": ("baja brazo", "brazo abajo", "lift down", "lower lift"),
    "head_up": ("cabeza arriba", "levanta cabeza", "head up", "look up"),
    "head_down": ("cabeza abajo", "baja cabeza", "head down", "look down"),
    "cube_search": ("busca el cubo", "busca cubo", "find the cube", "find cube"),
    "cube_approach": ("acércate al cubo", "acercate al cubo", "ve al cubo", "approach the cube", "go to the cube"),
    "cube_push": ("empuja el cubo", "empuja cubo", "push the cube", "push cube"),
    "cube_pickup": ("levanta el cubo", "levanta cubo", "pick up the cube", "pick up cube", "pickup cube"),
    "cube_play": ("juega con el cubo", "jugar con el cubo", "play with the cube", "play with cube"),
    "cube_line": ("pon el cubo en línea", "ponlos en línea", "alinea el cubo", "line up the cube", "line up the cubes"),
    "cube_bring": ("trae el cubo", "tráeme el cubo", "traeme el cubo", "bring the cube", "fetch the cube"),
    "cube_stack": ("apila los cubos", "apilar cubos", "apila el cubo", "stack the cubes", "stack cubes"),
    "sing": ("canta una canción", "canta una cancion", "canta algo", "canta por favor", "cántame", "cantame", "canta una", "sing a song", "sing something", "sing me", "sing a rude"),
    "bollos_joke": ("cuenta el chiste del enano", "chiste del enano", "enano peludo", "cuantos bollos", "cuántos bollos", "bollos se saco", "bollos se sacó", "how many clumps", "hairy dwarf"),
    # Voice mode switches: "cambia a modo conversación/mascota/juego…"
    "mode_conv_free": ("modo conversación", "modo conversacion", "modo manos libres", "manos libres", "modo libre", "conversation mode", "hands-free mode", "hands free mode"),
    "mode_conv_button": ("modo por botón", "modo por boton", "modo botón", "modo boton", "push-to-talk", "push to talk", "button mode"),
    "mode_conv_keyword": ("modo palabra clave", "modo por palabra clave", "modo cambio", "modo turnos", "modo keyword", "keyword mode", "turn mode"),
    "mode_wake": ("modo wake", "wake mode"),
    "mode_pet_on": ("modo mascota", "activa mascota", "enciende mascota", "pet mode"),
    "mode_pet_off": ("sal de modo mascota", "sal del modo mascota", "apaga mascota", "desactiva mascota", "pet off", "stop pet mode"),
    "mode_game": ("modo juego", "modo de juego", "game mode"),
    "stop_search": (
        "para de buscar", "deja de buscar", "cancela la búsqueda",
        "cancela la busqueda", "detén la búsqueda", "deten la busqueda",
        "stop searching", "cancel search", "stop search",
    ),
    "know_me": (
        "qué sabes de mí", "que sabes de mi", "qué recuerdas de mí",
        "que recuerdas de mi", "qué sabes sobre mí", "que sabes sobre mi",
        "me conoces", "cómo me llamo", "como me llamo", "quién soy",
        "quien soy", "what do you know about me", "what do you remember about me",
        "do you know me", "what's my name", "whats my name", "who am i",
    ),
}

ACTIVATION_WORDS = ("cozmo", "cosmo", "robot", "ok")

# Pet-mode target search: "busca las llaves", "busca a Alejo", "find the cup".
_FIND_ES_RE = re.compile(
    r"^(?:busca|buscame|búscame|encuentra|encontrame|encuéntrame|localiza)\s+(.+)$"
)
_FIND_EN_RE = re.compile(r"^(?:find|look for|locate)\s+(.+)$")
_FIND_SKIP_WORDS = {
    "cubo", "cubos", "cube", "cubes", "cara", "caras", "gente", "persona",
    "personas", "face", "faces", "people", "person", "google", "internet",
    "web", "alrededor", "around",
}


def _parse_find_target(text: str) -> Optional[str]:
    """Target phrase for pet search mode, or None for other 'busca' commands."""
    match = _FIND_ES_RE.match(text) or _FIND_EN_RE.match(text)
    if not match:
        return None
    target = match.group(1).strip(" ¿?¡!.,")
    if not target:
        return None
    if any(word in target.split() for word in _FIND_SKIP_WORDS):
        return None
    return target


# Semantic camera intent: ONLY phrases that actually ask Cozmo to look /
# turn the camera on may wake the camera by voice (never any random word).
_CAMERA_RE = re.compile(
    r"(m[ií]rame|m[ií]ranos"
    r"|activ\w*\s+(la\s+|tu\s+)?c[aá]mara|enc[ií]end\w*\s+(la\s+|tu\s+)?c[aá]mara"
    r"|prend\w*\s+(la\s+|tu\s+)?c[aá]mara|necesito que actives"
    r"|look at me|look here|turn on (the |your )?camera"
    r"|activate (the |your )?camera|switch on (the |your )?camera"
    r"|camera on\b|show me your (face|camera))"
)


def is_camera_request(text: str) -> bool:
    """True only for explicit look-at-me / turn-your-camera-on phrases."""
    return bool(_CAMERA_RE.search((text or "").lower()))


@dataclass
class Command:
    """A parsed robot command."""

    action: str
    number: Optional[float] = None
    text: str = ""
    color: Optional[str] = None
    raw: str = field(default="")

    def describe(self, lang: str = "es") -> str:
        """Human-readable summary of the parsed command."""
        descriptions = {
            "forward": {"es": f"adelante {self.number or 1}s", "en": f"forward {self.number or 1}s"},
            "backward": {"es": f"atrás {self.number or 1}s", "en": f"backward {self.number or 1}s"},
            "left": {"es": f"girar izquierda {self.number or 90}°", "en": f"turn left {self.number or 90}°"},
            "right": {"es": f"girar derecha {self.number or 90}°", "en": f"turn right {self.number or 90}°"},
            "dance": {"es": "bailar", "en": "dance"},
            "look": {"es": "mirar alrededor", "en": "look around"},
            "social": {"es": "mirar y juzgar a la gente", "en": "scan and judge people"},
            "leave_charger": {"es": "pedir salir del cargador", "en": "ask to leave the charger"},
            "photo": {"es": "tomar foto", "en": "take photo"},
            "search": {"es": f"buscar «{self.text}» (con burla)", "en": f"search \"{self.text}\" (with mockery)"},
            "camera_on": {"es": "activar la cámara y mirarme", "en": "turn the camera on and look at me"},
            "show_text": {"es": f"mostrar «{self.text}» en la cara", "en": f"show \"{self.text}\" on the face"},
            "learn_face": {"es": f"aprender cara de {self.text or 'la persona'}", "en": f"learn {self.text or 'the person'}'s face"},
            "sleep": {"es": "ir a dormir", "en": "go to sleep"},
            "happy": {"es": "ponerse feliz", "en": "be happy"},
            "sad": {"es": "ponerse triste", "en": "be sad"},
            "mood": {"es": "decir su estado", "en": "say mood"},
            "lift_up": {"es": "subir brazo", "en": "lift up"},
            "lift_down": {"es": "bajar brazo", "en": "lift down"},
            "head_up": {"es": "cabeza arriba", "en": "head up"},
            "head_down": {"es": "cabeza abajo", "en": "head down"},
            "cube_search": {"es": "buscar el cubo", "en": "find the cube"},
            "cube_approach": {"es": "acercarse al cubo", "en": "approach the cube"},
            "cube_push": {"es": "empujar el cubo", "en": "push the cube"},
            "cube_pickup": {"es": "levantar el cubo", "en": "pick up the cube"},
            "cube_play": {"es": "jugar con el cubo", "en": "play with the cube"},
            "cube_line": {"es": "poner el cubo en línea", "en": "line up the cube"},
            "cube_bring": {"es": "traer el cubo", "en": "bring the cube"},
            "cube_stack": {"es": "apilar los cubos", "en": "stack the cubes"},
            "sing": {"es": "cantar una canción grosera", "en": "sing a rude song"},
            "bollos_joke": {"es": "contar el chiste del enano peludo", "en": "tell the hairy dwarf joke"},
            "mode_conv_free": {"es": "modo conversación (manos libres)", "en": "conversation mode (hands-free)"},
            "mode_conv_button": {"es": "modo conversación por botón", "en": "push-to-talk mode"},
            "mode_conv_keyword": {"es": "modo conversación por palabra clave (cambio)", "en": "keyword-turn conversation mode (over)"},
            "mode_wake": {"es": "modo wake (decir «Cozmo»)", "en": "wake-word mode"},
            "mode_pet_on": {"es": "modo mascota", "en": "pet mode"},
            "mode_pet_off": {"es": "salir del modo mascota", "en": "leave pet mode"},
            "mode_game": {"es": "modo juego (cubos)", "en": "game mode (cubes)"},
            "find_target": {"es": f"buscar «{self.text}» por la habitación", "en": f"search the room for \"{self.text}\""},
            "stop_search": {"es": "cancelar la búsqueda", "en": "cancel the search"},
            "know_me": {"es": "contar lo que sabe de ti", "en": "tell you what he knows about you"},
            "remember_fact": {"es": f"recordar «{self.text}»", "en": f"remember \"{self.text}\""},
            "mode_google": {"es": "modo búsqueda en Google", "en": "Google search mode"},
            "say": {"es": f"decir «{self.text}»", "en": f"say «{self.text}»"},
            "lights": {"es": f"luces {self.color}", "en": f"lights {self.color}"},
        }
        entry = descriptions.get(self.action, {"es": self.action, "en": self.action})
        return entry.get(lang, entry["en"])


def _normalize(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[¿?¡!.,;:]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _strip_activation(text: str) -> str:
    """Remove leading activation words like 'cozmo,' or 'hey robot'."""
    words = text.split()
    while words and words[0] in ACTIVATION_WORDS:
        words.pop(0)
    return " ".join(words)


def _extract_number(text: str) -> Optional[float]:
    match = re.search(r"\d+(?:\.\d+)?", text)
    if match:
        return float(match.group())
    for word in text.split():
        if word in WORD_NUMBERS:
            return float(WORD_NUMBERS[word])
    return None


def parse(text: str) -> Optional[Command]:
    """Parse text into a Command, or None if it is not a robot command."""
    if not text:
        return None
    raw = text
    text = _strip_activation(_normalize(text))
    if not text:
        return None

    number = _extract_number(text)
    tokens = set(text.split())

    # "learn my face as Alejo" — capture the name after como/llamado/called.
    learn_triggers = KEYWORDS["learn_face"]
    if any(trigger in text for trigger in learn_triggers):
        match = re.search(
            r"\b(?:como|llamado|llamada|named|called|as)\s+([a-záéíóúñü]+(?:\s+[a-záéíóúñü]+)?)\s*$",
            text,
        )
        name = match.group(1).title() if match else ""
        return Command("learn_face", text=name, raw=raw)

    # Explicit long-term memory: "recuerda que ...", "remember that ...".
    for trigger in (
        "recuerda que ", "acuérdate de que ", "acuerdate de que ",
        "acuérdate que ", "acuerdate que ", "apunta que ", "apunta: ",
        "remember that ", "remember ",
    ):
        if text.startswith(trigger):
            payload = text[len(trigger):].strip()
            if payload:
                return Command("remember_fact", text=payload, raw=raw)

    # "show X" / "muestra X" — put text on Cozmo's OLED face.
    for trigger in ("muestra ", "muestre ", "show "):
        if text.startswith(trigger):
            payload = text[len(trigger):].strip()
            if payload:
                return Command("show_text", text=payload.upper()[:14], raw=raw)

    # "say X" / "di X" — keep the remainder verbatim.
    for trigger in ("di ", "dec ", "say ", "repite "):
        if text.startswith(trigger):
            payload = text[len(trigger):].strip()
            if payload:
                return Command("say", text=payload, raw=raw)

    # "Google it" style requests: Cozmo mocks the request (no internet on
    # Cozmo's WiFi anyway), then answers from the local LLM if available.
    if is_camera_request(text):
        return Command("camera_on", raw=raw)

    # "Google mode" entry: bare "modo google" asks what to search (the hub
    # then listens for the query); with a trailing query it searches directly.
    for _trig in (
        "modo google", "google mode", "modo búsqueda", "modo busqueda",
        "modo buscador", "search mode",
    ):
        if _trig in text:
            rest = text.replace(_trig, " ").strip()
            for _ in range(4):
                stripped = rest
                for _filler in ("cambia a", "activa", "enciende", "cambia", "pon", "entra en", "el", "a", "the", "por favor", "please"):
                    if rest == _filler:
                        stripped = ""
                        break
                    if rest.startswith(_filler + " "):
                        stripped = rest[len(_filler):].strip()
                        break
                if stripped == rest:
                    break
                rest = stripped
            if rest:
                return Command("search", text=rest, raw=raw)
            return Command("mode_google", raw=raw)

    search_phrases = [
        "busca en google", "busca en internet", "en google", "en internet",
        "en la web", "googlea", "google", "search google for",
        "search for", "search the web for", "look up",
    ]
    for phrase in search_phrases:
        if phrase in text:
            query = text.replace(phrase, " ").strip()
            query = re.sub(r"^(por favor|please)\s+", "", query).strip()
            return Command("search", text=query or text, raw=raw)

    # Pet-mode target search ("busca las llaves", "encuentra a Alejo").
    find_target = _parse_find_target(text)
    if find_target:
        return Command("find_target", text=find_target, raw=raw)

    # Lights: needs a light keyword + a color word.
    if tokens & {"luz", "luces", "light", "lights", "lámpara", "lampara"}:
        for word in tokens:
            if word in COLOR_WORDS:
                return Command("lights", color=COLOR_WORDS[word], raw=raw)

    # Keyword commands (longest trigger match wins so "cabeza arriba" beats "arriba").
    best: Optional[Tuple[str, str]] = None  # (action, trigger)
    for action, triggers in KEYWORDS.items():
        for trigger in triggers:
            if trigger in text:
                if best is None or len(trigger) > len(best[1]):
                    best = (action, trigger)
    if best:
        return Command(best[0], number=number, raw=raw)

    return None
