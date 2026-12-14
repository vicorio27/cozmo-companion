"""Autonomous pet mode: Cozmo acts on his own based on his mood.

A background thread picks mood-appropriate actions every few seconds while
the user is idle. Any user interaction (chat, command, button) resets the
idle timer via EmotionState.interact(), so the pet never interrupts.
"""
from __future__ import annotations

import logging
import random
import threading
import time
from typing import Callable, Optional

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

USER_IDLE_GRACE = 8.0  # seconds of user inactivity before the pet acts
SING_RANDOM_CHANCE = 0.15  # per pet action: burst into a rude song out of nowhere
EXPLORE_CHANCE = 0.6  # per pet action: physically wander/search for action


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
    ) -> None:
        self._robot = robot
        self._emotions = emotions
        self.lang = lang
        self.savage = savage
        self._owner_info = owner_info
        self._sing_hook = sing_hook
        self._home_hook = home_hook
        self._base_info = base_info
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
        log.info("Pet mode stopped")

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
        try:
            if self._robot.cube_fresh() and not tel.get("on_charger"):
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
        # Physical exploration is the default idle behavior (owner's spec:
        # look at things and explore a bit): scan, turn and drive a short
        # stretch, so pet mode feels like wandering, not just talking.
        if emotion not in ("tired", "sad", "scared") and random.random() < EXPLORE_CHANCE:
            self._robot.submit(self._wrap(self._explore_move))
            return "explora moviéndose 🧭"
        # Random singing burst: Cozmo just starts singing a rude song on his
        # own (not when tired/sad/scared). The song itself runs on the hub
        # via the hook so it can rotate voice presets line by line.
        if (
            self._sing_hook
            and emotion not in ("tired", "sad", "scared")
            and random.random() < SING_RANDOM_CHANCE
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
        if emotion not in ("tired", "sad", "scared") and random.random() < 0.25:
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
        # Cubes are handled by the priority routine at the top; here, if he
        # sees someone who is not the recognized owner, comment on it.
        try:
            info = self._owner_info() if self._owner_info else None
            if info and time.time() - float(info.get("ts", 0) or 0) < 120 and int(info.get("faces", 0) or 0) >= 1 and not info.get("name"):
                options.append(("comenta lo que ve 👀", self._observe))
        except Exception:  # noqa: BLE001
            pass
        if not options:
            return None

        description, action = random.choice(options)
        self._robot.submit(self._wrap(action))
        return description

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
            time.sleep(0.2)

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
        """Look around and say what he sees (or that he sees nothing)."""
        try:
            self._safe_look()
        except Exception:  # noqa: BLE001
            pass
        info = self._owner_info() if self._owner_info else {}
        faces = int((info or {}).get("faces", 0) or 0)
        if faces >= 1:
            line = random.choice(OBSERVE_SEEN.get(self.lang, OBSERVE_SEEN["en"])).format(n=faces)
        else:
            line = random.choice(OBSERVE_EMPTY.get(self.lang, OBSERVE_EMPTY["en"]))
        self._robot.say(line)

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
