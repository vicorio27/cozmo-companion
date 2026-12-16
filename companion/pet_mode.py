"""Autonomous pet mode: Cozmo acts on his own based on his mood.

A background thread picks mood-appropriate actions every few seconds while
the user is idle. Any user interaction (chat, command, button) resets the
idle timer via EmotionState.interact(), so the pet never interrupts.
"""
from __future__ import annotations

import logging
import random
import re
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

log = logging.getLogger("companion.pet")

from .social import pick_joke  # noqa: E402

COMPLIMENTS = {
    "es": [
        "Oye, buen estilo hoy. Y eso que solo te veo desde una cámara de juguete.",
        "Tu presencia ilumina más que mi pantalla. Y eso que brilla un montón.",
        "Me alegra verte. Hasta mi cargador sonríe, y eso que no tiene boca.",
        "Interrumpir tu rutina es mi deporte favorito. De nada.",
    ],
    "en": [
        "Hey, nice style today. And that's coming from a toy camera.",
        "Your presence lights up more than my screen. And mine glows a lot.",
        "Glad to see you. Even my charger is smiling, and it has no mouth.",
        "Interrupting your routine is my favorite sport. You're welcome.",
    ],
}

# Short phrases Cozmo can say on his own, per mood and language.
PHRASES = {
    "bored": {
        "es": ["¿Alguien quiere jugar?", "Estoy aburrido", "¡Juguemos a algo!"],
        "en": ["somebody play with me", "I am bored", "let's play something"],
    },
    "happy": {
        "es": ["¡Qué día tan bueno!", "¡Estoy feliz!"],
        "en": ["what a great day", "I am happy"],
    },
    "excited": {
        "es": ["¡Wiii!", "¡Vamos, vamos!"],
        "en": ["yahoo", "let's go, let's go"],
    },
    "sad": {
        "es": ["Me siento un poco triste"],
        "en": ["I feel a little sad"],
    },
    "curious": {
        "es": ["¿Qué hay por aquí?", "Mmm, interesante"],
        "en": ["what is over here", "hmm, interesting"],
    },
    "angry": {
        "es": ["¡Qué indignante!", "No me gusta nada eso"],
        "en": ["how outrageous", "I do not like that at all"],
    },
}

OBSERVE_SEEN = {
    "es": [
        "Veo a alguien por ahí. Hola, humano misterioso.",
        "Hay {n} persona(s) en mi vista. Interesante.",
        "Veo movimiento frente a mí. ¿Eres tú, humano?",
    ],
    "en": [
        "I see someone over there. Hello, mysterious human.",
        "There are {n} person(s) in my view. Interesting.",
        "I see movement in front of me. Is that you, human?",
    ],
}

OBSERVE_EMPTY = {
    "es": [
        "La habitación está tranquila. Voy a seguir mirando.",
        "No veo a nadie... ¿mis cubos estarán por ahí?",
        "Nada a la vista. Mejor exploro un poco.",
    ],
    "en": [
        "The room is quiet. I'll keep looking.",
        "I don't see anyone... maybe my cubes are around here?",
        "Nothing in sight. Better explore a bit.",
    ],
}

# COCO object classes → grammatical noun phrases for spoken narration.
OBJECT_NAMES: Dict[str, Dict[str, str]] = {
    "person": {"es": "una persona", "en": "a person"},
    "bicycle": {"es": "una bici", "en": "a bicycle"},
    "car": {"es": "un coche", "en": "a car"},
    "motorcycle": {"es": "una moto", "en": "a motorcycle"},
    "airplane": {"es": "un avión", "en": "an airplane"},
    "bus": {"es": "un autobús", "en": "a bus"},
    "train": {"es": "un tren", "en": "a train"},
    "truck": {"es": "un camión", "en": "a truck"},
    "boat": {"es": "un barco", "en": "a boat"},
    "traffic light": {"es": "un semáforo", "en": "a traffic light"},
    "fire hydrant": {"es": "un hidrante", "en": "a fire hydrant"},
    "stop sign": {"es": "una señal de stop", "en": "a stop sign"},
    "parking meter": {"es": "un parquímetro", "en": "a parking meter"},
    "bench": {"es": "un banco", "en": "a bench"},
    "bird": {"es": "un pájaro", "en": "a bird"},
    "cat": {"es": "un gato", "en": "a cat"},
    "dog": {"es": "un perro", "en": "a dog"},
    "horse": {"es": "un caballo", "en": "a horse"},
    "sheep": {"es": "una oveja", "en": "a sheep"},
    "cow": {"es": "una vaca", "en": "a cow"},
    "elephant": {"es": "un elefante", "en": "an elephant"},
    "bear": {"es": "un oso", "en": "a bear"},
    "zebra": {"es": "una cebra", "en": "a zebra"},
    "giraffe": {"es": "una jirafa", "en": "a giraffe"},
    "backpack": {"es": "una mochila", "en": "a backpack"},
    "umbrella": {"es": "un paraguas", "en": "an umbrella"},
    "handbag": {"es": "un bolso", "en": "a handbag"},
    "tie": {"es": "una corbata", "en": "a tie"},
    "suitcase": {"es": "una maleta", "en": "a suitcase"},
    "frisbee": {"es": "un frisbi", "en": "a frisbee"},
    "sports ball": {"es": "una pelota", "en": "a ball"},
    "bottle": {"es": "una botella", "en": "a bottle"},
    "wine glass": {"es": "una copa", "en": "a wine glass"},
    "cup": {"es": "una taza", "en": "a cup"},
    "fork": {"es": "un tenedor", "en": "a fork"},
    "knife": {"es": "un cuchillo", "en": "a knife"},
    "spoon": {"es": "una cuchara", "en": "a spoon"},
    "bowl": {"es": "un cuenco", "en": "a bowl"},
    "banana": {"es": "un plátano", "en": "a banana"},
    "apple": {"es": "una manzana", "en": "an apple"},
    "orange": {"es": "una naranja", "en": "an orange"},
    "sandwich": {"es": "un sándwich", "en": "a sandwich"},
    "pizza": {"es": "una pizza", "en": "a pizza"},
    "donut": {"es": "una dona", "en": "a donut"},
    "cake": {"es": "un pastel", "en": "a cake"},
    "chair": {"es": "una silla", "en": "a chair"},
    "couch": {"es": "un sofá", "en": "a couch"},
    "potted plant": {"es": "una planta", "en": "a potted plant"},
    "bed": {"es": "una cama", "en": "a bed"},
    "dining table": {"es": "una mesa", "en": "a table"},
    "toilet": {"es": "un váter", "en": "a toilet"},
    "tv": {"es": "una tele", "en": "a TV"},
    "laptop": {"es": "un portátil", "en": "a laptop"},
    "mouse": {"es": "un ratón", "en": "a mouse"},
    "remote": {"es": "un mando", "en": "a remote"},
    "keyboard": {"es": "un teclado", "en": "a keyboard"},
    "cell phone": {"es": "un móvil", "en": "a phone"},
    "microwave": {"es": "un microondas", "en": "a microwave"},
    "oven": {"es": "un horno", "en": "an oven"},
    "toaster": {"es": "una tostadora", "en": "a toaster"},
    "sink": {"es": "un fregadero", "en": "a sink"},
    "refrigerator": {"es": "una nevera", "en": "a fridge"},
    "book": {"es": "un libro", "en": "a book"},
    "clock": {"es": "un reloj", "en": "a clock"},
    "vase": {"es": "un jarrón", "en": "a vase"},
    "scissors": {"es": "unas tijeras", "en": "scissors"},
    "teddy bear": {"es": "un osito de peluche", "en": "a teddy bear"},
    "hair drier": {"es": "un secador", "en": "a hair drier"},
    "toothbrush": {"es": "un cepillo de dientes", "en": "a toothbrush"},
}

_DIRECTIONS = {
    "es": {"left": "a la izquierda", "center": "en el centro", "right": "a la derecha"},
    "en": {"left": "on the left", "center": "in the middle", "right": "on the right"},
}

NARRATE_ONE = {
    "es": [
        "Veo {obj}{dir}.",
        "Ahí hay {obj}{dir}.",
        "Mis ojos de juguete detectan {obj}{dir}.",
        "¿Eso de ahí es {obj}? Pues sí.",
    ],
    "en": [
        "I see {obj}{dir}.",
        "There's {obj}{dir}.",
        "My toy eyes spot {obj}{dir}.",
        "Is that {obj} over there? Yes it is.",
    ],
}

NARRATE_TWO = {
    "es": [
        "Veo {a} y {b}.",
        "Tengo {a} y {b} delante.",
        "Por aquí hay {a} y también {b}.",
    ],
    "en": [
        "I see {a} and {b}.",
        "I've got {a} and {b} in view.",
        "There's {a} and {b} around here.",
    ],
}

NARRATE_MANY = {
    "es": [
        "Veo {items}.",
        "En mi vista hay {items}.",
        "Detecto {items}. Vaya panorama.",
    ],
    "en": [
        "I see {items}.",
        "In my view there's {items}.",
        "I detect {items}. What a view.",
    ],
}

_OBJECT_GROUPS = {
    "tech": {"laptop", "mouse", "keyboard", "cell phone", "tv", "remote", "clock"},
    "food": {
        "banana", "apple", "orange", "sandwich", "pizza", "donut", "cake",
        "cup", "wine glass", "bottle", "bowl", "fork", "knife", "spoon",
    },
    "furniture": {"chair", "couch", "bed", "dining table", "bench"},
    "animal": {
        "cat", "dog", "bird", "teddy bear", "horse", "sheep", "cow",
        "elephant", "bear", "zebra", "giraffe",
    },
    "vehicle": {"car", "bicycle", "motorcycle", "bus", "train", "truck", "airplane", "boat"},
}

_OBJECT_COMMENTS = {
    "es": {
        "tech": [
            "Alguien trabaja demasiado.",
            "Esa pantalla no brilla más que yo.",
            "Otro cacharro que no me hace caso.",
        ],
        "food": [
            "Me está dando hambre, aunque no tengo estómago.",
            "¿Eso es para mí? Dime que sí.",
            "Huele rico. Supongo. No tengo nariz.",
        ],
        "furniture": [
            "Ahí me sentaría yo, si tuviera piernas.",
            "Parece cómodo. Para un humano.",
        ],
        "animal": [
            "¿Un amigo peludo o un rival?",
            "Mejor mantengo las ruedas en el suelo.",
        ],
        "vehicle": ["Eso corre más que yo, y me da igual."],
        "general": [
            "Qué panorama tan interesante.",
            "Mi cámara de juguete lo ve todo.",
            "El mundo está lleno de cosas que no son yo.",
        ],
    },
    "en": {
        "tech": [
            "Someone works too much.",
            "That screen doesn't shine brighter than me.",
            "Another gadget ignoring me.",
        ],
        "food": [
            "I'm getting hungry, even without a stomach.",
            "Is that for me? Say yes.",
            "Smells nice. I guess. No nose here.",
        ],
        "furniture": [
            "I'd sit there if I had legs.",
            "Looks comfy. For a human.",
        ],
        "animal": [
            "A furry friend or a rival?",
            "Better keep my wheels on the ground.",
        ],
        "vehicle": ["Faster than me. Don't care."],
        "general": [
            "What an interesting view.",
            "My toy camera sees everything.",
            "The world is full of things that aren't me.",
        ],
    },
}

_SAVAGE_COMMENTS = {
    "es": {
        "tech": [
            "Ese cacharro debería estar trabajando y no mirándome.",
            "Tecnología barata. Mi pantalla es mejor.",
        ],
        "food": [
            "Eso tiene pintilla de sobras.",
            "Si eso lleva ahí desde ayer, invita.",
        ],
        "furniture": [
            "Ese mueble tiene más polvo que personalidad.",
            "Alguien debería ordenar este sitio.",
        ],
        "animal": [
            "Ese bicho me mira raro.",
            "Si se acerca, me subo a algo.",
        ],
        "vehicle": ["Ese trasto ocupa sitio y no hace nada útil."],
        "general": [
            "Vaya desorden tienes.",
            "Todo esto sobra, menos yo.",
        ],
    },
    "en": {
        "tech": [
            "That junk should be working instead of staring at me.",
            "Cheap tech. My screen is better.",
        ],
        "food": [
            "That looks like leftovers.",
            "If that's been there since yesterday, nice.",
        ],
        "furniture": [
            "That furniture has more dust than personality.",
            "Somebody should clean this place.",
        ],
        "animal": [
            "That critter is giving me weird looks.",
            "If it gets closer, I'm climbing something.",
        ],
        "vehicle": ["That thing takes up space and does nothing useful."],
        "general": [
            "What a mess you have here.",
            "All this is useless. Except me.",
        ],
    },
}

USER_IDLE_GRACE = 8.0  # seconds of user inactivity before the pet acts
SING_RANDOM_CHANCE = 0.15  # per pet action: burst into a rude song out of nowhere
EXPLORE_CHANCE = 0.6  # per pet action: physically wander/search for action
SCENE_NARRATE_GAP = 4.0  # minimum gap between scene narrations (new view)
SCENE_REPEAT_SECS = 25.0  # re-comment an unchanged scene after this long
SCENE_STALE_SECS = 20.0  # ignore scene snapshots older than this

# Routines / battery / search memory lines.
ROUTINE_LINES = {
    "es": {
        "night_sleep": [
            "Es de noche: me voy a dormir. Buenas noches.",
            "Ya es hora de descansar. Apago luces y sueño con cubos.",
        ],
        "night_off": [
            "Es de noche y estoy despierto. Voy a descansar un poco.",
            "Qué hora tan rara para explorar. Mejor descanso.",
        ],
        "morning": [
            "Buenos días. ¿Hoy sí jugamos?",
            "Huele a mañana. Tengo ganas de explorar.",
        ],
        "afternoon": [
            "Buenas tardes. ¿Qué toca hoy?",
            "La tarde está perfecta para una travesura.",
        ],
        "evening": [
            "Se está acabando el día. Voy bajando el ritmo.",
            "Buenas noches dentro de poco. Un último vistazo.",
        ],
        "low_battery": [
            "Me queda poca batería: voy a descansar.",
            "Batería baja. Mejor me quedo quietecito.",
        ],
        "charger_rest": [
            "Estoy en el cargador. Aprovecho para descansar.",
            "Recargando batería y paciencia.",
        ],
    },
    "en": {
        "night_sleep": [
            "It's night time: I'm going to sleep. Good night.",
            "Time to rest. Lights off and dreaming of cubes.",
        ],
        "night_off": [
            "It's night and I'm awake. I'll rest for a bit.",
            "A weird hour to explore. Better rest.",
        ],
        "morning": [
            "Good morning. Are we playing today?",
            "Smells like morning. I feel like exploring.",
        ],
        "afternoon": [
            "Good afternoon. What's the plan?",
            "The afternoon is perfect for some mischief.",
        ],
        "evening": [
            "The day is winding down. Slowing down too.",
            "Almost bedtime. One last look around.",
        ],
        "low_battery": [
            "My battery is low: I'll rest.",
            "Low battery. Better stay still.",
        ],
        "charger_rest": [
            "I'm on the charger. Taking a little rest.",
            "Recharging battery and patience.",
        ],
    },
}

SEARCH_LINES = {
    "es": {
        "start": "Modo búsqueda 🕵️ Voy a buscar {label}.",
        "found_object": "¡Encontré {label}{dir}! 👀",
        "found_person": "¡{label}, te encontré! ¿Jugamos?",
        "found_cube": "¡Encontré el cubo! 🧱",
        "not_found": "No encontré {label} por aquí. Sigo explorando.",
        "wrong_person": "Ese es {name}, no {label}. Sigo buscando.",
        "hint": "Creo que vi {label}{dir} hace un rato. Voy a comprobar.",
        "memory": "Recuerdo que vi {label}{dir} {when}.",
        "when_recent": "hace un rato",
        "when_today": "hoy",
        "when_yesterday": "ayer",
        "cancelled": "Búsqueda cancelada. Vuelvo a explorar.",
        "unsupported": "No sé reconocer «{raw}». Puedo buscar el cubo, personas o cosas como silla, taza, portátil, libro, móvil…",
    },
    "en": {
        "start": "Search mode 🕵️ I'll look for {label}.",
        "found_object": "Found {label}{dir}! 👀",
        "found_person": "Found you, {label}! Shall we play?",
        "found_cube": "Found the cube! 🧱",
        "not_found": "I didn't find {label} around here. Back to exploring.",
        "wrong_person": "That's {name}, not {label}. Still looking.",
        "hint": "I think I saw {label}{dir} a while ago. Let me check.",
        "memory": "I remember seeing {label}{dir} {when}.",
        "when_recent": "a while ago",
        "when_today": "today",
        "when_yesterday": "yesterday",
        "cancelled": "Search cancelled. Back to exploring.",
        "unsupported": "I don't recognize \"{raw}\". I can search for the cube, people, or things like chair, cup, laptop, book, phone…",
    },
}

_ARTICLES = {
    "el", "la", "los", "las", "un", "una", "unos", "unas", "a", "al", "the", "an",
}


def _strip_articles(text: str) -> str:
    words = re.findall(r"[^\W_]+", (text or "").lower(), re.UNICODE)
    while words and words[0] in _ARTICLES:
        words.pop(0)
    return " ".join(words)


def object_query(text: str) -> Tuple[Optional[str], str]:
    """Map a spoken target to a COCO class label (or 'cube'), plus clean text."""
    norm = _strip_articles(text)
    if not norm:
        return None, (text or "").strip()
    if norm in ("cubo", "cubos", "cube", "cubes"):
        return "cube", norm
    for coco, names in OBJECT_NAMES.items():
        for phrase in names.values():
            stripped = _strip_articles(phrase)
            if stripped and (
                stripped == norm or stripped.rstrip("s") == norm.rstrip("s")
            ):
                return coco, norm
    return None, norm


def _same_name(a: Optional[str], b: Optional[str]) -> bool:
    return bool(a and b) and _strip_articles(a) == _strip_articles(b)


def _time_slot(hour: Optional[int] = None) -> str:
    """Time-of-day routine slot for the current (or given) hour."""
    try:
        h = time.localtime().tm_hour if hour is None else int(hour)
    except Exception:  # noqa: BLE001
        h = 12
    if h >= 22 or h < 7:
        return "night"
    if h < 12:
        return "morning"
    if h < 20:
        return "afternoon"
    return "evening"


def _join_items(items: List[str], lang: str) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        conj = "y" if lang == "es" else "and"
        return f"{items[0]} {conj} {items[1]}"
    conj = " y " if lang == "es" else " and "
    return ", ".join(items[:-1]) + conj + items[-1]


def _scene_object_list(scene: dict) -> List[dict]:
    """Normalize scene objects to ``[{name, direction}]`` (unique names)."""
    out: List[dict] = []
    seen = set()
    for item in scene.get("objects") or []:
        if isinstance(item, dict):
            name = str(item.get("name") or "")
            direction = item.get("direction")
        else:
            name, direction = str(item or ""), None
        if not name or name in seen:
            continue
        seen.add(name)
        if direction not in ("left", "center", "right"):
            direction = None
        out.append({"name": name, "direction": direction})
    return out


class PetMode:
    """Background autonomous behavior driven by the emotional state."""

    def __init__(
        self,
        robot,
        emotions,
        lang: str = "es",
        on_action: Optional[Callable[[str], None]] = None,
        min_interval: float = 18.0,
        max_interval: float = 45.0,
        savage: bool = False,
        owner_info: Optional[Callable[[], dict]] = None,
        sing_hook: Optional[Callable[[], None]] = None,
        home_hook: Optional[Callable[[], None]] = None,
        base_info: Optional[Callable[[], dict]] = None,
        scene_hook: Optional[Callable[[], dict]] = None,
        narrate: bool = True,
        playful: bool = True,
        play_cubes: bool = True,
        routines: bool = True,
        memory: bool = True,
        battery_info: Optional[Callable[[], dict]] = None,
        busy_hook: Optional[Callable[[], bool]] = None,
    ) -> None:
        self._robot = robot
        self._emotions = emotions
        self.lang = lang
        self.savage = savage
        # Setup-configurable behaviors (data/settings.json).
        self.narrate = bool(narrate)
        self.playful = bool(playful)
        self.play_cubes = bool(play_cubes)
        self.routines = bool(routines)
        self.use_memory = bool(memory)
        self._owner_info = owner_info
        self._sing_hook = sing_hook
        self._home_hook = home_hook
        self._base_info = base_info
        self._scene_hook = scene_hook
        self._battery_info = battery_info
        self._busy_hook = busy_hook
        self._last_scene_sig: Optional[tuple] = None
        self._last_narrate_ts = 0.0
        self._search: Optional[dict] = None
        self._search_started = 0.0
        self._search_steps = 0
        self._search_wrong_ts = 0.0
        self._last_night_line_ts = 0.0
        self._last_night_home_ts = 0.0
        self._last_low_bat_ts = 0.0
        self._last_memory_ts = 0.0
        self._last_memory_key: Optional[tuple] = None
        self._cube_routine_idx = 0
        self._on_action = on_action
        self._min = min_interval
        self._max = max_interval
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        with self._lock:
            return self._running

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._running = True
            self._stop.clear()
        # Backdate the idle clock so the first pet action is not held back
        # by the idle grace (the loop's first tick may already act).
        try:
            self._emotions._last_interaction -= USER_IDLE_GRACE  # noqa: SLF001
        except Exception:  # noqa: BLE001
            pass
        self._thread = threading.Thread(target=self._loop, name="pet-mode", daemon=True)
        self._thread.start()
        log.info("Pet mode started")

    def stop(self) -> None:
        self._stop.set()
        with self._lock:
            self._running = False
        self._search = None
        log.info("Pet mode stopped")

    @property
    def search_target(self) -> Optional[str]:
        return self._search.get("raw") if self._search else None

    def start_search(self, target: dict) -> None:
        """Start a target search (cube / person / object) during pet mode."""
        self._search = dict(target or {})
        self._search_started = time.time()
        self._search_steps = 0
        self._search_wrong_ts = 0.0

    def cancel_search(self) -> bool:
        had = self._search is not None
        self._search = None
        self._search_steps = 0
        self._search_wrong_ts = 0.0
        return had

    def sing_now(self) -> bool:
        """Sing right now through the pet song hook (pet-mode sing test)."""
        if not self._sing_hook:
            return False
        try:
            self._sing_hook()
            return True
        except Exception as e:  # noqa: BLE001
            log.warning("pet sing_now failed: %s", e)
            return False

    # ------------------------------------------------------------------

    def _loop(self) -> None:
        while not self._stop.wait(random.uniform(self._min, self._max)):
            try:
                self._maybe_act()
            except Exception:  # noqa: BLE001 - the pet must never crash
                log.exception("pet mode iteration failed")

    def _maybe_act(self) -> None:
        if not self._robot.connected:
            return
        if time.time() - self._emotions.last_interaction < USER_IDLE_GRACE:
            return  # the user is actively playing; do not interrupt
        if self._busy_hook:
            try:
                if self._busy_hook():
                    return  # user speaking/listening or another activity running
            except Exception:  # noqa: BLE001
                pass
        description = self._choose_and_run()
        if description and self._on_action:
            try:
                self._on_action(description)
            except Exception:  # noqa: BLE001
                pass

    def _choose_and_run(self) -> Optional[str]:
        """Pick a mood-appropriate action and queue it on the robot thread."""
        emotion = self._emotions.get()
        phrases = PHRASES.get(emotion, {}).get(self.lang) or PHRASES.get(emotion, {}).get("en", [])
        phrase = random.choice(phrases) if phrases else None

        # Routine priority (owner's spec): cubes first, then his owner,
        # then mood/explore. Upside-down or held: ask to be put right first.
        try:
            tel = self._robot.telemetry() or {}
        except Exception:  # noqa: BLE001
            tel = {}
        _orientation = str(tel.get("orientation") or "")
        if tel.get("picked_up") or (_orientation and _orientation != "ON_THREADS"):
            line = (
                "Estoy del revés o me tienes en la mano: ponme derecho para seguir explorando."
                if self.lang == "es" else
                "I'm upside down or you're holding me: put me upright so I can keep exploring."
            )
            self._robot.submit(self._wrap(lambda: self._robot.say(line)))
            return "pide que lo pongan derecho 🙃"
        now = time.time()
        if self._search:
            return self._search_step(tel)
        slot = _time_slot() if self.routines else "afternoon"
        if self.routines and slot == "night":
            return self._night_routine(tel)
        battery = self._battery_now()
        if battery and not battery.get("on_charger") and battery.get("low"):
            if self._base_marked():
                if now - self._last_low_bat_ts > 90:
                    self._last_low_bat_ts = now
                    if self._home_hook:
                        self._home_hook()
                return "batería baja: vuelve a su base 🔋"
            if now - self._last_low_bat_ts > 120:
                self._last_low_bat_ts = now
                line = random.choice(ROUTINE_LINES[self.lang]["low_battery"])
                self._robot.submit(self._wrap(self._rest_pose))
                self._robot.submit(self._wrap(lambda l=line: self._robot.say(l)))
            return "descansa por batería baja 🔋"
        try:
            if self.play_cubes and self._robot.cube_fresh() and not tel.get("on_charger"):
                kind = ("line", "bring", "stack", "play")[self._cube_routine_idx % 4]
                self._cube_routine_idx += 1
                desc = {
                    "line": "pone el cubo en línea 🧱",
                    "bring": "trae el cubo 🧱",
                    "stack": "apila los cubos 🧱",
                    "play": "juega con el cubo 🧱",
                }[kind]
                self._robot.submit(self._wrap(lambda k=kind: self._robot.cube_routine(k)))
                return desc
        except Exception:  # noqa: BLE001
            pass
        try:
            info = self._owner_info() if self._owner_info else None
        except Exception:  # noqa: BLE001
            info = None
        if info and int(info.get("faces", 0) or 0) >= 1 and not info.get("not_human") and time.time() - float(info.get("ts", 0) or 0) < 90:
            # Someone is in view: follow and center them, then identify who
            # (known owner by name, or an unknown person) before doing more.
            self._robot.submit(self._wrap(self._track_person))
            return f"sigue a {info.get('name') or 'una persona'} 👁️"
        # Base leash: if a docked base pose is marked and exploration took
        # him >60 cm away, head home instead of wandering off getting lost
        # (go-home = staging point + blind reverse onto the charger). The
        # server also auto-returns on sustained low battery.
        try:
            _bi = self._base_info() if self._base_info else None
        except Exception:  # noqa: BLE001
            _bi = None
        if _bi and _bi.get("marked") and not _bi.get("on_charger"):
            _dist = _bi.get("distance_mm")
            if _dist is not None and float(_dist) > 600:
                if self._home_hook:
                    self._home_hook()
                return "volviendo a su base 🏠"
        # On the charger, rest more often (battery-friendly and calmer).
        if self.routines and tel.get("on_charger"):
            chance = 0.45 if slot == "evening" else 0.25
            if random.random() < chance:
                self._robot.submit(self._wrap(lambda: self._robot.move_head(0.1)))
                if random.random() < 0.35:
                    line = random.choice(ROUTINE_LINES[self.lang]["charger_rest"])
                    self._robot.submit(self._wrap(lambda l=line: self._robot.say(l)))
                return "descansa en el cargador 🔋"
        # Narrate what he is seeing: whenever the scene has objects (new or
        # changed, or unchanged for a while), comment on them before doing
        # anything else so pet mode verbalizes its view as it goes.
        scene = self._get_scene() if self.narrate else None
        if scene:
            names = self._scene_names(scene)
            sig = tuple(names)
            if names and now - self._last_narrate_ts >= SCENE_NARRATE_GAP and (
                sig != self._last_scene_sig
                or now - self._last_narrate_ts >= SCENE_REPEAT_SECS
            ):
                line = self._scene_line(scene)
                if line:
                    self._robot.submit(
                        self._wrap(
                            lambda s=scene, l=line, g=sig: self._narrate_scene(
                                s, line=l, sig=g
                            )
                        )
                    )
                    return f"narra lo que ve: «{line}» 👀"
        # Physical exploration is the default idle behavior (owner's spec:
        # look at things and explore a bit): scan, turn and drive a short
        # stretch, so pet mode feels like wandering, not just talking.
        explore_chance = EXPLORE_CHANCE
        if self.routines:
            explore_chance = {"morning": 0.7, "afternoon": 0.6, "evening": 0.45}.get(
                slot, EXPLORE_CHANCE
            )
        if emotion not in ("tired", "sad", "scared") and random.random() < explore_chance:
            self._robot.submit(self._wrap(self._explore_move))
            return "explora moviéndose 🧭"
        # Random singing burst: Cozmo just starts singing a rude song on his
        # own (not when tired/sad/scared). The song itself runs on the hub
        # via the hook so it can rotate voice presets line by line.
        sing_chance = SING_RANDOM_CHANCE * (0.5 if slot == "evening" else 1.0)
        if (
            self.playful
            and self._sing_hook
            and emotion not in ("tired", "sad", "scared")
            and random.random() < sing_chance
        ):
            self._sing_hook()
            return "canta una canción al azar 🎤"

        def say_phrase() -> None:
            self._robot.say(phrase)

        options = []
        # On the charger, movement options are not even offered: picking one
        # and then no-op'ing it (safe_* guards) looks like "he does nothing".
        # Head scans, dances (lights/head), speech and songs stay visible.
        _on_charger = bool(tel.get("on_charger"))
        if emotion == "bored":
            options = [
                ("explora por aburrimiento", self._safe_look),
                ("baila para llamar la atención", self._robot.dance),
            ]
            if not _on_charger:
                options.append(("pide atención", self._safe_anim("anim_bored_01")))
            if phrase:
                options.append((f"dice «{phrase}»", say_phrase))
        elif emotion == "curious":
            options = [("explora los alrededores", self._safe_look)]
            if not _on_charger:
                options += [
                    ("mira a un lado", lambda: self._safe_turn(random.uniform(20, 60))),
                    ("mira al otro lado", lambda: self._safe_turn(-random.uniform(20, 60))),
                ]
            if phrase:
                options.append((f"dice «{phrase}»", say_phrase))
        elif emotion in ("happy", "excited"):
            options = [("baila de alegría", self._robot.dance)]
            if not _on_charger:
                options += [
                    ("hace una animación", self._safe_anim("anim_pounce_success_01")),
                    ("da un paseo corto", self._short_drive),
                ]
            if phrase:
                options.append((f"dice «{phrase}»", say_phrase))
        elif emotion == "tired":
            options = [
                ("baja la cabeza para descansar", self._rest_pose),
                (None, None),  # often does nothing when tired
            ]
        elif emotion == "sad":
            options = [
                ("baja la cabeza", lambda: self._robot.move_head(0.1)),
                (None, None),
            ]
            if phrase:
                options.append((f"dice «{phrase}»", say_phrase))
        elif emotion == "scared":
            options = [("baja la cabeza", lambda: self._robot.move_head(0.2))]
            if not _on_charger:
                options.append(("retrocede con cuidado", lambda: self._short_drive(-60.0, 0.5)))
            options.append((None, None))
        elif emotion == "angry":
            options = [(None, None)]
            if not _on_charger:
                options += [
                    ("se queja", self._safe_anim("anim_reacttoblock_frustrated_01")),
                    ("gira la espalda", lambda: self._safe_turn(-40.0)),
                ]
            if phrase:
                options.append((f"dice «{phrase}»", say_phrase))

        options = [(d, fn) for d, fn in options if fn is not None]
        # Routine-breaker: about 1 in 4 actions is a surprise (joke, spin,
        # light party or compliment) so free mode never feels mechanical.
        # Driving surprises are skipped on the charger (motor peaks).
        surprise_chance = 0.25 if slot in ("morning", "afternoon") else 0.15
        if self.playful and emotion not in ("tired", "sad", "scared") and random.random() < surprise_chance:
            def _party() -> None:
                self._robot.set_lights((255, 0, 255))
                self._robot.dance()

            def _joke() -> None:
                try:
                    self._robot.set_face("smug")
                except Exception:  # noqa: BLE001
                    pass
                self._robot.say(pick_joke(self.lang, savage=self.savage))

            def _sing() -> None:
                if self._sing_hook:
                    self._sing_hook()
                else:
                    _joke()

            surprises = [
                ("cuenta un chiste 😄", _joke),
                ("canta una canción 🎤", _sing),
                ("fiesta de luces 🪩", _party),
                ("echa un cumplido 💬", lambda: self._robot.say(random.choice(COMPLIMENTS.get(self.lang, COMPLIMENTS["en"])))),
            ]
            try:
                on_charger = bool(self._robot.telemetry().get("on_charger"))
            except Exception:  # noqa: BLE001
                on_charger = True
            if not on_charger:
                surprises.append(("giro sorpresa 🌀", lambda: self._robot.turn(360.0)))
            options = [random.choice(surprises)]
        # Commenting on the view stays on the table when nothing new was
        # narrated yet (new objects were handled as a priority above).
        if scene is not None:
            options.append(("mira y comenta lo que ve 👀", self._observe))
        else:
            try:
                info = self._owner_info() if self._owner_info else None
                if info and time.time() - float(info.get("ts", 0) or 0) < 120 and int(info.get("faces", 0) or 0) >= 1 and not info.get("name"):
                    options.append(("comenta lo que ve 👀", self._observe))
            except Exception:  # noqa: BLE001
                pass
        # Place memory: occasionally recall where something was last seen.
        if (
            self.use_memory
            and scene is not None
            and self._memory_places(scene)
            and time.time() - self._last_memory_ts > 45
        ):
            options.append(("recuerda dónde vio algo 🧠", lambda s=scene: self._say_memory(s)))
        # Time-of-day routine flavour (morning / afternoon / evening).
        if self.routines:
            routine_pool = ROUTINE_LINES[self.lang].get(slot) or []
            if routine_pool and random.random() < 0.4:
                rline = random.choice(routine_pool)
                options.append(
                    (f"rutina ({slot}): «{rline}»", lambda l=rline: self._robot.say(l))
                )
        if not options:
            return None

        description, action = random.choice(options)
        self._robot.submit(self._wrap(action))
        return description

    # ------------------------------------------------------------------
    # Routines / battery / search / place memory
    # ------------------------------------------------------------------

    def _base_marked(self) -> bool:
        try:
            bi = self._base_info() if self._base_info else None
        except Exception:  # noqa: BLE001
            bi = None
        return bool(bi and bi.get("marked") and not bi.get("on_charger"))

    def _battery_now(self) -> dict:
        if not self._battery_info:
            return {}
        try:
            info = dict(self._battery_info() or {})
        except Exception:  # noqa: BLE001
            return {}
        low = False
        try:
            if info.get("pct") is not None and float(info["pct"]) <= 22:
                low = True
        except (TypeError, ValueError):
            pass
        try:
            if info.get("voltage") is not None and float(info["voltage"]) <= 3.68:
                low = True
        except (TypeError, ValueError):
            pass
        info["low"] = bool(info.get("low", low))
        return info

    def _night_routine(self, tel: dict) -> Optional[str]:
        now = time.time()
        lines = ROUTINE_LINES[self.lang]
        if tel.get("on_charger"):
            self._robot.submit(self._wrap(self._rest_pose))
            if now - self._last_night_line_ts > 600:
                self._last_night_line_ts = now
                line = random.choice(lines["night_sleep"])
                self._robot.submit(self._wrap(lambda l=line: self._robot.say(l)))
            return "duerme en su cargador (rutina nocturna) 😴"
        if self._base_marked() and self._home_hook:
            if now - self._last_night_home_ts > 300:
                self._last_night_home_ts = now
                self._home_hook()
                return "vuelve a su base por la noche 🏠"
        self._robot.submit(self._wrap(lambda: self._robot.move_head(0.08)))
        if now - self._last_night_line_ts > 600:
            self._last_night_line_ts = now
            line = random.choice(lines["night_off"])
            self._robot.submit(self._wrap(lambda l=line: self._robot.say(l)))
        return "descansa (rutina nocturna) 😴"

    def _search_step(self, tel: dict) -> Optional[str]:
        target = dict(self._search or {})
        lang = "es" if self.lang == "es" else "en"
        lines = SEARCH_LINES[lang]
        kind = target.get("kind")
        canonical = target.get("canonical")
        label = target.get("label") or target.get("raw") or ("eso" if lang == "es" else "it")
        now = time.time()
        self._search_steps += 1

        if kind == "cube":
            try:
                found = bool(self._robot.cube_fresh())
            except Exception:  # noqa: BLE001
                found = False
            if found:
                return self._search_found(target)
        elif kind == "person":
            try:
                info = (self._owner_info() or {}) if self._owner_info else {}
            except Exception:  # noqa: BLE001
                info = {}
            faces = int(info.get("faces", 0) or 0)
            name = info.get("name")
            if faces >= 1 and not info.get("not_human"):
                if name and _same_name(name, canonical):
                    return self._search_found(target)
                if name:
                    if now - self._search_wrong_ts > 30:
                        self._search_wrong_ts = now
                        line = lines["wrong_person"].format(name=name, label=label)
                        self._robot.submit(self._wrap(lambda l=line: self._robot.say(l)))
                        return f"busca a {label}: vio a {name}, sigue 🔍"
                else:
                    self._robot.submit(self._wrap(self._track_person))
                    return f"sigue a una persona para ver si es {label} 👁️"
        else:
            scene = self._get_scene()
            names = self._scene_names(scene) if scene else []
            if scene and canonical and canonical in names:
                direction = next(
                    (o.get("direction") for o in _scene_object_list(scene)
                     if o["name"] == canonical),
                    None,
                )
                return self._search_found(target, direction)
            if scene and not canonical:
                # Unknown-vocabulary fallback: match by translated label words.
                for obj in _scene_object_list(scene):
                    nm = OBJECT_NAMES.get(obj["name"], {}).get(lang, "")
                    if nm and _strip_articles(nm) == _strip_articles(label):
                        return self._search_found(target, obj.get("direction"))

        if self._search_steps > 16 or now - self._search_started > 240:
            self._search = None
            line = lines["not_found"].format(label=label)
            self._robot.submit(self._wrap(lambda l=line: self._robot.say(l)))
            return f"no encontró {label} 🔍"

        if self._search_steps <= 2 and self.use_memory:
            hint = self._search_hint(target)
            if hint:
                def _hint_then_scan(l=hint):
                    self._robot.say(l)
                    self._safe_look()
                    self._narrate_scene(only_new=True)

                self._robot.submit(self._wrap(_hint_then_scan))
                return f"busca {label}: recuerda dónde lo vio 🧠"

        if self._search_steps % 2 == 1:
            def _scan():
                self._safe_look()
                self._narrate_scene(only_new=True)

            self._robot.submit(self._wrap(_scan))
            return f"busca {label} 🔍"

        def _move():
            try:
                on_charger = bool((self._robot.telemetry() or {}).get("on_charger"))
            except Exception:  # noqa: BLE001
                on_charger = True
            if on_charger:
                self._head_scan()
            else:
                self._safe_turn(random.choice([-1, 1]) * random.uniform(30, 75))
                if not self._blocked():
                    self._short_drive(55.0, 0.75)
            self._narrate_scene(only_new=True)

        self._robot.submit(self._wrap(_move))
        return f"busca {label} 🧭"

    def _search_found(self, target: dict, direction: Optional[str] = None) -> str:
        self._search = None
        self._search_steps = 0
        lang = "es" if self.lang == "es" else "en"
        lines = SEARCH_LINES[lang]
        kind = target.get("kind")
        label = target.get("label") or target.get("raw") or "eso"
        if kind == "cube":
            line = lines["found_cube"]
        elif kind == "person":
            line = lines["found_person"].format(label=label)
        else:
            d = _DIRECTIONS[lang].get(direction or "", "")
            dir_part = f" {d}" if d else ""
            line = lines["found_object"].format(label=label, dir=dir_part)
        self._robot.submit(self._wrap(lambda l=line: self._robot.say(l)))
        return f"encontró {label} ✅"

    def _search_hint(self, target: dict) -> Optional[str]:
        if not self.use_memory:
            return None
        scene = self._get_scene()
        places = (scene or {}).get("known_places") or []
        kind = target.get("kind")
        canonical = target.get("canonical")
        match = None
        for p in places:
            if not isinstance(p, dict):
                continue
            if kind == "person" and p.get("kind") == "person" and canonical and _same_name(p.get("name"), canonical):
                match = p
                break
            if kind == "object" and p.get("kind") == "object" and canonical and p.get("name") == canonical:
                match = p
                break
        if not match:
            return None
        age = time.time() - float(match.get("ts") or 0.0)
        if age > 6 * 3600:
            return None
        lang = "es" if self.lang == "es" else "en"
        label = target.get("label") or target.get("raw") or "eso"
        if kind == "person" and lang == "es":
            label = f"a {label}"
        d = _DIRECTIONS[lang].get(match.get("direction") or "", "")
        dir_part = f" {d}" if d else ""
        return SEARCH_LINES[lang]["hint"].format(label=label, dir=dir_part)

    def _memory_places(self, scene: dict) -> List[dict]:
        places = []
        for p in (scene or {}).get("known_places") or []:
            if not isinstance(p, dict):
                continue
            if p.get("kind") not in ("object", "person") or not p.get("name"):
                continue
            if time.time() - float(p.get("ts") or 0.0) >= 86400:
                continue
            places.append(p)
        places.sort(key=lambda p: float(p.get("ts") or 0.0), reverse=True)
        if self._last_memory_key:
            rotated = [
                p for p in places
                if (p.get("kind"), p.get("name")) != self._last_memory_key
            ]
            if rotated:
                places = rotated
        # Objects are more fun to mention than people; prefer them.
        places.sort(key=lambda p: 0 if p.get("kind") == "object" else 1)
        return places

    def _say_memory(self, scene: dict) -> Optional[str]:
        places = self._memory_places(scene)
        if not places:
            return None
        p = places[0]
        lang = "es" if self.lang == "es" else "en"
        lines = SEARCH_LINES[lang]
        kind = p.get("kind")
        name = str(p.get("name") or "")
        if kind == "object":
            label = OBJECT_NAMES.get(name, {}).get(lang) or name.replace("_", " ")
        else:
            label = name
        if kind == "person" and lang == "es":
            label = f"a {label}"
        d = _DIRECTIONS[lang].get(p.get("direction") or "", "")
        dir_part = f" {d}" if d else ""
        age = time.time() - float(p.get("ts") or 0.0)
        if age < 3600:
            when = lines["when_recent"]
        elif age < 12 * 3600:
            when = lines["when_today"]
        else:
            when = lines["when_yesterday"]
        line = lines["memory"].format(label=label, dir=dir_part, when=when)
        self._last_memory_ts = time.time()
        self._last_memory_key = (kind, name)
        self._robot.say(line)
        return line

    def _blocked(self) -> bool:
        """True when moving is unsafe right now (held, cliff edge, falling)."""
        try:
            tel = self._robot.telemetry() or {}
        except Exception:  # noqa: BLE001
            return True
        return bool(tel.get("picked_up") or tel.get("cliff") or tel.get("falling"))

    def _short_drive(self, speed: float = 70.0, duration: float = 0.9) -> None:
        """One short drive, only when safely off the charger."""
        try:
            tel = self._robot.telemetry() or {}
        except Exception:  # noqa: BLE001
            return
        if tel.get("on_charger") or self._blocked():
            return
        self._robot.drive(speed, speed, duration)

    def _head_scan(self) -> None:
        """Scan with head turns only (safe on the charger: no wheel motion)."""
        for pos in (0.75, 0.25, 0.6, 0.35):
            if self._blocked():
                return
            try:
                self._robot.move_head(pos)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.45)

    def _safe_look(self) -> None:
        """Look around without ever driving/turning on the charger.

        Wheel turns on the dock trigger cliff sensors and the firmware's
        back-away reflex, which tips Cozmo over — on the charger pet mode
        only scans with the head.
        """
        try:
            tel = self._robot.telemetry() or {}
        except Exception:  # noqa: BLE001
            return
        if tel.get("on_charger"):
            self._head_scan()
            return
        if self._blocked():
            return
        self._robot.look_around()

    def _safe_turn(self, degrees: float) -> None:
        """Turn in place only off-charger and unblocked (see _safe_look)."""
        try:
            tel = self._robot.telemetry() or {}
        except Exception:  # noqa: BLE001
            return
        if tel.get("on_charger") or self._blocked():
            return
        self._robot.turn(degrees)

    def _base_too_far(self) -> bool:
        """True when a marked base exists and he wandered >60 cm from it."""
        try:
            bi = self._base_info() if self._base_info else None
        except Exception:  # noqa: BLE001
            return False
        if not bi or not bi.get("marked") or bi.get("on_charger"):
            return False
        dist = bi.get("distance_mm")
        return dist is not None and float(dist) > 600

    def _explore_move(self) -> None:
        """Really wander: segmented walking with turns, head bobbing and
        stop-and-scan pauses, hunting for action — not just looking around.

        Off-charger he walks several short stretches (each ~0.55 s at
        50 mm/s) with cliff/pickup/base-leash checks between segments, so
        an excursion covers real ground over ~10-20 s. On the charger he
        cannot leave the dock, so he head-scans (still visibly searching).
        """
        try:
            tel = self._robot.telemetry() or {}
        except Exception:  # noqa: BLE001
            tel = {}
        if tel.get("on_charger"):
            self._head_scan()
            self._narrate_scene(only_new=True)
            return
        steps = random.randint(3, 5)
        for i in range(steps):
            if self._blocked():
                return
            if self._base_too_far():
                if self._home_hook:
                    self._home_hook()
                return
            if i > 0:
                self._safe_turn(random.choice([-1, 1]) * random.uniform(25, 70))
                if self._blocked():
                    return
                time.sleep(0.25)
            for _seg in range(2):
                if self._blocked() or self._base_too_far():
                    return
                try:
                    self._robot.drive(50.0, 50.0, 0.55)
                except Exception:  # noqa: BLE001
                    return
                time.sleep(0.25)
            # Walking bob + a mid-wander stop-and-scan halfway through.
            try:
                self._robot.move_head(0.65 if i % 2 == 0 else 0.35)
            except Exception:  # noqa: BLE001
                pass
            if i == 1 and not self._blocked():
                try:
                    self._safe_look()
                except Exception:  # noqa: BLE001
                    pass
                self._narrate_scene(only_new=True)
            time.sleep(0.2)
        # Final look of the excursion: narrate anything new in view.
        if not self._blocked():
            self._narrate_scene(only_new=True)

    def _track_person(self) -> None:
        """Follow and center whoever is in view, then identify them.

        Turns/head-pitches in small corrections until the face is centered;
        if unrecognized and safely off the charger, creeps closer for a
        better recognition attempt; then says who it is: the known owner by
        name (with a low lift wave + play invite), an unknown person, or
        that he lost sight of them. A detected face is a person — objects
        without faces are handled by the on-demand object detector.
        """
        def fresh() -> dict:
            try:
                return (self._owner_info() or {}) if self._owner_info else {}
            except Exception:  # noqa: BLE001
                return {}

        info = fresh()
        if int(info.get("faces", 0) or 0) < 1 or info.get("not_human"):
            return
        for _ in range(4):
            info = fresh()
            if int(info.get("faces", 0) or 0) < 1:
                break
            try:
                angle = float(info.get("angle") or 0)
            except (TypeError, ValueError):
                angle = 0.0
            try:
                cy = float(info.get("cy") or 0.5)
            except (TypeError, ValueError):
                cy = 0.5
            if abs(angle) > 6:
                self._safe_turn(max(-35.0, min(35.0, angle)))
                time.sleep(0.3)
            try:
                self._robot.move_head(max(0.15, min(0.95, 0.95 - cy * 0.7)))
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.35)
            if abs(angle) <= 6:
                break
        info = fresh()
        name = info.get("name")
        faces_now = int(info.get("faces", 0) or 0)
        # Unknown face: creep a little closer so recognition gets a better
        # shot (only safely off the charger, never through a cliff/block).
        if not name and faces_now >= 1 and not self._blocked():
            try:
                telNow = self._robot.telemetry() or {}
            except Exception:  # noqa: BLE001
                telNow = {}
            if not telNow.get("on_charger"):
                try:
                    self._robot.drive(45.0, 45.0, 0.5)
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(1.2)
                info = fresh()
                name = info.get("name")
                faces_now = int(info.get("faces", 0) or 0)
        if name:
            # Attention gesture kept LOW (0.32) so the arm never crosses the
            # face camera ("I can't see anything" protests at higher raises).
            try:
                self._robot.move_lift(0.32)
            except Exception:  # noqa: BLE001
                pass
            line = (
                f"{name}, te veo. Eres tú, ¿no? ¿Jugamos? Di sí si quieres jugar conmigo."
                if self.lang == "es" else
                f"{name}, I see you. It's you, right? Shall we play? Say yes if you want to play with me."
            )
            self._robot.say(line)
            try:
                self._robot.move_lift(0.15)
            except Exception:  # noqa: BLE001
                pass
        elif faces_now >= 1:
            line = (
                "Veo a una persona frente a mí, pero todavía no la reconozco. "
                "Si eres mi dueño, acércate un poco o deja que memorice tu cara."
                if self.lang == "es" else
                "I see a person in front of me, but I don't recognize them yet. "
                "If you're my owner, come a little closer or let me memorize your face."
            )
            self._robot.say(line)
        else:
            line = (
                "Te perdí de vista. Vuelve a entrar en mi cámara si quieres que te siga."
                if self.lang == "es" else
                "I lost sight of you. Come back into my camera if you want me to follow you."
            )
            self._robot.say(line)

    # Backwards-compatible alias (older call sites/tests).
    def _seek_owner(self) -> None:
        self._track_person()

    def _observe(self) -> None:
        """Look around and say what he sees (objects, faces, or nothing)."""
        try:
            self._safe_look()
        except Exception:  # noqa: BLE001
            pass
        scene = self._get_scene() if self.narrate else None
        if scene:
            line = self._narrate_scene(scene, only_new=False, allow_empty=True)
            if line:
                return
        info = self._owner_info() if self._owner_info else {}
        faces = int((info or {}).get("faces", 0) or 0)
        if faces >= 1:
            line = random.choice(OBSERVE_SEEN.get(self.lang, OBSERVE_SEEN["en"])).format(n=faces)
        else:
            line = random.choice(OBSERVE_EMPTY.get(self.lang, OBSERVE_EMPTY["en"]))
        self._robot.say(line)

    # ------------------------------------------------------------------
    # Scene narration
    # ------------------------------------------------------------------

    def _get_scene(self) -> Optional[dict]:
        """Ask the server for a fresh view snapshot, or None if unavailable."""
        if not self._scene_hook:
            return None
        try:
            scene = self._scene_hook()
        except Exception as e:  # noqa: BLE001
            log.debug("pet scene hook failed: %s", e)
            return None
        if not isinstance(scene, dict):
            return None
        ts = scene.get("ts")
        if ts is not None and float(ts or 0.0) > 0:
            if time.time() - float(ts) > SCENE_STALE_SECS:
                return None
        return scene

    def _scene_names(self, scene: dict) -> List[str]:
        """Visible object names that are worth narrating (no duplicates)."""
        faces = int(scene.get("faces", 0) or 0)
        skip_person = bool(scene.get("not_human") or faces >= 1 or scene.get("name"))
        names: List[str] = []
        for obj in _scene_object_list(scene):
            if obj["name"] == "person" and skip_person:
                continue
            names.append(obj["name"])
        return names

    def _scene_comment(self, objs: List[dict], lang: str, rng) -> Optional[str]:
        category = "general"
        for obj in objs:
            for cat, members in _OBJECT_GROUPS.items():
                if obj["name"] in members:
                    category = cat
                    break
            if category != "general":
                break
        pool = list(_OBJECT_COMMENTS[lang].get(category, []))
        if self.savage:
            pool += _SAVAGE_COMMENTS[lang].get(category, [])
        if not pool:
            return None
        return rng.choice(pool)

    def _scene_line(
        self, scene: dict, allow_empty: bool = False, rng=None
    ) -> Optional[str]:
        """Build a spoken narration line for the given scene snapshot."""
        lang = "es" if self.lang == "es" else "en"
        rng = rng or random
        faces = int(scene.get("faces", 0) or 0)
        skip_person = bool(scene.get("not_human") or faces >= 1 or scene.get("name"))
        objs = [
            o for o in _scene_object_list(scene)
            if not (o["name"] == "person" and skip_person)
        ]
        if not objs:
            if not allow_empty:
                return None
            if faces >= 1:
                return rng.choice(OBSERVE_SEEN[lang]).format(n=faces)
            return rng.choice(OBSERVE_EMPTY[lang])
        chosen = objs[:4]
        names = [
            OBJECT_NAMES.get(o["name"], {}).get(lang) or o["name"].replace("_", " ")
            for o in chosen
        ]
        if len(names) == 1:
            direction = ""
            d = chosen[0].get("direction")
            if d in _DIRECTIONS[lang]:
                direction = " " + _DIRECTIONS[lang][d]
            line = rng.choice(NARRATE_ONE[lang]).format(obj=names[0], dir=direction)
        elif len(names) == 2:
            line = rng.choice(NARRATE_TWO[lang]).format(a=names[0], b=names[1])
        else:
            line = rng.choice(NARRATE_MANY[lang]).format(
                items=_join_items(names, lang)
            )
        comment = self._scene_comment(chosen, lang, rng)
        if comment and rng.random() < 0.55:
            line = f"{line} {comment}"
        return line

    def _narrate_scene(
        self,
        scene: Optional[dict] = None,
        only_new: bool = True,
        allow_empty: bool = False,
        line: Optional[str] = None,
        sig: Optional[tuple] = None,
    ) -> Optional[str]:
        """Speak what is in view (runs on the robot thread).

        With ``only_new`` the current object set must differ from the last
        narrated one, or enough time must have passed, so exploring doesn't
        repeat the same sentence every time. Returns the spoken line or None.
        """
        if not self.narrate:
            return None
        now = time.time()
        if scene is None:
            scene = self._get_scene()
        if not scene:
            return None
        if sig is None:
            sig = tuple(self._scene_names(scene))
        if line is None:
            if not sig and not allow_empty:
                return None
            if only_new:
                if sig and sig == self._last_scene_sig and now - self._last_narrate_ts < SCENE_REPEAT_SECS:
                    return None
                if not sig and now - self._last_narrate_ts < SCENE_REPEAT_SECS:
                    return None
            line = self._scene_line(scene, allow_empty=allow_empty)
        if not line:
            return None
        self._last_scene_sig = sig
        self._last_narrate_ts = now
        try:
            self._robot.say(line)
        except Exception as e:  # noqa: BLE001
            log.warning("pet narration failed: %s", e)
            return None
        return line

    def _rest_pose(self) -> None:
        self._robot.move_head(0.0)
        time.sleep(0.3)
        self._robot.move_lift(0.0)
        self._robot.lights_off()

    def _safe_anim(self, name: str) -> Callable[[], None]:
        def run() -> None:
            # Animations can move the body; on the dock that triggers cliff
            # reflexes and tips him over. Safety net behind choose-time
            # filtering.
            try:
                telNow = self._robot.telemetry() or {}
            except Exception:  # noqa: BLE001
                return
            if telNow.get("on_charger") or self._blocked():
                return
            self._robot.play_anim(name)
        return run

    @staticmethod
    def _wrap(fn: Callable[[], None]) -> Callable[[], None]:
        def wrapper() -> None:
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                log.warning("pet action failed: %s", e)
        return wrapper
