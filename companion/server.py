r"""FastAPI server for Cozmo Companion: REST + WebSocket real-time hub.

Architecture:
    Browser <--WebSocket--> Hub (asyncio) <--executor thread--> pycozmo Client
                                      \---- background thread --> Vosk STT

The WebSocket protocol is JSON both ways. Client messages carry an "action";
server messages carry a "type" (status, camera, log, chat, stt, photo, error).
"""
from __future__ import annotations

import asyncio
import base64
import copy
import csv
import difflib
import json
import logging
import os
import random
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List, Optional, Set

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__
from .blackjack import BlackjackGame
from .card_vision import read_cards_from_jpeg
from .commands import COLORS, Command, is_camera_request, parse
from .config import Config, find_vosk_model_for, installed_stt_languages, model_lang_of
from .emotions import (
    MILD_INSULT_WORDS,
    SEVERE_PHRASES,
    SEVERE_TOKENS,
    STRONG_SWEAR_WORDS,
    EmotionState,
    _normalize,
    emotion_list,
    profanity_severity,
)
from .embeddings import Embedder
from .face import EXPRESSIONS as FACE_EXPRESSIONS
from .face import expression_list, render_png, render_text_png
from .house import House, is_topic as is_house_topic, looks_like_advice as is_house_advice
from .faces import FaceRegistry, slugify_face_id
from .llm import OllamaClient
from .memory import (
    KIND_COMMAND,
    KIND_COZMO,
    KIND_EVENT,
    KIND_USER,
    Memory,
    backup_database,
)
from .news import fetch_it_news, format_news_briefing
from .perception import FaceDetector, ObjectDetector, faces_available, objects_available, turn_angle_for_face
from .pet_mode import OBJECT_NAMES, SEARCH_LINES, PetMode, object_query
from .recorder import VideoRecorder
from .robot import AUTO_RETURN_VOLTAGE, HEARTBEAT_TIMEOUT_SECS, Robot, dock_staging_pose, same_pose_origin, should_auto_return
from .settings import DEFAULT_PROFILE, load_settings, save_settings
from .soul import SOUL_FILENAME, Soul, load_soul, save_soul
from . import user_profile as user_profile_mod
from .sim_robot import SimRobot
from .social import bollos_setup, is_placating, is_user_down, parse_spoken_number, pick_angry, pick_checkin_line, pick_friend_support, pick_greeting, pick_grudge, pick_grudge_forgive, pick_joke, pick_laugh_line, pick_line, pick_name_joke, pick_search_mock, pick_soft_angry, pick_song, random_bollos_target
from .stt import VoskListener, stt_available
from .tts import list_voices, preset_list, tts_available

log = logging.getLogger("companion.server")

STATIC_DIR = Path(__file__).resolve().parent / "static"

# Localized emotion names for spoken mood reports.
EMOTION_NAMES = {
    "happy": {"es": "feliz", "en": "happy"},
    "sad": {"es": "triste", "en": "sad"},
    "curious": {"es": "curioso", "en": "curious"},
    "excited": {"es": "emocionado", "en": "excited"},
    "tired": {"es": "cansado", "en": "tired"},
    "bored": {"es": "aburrido", "en": "bored"},
    "scared": {"es": "asustado", "en": "scared"},
    "angry": {"es": "indignado", "en": "angry"},
}

# Emotion -> eye expression (Cozmo's monochrome OLED shapes).
EMOTION_FACE = {
    "happy": "happy",
    "sad": "sad",
    "curious": "confused",
    "excited": "excited",
    "tired": "sleepy",
    "bored": "smug",
    "scared": "scared",
    "angry": "angry",
}

LOG_STRINGS = {
    "es": {
        "connecting": "Conectando con Cozmo por WiFi...",
        "connected": "¡Cozmo conectado!",
        "connect_failed": "No se pudo conectar. ¿Estás en la WiFi de Cozmo?",
        "disconnected": "Cozmo desconectado",
        "need_robot": "Cozmo no está conectado",
        "cmd_not_recognized": "No reconocí ese comando",
        "stt_unavailable": "Voz no disponible (falta modelo Vosk o micrófono)",
        "llm_down": "Ollama no responde. Inícialo con: ollama serve",
        "pet_on": "Modo mascota activado 🐾",
        "pet_off": "Modo mascota desactivado",
        "memory_cleared": "Memoria borrada 🧠✕",
        "wake_on": "Wake-word activado: di «Cozmo» seguido de un comando 🗣️",
        "wake_off": "Wake-word desactivado",
        "wake_busy": "El wake-word ya está escuchando; pulsa el 🎤 para parar",
        "faces_on": "Detección de caras activada 👤",
        "faces_off": "Detección de caras desactivada",
        "face_seen": "¡Te veo! 👤",
        "rec_on": "⏺️ Grabando video...",
        "rec_saved": "🎬 Video guardado",
        "rec_empty": "No hay frames que guardar (¿cámara activada?)",
        # Physical events
        "evt_picked_up": "¡Me has levantado! 🙌",
        "evt_picked_up_say": "¡Suéltame, que me mareo!",
        "evt_put_down": "De vuelta en el suelo",
        "evt_put_down_say": "¡Uf, tierra firme!",
        "evt_falling": "¡Me estoy cayendo! 😱",
        "evt_cliff": "¡Borde detectado! Retrocedo. ⚠️",
        "evt_charging_start": "En el cargador: cargando 🔌",
        "evt_charging_say": "Estoy cargando, pero puedo hablar",
        "evt_charged": "Batería cargada, ¡despierto! ⚡",
        "evt_charged_say": "¡Batería lista! ¿Qué jugamos?",
        "evt_upside_down": "¡Estoy del revés! Ayúdame 🙃",
        "evt_upside_down_say": "¡No veo nada! Ponme de pie.",
        "evt_cube": "¡He cogido un cubo! 🧱",
        "evt_petted": "¡Le has acariciado! 🐾",
        "evt_petted_say": "¡Qué gustito!",
        "evt_low_battery": "Batería baja, ponme en el cargador 🔋",
        "evt_low_battery_say": "Tengo poca batería...",
        "evt_battery_critical": (
            "Batería crítica: apago cámara y animaciones para protegerla. "
            "Ponme a cargar 🔋"
        ),
        "social_search": "Buscándote... ¡hey, estoy buscándote! ¿Dónde estás?",
        "cant_leave_charger": (
            "No puedo salir del cargador yo solo; sácame tú y seguimos."
        ),
        "already_off_charger": "Ya estoy fuera del cargador.",
        "anim_assets_missing": (
            "Animaciones desactivadas: faltan los recursos de pycozmo. "
            "Ejecuta: pycozmo_resources.py download"
        ),
        "anim_assets_ok": "Animaciones cargadas: %d",
        "tts_unavailable": (
            "Voz de Cozmo no disponible: instala un motor TTS offline "
            "(pip install pyttsx3)"
        ),
        "narration_on": "Narración activada: Cozmo dirá lo que hace 🗣️",
        "narration_off": "Narración desactivada",
        "narr_lift_up": "Estoy subiendo los brazos",
        "narr_lift_down": "Estoy bajando los brazos",
        "narr_head_up": "Levanto la cabeza",
        "narr_head_down": "Bajo la cabeza",
        "narr_forward": "Voy hacia adelante",
        "narr_backward": "Voy hacia atrás",
        "narr_left": "Giro a la izquierda",
        "narr_right": "Giro a la derecha",
        "narr_dance": "¡A bailar!",
        "narr_look": "Voy a mirar alrededor",
        "narr_photo": "Sonríe, que te hago una foto",
        "narr_sleep": "Me voy a dormir",
        "narr_lights": "Cambio las luces",
        "narr_anim": "Reproduzco una animación",
    },
    "en": {
        "connecting": "Connecting to Cozmo over WiFi...",
        "connected": "Cozmo connected!",
        "connect_failed": "Could not connect. Are you on Cozmo's WiFi?",
        "disconnected": "Cozmo disconnected",
        "need_robot": "Cozmo is not connected",
        "cmd_not_recognized": "Command not recognized",
        "stt_unavailable": "Voice unavailable (missing Vosk model or mic)",
        "llm_down": "Ollama is not responding. Start it with: ollama serve",
        "pet_on": "Pet mode enabled 🐾",
        "pet_off": "Pet mode disabled",
        "memory_cleared": "Memory cleared 🧠✕",
        "wake_on": "Wake-word enabled: say \"Cozmo\" followed by a command 🗣️",
        "wake_off": "Wake-word disabled",
        "wake_busy": "Wake-word is already listening; press 🎤 to stop",
        "faces_on": "Face detection enabled 👤",
        "faces_off": "Face detection disabled",
        "face_seen": "I can see you! 👤",
        "rec_on": "⏺️ Recording video...",
        "rec_saved": "🎬 Video saved",
        "rec_empty": "No frames to save (is the camera on?)",
        # Physical events
        "evt_picked_up": "You picked me up! 🙌",
        "evt_picked_up_say": "Let go of me, I'm dizzy!",
        "evt_put_down": "Back on the ground",
        "evt_put_down_say": "Ah, solid ground!",
        "evt_falling": "I'm falling! 😱",
        "evt_cliff": "Edge detected! Backing up. ⚠️",
        "evt_charging_start": "On the charger: charging 🔌",
        "evt_charging_say": "I'm charging, but I can still talk",
        "evt_charged": "Battery charged, I'm awake! ⚡",
        "evt_charged_say": "Battery full! What are we playing?",
        "evt_upside_down": "I'm upside down! Help 🙃",
        "evt_upside_down_say": "I can't see anything! Stand me up.",
        "evt_cube": "I picked up a cube! 🧱",
        "evt_petted": "You petted me! 🐾",
        "evt_petted_say": "That tickles!",
        "evt_low_battery": "Battery low, put me on the charger 🔋",
        "evt_low_battery_say": "I'm running out of battery...",
        "evt_battery_critical": (
            "Battery critical: turning off camera and animations to protect it. "
            "Please charge me 🔋"
        ),
        "social_search": "Looking for you... hey, I'm looking for you! Where are you?",
        "cant_leave_charger": (
            "I cannot get off the charger by myself; take me off and we'll continue."
        ),
        "already_off_charger": "I'm already off the charger.",
        "anim_assets_missing": (
            "Animations disabled: pycozmo resources are missing. "
            "Run: pycozmo_resources.py download"
        ),
        "anim_assets_ok": "Animations loaded: %d",
        "tts_unavailable": (
            "Cozmo's voice is unavailable: install an offline TTS engine "
            "(pip install pyttsx3)"
        ),
        "narration_on": "Narration enabled: Cozmo will say what he does 🗣️",
        "narration_off": "Narration disabled",
        "narr_lift_up": "I'm raising my lift",
        "narr_lift_down": "I'm lowering my lift",
        "narr_head_up": "Looking up",
        "narr_head_down": "Looking down",
        "narr_forward": "Going forward",
        "narr_backward": "Going backward",
        "narr_left": "Turning left",
        "narr_right": "Turning right",
        "narr_dance": "Let's dance!",
        "narr_look": "Looking around",
        "narr_photo": "Smile, taking a photo",
        "narr_sleep": "Going to sleep",
        "narr_lights": "Changing the lights",
        "narr_anim": "Playing an animation",
    },
}

# Per-event debounce so hardware flags do not spam the UI.
EVENT_COOLDOWNS = {
    "picked_up": 3.0,
    "falling": 3.0,
    "cliff": 3.0,
    "on_charger": 5.0,
    "carrying_block": 5.0,
    "orientation": 8.0,
    "petted": 1.0,
}

LOW_BATTERY_VOLTAGE = 3.6  # volts
LOW_BATTERY_CRITICAL = 3.5  # volts: disable camera/animations to protect the LiPo
LOW_BATTERY_INTERVAL = 180.0  # seconds between spoken warnings

# Battery saving: turn the camera off when nobody is watching it.
CAMERA_NO_VIEWER_SECS = 8.0

# Free-mode (pet) camera watch is duty-cycled: short bursts instead of an
# always-on stream. Cozmo has no proximity sensor, so bursts are also woken
# by events (petting, being picked up, a voice on the PC mic).
try:
    WATCH_INTERVAL_SECS = max(5.0, min(120.0, float(os.environ.get("COZMO_WATCH_INTERVAL_SECS", "20"))))
except ValueError:
    WATCH_INTERVAL_SECS = 20.0
try:
    WATCH_BURST_SECS = max(2.0, min(15.0, float(os.environ.get("COZMO_WATCH_BURST_SECS", "4"))))
except ValueError:
    WATCH_BURST_SECS = 4.0

# Battery saving: disconnect after this many minutes with no browser clients.
# 0 disables it. Pet mode, recording and wake-word listening keep it alive.
IDLE_DISCONNECT_MIN = float(os.environ.get("COZMO_IDLE_DISCONNECT_MIN", "10") or 0)


WAKE_WORDS = ("cozmo", "cosmo")
WAKE_ACKS = {
    "es": ["¿Sí?", "¿Dime?", "¿Qué pasa?"],
    "en": ["Yes?", "I'm listening", "What is it?"],
}


_EN_STOPWORDS = {
    "the", "you", "your", "yours", "is", "are", "am", "i", "we", "please",
    "thanks", "thank", "hello", "hi", "yes", "switch", "change", "english",
    "speak", "talk", "want", "can", "could", "would", "do", "does", "it",
    "this", "that", "to", "and", "in", "on", "for", "with", "what", "how",
    "when", "where", "why", "who", "then", "now",
}
_ES_STOPWORDS = {
    "el", "la", "los", "las", "un", "una", "es", "eres", "soy", "quiero",
    "por", "favor", "gracias", "hola", "habla", "hablar", "cambia",
    "cambiar", "espanol", "ingles", "si", "tu", "tus", "te", "mi", "yo",
    "que", "como", "cuando", "donde", "para", "con", "sin", "este", "esta",
    "eso", "haz", "dime", "cuentame", "tambien", "ahora",
}
_YES_TOKENS = {"yes", "yeah", "yep", "sure", "ok", "okay", "claro", "si", "vale", "bueno", "confirmo", "confirm"}
_NO_TOKENS = {"no", "nope", "nah", "nunca", "nel"}


_EN_INSULT_TOKENS = {
    "fuck", "fucking", "fucker", "motherfucker", "motherfuckers", "shit",
    "bitch", "bastard", "asshole", "dumb", "stupid", "idiot", "idiots",
    "dumbass", "jackass", "wanker", "twat", "cunt", "dickhead", "dipshit",
    "shithead", "prick", "douchebag", "scumbag",
}
_ES_INSULT_TOKENS = {
    "mierda", "mierdas", "carajo", "joder", "hijueputa", "puta", "putas",
    "cabron", "tonto", "tonta", "idiota", "imbecil", "inutil", "gonorrea",
    "malparido", "malparida", "gilipollas", "pendejo", "culero", "maricon",
}


def _detect_language(text: str) -> Optional[str]:
    """Best-effort ES/EN guess; None when too short/ambiguous.

    Stopword scoring first, but short insult phrases ("fuck you", "tonto")
    count too: an insult token only exists in one language's vocabulary.
    """
    tokens = _normalize(text).split()
    if not tokens:
        return None
    en_insult = sum(1 for t in tokens if t in _EN_INSULT_TOKENS)
    es_insult = sum(1 for t in tokens if t in _ES_INSULT_TOKENS)
    if en_insult != es_insult:
        return "en" if en_insult > es_insult else "es"
    if len(tokens) < 2:
        return None
    en = sum(1 for t in tokens if t in _EN_STOPWORDS)
    es = sum(1 for t in tokens if t in _ES_STOPWORDS)
    if en >= 2 and en > es:
        return "en"
    if es >= 2 and es > en:
        return "es"
    return None


def _voice_score(text: str, src_lang: str) -> float:
    """How plausible a transcript is as speech in the model language that made it."""
    tokens = _normalize(text).split()
    if not tokens:
        return -10.0
    own = _EN_STOPWORDS if src_lang == "en" else _ES_STOPWORDS
    other = _ES_STOPWORDS if src_lang == "en" else _EN_STOPWORDS
    return (
        2.0 * sum(1 for t in tokens if t in own)
        - 2.0 * sum(1 for t in tokens if t in other)
        + min(len(tokens), 12) * 0.1
    )


def _pick_transcript(primary: str, alt: str, primary_lang: str) -> str:
    """Choose between the active model's transcript and the other model's.

    Small Vosk models happily hallucinate fluent stopword soup in their own
    language when fed foreign speech, so raw stopword scores mislead. The
    primary model wins whenever its transcript coherently reads as its own
    language; the alternate only wins when the primary transcript does NOT
    read as the primary language but the alternate reads as its language
    (or is a clear short "yes" the primary garbled).
    """
    if not alt:
        return primary
    if not primary:
        return alt
    # Short-amiguity guards: a one-word primary that is a known control word
    # («cambio», «salir», yes/no) must never be replaced by the other model's
    # hallucinated stopword soup (EN small Vosk turned «cambio» into a whole
    # invented English sentence and triggered a bogus language offer).
    _p_toks = _normalize(primary).split()
    _a_toks = _normalize(alt).split()
    _other_lang = "en" if primary_lang == "es" else "es"
    if len(_p_toks) == 1 and _p_toks[0] in (
        KEYWORD_TURN_WORDS | KEYWORD_EXIT_WORDS | _YES_TOKENS | _NO_TOKENS
    ):
        return primary
    if (
        len(_p_toks) <= 2
        and len(_a_toks) >= len(_p_toks) + 8
        and _detect_language(primary) != _other_lang
    ):
        return primary
    other = "en" if primary_lang == "es" else "es"
    primary_coherent = _detect_language(primary) == primary_lang
    alt_coherent = (
        _detect_language(alt) == other
        or profanity_severity(alt) >= 2
        or (_confirm_verdict(alt) == "yes" and _confirm_verdict(primary) != "yes")
    )
    if (
        not primary_coherent
        and alt_coherent
        and _voice_score(alt, other) > _voice_score(primary, primary_lang)
    ):
        return alt
    return primary


_LAUGH_RE_TEXT = re.compile(r"(?:\b(?:ja|je|ji|jo|ju|he|ha|hi)\b[\s,]*){2,}|jaj+|jeje+|risas?\b")


def _is_laugh_text(text: str) -> bool:
    """True for laughter transcripts, including Vosk's mangled 'ajá'."""
    if _LAUGH_RE_TEXT.search((text or "").lower()):
        return True
    squashed = re.sub(r"[^a-z]", "", _normalize(text))
    if squashed in ("aja", "aha"):
        return True
    return len(squashed) >= 4 and bool(
        re.fullmatch(r"(?:aja|aha|ja|je|ji|jo|ju|ha|he|hi|ho|hu|aj|ah)+", squashed)
    )


KEYWORD_TURN_WORDS = {"cambio", "over"}
KEYWORD_EXIT_WORDS = {"salir", "sal", "terminar", "termina", "detener", "basta", "stop", "exit", "quit"}


def _keyword_turn(text: str, buffer: str = ""):
    """One utterance in keyword-turn conversation mode.

    Returns ``(ready, full_text, new_buffer, exited)``: the human's turn is
    only complete when an utterance ENDS with the turn keyword («cambio» /
    "over"); earlier fragments accumulate in ``buffer`` so pauses inside a
    long turn do not trigger a reply. A lone exit word («salir») leaves the
    mode. Accents are preserved in the returned text.
    """
    raw_tokens = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+|\d+", text or "")

    def _norm(tok: str) -> str:
        return unicodedata.normalize("NFKD", tok.lower()).encode("ascii", "ignore").decode("ascii")

    if not raw_tokens:
        return (False, "", buffer, False)
    if len(raw_tokens) == 1 and _norm(raw_tokens[0]) in KEYWORD_EXIT_WORDS:
        return (False, "", "", True)
    ends_turn = _norm(raw_tokens[-1]) in KEYWORD_TURN_WORDS
    core = raw_tokens[:-1] if ends_turn else raw_tokens
    combined = ((buffer + " ") if buffer else "") + " ".join(core)
    combined = re.sub(r"\s+", " ", combined).strip()
    if ends_turn:
        return (bool(combined), combined, "", False)
    return (False, "", combined, False)


_RIVAL_GREET_CYCLE = [
    ("excited", "smug"), ("happy", "happy"), ("excited", "smug"),
    ("happy", "excited"), ("angry", "angry"),
]
_FRIEND_GREET_CYCLE = [
    ("happy", "happy"), ("excited", "smug"),
    ("happy", "happy"), ("excited", "excited"),
]


def _greeting_face_variant(person: Optional[dict]):
    """(emotion, face) for a recognition greeting: playful by default.

    Rival-tone people usually get the mischievous smug face (only 1 in 5
    greetings is properly angry, never always angry); friends rotate
    happy/smug/excited. Rotation keys off meet_count so consecutive
    greetings differ.
    """
    if not person:
        return None
    try:
        count = int(person.get("meet_count") or 0)
    except (TypeError, ValueError):
        count = 0
    if person.get("tone") == "rival":
        return _RIVAL_GREET_CYCLE[count % len(_RIVAL_GREET_CYCLE)]
    return _FRIEND_GREET_CYCLE[count % len(_FRIEND_GREET_CYCLE)]


_NOT_HUMAN_PHRASES = (
    "no es un humano", "no es una persona", "no es humano", "no es persona",
    "no es un ser humano", "no es humana", "es un objeto", "no es real",
    "no es una persona real", "not a human", "not human", "is an object",
    "not a person", "fake person",
)


def _is_not_human_correction(text: str) -> bool:
    """True when the user corrects a face identification («no es un humano»)."""
    normalized = _normalize(text)
    return any(phrase in normalized for phrase in _NOT_HUMAN_PHRASES)


def _confirm_verdict(text: str) -> Optional[str]:
    """'yes'/'no' for short confirmation utterances, else None."""
    tokens = _normalize(text).split()
    if not tokens or len(tokens) > 5:
        return None
    token_set = set(tokens)
    if token_set & _YES_TOKENS:
        return "yes"
    if token_set & _NO_TOKENS:
        return "no"
    return None


class Hub:
    """Application state and message routing for all connected clients."""

    def __init__(self, config: Config) -> None:
        self.config = config
        # Persisted robot setup (modes, language, voice, AI): loaded before
        # wiring anything so defaults apply from the first launch onwards.
        self.settings = load_settings(config.data_dir)
        # Canonical user personality profile (data/user_personality.json): it
        # survives twin Discard/Accept, just like the growing teen soul.
        self.user_profile = user_profile_mod.load_profile(config.data_dir)
        legacy_profile = self.settings.get("user_personality")
        legacy_migrated = False
        if legacy_profile is not None:
            if (
                isinstance(legacy_profile, dict) and legacy_profile
                and not user_profile_mod.has_info(self.user_profile)
            ):
                self.user_profile = user_profile_mod.sanitize_profile(legacy_profile)
                user_profile_mod.save_profile(config.data_dir, self.user_profile)
                legacy_migrated = True
            # The canonical file is the source of truth now; drop the old
            # twin-isolated copy from settings.json.
            self.settings["user_personality"] = None
            try:
                self.settings = save_settings(config.data_dir, self.settings)
            except Exception:  # noqa: BLE001
                pass
        # Cozmo's virtual home (twin 3D): persisted in settings["house"] so it
        # follows the transactional twin session (Discard restores it). Its
        # build order is tailored to the user's personality profile.
        self.house = House(
            self.settings.get("house"),
            order=user_profile_mod.build_order(self.user_profile),
        )
        # Canonical growing teen soul: personality growth in the twin syncs to
        # data/twin_soul.json and wakes up with the physical Cozmo.
        self.soul = Soul(load_soul(config.data_dir))
        self.house.set_tier(self.soul.stage_id())
        if legacy_migrated:
            self.soul.state["pending_hardware"] = True
            self.soul.state["updated_at"] = round(time.time(), 2)
            self._save_soul()
        saved_lang = self.settings.get("lang")
        if saved_lang in LOG_STRINGS:
            self.lang = saved_lang
        else:
            self.lang = config.language if config.language in LOG_STRINGS else "es"
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.clients: Set[WebSocket] = set()

        self.robot = SimRobot() if getattr(config, "sim_mode", False) else Robot()
        self.robot.on_event = self._on_robot_event
        self.robot.tts_lang = self.lang
        if self.settings.get("tts_voice"):
            self.robot.configure_tts(voice=self.settings["tts_voice"])
        if self.settings.get("tts_preset"):
            self.robot.configure_tts(preset=self.settings["tts_preset"])
        elif (
            self.lang == "en"
            and self.robot.tts_preset in (None, "cozmo", "normal")
        ):
            self.robot.configure_tts(preset="robot")
        self._event_last = {}
        self._last_battery_warn = 0.0
        self._last_emotion_anim = 0.0
        env_narrate = os.environ.get("COZMO_NARRATE")
        if env_narrate is not None:
            self._narrate = env_narrate != "0"
        elif self.settings.get("narrate") is not None:
            self._narrate = bool(self.settings["narrate"])
        else:
            self._narrate = True
        self._last_narrate = {}
        self._no_clients_since = None
        self._low_battery_mode = False
        self._lowbat_streak = 0
        self._auto_return_attempted = False
        self._social_active = False
        self._cube_active = False
        # Explicit user camera-off: pet-mode bursts / event boosts must not
        # turn the camera back on until the user enables it again.
        self._camera_manual_off = False
        self._pending_speech = 0
        self._speech_epoch = 0
        self._last_battery_log = 0.0
        self._battery_history: deque = deque(maxlen=120)
        self._load_battery_history()
        self.emotions = EmotionState(on_change=self._on_emotion_change)
        self.llm = OllamaClient(
            config.ollama_url,
            self.settings.get("llm_model") or config.ollama_model,
            self.settings.get("personality") or config.personality,
        )
        self.embedder = Embedder(config.ollama_url)
        self.memory = Memory(config.data_dir / "companion.db", embedder=self.embedder)
        self.blackjack = BlackjackGame(stats=self.memory.get_game_state("blackjack"))
        # Transactional twin session: the canonical memory lives in
        # data/companion.db; testing in the twin copies it to
        # data/twin/session.db and only "Accept simulation" merges it back.
        self._main_memory = self.memory
        self._twin_memory = None
        self._twin_session_active = False
        self._twin_accepted = False
        self._settings_snapshot: Optional[dict] = None
        self._lang_snapshot: Optional[str] = None
        self._twin_dir = config.data_dir / "twin"
        self._twin_db_path = self._twin_dir / "session.db"
        self._twin_notice_flag = self._twin_dir / "soul_pending.flag"
        # Sandbox world summary (baseline captured when a twin session starts)
        self._sandbox_baseline: Optional[dict] = None
        self._sandbox_house_snapshot: Optional[dict] = None
        self._rag_stop_event = threading.Event()
        self._pet_scene_cache: dict = {}
        self._pet_scene_lock = threading.Lock()
        self._pet_voice_active = False

        self.pet = self._build_pet(self.robot)

        # Speech recognition follows the panel language when a Vosk model for
        # it is installed (find_vosk_model only guarantees *some* model).
        preferred_stt = find_vosk_model_for(self.lang)
        if (
            preferred_stt is not None
            and config.vosk_model is not None
            and model_lang_of(config.vosk_model) != self.lang
        ):
            config.vosk_model = preferred_stt
        self.stt_lang = model_lang_of(config.vosk_model) or self.lang
        self._stt_langs = installed_stt_languages()
        self._pending_lang_offer: Optional[str] = None
        self._pending_lang_offer_ts = 0.0
        self._angry_face_idx = 0
        self._grudge_active = False
        self._last_reminder_check = 0.0
        self._last_checkin_ts = 0.0
        self._singing = False
        # Dual listening: during a listening window the other language's Vosk
        # model transcribes the same mic audio in parallel (PC-side only —
        # Cozmo's battery is unaffected), so speech in the "wrong" language
        # still transcribes correctly and can trigger the switch offer.
        self.stt_alt: Optional[VoskListener] = None
        self.stt_conv_alt: Optional[VoskListener] = None
        self.stt_wake_alt: Optional[VoskListener] = None
        self._voice_race: Optional[dict] = None
        self._voice_race_lock = threading.Lock()
        self._voice_race_seq = 0
        self._last_voice_norm = ""
        self._last_voice_ts = 0.0
        self._stt_available = stt_available(config.vosk_model)
        self.stt: Optional[VoskListener] = self._make_listener(continuous=False, race_kind="ptt")
        self.stt_wake: Optional[VoskListener] = None  # created on demand
        self.wake_mode = False

        # Video recording + face detection
        self.recorder = VideoRecorder(fps=config.camera_fps)
        self._faces_available = faces_available()
        self._face_detector: Optional[FaceDetector] = None
        if self._faces_available:
            try:
                self._face_detector = FaceDetector()
            except RuntimeError as e:
                log.warning("Face detector disabled: %s", e)
                self._faces_available = False
        self.faces_enabled = (
            bool(self.settings.get("faces_live", False)) and self._faces_available
        )
        self._face_present = False
        self._last_recognized: Optional[dict] = None
        self._last_faces_info: Dict[str, object] = {"faces": 0, "ts": 0.0}
        self._face_absent_checks = 0
        self._face_task = None
        self._social_detector = None
        if self._faces_available:
            try:
                self._social_detector = FaceDetector(
                    scale_factor=1.1, min_neighbors=3, min_size=(20, 20)
                )
            except RuntimeError:
                self._social_detector = self._face_detector

        # Generic object detection (YOLOv8 ONNX via OpenCV DNN, on demand;
        # the model file is optional and the net is loaded lazily).
        self._yolo_model_path = config.yolo_model
        self._objects_available = objects_available(config.yolo_model)
        self._object_detector: Optional[ObjectDetector] = None
        self._marked_pose: Optional[dict] = None

        # Per-person face memory (local LBPH enrollment/recognition).
        try:
            self.face_registry = FaceRegistry(
                config.data_dir / "faces",
                detector=self._social_detector or self._face_detector,
            )
        except Exception as e:  # noqa: BLE001
            log.warning("Face registry disabled: %s", e)
            self.face_registry = None
        self._current_person_id: Optional[str] = None
        self._last_face_greet = 0.0
        self._awaiting_name = False
        self._awaiting_name_ts = 0.0
        self._bollos_active = False
        self._bollos_awaiting = False
        self._bollos_future = None
        self._awaiting_google = False
        self._awaiting_google_ts = 0.0
        self._awaiting_confirm_name: Optional[str] = None
        self._awaiting_confirm_ts = 0.0
        self._confirm_stage = 0
        self._last_laugh_ts = 0.0
        self._laugh_pending = False
        self._pet_watch_until = 0.0
        self._not_human_until = 0.0
        self._camera_boost_until = 0.0
        self._phone_models: Dict[str, object] = {}
        # Conversational mode: "button" (push-to-talk) or "free" (hands-free
        # turn-taking; the mic reopens conv_pause seconds after speech ends).
        try:
            _pause = float(os.environ.get("COZMO_CONV_PAUSE_SECS", "1.5"))
        except ValueError:
            _pause = 1.5
        self.conv_pause = max(0.3, min(5.0, _pause))
        if self.settings.get("conv_pause") is not None:
            try:
                self.conv_pause = max(0.3, min(5.0, float(self.settings["conv_pause"])))
            except (TypeError, ValueError):
                pass
        self.conv_mode = self.settings.get("conv_mode", "button")
        if self.conv_mode not in ("button", "free", "keyword"):
            self.conv_mode = "button"
        if self.conv_mode in ("free", "keyword") and not self._stt_available:
            self.conv_mode = "button"
        self._keyword_buffer = ""
        self.stt_conv: Optional[VoskListener] = None
        self._conv_task = None
        self._conv_skip_pause = False
        self._hb_warned = False
        self._hb_disconnecting = False
        self._hb_probed = False
        self._hb_reconnect_tried = False
        self._pickup_reacted = False
        self._last_event_say_ts = 0.0
        self._recent_greetings: List[str] = []

        self._llm_ok = False
        self._llm_checked = 0.0
        self._tasks = []

    @staticmethod
    def _pet_env_interval(key: str, default: float) -> float:
        try:
            return max(5.0, float(os.environ.get(key, "") or default))
        except ValueError:
            return default

    def _build_pet(self, robot):
        """Create a PetMode bound to ``robot`` using the current settings."""
        pmin = self._pet_env_interval("COZMO_PET_MIN_SECS", 10.0)
        pmax = max(pmin, self._pet_env_interval("COZMO_PET_MAX_SECS", 25.0))
        return PetMode(
            robot,
            self.emotions,
            lang=self.lang,
            on_action=self._on_pet_action,
            min_interval=pmin,
            max_interval=pmax,
            savage=self.llm.personality == "unleashed",
            owner_info=self._pet_vision_info,
            sing_hook=lambda: self._run_coro(self._sing_song()),
            home_hook=lambda: self._run_coro(self._go_home()),
            base_info=self._pet_base_info,
            scene_hook=self._pet_scene_info,
            narrate=bool(self.settings.get("pet_narrate", True)),
            playful=bool(self.settings.get("pet_playful", True)),
            play_cubes=(
                bool(self.settings.get("pet_cubes", True))
                and bool(self.settings.get("cubes_enabled", True))
            ),
            routines=bool(self.settings.get("pet_routines", True)),
            memory=bool(self.settings.get("pet_memory", True)),
            battery_info=self._pet_battery_info,
            busy_hook=self._pet_busy,
        )

    def _dual_listen_on(self) -> bool:
        """True when the other language's Vosk model should race alongside."""
        if os.environ.get("COZMO_DUAL_LISTEN", "1") == "0":
            return False
        other = "en" if self.stt_lang == "es" else "es"
        return other in self._stt_langs

    def _make_listener(
        self, continuous: bool = False, wake: bool = False, race_kind: Optional[str] = None
    ) -> Optional[VoskListener]:
        """Build a Vosk listener: push-to-talk, wake-word, or free conversation.

        With ``race_kind`` and dual listening available, finals are routed to
        the race collector instead of being processed directly, so the other
        language's transcript of the same audio can win.
        """
        if not self._stt_available:
            return None
        use_race = bool(race_kind) and self._dual_listen_on()
        if continuous and wake:
            if use_race:
                on_final_wake = lambda t: self._voice_candidate(self.stt_lang, "wake", t)  # noqa: E731
            else:
                on_final_wake = lambda t: self._run_coro(self._on_wake_utterance(t))  # noqa: E731
            return VoskListener(
                self.config.vosk_model,
                continuous=True,
                on_final=on_final_wake,
                on_error=lambda m: self.send_error_ts(m),
            )
        if continuous:
            # Free conversation: every utterance is a normal voice turn.
            def on_final_conv(text: str) -> None:
                if use_race:
                    self._voice_candidate(self.stt_lang, "conv", text)
                    return
                self.broadcast_ts({"type": "stt", "state": "listening", "final": text})
                self._run_coro(self._on_voice_final(text))

            return VoskListener(
                self.config.vosk_model,
                continuous=True,
                on_partial=lambda t: self.broadcast_ts({"type": "stt", "state": "listening", "partial": t}),
                on_final=on_final_conv,
                on_state=lambda on: self.broadcast_ts({"type": "stt", "state": "listening" if on else "off"}),
                on_error=lambda m: self.send_error_ts(m),
            )
        def on_final(text: str) -> None:
            if use_race:
                self._voice_candidate(self.stt_lang, "ptt", text)
                return
            self.broadcast_ts({"type": "stt", "state": "off", "final": text})
            self._run_coro(self._on_voice_final(text))

        return VoskListener(
            self.config.vosk_model,
            on_partial=lambda t: self.broadcast_ts({"type": "stt", "state": "listening", "partial": t}),
            on_final=on_final,
            on_state=lambda on: self.broadcast_ts({"type": "stt", "state": "listening" if on else "off"}),
            on_error=lambda m: self.send_error_ts(m),
        )

    def _make_alt_listener(self, kind: str) -> Optional[VoskListener]:
        """Other-language listener racing the primary during a listening window.

        Runs entirely on the PC (its own mic stream + Vosk model); Cozmo's
        battery is unaffected — it only ever receives the winning transcript.
        """
        if not self._dual_listen_on():
            return None
        other = "en" if self.stt_lang == "es" else "es"
        path = find_vosk_model_for(other)
        if path is None or model_lang_of(path) != other:
            return None
        continuous = kind in ("conv", "wake")

        def on_final(text: str) -> None:
            self._voice_candidate(other, kind, text)

        is_wake = kind == "wake"
        return VoskListener(
            path,
            continuous=continuous,
            on_partial=None if is_wake else (lambda t: self.broadcast_ts({"type": "stt", "state": "listening", "partial": t})),
            on_final=on_final,
            on_state=None if is_wake else (lambda on: self.broadcast_ts({"type": "stt", "state": "listening" if on else "off"})),
            on_error=lambda m: self.send_error_ts(m),
        )

    _PAIR_ATTRS = {
        "ptt": ("stt", "stt_alt"),
        "conv": ("stt_conv", "stt_conv_alt"),
        "wake": ("stt_wake", "stt_wake_alt"),
    }

    def _start_pair(self, kind: str) -> None:
        primary_attr, alt_attr = self._PAIR_ATTRS[kind]
        primary = getattr(self, primary_attr)
        if primary is not None:
            primary.start_listening()
        alt = self._make_alt_listener(kind)
        setattr(self, alt_attr, alt)
        if alt is not None:
            alt.start_listening()

    def _stop_pair(self, kind: str) -> None:
        primary_attr, alt_attr = self._PAIR_ATTRS[kind]
        for attr in (primary_attr, alt_attr):
            listener = getattr(self, attr, None)
            if listener is not None and listener.listening:
                try:
                    listener.stop_listening()
                except Exception:  # noqa: BLE001
                    pass

    def _cancel_voice_race(self) -> None:
        with self._voice_race_lock:
            self._voice_race = None
            self._voice_race_seq += 1

    def _voice_candidate(self, src_lang: str, kind: str, text: str) -> None:
        """Collect one model's transcript of an utterance; decide fast."""
        norm = _normalize(text)
        if not norm.strip():
            return
        with self._voice_race_lock:
            if norm == self._last_voice_norm and time.time() - self._last_voice_ts < 3.0:
                return  # the other model's copy of the utterance just decided
            race = self._voice_race
            if race is None or race["kind"] != kind or time.time() - race["ts"] > 3.0:
                self._voice_race_seq += 1
                race = {"id": self._voice_race_seq, "kind": kind, "ts": time.time(), "cands": {}}
                self._voice_race = race
                threading.Timer(1.8, self._decide_voice_race, args=(race["id"],)).start()
            race["cands"].setdefault(src_lang, text)
            race_id = race["id"]
            both = len(race["cands"]) >= 2
        if both:
            self._decide_voice_race(race_id)

    def _decide_voice_race(self, race_id: int) -> None:
        with self._voice_race_lock:
            race = self._voice_race
            if race is None or race["id"] != race_id:
                return
            self._voice_race = None
            cands = dict(race["cands"])
            kind = race["kind"]
        other = "en" if self.stt_lang == "es" else "es"
        if self.stt_lang in cands and other in cands:
            text = _pick_transcript(cands[self.stt_lang], cands[other], self.stt_lang)
        else:
            text = next(iter(cands.values()))
        with self._voice_race_lock:
            self._last_voice_norm = _normalize(text)
            self._last_voice_ts = time.time()
        if kind == "ptt":
            self._stop_pair("ptt")
        if kind == "wake":
            self._run_coro(self._on_wake_utterance(text))
            return
        if kind == "conv":
            self.broadcast_ts({"type": "stt", "state": "listening", "final": text})
        else:
            self.broadcast_ts({"type": "stt", "state": "off", "final": text})
        self._run_coro(self._on_voice_final(text))

    def _set_stt_language(self, lang: str) -> bool:
        """Switch Vosk recognition to ``lang`` if a model for it is installed.

        Listeners are stopped and rebuilt against the new model directory;
        the free-mode loop picks the new listener up on its next cycle.
        """
        if lang == self.stt_lang:
            return True
        target = find_vosk_model_for(lang)
        self._stt_langs = installed_stt_languages()
        if target is None or model_lang_of(target) != lang:
            self.broadcast_ts({"type": "log", "level": "warn", "message": (
                f"🎤 Reconocimiento en {'inglés' if lang == 'en' else 'español'} no instalado; sigo con {'español' if self.stt_lang == 'es' else 'inglés'}."
                if self.lang == "es" else
                f"🎤 {'English' if lang == 'en' else 'Spanish'} voice model not installed; recognition stays {self.stt_lang}."
            )})
            return False
        for listener in (self.stt, self.stt_alt, self.stt_conv, self.stt_conv_alt, self.stt_wake, self.stt_wake_alt):
            if listener is not None and listener.listening:
                try:
                    listener.stop_listening()
                except Exception:  # noqa: BLE001
                    pass
        self._cancel_voice_race()
        self.stt_alt = None
        self.stt_conv_alt = None
        self.stt_wake_alt = None
        getattr(self, "_phone_models", {}).clear()
        self.config.vosk_model = target
        self.stt_lang = lang
        self._stt_available = stt_available(target)
        self.stt = self._make_listener(continuous=False, race_kind="ptt")
        if self.stt_conv is not None:
            self.stt_conv = self._make_listener(continuous=True, race_kind="conv")
        if self.wake_mode:
            self.stt_wake = self._make_listener(continuous=True, wake=True, race_kind="wake")
            if self.stt_wake:
                self._start_pair("wake")
        self.broadcast_ts({"type": "log", "level": "ok", "message": (
            f"🎤 Reconocimiento de voz: {'inglés' if lang == 'en' else 'español'}"
            if self.lang == "es" else
            f"🎤 Voice recognition: {'English' if lang == 'en' else 'Spanish'}"
        )})
        return True

    async def _switch_language(self, lang: str) -> None:
        """Full language switch: UI strings, TTS voice and Vosk model.

        English gets the robotic TTS preset by default (unless the user
        picked a custom one); switching back to Spanish restores the
        default Cozmo character preset.
        """
        self.lang = lang
        self.pet.lang = lang
        self.robot.tts_lang = lang
        if lang == "en" and self.robot.tts_preset in (None, "cozmo", "normal"):
            self.robot.configure_tts(preset="robot")
        elif lang == "es" and self.robot.tts_preset == "robot":
            self.robot.configure_tts(preset="cozmo")
        self._set_stt_language(lang)
        self._save_settings(lang=lang)
        await self.broadcast(self.status())

    def _maybe_offer_lang_switch(self, reply: str, detected: Optional[str]) -> str:
        """Append a switch confirmation (in the detected language) to a reply."""
        if not detected or detected == self.lang or self._pending_lang_offer:
            return reply
        self._pending_lang_offer = detected
        self._pending_lang_offer_ts = time.time()
        if detected == "en":
            offer = "I noticed you're speaking English — want me to switch to English? Say 'yes' and I'll change everything (panel, replies and voice recognition)."
        else:
            offer = "Noté que hablas español — ¿quieres que cambie a español? Di 'sí' y cambio todo (panel, respuestas y reconocimiento de voz)."
        return f"{reply} {offer}".strip()

    # ------------------------------------------------------------------
    # Strings
    # ------------------------------------------------------------------

    def t(self, key: str) -> str:
        return LOG_STRINGS[self.lang][key]

    # ------------------------------------------------------------------
    # Persisted setup / mode defaults
    # ------------------------------------------------------------------

    def _save_settings(self, **updates) -> None:
        """Persist setup/mode defaults to data/settings.json.

        During an unaccepted twin session writes go to data/twin/settings.json
        so discarding the simulation leaves the robot's settings untouched.
        """
        # Accept the legacy profile shape too: route it to the canonical file
        # instead of letting it live only inside settings.json.
        if isinstance(updates.get("user_personality"), dict):
            raw = updates.pop("user_personality")
            clean = user_profile_mod.sanitize_profile(raw)
            self.user_profile = clean
            user_profile_mod.save_profile(self._sandbox_dir(), clean)
            self._sync_house_personality()
            self._mark_hardware_sync_pending()
            updates["user_personality"] = None
        if updates:
            self.settings.update(updates)
        if self._twin_session_active:
            self._twin_dir.mkdir(parents=True, exist_ok=True)
            save_settings(self._twin_dir, self.settings)
        else:
            self.settings = save_settings(self.config.data_dir, self.settings)

    def _sandbox_dir(self) -> Path:
        """Where canonical state lives: twin sandbox during a twin session."""
        return self._twin_dir if self._twin_session_active else self.config.data_dir

    def _profile(self) -> dict:
        return user_profile_mod.sanitize_profile(getattr(self, "user_profile", None))

    def _profile_public(self):
        prof = getattr(self, "user_profile", None)
        if isinstance(prof, dict) and user_profile_mod.has_info(prof):
            return user_profile_mod.public_profile(prof)
        return None

    def _save_profile(self, profile: dict) -> dict:
        clean = user_profile_mod.sanitize_profile(profile)
        self.user_profile = clean
        user_profile_mod.save_profile(self._sandbox_dir(), clean)
        # Keep a sanitized/cleared legacy copy in settings.json so a twin
        # snapshot can never restore an older profile over the canonical file.
        self.settings["user_personality"] = None
        self._save_settings(user_personality=None)
        self._sync_house_personality()
        self._mark_hardware_sync_pending()
        return clean

    def _on_live_hardware(self) -> bool:
        """True when the physical Cozmo is connected right now."""
        try:
            return (not isinstance(self.robot, SimRobot)) and bool(self.robot.connected)
        except Exception:  # noqa: BLE001
            return False

    def _mark_hardware_sync_pending(self) -> None:
        """Flag the canonical soul so hardware announces the forged profile."""
        try:
            soul = getattr(self, "soul", None)
            if self._on_live_hardware():
                # Physical Cozmo is on: changes apply live, no pending sync.
                if soul is not None and soul.state.get("pending_hardware"):
                    self._save_soul()
                return
            if soul is None:
                return
            soul.state["pending_hardware"] = True
            soul.state["updated_at"] = round(time.time(), 2)
            self._save_soul()
        except Exception:  # noqa: BLE001
            log.exception("Could not flag soul for hardware sync")

    def _sync_house_personality(self) -> None:
        """Keep the house build order/tier aligned with profile + soul."""
        try:
            self.house.set_order(user_profile_mod.build_order(self._profile()))
            self.house.set_tier(self.soul.stage_id())
        except Exception:  # noqa: BLE001
            pass

    def _update_settings(self, updates: dict) -> None:
        """Apply mode options chosen in the setup wizard and persist them."""
        allowed = {
            "pet_narrate", "pet_playful", "pet_cubes", "pet_voice",
            "pet_routines", "pet_memory", "faces_live",
            "search_enabled", "cubes_enabled",
        }
        if isinstance(updates.get("user_personality"), dict):
            answers = updates["user_personality"]
            prof = user_profile_mod.apply_quiz(
                self._profile(),
                style=answers.get("style"),
                interest=answers.get("interest"),
                banter=answers.get("banter"),
                note=answers.get("note"),
                quiz_done=bool(answers.get("quiz_done", True)),
            )
            self._save_profile(prof)
        clean = {k: updates.get(k) for k in allowed if k in updates}
        if not clean:
            return
        self._save_settings(**clean)
        if "faces_live" in clean:
            self.faces_enabled = bool(clean.get("faces_live")) and self._faces_available
        self.pet.narrate = bool(self.settings.get("pet_narrate", True))
        self.pet.playful = bool(self.settings.get("pet_playful", True))
        self.pet.play_cubes = (
            bool(self.settings.get("pet_cubes", True))
            and bool(self.settings.get("cubes_enabled", True))
        )
        self.pet.routines = bool(self.settings.get("pet_routines", True))
        self.pet.use_memory = bool(self.settings.get("pet_memory", True))
        if not self.settings.get("search_enabled", True):
            self._awaiting_google = False
        if not self.settings.get("pet_voice", True) and self._pet_voice_active:
            self._toggle_wake(False, persist=False)
        self._sync_pet_voice()

    def _run_rag_reindex(self) -> None:
        """Background legacy RAG backfill + re-embed after backend changes."""
        try:
            result = self.memory.startup_rag_maintenance(
                stop_event=self._rag_stop_event
            )
            if result.get("backfilled") or result.get("reindexed"):
                log.info(
                    "RAG maintenance: backfilled=%d reindexed=%d model=%s",
                    result.get("backfilled", 0),
                    result.get("reindexed", 0),
                    self.embedder.info().get("model"),
                )
        except Exception:  # noqa: BLE001
            log.exception("RAG reindex failed")

    def _apply_startup_modes(self) -> None:
        """Restore saved mode defaults once the event loop is running."""
        s = self.settings
        if s.get("wake_mode") and self._stt_available:
            self._toggle_wake(True)
        else:
            mode = s.get("conv_mode", "button")
            if mode in ("free", "keyword") and self._stt_available:
                self._set_conv_mode(mode, s.get("conv_pause"))
        if s.get("pet_enabled"):
            self._toggle_pet(True)

    # ------------------------------------------------------------------
    # Async plumbing
    # ------------------------------------------------------------------

    def _run_coro(self, coro) -> None:
        """Schedule a coroutine from any thread."""
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(coro, self.loop)

    def broadcast_ts(self, message: dict) -> None:
        """Thread-safe broadcast."""
        self._run_coro(self.broadcast(message))

    def send_error_ts(self, message: str) -> None:
        self.broadcast_ts({"type": "error", "message": message})

    async def broadcast(self, message: dict) -> None:
        if not self.clients:
            return
        payload = json.dumps(message, ensure_ascii=False)
        stale = []
        for ws in list(self.clients):
            try:
                await ws.send_text(payload)
            except Exception:  # noqa: BLE001
                stale.append(ws)
        for ws in stale:
            self.clients.discard(ws)

    async def log_to_ui(self, message: str, level: str = "info") -> None:
        await self.broadcast({"type": "log", "level": level, "message": message})

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------

    def llm_ok(self) -> bool:
        """Cached Ollama reachability, refreshed at most every 10 s."""
        if time.time() - self._llm_checked > 10:
            self._llm_checked = time.time()
            self._llm_ok = self.llm.is_reachable()
        return self._llm_ok

    def _effective_face(self) -> str:
        """Expression actually shown on the OLED (resolves 'auto' via mood)."""
        expr = getattr(self.robot, "face_expression", "auto")
        if expr == "custom":
            return "custom"
        if expr in FACE_EXPRESSIONS and expr != "auto":
            return expr
        return EMOTION_FACE.get(self.emotions.get(), "neutral")

    def status(self) -> dict:
        self._sync_house_personality()
        return {
            "type": "status",
            "connected": self.robot.connected,
            "sim_mode": hasattr(self.robot, "sim_command"),
            "twin_session": bool(self._twin_session_active),
            "twin_accepted": bool(self._twin_accepted),
            "grudge_active": bool(self._grudge_active),
            "friendship": self._friendship_stats(),
            "blackjack": self.blackjack.public_state(),
            "robot_link_ok": self.robot.link_ok,
            "heartbeat_age_s": (
                round(age, 1) if (age := self.robot.heartbeat_age()) is not None else None
            ),
            "heartbeat_count": self.robot.heartbeat_count,
            "cube": self.robot.cube_info(),
            "cube_no_lights": bool(getattr(self.robot, "cube_no_lights", False)),
            "robot_available": self.robot.available,
            "battery": self.robot.battery_voltage(),
            "battery_pct": self.robot.battery_percent(),
            "low_battery": self._low_battery_mode,
            "camera": self.robot.camera_enabled,
            "emotion": self.emotions.info(),
            "emotions": emotion_list(),
            "stt_available": self._stt_available,
            "stt_listening": bool(
                (self.stt and self.stt.listening)
                or (self.stt_conv and self.stt_conv.listening)
                or (self.stt_wake and self.stt_wake.listening)
            ),
            "stt_lang": self.stt_lang,
            "stt_langs": self._stt_langs,
            "dual_listen": self._dual_listen_on(),
            "conv_mode": self.conv_mode,
            "conv_pause": self.conv_pause,
            "insult_words": {
                "mild": sorted(MILD_INSULT_WORDS),
                "strong": sorted(STRONG_SWEAR_WORDS),
                "severe": sorted(SEVERE_TOKENS),
                "severe_phrases": list(SEVERE_PHRASES),
            },
            "watch_interval_s": WATCH_INTERVAL_SECS,
            "watch_burst_s": WATCH_BURST_SECS,
            "llm_ok": self._llm_ok,
            "llm_model": self.llm.model,
            "battery_history": list(self._battery_history),
            "pet_mode": self.pet.running,
            "pet_search": self.pet.search_target,
            "memory_count": self.memory.count(),
            "recording": self.recorder.recording,
            "faces_available": self._faces_available,
            "faces_enabled": self.faces_enabled and self._faces_available,
            "face_recognition_available": bool(
                self.face_registry and self.face_registry.available
            ),
            "objects_available": self._objects_available,
            "yolo_model": self._yolo_model_path.name if self._yolo_model_path else None,
            "marked_pose": self._marked_pose,
            "known_faces": self.memory.people(),
            "current_person": self._current_person_id,
            "wake_mode": self.wake_mode,
            "settings": dict(self.settings),
            "personality": self.llm.personality,
            "personality_display": self.llm.personality_display(self.lang),
            "personalities": self.llm.list_personalities(self.lang),
            "personality_samples": self.llm.list_personality_samples(self.lang),
            "personality_sample_prompt": self.llm.personality_sample_prompt(self.lang),
            "telemetry": self.robot.telemetry(),
            "speaking": self.robot.is_speaking or self._pending_speech > 0,
            "animations_loaded": self.robot.animations_loaded,
            "anim_count": self.robot.animation_count,
            "tts_available": tts_available(),
            "tts_voice": self.robot.tts_voice,
            "tts_preset": self.robot.tts_preset,
            "tts_presets": preset_list(self.lang),
            "sim_audio": bool(getattr(self.robot, "sim_audio", False)),
            "sim_audio_backend": getattr(self.robot, "sim_audio_backend", ""),
            "sim_lights": (
                list(self.robot.lights_rgb)
                if getattr(self.robot, "lights_rgb", None) is not None
                else None
            ),
            "narrate": self._narrate,
            "face": self.robot.face_expression,
            "face_shown": self._effective_face(),
            "face_text": getattr(self.robot, "face_text", ""),
            "face_expressions": expression_list(self.lang),
            "house": self.house.public(self.lang),
            "soul": self.soul.public(self.lang),
            "user_personality": self._profile_public(),
            "sandbox": self._sandbox_public(),
            "lang": self.lang,
            "version": __version__,
        }

    # ------------------------------------------------------------------
    # Emotion expression
    # ------------------------------------------------------------------

    def _on_emotion_change(self, new: str, old: str) -> None:
        """Called (from any thread) when the mood changes."""
        log.info("Emotion: %s -> %s", old, new)
        self.broadcast_ts(self.status())
        if self.robot.connected:
            # Lights and eyes change immediately; body animations are played
            # after speech (see handle_chat) so they never delay a reply.
            self.robot.submit(self._safe(self.robot.set_lights, self.emotions.color()))
            face = EMOTION_FACE.get(new)
            if face:
                self.robot.submit(self._safe(self.robot.set_face, face))

    def _apply_greeting_face(self, person: Optional[dict]) -> None:
        """Recognition greeting face: playful/mischievous by default.

        Rivals get the smug (travieso) face most greetings instead of the
        angry face every time; the emotion underneath drives the lights.
        """
        variant = _greeting_face_variant(person)
        if not variant:
            return
        emotion, face = variant
        self.emotions.set(emotion, reason="greeting", force=True)
        if self.robot.connected:
            self.robot.submit(self._safe(self.robot.set_face, face))

    def _push_current_face(self) -> bool:
        """Re-send the current emotion's eyes (animations can blank the OLED)."""
        face = EMOTION_FACE.get(self.emotions.get())
        if face and self.robot.connected:
            self.robot.submit(self._safe(self.robot.set_face, face))
            return True
        return False

    # ------------------------------------------------------------------
    # Physical events (called from pycozmo's threads via Robot.on_event)
    # ------------------------------------------------------------------

    def _on_robot_event(self, name: str, value: object) -> None:
        """Bridge pycozmo events into the asyncio loop (any thread)."""
        self._run_coro(self._handle_robot_event(name, value))

    async def _handle_robot_event(self, name: str, value: object) -> None:
        if name == "sim_anim":
            if isinstance(value, dict):
                await self.broadcast({
                    "type": "sim_anim",
                    "name": value.get("name", ""),
                    "clip": value.get("clip"),
                })
            return
        if name == "sim_anim_end":
            await self.broadcast({
                "type": "sim_anim_end",
                "name": value.get("name", "") if isinstance(value, dict) else "",
            })
            return
        # During the social scan, charger/cliff/orientation events are caused
        # by the scan itself (turning on the dock). Do not let them change the
        # mood or queue speech; only the cliff stop is kept for safety.
        if self._social_active and name in (
            "cliff", "picked_up", "orientation", "on_charger"
        ):
            if name == "cliff" and value:
                self.robot.submit(self._safe(self.robot.stop_all_motors))
            return
        now = time.time()
        cooldown = EVENT_COOLDOWNS.get(name, 2.0)
        if now - self._event_last.get(name, 0.0) < cooldown:
            return
        self._event_last[name] = now
        r = self.robot

        if name == "cliff":
            if not value:
                return
            telemetry = r.telemetry()
            if telemetry.get("picked_up") or telemetry.get("falling"):
                return  # held in the air: there is no ground to protect from
            r.submit(self._safe(r.stop_all_motors))
            r.submit(self._safe(r.drive, -80.0, -80.0, 0.8))
            self.emotions.set("scared", reason="cliff")
            await self.log_to_ui(self.t("evt_cliff"), "warn")
            self.memory.add(KIND_EVENT, "cliff detected", lang=self.lang)
            return

        if name == "falling":
            if value:
                r.submit(self._safe(r.stop_all_motors))
                self.emotions.set("scared", reason="falling")
                await self.log_to_ui(self.t("evt_falling"), "warn")
            return

        if name == "picked_up":
            if value:
                # Debounce: sliding/turning him on the desk flickers picked_up
                # briefly — only a sustained lift counts as "picked up".
                await asyncio.sleep(1.2)
                if not (r.telemetry() or {}).get("picked_up"):
                    return
                self._pickup_reacted = True
                self._boost_camera()
                self.emotions.set("curious", reason="picked up")
                await self.log_to_ui(self.t("evt_picked_up"))
                self._event_say("evt_picked_up_say")
                # Dizzy = red backpack light while held (emotion color returns on put-down).
                r.submit(self._safe(r.set_lights, (255, 0, 0)))
                r.submit(self._safe(r.move_head, 1.0))
                r.submit(self._safe(r.play_anim, "anim_dizzy_pickup_02"))
            else:
                if not self._pickup_reacted:
                    return
                self._pickup_reacted = False
                self.emotions.set("happy", reason="put down")
                await self.log_to_ui(self.t("evt_put_down"), "ok")
                self._event_say("evt_put_down_say")
                r.submit(self._safe(r.move_head, 0.5))
            return

        if name == "on_charger":
            if value:
                # Keep Cozmo awake and responsive while docked: no head/lift
                # drop and no lights-off, just a friendly charging note.
                await self.log_to_ui(self.t("evt_charging_start"), "ok")
                self._event_say("evt_charging_say")
            else:
                self.emotions.set("happy", reason="charged")
                await self.log_to_ui(self.t("evt_charged"), "ok")
                self._event_say("evt_charged_say")
            return

        if name == "carrying_block":
            if value:
                self.emotions.set("curious", reason="cube")
                await self.log_to_ui(self.t("evt_cube"))
            return

        if name == "orientation":
            # While held in the air the orientation flips constantly; that is
            # expected, not an emergency worth shouting over "dizzy".
            if r.telemetry().get("picked_up"):
                return
            orientation = getattr(value, "name", str(value))
            bad = ("ON_FACE", "ON_BACK", "ON_LEFT_SIDE", "ON_RIGHT_SIDE")
            if orientation in bad:
                # Brief tilts while sliding him sideways are not a fall:
                # only react if he stays bad-side-down.
                await asyncio.sleep(1.5)
                tel = r.telemetry() or {}
                if tel.get("picked_up") or tel.get("orientation") not in bad:
                    return
                self.emotions.set("scared", reason="orientation")
                await self.log_to_ui(self.t("evt_upside_down"), "warn")
                self._event_say("evt_upside_down_say")
            return

        if name == "petted":
            self._boost_camera()
            self.emotions.interact()
            self.emotions.set("happy", reason="petted")
            await self.log_to_ui(self.t("evt_petted"), "ok")
            self.memory.add(KIND_EVENT, "petted", lang=self.lang)
            r.submit(self._safe(r.react_petted))
            self._event_say("evt_petted_say")
            return

    # ------------------------------------------------------------------
    # Chat / LLM
    # ------------------------------------------------------------------

    @staticmethod
    def _shorten(text: str, limit: int = 100) -> str:
        text = " ".join((text or "").split())
        return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"

    def _place_label(self, place: dict, lang: str) -> str:
        kind = place.get("kind")
        name = str(place.get("name") or "")
        if kind == "object":
            label = OBJECT_NAMES.get(name, {}).get(lang) or name.replace("_", " ")
        else:
            label = name
        dmap = {
            "es": {"left": "a la izquierda", "right": "a la derecha", "center": "en el centro"},
            "en": {"left": "on the left", "right": "on the right", "center": "in the middle"},
        }.get(lang, {})
        d = dmap.get(place.get("direction") or "", "")
        if kind == "person" and lang == "es" and label:
            label = f"a {label}"
        return f"{label} {d}".strip()

    def _friendship_stats(self) -> dict:
        """Best-friend stats for status/UI (always returns a complete dict)."""
        fallback = {
            "days_together": 1,
            "user_messages": 0,
            "cozmo_messages": 0,
            "facts": 0,
            "places": 0,
            "people": 0,
            "pending_reminders": 0,
            "last_topic": None,
            "hours_since_last": None,
            "first_ts": None,
            "last_ts": None,
            "name": None,
        }
        try:
            stats = dict(self.memory.relationship_stats())
        except Exception:  # noqa: BLE001
            stats = dict(fallback)
        try:
            if self._current_person_id:
                person = self.memory.get_person(self._current_person_id)
                if person and person.get("name"):
                    stats["name"] = person["name"]
        except Exception:  # noqa: BLE001
            pass
        return stats

    def _reminder_when_label(self, due_ts: float, lang: Optional[str] = None) -> str:
        """Human-friendly localized 'when' for a reminder due timestamp."""
        code = lang or self.lang
        es = not str(code).startswith("en")
        now = time.time()
        delta = max(0.0, float(due_ts) - now)
        lt = time.localtime(due_ts)
        nt = time.localtime(now)
        hhmm = time.strftime("%H:%M", lt)
        if delta < 60:
            secs = max(1, int(round(delta)))
            return (f"en {secs} segundo{'s' if secs != 1 else ''}" if es
                    else f"in {secs} second{'s' if secs != 1 else ''}")
        if delta <= 90 * 60:
            mins = max(1, int(round(delta / 60.0)))
            if mins < 60:
                return (f"en {mins} minuto{'s' if mins != 1 else ''}" if es
                        else f"in {mins} minute{'s' if mins != 1 else ''}")
            h, m = divmod(mins, 60)
            if not m:
                return (f"en {h} hora{'s' if h != 1 else ''}" if es
                        else f"in {h} hour{'s' if h != 1 else ''}")
            return (f"en {h} h y {m} min" if es else f"in {h} h {m} min")
        if lt[:3] == nt[:3]:
            return f"hoy a las {hhmm}" if es else f"today at {hhmm}"
        tomorrow = time.localtime(now + 86400)
        if lt[:3] == tomorrow[:3]:
            return f"mañana a las {hhmm}" if es else f"tomorrow at {hhmm}"
        date = time.strftime("%d/%m", lt)
        return f"el {date} a las {hhmm}" if es else f"on {date} at {hhmm}"

    async def _maybe_friend_checkin(self) -> None:
        """Proactively greet the user when they open the panel after a while."""
        try:
            rel = self.memory.relationship_stats()
        except Exception:  # noqa: BLE001
            return
        hours = rel.get("hours_since_last")
        now = time.time()
        if hours is None or float(hours) < 4.0:
            return
        if now - self._last_checkin_ts < 6 * 3600:
            return
        self._last_checkin_ts = now
        name = None
        try:
            if self._current_person_id:
                person = self.memory.get_person(self._current_person_id)
                if person and person.get("name"):
                    name = person["name"]
        except Exception:  # noqa: BLE001
            pass
        line = pick_checkin_line(
            self.lang, name=name, topic=rel.get("last_topic"), hours=float(hours)
        )
        self.emotions.set("happy", reason="friend check-in")
        await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
        self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="happy")
        if self.robot.connected:
            self._speak_async(line)

    # ------------------------------------------------------------------
    # Blackjack table (virtual cards + real cards read from the floor)
    # ------------------------------------------------------------------

    def _blackjack_save(self) -> None:
        try:
            self.memory.save_game_state("blackjack", self.blackjack.to_save())
        except Exception:  # noqa: BLE001
            pass

    def _blackjack_reload(self) -> None:
        try:
            self.blackjack.load_stats(self.memory.get_game_state("blackjack"))
        except Exception:  # noqa: BLE001
            pass
        self.blackjack.phase = "idle"
        self.blackjack.player = []
        self.blackjack.dealer = []
        self.blackjack.result = ""
        self.blackjack.message = ""
        self.blackjack.dealer_hidden = True
        self.blackjack.last_choice = None
        self.blackjack.new_challenges = []

    async def _blackjack_say(self, line: str) -> None:
        if not (line or "").strip():
            return
        await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
        self.memory.add(KIND_COZMO, line, lang=self.lang, emotion=self.emotions.get())
        if self.robot.connected:
            self._speak_async(line)

    async def _blackjack_scan(self) -> None:
        es = self.lang == "es"
        if not self.robot.connected:
            await self.broadcast({
                "type": "blackjack_scan", "cards": [], "image": "", "error": "no_robot",
            })
            await self.log_to_ui(
                "🃏 Conecta a Cozmo para mirar las cartas del suelo." if es
                else "🃏 Connect Cozmo to look at the cards on the floor.",
                "warn",
            )
            return
        await self.log_to_ui(
            "🃏 Mirando las cartas del suelo..." if es
            else "🃏 Looking at the cards on the floor...",
            "info",
        )
        was_camera = self.robot.camera_enabled

        def _capture():
            try:
                if not self.robot.camera_enabled:
                    self.robot.set_camera(True)
                    time.sleep(0.9)
                try:
                    self.robot.move_head(0.25)  # look down toward the floor
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(0.35)
                mark = self.robot.latest_frame_ts()
                return self.robot.latest_jpeg_since(mark, timeout=4.0, quality=80)
            finally:
                if not was_camera:
                    try:
                        self.robot.set_camera(False)
                    except Exception:  # noqa: BLE001
                        pass

        loop = asyncio.get_running_loop()
        jpeg = await loop.run_in_executor(None, _capture)
        if not jpeg:
            await self.broadcast({
                "type": "blackjack_scan", "cards": [], "image": "", "error": "no_frame",
            })
            await self.log_to_ui(
                "🃏 No he podido capturar la cámara." if es
                else "🃏 Could not capture the camera.",
                "warn",
            )
            return
        timeout = float(getattr(self.config, "vision_timeout", 40.0) or 40.0)
        model = getattr(self.config, "vision_model", "qwen3.5:0.8B") or "qwen3.5:0.8B"
        ollama_url = self.config.ollama_url or "http://localhost:11434"
        try:
            result = await loop.run_in_executor(
                None,
                lambda: read_cards_from_jpeg(
                    jpeg, ollama_url=ollama_url, model=model,
                    timeout=timeout, max_cards=6,
                ),
            )
        except Exception:  # noqa: BLE001
            log.exception("Blackjack card scan failed")
            result = {"cards": [], "annotated_jpeg": b"", "error": "vision_failed"}
        cards = result.get("cards") or []
        image_b64 = ""
        ann = result.get("annotated_jpeg") or b""
        if ann:
            try:
                image_b64 = "data:image/jpeg;base64," + base64.b64encode(ann).decode("ascii")
            except Exception:  # noqa: BLE001
                image_b64 = ""
        await self.broadcast({
            "type": "blackjack_scan",
            "cards": cards,
            "image": image_b64,
            "error": result.get("error"),
        })
        await self.log_to_ui(
            f"🃏 Cartas detectadas: {len(cards)}" if es
            else f"🃏 Cards detected: {len(cards)}",
            "ok" if cards else "warn",
        )

    async def _handle_blackjack(self, msg: dict) -> None:
        cmd = str(msg.get("cmd") or "").strip().lower()
        es = self.lang == "es"
        lang = self.lang
        if cmd in ("open", "state"):
            await self.broadcast(self.status())
            return
        if cmd == "scan":
            await self._blackjack_scan()
            return
        if cmd == "reset":
            self.blackjack.load_stats({})
            self.blackjack.phase = "idle"
            self.blackjack.player = []
            self.blackjack.dealer = []
            self.blackjack.result = ""
            self.blackjack.dealer_hidden = True
            self.blackjack.last_choice = None
            self.blackjack.message = (
                "Estadísticas de blackjack reiniciadas." if es
                else "Blackjack stats reset."
            )
            self._blackjack_save()
            await self.broadcast(self.status())
            await self._blackjack_say(self.blackjack.message)
            return
        if cmd in ("new", "start", "deal"):
            self.blackjack.new_round(lang=lang)
            await self.broadcast({"type": "blackjack", "event": "open"})
        elif cmd == "hit":
            self.blackjack.hit(lang=lang)
        elif cmd == "stand":
            self.blackjack.stand(lang=lang)
        elif cmd in ("use_cards", "use_real_cards"):
            self.blackjack.use_player_cards(msg.get("cards") or [], lang=lang)
        elif cmd in ("choose_best", "best"):
            self.blackjack.choose_best(msg.get("cards") or [], lang=lang)
        else:
            return
        self._blackjack_save()
        state = self.blackjack.public_state()
        face = None
        if state.get("result") in ("win", "blackjack"):
            face = "happy"
        elif state.get("result") == "lose":
            face = "sad"
        elif state.get("result") == "push":
            face = "smug"
        elif cmd in ("hit", "use_cards", "use_real_cards", "choose_best", "best"):
            face = "curious"
        if face and self.robot.connected:
            self.robot.submit(self._safe(self.robot.set_face, face))
        await self.broadcast(self.status())
        if state.get("message"):
            await self._blackjack_say(str(state["message"]))
        for cid in state.get("new_challenges") or []:
            await self.log_to_ui(
                f"🏆 Reto completado: {cid}" if es else f"🏆 Challenge completed: {cid}",
                "ok",
            )

    async def _check_due_reminders(self) -> None:
        """Fire best-friend reminders whose time has come."""
        try:
            due = self.memory.due_reminders()
        except Exception:  # noqa: BLE001
            return
        es = self.lang == "es"
        for rem in due:
            try:
                self.memory.mark_reminder_fired(int(rem["id"]))
            except Exception:  # noqa: BLE001
                pass
            text = str(rem.get("text") or "")
            if not text:
                continue
            line = (
                f"⏰ Oye, me pediste que te recordara: «{text}». ¡Que no se te olvide!"
                if es else
                f"⏰ Hey, you asked me to remind you: \"{text}\". Don't forget!"
            )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(KIND_COZMO, line, lang=self.lang, emotion=self.emotions.get())
            if self.robot.connected:
                self._speak_async(line)

    def _memory_answer(self) -> str:
        """Direct, factual answer to 'what do you know about me?'."""
        es = self.lang == "es"
        lang = "es" if es else "en"
        person = None
        if self._current_person_id:
            try:
                person = self.memory.get_person(self._current_person_id)
            except Exception:  # noqa: BLE001
                person = None
        try:
            people = [p for p in self.memory.people() if p.get("name")]
        except Exception:  # noqa: BLE001
            people = []
        try:
            facts = self.memory.facts(limit=10)
        except Exception:  # noqa: BLE001
            facts = []
        try:
            places = self.memory.places(limit=6)
        except Exception:  # noqa: BLE001
            places = []
        recent = []
        try:
            for row in self.memory.recent(limit=60, kinds=(KIND_USER,)):
                txt = self._shorten(row.get("text") or "", 90)
                if not txt:
                    continue
                low = _normalize(txt)
                if low.startswith(("que sabes de mi", "que recuerdas de mi", "que sabes sobre mi")):
                    continue
                recent.append(txt)
        except Exception:  # noqa: BLE001
            recent = []
        recent = recent[-3:]
        parts: List[str] = []
        if person and person.get("name"):
            name = person["name"]
            meets = int(person.get("meet_count") or 0)
            if es:
                intro = f"Te llamas {name}."
                if meets > 1:
                    intro += f" Nos hemos visto {meets} veces."
                elif meets == 1:
                    intro += " Ya nos vimos una vez."
                tone = person.get("tone")
                if tone == "amigo":
                    intro += " Me caes bien."
                elif tone == "rival":
                    intro += " Y sí, a veces discutimos, pero te aguanto."
                parts.append(intro)
            else:
                intro = f"Your name is {name}."
                if meets > 1:
                    intro += f" We've met {meets} times."
                elif meets == 1:
                    intro += " We met once."
                tone = person.get("tone")
                if tone == "amigo":
                    intro += " I like you."
                elif tone == "rival":
                    intro += " We argue sometimes, but I put up with you."
                parts.append(intro)
            topic = (person.get("last_topic") or "").strip()
            if len(topic) >= 3:
                parts.append(
                    f"Lo último que hablamos fue de «{topic}»."
                    if es else f"The last thing we talked about was \"{topic}\"."
                )
        else:
            names = ", ".join(p["name"] for p in people[:6])
            if es:
                if people:
                    parts.append(
                        "Ahora mismo no tengo tu cara delante, así que no sé cuál de las caras que reconozco eres tú."
                    )
                    parts.append(f"Caras que reconozco: {names}.")
                    parts.append(
                        "Dime tu nombre o enséñame tu cara con «aprende mi cara como [tu nombre]» "
                        "y así te reconozco; también puedes decirme «recuerda que ...» para que apunte cosas de ti."
                    )
                else:
                    parts.append(
                        "Todavía no tengo tu cara o tu nombre guardados, así que no sé bien quién eres."
                    )
                    parts.append(
                        "Puedes enseñarme tu cara con «aprende mi cara como [tu nombre]» "
                        "o decirme «recuerda que ...» para que apunte cosas de ti."
                    )
            else:
                if people:
                    parts.append(
                        "I don't have your face in front of me right now, so I don't know which of the faces I recognize is you."
                    )
                    parts.append(f"Faces I recognize: {names}.")
                    parts.append(
                        "Tell me your name or teach me your face with \"learn my face as [your name]\" "
                        "so I can recognize you; you can also say \"remember that ...\" so I save things about you."
                    )
                else:
                    parts.append(
                        "I don't have your face or name saved yet, so I don't really know who you are."
                    )
                    parts.append(
                        "You can teach me your face with \"learn my face as [your name]\" "
                        "or say \"remember that ...\" so I save things about you."
                    )
        try:
            rel = self.memory.relationship_stats()
        except Exception:  # noqa: BLE001
            rel = {}
        days = int(rel.get("days_together") or 1)
        chats = int(rel.get("user_messages") or 0) + int(rel.get("cozmo_messages") or 0)
        if chats:
            parts.append(
                f"Llevamos {days} día{'s' if days != 1 else ''} juntos y hemos hablado {chats} veces."
                if es else
                f"We've been together for {days} day{'s' if days != 1 else ''} and talked {chats} times."
            )
        if facts:
            items = "; ".join(f["text"] for f in facts[:5])
            parts.append(
                ("Cosas que me pediste recordar: " if es else "Things you asked me to remember: ")
                + items + "."
            )
        if places:
            items = ", ".join(self._place_label(p, lang) for p in places[:4])
            parts.append(
                ("También recuerdo dónde vi: " if es else "I also remember seeing: ")
                + items + "."
            )
        if recent:
            joined = " / ".join(f"«{r}»" for r in recent[-2:])
            parts.append(
                ("Hace poco me dijiste: " if es else "Recently you told me: ")
                + joined + "."
            )
        if len(parts) <= 1:
            parts.append(
                "Todavía sé poquito de ti; cuéntame algo o pídeme que lo recuerde."
                if es else
                "I still know very little about you; tell me something or ask me to remember it."
            )
        else:
            parts.append(
                "¿Quieres contarme algo más o charlamos de lo que quieras?"
                if es else
                "Want to tell me something else, or shall we chat about anything?"
            )
        return " ".join(parts)

    def _memory_knowledge_context(self, person_id: Optional[str], query: str = "") -> str:
        """Build the 'what Cozmo knows' block injected into the LLM prompt."""
        lines = ["Current local time: " + time.strftime("%Y-%m-%d %H:%M")]
        person = None
        if person_id:
            try:
                person = self.memory.get_person(person_id)
            except Exception:  # noqa: BLE001
                person = None
        if person and person.get("name"):
            desc = (
                f"Name: {person['name']}; tone: {person.get('tone') or 'neutral'}; "
                f"times met: {int(person.get('meet_count') or 0)}"
            )
            topic = (person.get("last_topic") or "").strip()
            if len(topic) >= 3:
                desc += f"; last topic: {topic}"
            lines.append("Person you are talking to: " + desc)
        else:
            lines.append(
                "Person you are talking to: unidentified (face/name not recognized right now)."
            )
        try:
            rel = self.memory.relationship_stats()
        except Exception:  # noqa: BLE001
            rel = {}
        days = int(rel.get("days_together") or 1)
        rel_line = (
            "Best friend relationship: you are the user's loyal best friend; "
            f"you have known each other for {days} day(s); messages from them: "
            f"{int(rel.get('user_messages') or 0)}, from you: "
            f"{int(rel.get('cozmo_messages') or 0)}; facts remembered: "
            f"{int(rel.get('facts') or 0)}."
        )
        hours = rel.get("hours_since_last")
        if hours is not None:
            rel_line += f" Hours since last chat: {hours}."
            if hours >= 6:
                rel_line += (
                    " It has been a while: welcome them back warmly and ask how "
                    "they have been."
                )
        lines.append(rel_line)
        pending_rem = int(rel.get("pending_reminders") or 0)
        if pending_rem:
            lines.append(f"Reminders you promised to give them: {pending_rem}.")
        try:
            people = [p["name"] for p in self.memory.people() if p.get("name")]
        except Exception:  # noqa: BLE001
            people = []
        if people:
            lines.append("Known people: " + ", ".join(people[:8]))
        try:
            facts = [f["text"] for f in self.memory.facts(limit=15)]
        except Exception:  # noqa: BLE001
            facts = []
        if facts:
            lines.append("Facts the user asked you to remember: " + " | ".join(facts))
        recent = []
        try:
            for row in self.memory.recent(limit=40, kinds=(KIND_USER,)):
                txt = self._shorten(row.get("text") or "", 120)
                if not txt:
                    continue
                low = _normalize(txt)
                if low.startswith(("que sabes de mi", "que recuerdas de mi", "que sabes sobre mi")):
                    continue
                if person_id and row.get("person_id") not in (None, person_id):
                    continue
                recent.append(txt)
        except Exception:  # noqa: BLE001
            recent = []
        if recent:
            lines.append("Recent things the user said: " + " | ".join(recent[-5:]))
        if query:
            try:
                hits = self.memory.hybrid_search(query, limit=6, person_id=person_id)
            except Exception as e:  # noqa: BLE001
                log.debug("Hybrid memory retrieval failed: %s", e)
                hits = []
            merged = []
            seen_texts = set()
            q_norm = _normalize(query)
            for h in hits:
                text = str(h.get("text") or "")
                norm = _normalize(text)
                if not norm or norm == q_norm or norm in seen_texts:
                    continue
                seen_texts.add(norm)
                merged.append(f"[{h.get('kind') or 'memory'}] {self._shorten(text, 120)}")
            if merged:
                lines.append(
                    "Relevant past memories retrieved for this message "
                    "(hybrid semantic + lexical, RRF): " + " | ".join(merged)
                )
        try:
            places = self.memory.places(limit=8)
        except Exception:  # noqa: BLE001
            places = []
        if places:
            lines.append(
                "Last seen places: " + "; ".join(self._place_label(p, "en") for p in places[:6])
            )
        try:
            acts = [a["text"] for a in self.memory.activity(4)]
        except Exception:  # noqa: BLE001
            acts = []
        if acts:
            lines.append("Your recent pet activity: " + " | ".join(acts))
        lines.append(
            "Answer in the user's language. For general topics use your own "
            "knowledge; if you truly don't know, say so briefly and stay in character."
        )
        return "\n".join(lines)

    async def handle_chat(self, text: str, speak: bool = True) -> None:
        text = (text or "").strip()
        if not text:
            return
        # "No es un humano" correction: stop tracking that face and resume
        # searching/exploring (pet mode checks this flag before tracking).
        if _is_not_human_correction(text):
            self._not_human_until = time.time() + 300
            self.memory.add(
                KIND_USER, text, lang=self.lang,
                emotion=self.emotions.get(), person_id=self._current_person_id,
            )
            line = (
                "Entendido: eso no es un humano. Sigo explorando. 🔍"
                if self.lang == "es" else
                "Got it: that's not a human. Back to exploring. 🔍"
            )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="curious")
            if speak and self.robot.connected:
                self._speak_async(line)
            return
        # Google mode: the next utterance is the search query.
        if self._awaiting_google:
            if time.time() - self._awaiting_google_ts > 120:
                self._awaiting_google = False
            else:
                _gcmd = parse(text)
                if _gcmd is not None and _gcmd.action.startswith("mode_"):
                    self._awaiting_google = False  # mode switch wins; fall through
                else:
                    self._awaiting_google = False
                    self.memory.add(
                        KIND_USER, text, lang=self.lang,
                        emotion=self.emotions.get(), person_id=self._current_person_id,
                    )
                    await self.execute_command(Command("search", text=text.strip(), raw=text))
                    return
        # Bollos joke: a number inside the 5 s window sets the count target.
        if self._bollos_awaiting:
            _n = parse_spoken_number(text)
            if _n is not None:
                self._bollos_awaiting = False
                _fut = self._bollos_future
                self.memory.add(
                    KIND_USER, text, lang=self.lang,
                    emotion=self.emotions.get(), person_id=self._current_person_id,
                )
                if _fut is not None and not _fut.done():
                    _fut.set_result(_n)
                return
            # Not a number: falls through to normal chat; the countdown
            # still fires when the 5 s window expires.
        # Name confirmation: Cozmo repeats the heard name and asks sí/no.
        if (
            self._awaiting_confirm_name
            and time.time() - self._awaiting_confirm_ts < 180
        ):
            answer = self._parse_yes_no(text)
            cname = self._awaiting_confirm_name
            self._awaiting_confirm_name = None
            if self.stt and self.stt.listening and not self.wake_mode:
                try:
                    self._stop_pair("ptt")
                except Exception:  # noqa: BLE001
                    pass
            if answer is True:
                if self._confirm_stage < 1:
                    await self._ask_name_confirm(cname, stage=self._confirm_stage + 1)
                    return
                self._confirm_stage = 0
                joke = pick_name_joke(self.lang, cname)
                await self.broadcast({"type": "chat", "role": "cozmo", "text": joke})
                self._speak_async(joke)
                asyncio.create_task(self._learn_face(cname, guided=True))
                return
            if answer is False:
                self._confirm_stage = 0
                line = (
                    f"Vale, borrón y cuenta nueva, misterio. ¿Cómo te llamas entonces?"
                    if self.lang == "es"
                    else "Okay, blank slate, mystery. What's your name then?"
                )
                await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
                self._speak_async(line)
                self._ask_name()
                return
            # Neither yes nor no: confirmation cancelled, message flows to chat.
            self._confirm_stage = 0
        # Conversational enrollment: Cozmo just asked a stranger's name.
        if self._awaiting_name and time.time() - self._awaiting_name_ts < 300:
            name = self._parse_name_answer(text)
            self._awaiting_name = False
            if name:
                await self.log_to_ui(f"🎓 ¿Te llamas {name}? Confirmando…" if self.lang == "es" else f"🎓 Is your name {name}? Confirming…", "ok")
                await self._ask_name_confirm(name)
                return
            # Not a name (e.g. an insult or a question): asking is cancelled
            # and the message flows to the normal chat below.
            if self.stt and self.stt.listening and not self.wake_mode:
                try:
                    self._stop_pair("ptt")
                except Exception:  # noqa: BLE001
                    pass
        # Pending language-switch offer: a short yes/no within a minute
        # switches panel language, replies and the Vosk recognition model.
        if self._pending_lang_offer:
            if time.time() - self._pending_lang_offer_ts > 60:
                self._pending_lang_offer = None
            else:
                verdict = _confirm_verdict(text)
                if verdict is not None:
                    detected = self._pending_lang_offer
                    self._pending_lang_offer = None
                    self.memory.add(
                        KIND_USER, text, lang=self.lang,
                        emotion=self.emotions.get(), person_id=self._current_person_id,
                    )
                    if verdict == "yes":
                        await self._switch_language(detected)
                        line = (
                            "Done — English from now on. 🎤"
                            if detected == "en"
                            else "Listo — español desde ahora. 🎤"
                        )
                        await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
                        self.memory.add(KIND_COZMO, line, lang=self.lang, emotion=self.emotions.get())
                        if speak and self.robot.connected:
                            self._speak_async(line)
                    else:
                        line = (
                            "Okay, staying in Spanish."
                            if detected == "en"
                            else "Vale, seguimos en inglés."
                        )
                        await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
                        self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="curious")
                        if speak and self.robot.connected:
                            self._speak_async(line, lang=detected)
                    return
                if _detect_language(text) == self.lang:
                    # Hablando claro en el idioma actual: la oferta caduca ya,
                    # sin dejar a Cozmo "esperando un sí/no" en silencio.
                    self._pending_lang_offer = None
        # Semantic camera request typed in chat ("look at me", "activa tu cámara"…)
        if is_camera_request(text):
            line = (
                "Cámara activada, te estoy mirando 👀"
                if self.lang == "es"
                else "Camera on, I'm looking at you 👀"
            )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="curious")
            if self.robot.connected:
                self._boost_camera(30.0)
                self._speak_async(line)
            return
        # Memory intents typed in chat: answer / remember directly without
        # depending on the LLM (so it never invents personal facts).
        _special = parse(text)
        if _special is not None and _special.action in (
            "know_me", "remember_fact", "forget_fact",
            "remind_me", "list_reminders", "it_news",
            "blackjack_new", "blackjack_hit", "blackjack_stand", "blackjack_scan",
        ):
            await self.execute_command(_special)
            return
        # Cozmo's virtual home: ideas build it and it is always a welcome topic.
        if is_house_topic(text):
            house_lang = _detect_language(text) or self.lang
            if is_house_advice(text):
                self.memory.add(
                    KIND_USER, text, lang=self.lang, emotion=self.emotions.get(),
                    person_id=self._current_person_id,
                )
                res = self.house.add_advice(text, explicit=False)
                self._save_settings(house=self.house.to_dict())
                line = self.house.advice_reply(res, house_lang)
                await self._house_publish(
                    res, line, house_lang, speak=speak,
                    face="excited" if res.get("built") else "happy",
                )
                return
            if not self.llm_ok():
                self.memory.add(
                    KIND_USER, text, lang=self.lang, emotion=self.emotions.get(),
                    person_id=self._current_person_id,
                )
                line = self.house.topic_reply(house_lang)
                await self._house_publish(
                    {"ok": True, "counted": False, "duplicate": False, "built": None},
                    line, house_lang, speak=speak, face="happy", changed=False,
                )
                return
        self.emotions.interact()
        self.emotions.detect_from_text(text)
        insult_severity = profanity_severity(text)
        is_insult = insult_severity >= 1
        acid = getattr(self.llm, "personality", "") == "unleashed"
        detected_lang = _detect_language(text)
        reply_lang = detected_lang or self.lang
        person_id = self._current_person_id
        forge = await self._forge_personality_from_chat(text, reply_lang)
        # Best friend mode: if the user sounds down, drop any grudge/insult
        # and answer with warmth first (acid personality included).
        friend_mode = is_user_down(text)
        if friend_mode:
            is_insult = False
            self._grudge_active = False
            self.emotions.set("sad", reason="friend needs me")
        if not acid:
            self._grudge_active = False
        # Acid Cozmo behaves like a grumpy human: after an insult he keeps
        # "two stones in hand" and answers EVERY following message with
        # hostility until the user apologizes or says something genuinely
        # nice that changes his mind.
        if acid and self._grudge_active and not is_insult:
            self.memory.add(
                KIND_USER, text, lang=self.lang,
                emotion=self.emotions.get(), person_id=person_id,
            )
            forgiven = is_placating(text)
            if forgiven:
                self._grudge_active = False
                reply = pick_grudge_forgive(reply_lang)
                reply_emotion = "happy"
                self.emotions.set(reply_emotion, reason="forgiven")
                if person_id:
                    self.memory.set_person_tone(person_id, "amigo", topic=text)
            else:
                reply = pick_grudge(reply_lang)
                reply_emotion = "angry"
                self.emotions.set(reply_emotion, reason="grudge")
            reply = self._maybe_offer_lang_switch(reply, detected_lang)
            if self.robot.connected:
                if forgiven:
                    face = "happy"
                else:
                    variants = ("angry", "smug", "focused", "confused")
                    face = variants[self._angry_face_idx % len(variants)]
                    self._angry_face_idx += 1
                self.robot.submit(self._safe(self.robot.set_face, face))
            self.memory.add(
                KIND_COZMO, reply, lang=reply_lang, emotion=reply_emotion, person_id=person_id
            )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": reply})
            if speak and self.robot.connected:
                self._speak_async(reply, lang=reply_lang)
            await self._emit_forge_lines(forge, reply_lang, speak)
            return
        # Anger from an earlier turn must not hijack later neutral messages:
        # only an insult in *this* message triggers the instant comeback.
        if not is_insult and self.emotions.get() == "angry":
            self.emotions.set("curious", reason="calmed down")
        history = self.memory.conversation_messages(turns=4, person_id=person_id)
        self.memory.add(
            KIND_USER, text, lang=self.lang, emotion=self.emotions.get(), person_id=person_id
        )
        # Insults/swears get an immediate, reliable reply without a slow LLM
        # round-trip: the acid personality returns the insult MUCH worse and
        # remembers the grudge, while the sweet personalities answer gently
        # and a bit sad.
        if is_insult:
            if acid:
                self._grudge_active = True
            reply = (
                pick_angry(reply_lang, severity=insult_severity or 1)
                if acid else pick_soft_angry(reply_lang)
            )
            reply = self._maybe_offer_lang_switch(reply, detected_lang)
            reply_emotion = "angry" if acid else "sad"
            self.emotions.set(reply_emotion, reason="user insult")
            if self.robot.connected:
                if acid:
                    # Rotate the angry eyes so repeated insults don't look identical.
                    variants = ("angry", "smug", "focused", "confused")
                    face = variants[self._angry_face_idx % len(variants)]
                    self._angry_face_idx += 1
                else:
                    face = "sad"
                self.robot.submit(self._safe(self.robot.set_face, face))
            if acid:
                self._soul_record_roast_ts()
            self.memory.add(
                KIND_COZMO, reply, lang=reply_lang, emotion=reply_emotion, person_id=person_id
            )
            if person_id and acid:
                self.memory.set_person_tone(person_id, "rival", topic=text)
            self._emit_webhook("insult", text=text, person=person_id)
            await self.broadcast({"type": "chat", "role": "cozmo", "text": reply})
            if speak and self.robot.connected:
                self._speak_async(reply, lang=reply_lang)
            await self._emit_forge_lines(forge, reply_lang, speak)
            return
        if not self.llm_ok():
            if friend_mode:
                # Offline best friend: curated warm reply instead of silence.
                reply = pick_friend_support(reply_lang)
                reply = self._maybe_offer_lang_switch(reply, detected_lang)
                self.memory.add(
                    KIND_COZMO, reply, lang=reply_lang, emotion="sad",
                    person_id=person_id,
                )
                await self.broadcast({"type": "chat", "role": "cozmo", "text": reply})
                if speak and self.robot.connected:
                    self._speak_async(reply, lang=reply_lang)
                await self._emit_forge_lines(forge, reply_lang, speak)
                return
            # Even with the LLM down, an other-language message still gets
            # the switch offer (in their language) instead of silence.
            if detected_lang and detected_lang != self.lang:
                reply = self._maybe_offer_lang_switch("", detected_lang)
                self.memory.add(
                    KIND_COZMO, reply, lang=detected_lang,
                    emotion=self.emotions.get(), person_id=person_id,
                )
                await self.broadcast({"type": "chat", "role": "cozmo", "text": reply})
                if speak and self.robot.connected:
                    self._speak_async(reply, lang=detected_lang)
                await self._emit_forge_lines(forge, reply_lang, speak)
                return
            await self.log_to_ui(self.t("llm_down"), "warn")
            await self._emit_forge_lines(forge, reply_lang, speak)
            return
        loop = asyncio.get_running_loop()
        await self.log_to_ui("🤔 Pensando...", "info")
        knowledge = self._memory_knowledge_context(person_id, query=text)
        try:
            house_ctx = self.house.prompt_context(reply_lang)
            if house_ctx:
                knowledge = f"{knowledge}\n{house_ctx}"
            soul_ctx = self.soul.prompt_context(reply_lang)
            if soul_ctx:
                knowledge = f"{knowledge}\n{soul_ctx}"
            prof_ctx = user_profile_mod.prompt_context(self._profile(), reply_lang)
            if prof_ctx:
                knowledge = f"{knowledge}\n{prof_ctx}"
        except Exception:  # noqa: BLE001
            pass
        llm_started = time.perf_counter()
        try:
            tag_emotion, reply = await loop.run_in_executor(
                None,
                lambda: self.llm.chat(
                    text,
                    emotion_modifier=self.emotions.modifier(self.lang),
                    history=history,
                    knowledge=knowledge,
                    lang=self.lang,
                    return_emotion=True,
                    friend_mode=friend_mode,
                ),
            )
        except RuntimeError as e:
            await self.log_to_ui(str(e), "error")
            return
        log.debug("LLM reply in %.1f s", time.perf_counter() - llm_started)
        reply = (reply or "").strip()
        # Express the emotion of the reply (or infer it from its words) before
        # speaking, so lights/eyes match what Cozmo is about to say. If the
        # user insulted it, keep the indignation even if the model softens it.
        if is_insult:
            if acid:
                if tag_emotion and tag_emotion in EMOTION_NAMES and tag_emotion != "angry":
                    self.emotions.set("angry", reason="user insult")
                elif tag_emotion and tag_emotion in EMOTION_NAMES:
                    self.emotions.set(tag_emotion, reason="llm reply")
            else:
                self.emotions.set("sad", reason="user insult")
        elif tag_emotion and tag_emotion in EMOTION_NAMES:
            self.emotions.set(tag_emotion, reason="llm reply")
        if not reply:
            log.warning("LLM returned an empty reply; using fallback")
            if (
                is_insult
                or tag_emotion == "angry"
                or self.emotions.get() == "angry"
            ):
                reply = (
                    pick_angry(reply_lang, severity=insult_severity or 1)
                    if acid else pick_soft_angry(reply_lang)
                )
            elif friend_mode:
                reply = pick_friend_support(reply_lang)
            else:
                reply = (
                    "Me he quedado sin palabras... qué incómodo."
                    if self.lang == "es"
                    else "I am speechless... awkward."
                )
        reply = self._maybe_offer_lang_switch(reply, detected_lang)
        self.memory.add(
            KIND_COZMO, reply, lang=reply_lang, emotion=self.emotions.get(), person_id=person_id
        )
        if person_id:
            # Remember how this conversation felt for the next greeting.
            if (is_insult or tag_emotion == "angry") and acid:
                self.memory.set_person_tone(person_id, "rival", topic=text)
            elif tag_emotion in ("happy", "excited"):
                self.memory.set_person_tone(person_id, "amigo", topic=text)
        await self.broadcast({"type": "chat", "role": "cozmo", "text": reply})
        if speak and self.robot.connected:
            self._speak_async(reply, lang=reply_lang)
        await self._emit_forge_lines(forge, reply_lang, speak)

    # ------------------------------------------------------------------
    # Personality forged through chats + self-built house
    # ------------------------------------------------------------------

    async def _forge_personality_from_chat(self, text: str, reply_lang: str) -> dict:
        """Every real chat with the user forges Cozmo's personality and house.

        The first chat starts the forging (and announces it); each chat adds
        offline personality signals to the user's profile and gives Cozmo one
        self-inspiration point. Every 2 points he builds the next house upgrade
        on his own and announces it in character, referencing the chat.
        """
        clean = " ".join(str(text or "").split())[:200]
        letters = re.sub(r"[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ]", "", clean)
        if len(letters) < 2:
            return {}
        try:
            before = self._profile()
            first = (
                not bool(before.get("forged"))
                and not bool(self.soul.state.get("forged"))
            )
            profile = user_profile_mod.merge_text(before, clean, reply_lang)
            self._save_profile(profile)
            try:
                self.soul.record_talk(first=first)
                self._save_soul()
            except Exception:  # noqa: BLE001
                log.exception("Could not record talk in twin soul")
            out: dict = {"lines": [], "built": None, "first": first, "house_changed": False}
            if first:
                out["lines"].append(user_profile_mod.first_talk_line(profile, reply_lang))
            changed_house = False
            if int(self.house.state.get("level", 0)) < 8:
                phrase = user_profile_mod.topic_phrase(clean, reply_lang)
                idea_text = self.house.self_idea_text(phrase, reply_lang)
                res = self.house.add_self_idea(idea_text)
                if res.get("counted"):
                    self._save_settings(house=self.house.to_dict())
                    changed_house = True
                if res.get("built"):
                    self._soul_record_house(res)
                    out["built"] = res["built"]
                    line = self.house.self_build_reply(res, reply_lang, reason=phrase)
                    if line and line not in out["lines"]:
                        out["lines"].append(line)
                    try:
                        self.memory.add(
                            KIND_EVENT,
                            f"house built by Cozmo from chat: {res['built']['name']['es']}",
                            lang=self.lang,
                        )
                    except Exception:  # noqa: BLE001
                        pass
            out["house_changed"] = bool(changed_house or out["built"])
            self._sync_house_personality()
            await self.broadcast({
                "type": "house",
                "house": self.house.public(self.lang),
                "soul": self.soul.public(self.lang),
                "profile": self._profile_public(),
                "sandbox": self._sandbox_public(),
            })
            return out
        except Exception:  # noqa: BLE001
            log.exception("Could not forge personality from chat")
            return {}

    async def _emit_forge_lines(self, forge: dict, reply_lang: str, speak: bool) -> None:
        """Broadcast Cozmo's forging/self-build chat lines after his main reply."""
        if not forge:
            return
        for line in forge.get("lines") or []:
            if not line:
                continue
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(KIND_EVENT, line, lang=reply_lang)
            if self.robot.connected:
                if forge.get("built"):
                    self.robot.submit(self._safe(self.robot.play_anim, "anim_celebrate_01"))
                self.robot.submit(self._safe(self.robot.set_face, "happy"))
            if speak and self.robot.connected:
                self._speak_async(line, lang=reply_lang)

    # ------------------------------------------------------------------
    # Cozmo's virtual house (twin 3D)
    # ------------------------------------------------------------------

    async def _house_publish(
        self,
        res: dict,
        line: str,
        reply_lang: str,
        *,
        speak: bool = True,
        face: str = "happy",
        changed: bool = True,
    ) -> None:
        """Broadcast a house change/reply and make Cozmo react on the robot."""
        if changed:
            self._soul_record_house(res)
            self._sync_house_personality()
            await self.broadcast({
                "type": "house",
                "house": self.house.public(self.lang),
                "soul": self.soul.public(self.lang),
                "profile": self._profile_public(),
                "sandbox": self._sandbox_public(),
            })
        await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
        self.memory.add(KIND_COZMO, line, lang=reply_lang, emotion="happy")
        built = res.get("built") if isinstance(res, dict) else None
        if built:
            try:
                self.memory.add(
                    KIND_EVENT,
                    f"house built: {built['name']['es']}",
                    lang=self.lang,
                )
            except Exception:  # noqa: BLE001
                pass
        if self.robot.connected:
            self.robot.submit(self._safe(self.robot.set_face, face))
            target = res.get("target") if isinstance(res, dict) else None
            if built:
                self.robot.submit(
                    self._safe(self.robot.play_anim, "anim_celebrate_01")
                )
            elif res.get("ok") and target:
                # Same feedback as the twin 3D house objects: every successful
                # interaction makes Cozmo physically wiggle and react.
                self.robot.submit(
                    self._safe(self.robot.play_anim, "anim_pounce_success_01")
                )
        if speak and self.robot.connected:
            self._speak_async(line, lang=reply_lang)

    async def _handle_house_action(self, msg: dict, ws: WebSocket) -> None:
        cmd = str(msg.get("cmd") or "state").strip().lower()
        es = self.lang == "es"
        self._sync_house_personality()
        if cmd == "state":
            await ws.send_text(json.dumps(
                {"type": "house", "house": self.house.public(self.lang),
                 "soul": self.soul.public(self.lang),
                 "profile": self._profile_public(),
                 "sandbox": self._sandbox_public()},
                ensure_ascii=False,
            ))
            return
        if cmd == "advice":
            text = " ".join(str(msg.get("text") or "").split())[:140]
            if not text:
                line = self.house.topic_reply(self.lang)
                await self._house_publish(
                    {"ok": False, "built": None}, line, self.lang,
                    speak=True, face="curious", changed=False,
                )
                return
            await self.broadcast({"type": "chat", "role": "user", "text": text})
            self.memory.add(
                KIND_USER, text, lang=self.lang, emotion=self.emotions.get(),
                person_id=self._current_person_id,
            )
            res = self.house.add_advice(text, explicit=True)
            self._save_settings(house=self.house.to_dict())
            line = self.house.advice_reply(res, self.lang)
            await self._house_publish(
                res, line, self.lang, speak=True,
                face="excited" if res.get("built") else "happy",
            )
            return
        if cmd == "interact":
            target = str(msg.get("target") or "").strip().lower()
            res = self.house.interact(target)
            if res.get("ok"):
                self._save_settings(house=self.house.to_dict())
                self.emotions.interact()
            line = self.house.interact_reply(res, self.lang)
            await self._house_publish(
                res, line, self.lang, speak=True,
                face="happy" if res.get("ok") else "curious",
                changed=bool(res.get("ok")),
            )
            return
        if cmd == "go_home":
            if not self.robot.connected:
                await self.log_to_ui(
                    "🔌 Conecta a Cozmo para llamarle a casa." if es
                    else "🔌 Connect Cozmo to call him home.",
                    "warn",
                )
                return
            self.emotions.interact()
            if isinstance(self.robot, SimRobot):
                sim_cmd = getattr(self.robot, "sim_command", None)
                if sim_cmd is not None:
                    sim_cmd({"cmd": "place_on_charger"})
                await self.broadcast(self.status())
                line = (
                    "🏠 ¡Vuelvo a casa! Aquí se está de lujo."
                    if es else
                    "🏠 Back home! Nothing like my own place."
                )
                await self._house_publish(
                    {"ok": True, "built": None}, line, self.lang,
                    speak=True, face="happy", changed=False,
                )
                return
            # Physical Cozmo: same "come home" intent, real navigation. Use
            # the marked home pose (staging + blind reverse onto the charger)
            # when available; never teleport the physical robot.
            telemetry = self.robot.telemetry() or {}
            if telemetry.get("on_charger"):
                line = (
                    "🏠 Ya estoy en casa, en mi cargador. Aquí se está de lujo."
                    if es else
                    "🏠 I'm already home on my charger. Nothing like my own place."
                )
                await self._house_publish(
                    {"ok": True, "built": None}, line, self.lang,
                    speak=True, face="happy", changed=False,
                )
                return
            marked = self._marked_pose
            current = telemetry.get("pose") or {}
            if not marked or not same_pose_origin(marked, current):
                line = (
                    "🏠 Aún no sé dónde está mi casa: marca la pose con 📍 y vuelve a llamarme."
                    if es else
                    "🏠 I don't know where home is yet: mark the pose with 📍 and call me again."
                )
                await self._house_publish(
                    {"ok": False, "built": None}, line, self.lang,
                    speak=True, face="curious", changed=False,
                )
                return
            line = (
                "🏠 ¡Vuelvo a casa! Aquí se está de lujo."
                if es else
                "🏠 Back home! Nothing like my own place."
            )
            await self._house_publish(
                {"ok": True, "built": None}, line, self.lang,
                speak=False, face="happy", changed=False,
            )
            await self._go_home(call_line=line)
            await self.broadcast(self.status())
            return
        if cmd == "reset":
            self.house.reset()
            self._save_settings(house=self.house.to_dict())
            await self.broadcast({
                "type": "house",
                "house": self.house.public(self.lang),
                "soul": self.soul.public(self.lang),
                "profile": self._profile_public(),
                "sandbox": self._sandbox_public(),
            })
            await self.log_to_ui(
                "🏗️ Casa de Cozmo reiniciada." if es else "🏗️ Cozmo's house reset.",
                "info",
            )
            return
        await ws.send_text(json.dumps(
            {"type": "error", "message": f"unknown house cmd: {cmd}"},
            ensure_ascii=False,
        ))

    async def _handle_sandbox_action(self, msg: dict, ws: Optional[WebSocket] = None) -> None:
        """God-mode tools for the isolated twin world (never touches Cozmo)."""
        es = self.lang == "es"
        cmd = str(msg.get("cmd") or "").strip().lower()
        if not self._twin_session_active:
            await self.log_to_ui(
                "🧪 El Modo Dios solo funciona dentro de un mundo twin aislado."
                if es else
                "🧪 God Mode only works inside an isolated twin world.",
                "warn",
            )
            return
        if cmd == "god_house":
            note = "Modo Dios" if es else "God mode"
            res = self.house.force_build_next(note)
            self._save_settings(house=self.house.to_dict())
            if res.get("built"):
                line = self.house.self_build_reply(res, self.lang, reason=note)
                await self._house_publish(
                    res, line, self.lang, speak=True, face="excited", changed=True,
                )
            else:
                line = (
                    "🏠 Mi casa ya está completa; ni en Modo Dios queda más que construir."
                    if es else
                    "🏠 My house is already complete; not even God Mode has anything left to build."
                )
                await self._house_publish(
                    res, line, self.lang, speak=True, face="happy", changed=False,
                )
            return
        if cmd == "god_soul":
            self.soul.add_xp(20, trait="builder")
            self._save_soul()
            self._sync_house_personality()
            await self.broadcast({
                "type": "house",
                "house": self.house.public(self.lang),
                "soul": self.soul.public(self.lang),
                "profile": self._profile_public(),
                "sandbox": self._sandbox_public(),
            })
            await self.log_to_ui(
                f"🧬 Modo Dios: alma subida a «{self.soul.stage_name(self.lang)}» (solo en este mundo twin)."
                if es else
                f"🧬 God Mode: soul raised to \"{self.soul.stage_name(self.lang)}\" (twin world only).",
                "ok",
            )
            if self.robot.connected:
                self.robot.submit(self._safe(self.robot.set_face, "smug"))
            return
        if ws is not None:
            await ws.send_text(json.dumps(
                {"type": "error", "message": f"unknown sandbox cmd: {cmd}"},
                ensure_ascii=False,
            ))

    def _event_say(self, key: str) -> None:
        """Speak an event phrase through the protected queue, with cooldown.

        Burst events (picked up + tilted + put down) used to pile up queued
        phrases that played late and felt chopped; keep the first, skip the
        chatter that follows within 3 s.
        """
        now = time.time()
        if now - self._last_event_say_ts < 3.0:
            return
        self._last_event_say_ts = now
        self._speak_async(self.t(key))

    def _greeting_line(self, **kwargs) -> str:
        """Pick a greeting, avoiding repeats of the last few (never always the same)."""
        line = pick_greeting(self.lang, **kwargs)
        for _ in range(6):
            if line not in self._recent_greetings:
                break
            line = pick_greeting(self.lang, **kwargs)
        self._recent_greetings.append(line)
        self._recent_greetings = self._recent_greetings[-4:]
        return line

    def _ask_name(self) -> None:
        """Arm name capture after greeting a stranger, then listen for the answer."""
        registry = getattr(self, "face_registry", None)
        if not registry or not getattr(registry, "available", False):
            return
        self._awaiting_name = True
        self._awaiting_name_ts = time.time()
        try:
            asyncio.create_task(self._listen_for_name())
        except RuntimeError:
            pass  # no running loop (e.g. unit tests); typed/voice chat still works

    def _with_name_question(self, line: str) -> str:
        """Append 'What's your name?' for a stranger and arm name capture."""
        registry = getattr(self, "face_registry", None)
        if not registry or not getattr(registry, "available", False):
            return line
        line += " ¿Cómo te llamas?" if self.lang == "es" else " What's your name?"
        self._ask_name()
        return line

    def _camera_click(self) -> None:
        """Camera-shutter double click on the PC speakers (photo taken!)."""
        def _click() -> None:
            try:
                import winsound

                winsound.Beep(2800, 35)
                time.sleep(0.06)
                winsound.Beep(2200, 45)
            except Exception:  # noqa: BLE001 - non-Windows / no audio: silent no-op
                pass

        threading.Thread(target=_click, daemon=True).start()

    def _emit_webhook(self, event: str, **data) -> None:
        """POST a life event to COZMO_WEBHOOK_URL (home automation hooks)."""
        url = os.environ.get("COZMO_WEBHOOK_URL", "").strip()
        if not url:
            return
        payload = {
            "event": event,
            "ts": time.time(),
            "data": data,
            "robot": {
                "battery": self.robot.battery_voltage(),
                "battery_pct": self.robot.battery_percent(),
                "link_ok": self.robot.link_ok,
            },
        }

        def post() -> None:
            try:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=5).close()
            except Exception as e:  # noqa: BLE001
                log.debug("Webhook %s failed: %s", event, e)

        threading.Thread(target=post, daemon=True).start()

    def _pc_beep(self) -> None:
        """Short pleasant PC-speaker chime so humans know Cozmo is listening."""
        def _beep() -> None:
            try:
                import winsound

                for freq in (784, 988, 1175):
                    winsound.Beep(freq, 90)
                    time.sleep(0.04)
            except Exception:  # noqa: BLE001 - non-Windows / no audio: silent no-op
                pass

        try:
            asyncio.create_task(asyncio.to_thread(_beep))
        except RuntimeError:
            _beep()

    @staticmethod
    def _estimate_laugh_pitch() -> str:
        """Quick mic pitch estimate: 'high', 'low' or 'media' (sync; executor-safe).

        Records ~1.2 s from the PC mic and takes the median F0 (autocorrelation,
        60–400 Hz). Squeaky laughs and deep laughs get different jokes. Any
        failure (no mic, stream busy) falls back to 'media'.
        """
        try:
            import sounddevice as sd

            import numpy as np
        except Exception:  # noqa: BLE001
            return "media"
        try:
            fs = 16000
            clip = sd.rec(int(1.2 * fs), samplerate=fs, channels=1, dtype="float32")
            sd.wait()
            x = np.asarray(clip, dtype=np.float64).reshape(-1)
        except Exception:  # noqa: BLE001
            return "media"
        if x.size < 2048:
            return "media"
        frame, hop = 1024, 512
        min_lag, max_lag = int(fs / 400), int(fs / 60)  # 40..266 samples
        pitches = []
        for start in range(0, len(x) - frame, hop):
            seg = x[start:start + frame]
            seg = seg - seg.mean()
            if float(np.sqrt(np.mean(seg * seg))) < 0.02:
                continue
            corr = np.correlate(seg, seg, mode="full")[frame - 1:]
            if corr[0] <= 0:
                continue
            window = corr[min_lag:max_lag]
            if window.size == 0:
                continue
            lag = int(np.argmax(window)) + min_lag
            if corr[lag] / corr[0] > 0.3:
                pitches.append(fs / lag)
        if len(pitches) < 3:
            return "media"
        median = float(np.median(pitches))
        log.info("Laugh pitch estimate: %.0f Hz -> %s", median,
                 "high" if median >= 230 else "low" if median <= 160 else "media")
        if median >= 230:
            return "high"
        if median <= 160:
            return "low"
        return "media"

    async def _laugh_reaction(self) -> None:
        """Cozmo laughs back and dances: shared joy, with personality."""
        now = time.time()
        if now - self._last_laugh_ts < 20.0:
            return
        self._last_laugh_ts = now
        person = None
        if self._current_person_id:
            person = self.memory.get_person(self._current_person_id)
        savage = getattr(self.llm, "personality", "") == "unleashed"
        loop = asyncio.get_running_loop()
        pitch = await loop.run_in_executor(None, self._estimate_laugh_pitch)
        line = pick_laugh_line(
            self.lang,
            name=person.get("name") if person else None,
            tone=person.get("tone") if person else None,
            pitch=pitch,
        )
        if person and person.get("tone") == "rival" and not savage and self.lang == "es":
            line += " Y bailando, para que no digas que no tengo ritmo."
        self.emotions.set("happy", reason="shared laughter", force=True)
        await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
        self.memory.add(
            KIND_COZMO, line, lang=self.lang,
            emotion=self.emotions.get(), person_id=self._current_person_id,
        )
        self._speak_async(line)
        # Dance right after the laugh line (single robot thread = in order).
        self.robot.submit(self._safe(self.robot.dance))
        await self.log_to_ui("🎉 ¡Ja, ja! A bailar de la risa" if self.lang == "es" else "🎉 Ha, ha! Time to dance laughing", "ok")

    async def _sing_song(self) -> None:
        """Sing a short dark-humour rude song line by line (rotating presets)."""
        if not self._require_robot():
            return
        if self._singing:
            await self.log_to_ui("🎤 Ya estoy cantando, espera…" if self.lang == "es" else "🎤 Already singing, hang on…", "warn")
            return
        self._singing = True
        try:
            song = pick_song(self.lang)
            self.emotions.set("excited", reason="singing", force=True)
            if self.robot.connected:
                self.robot.submit(self._safe(self.robot.set_face, "smug"))
            title = f"🎤 {song['title']}"
            await self.broadcast({"type": "chat", "role": "cozmo", "text": title})
            self.memory.add(KIND_COZMO, title, lang=self.lang, emotion="excited")
            self._speak_async(title, preset="robot")
            await asyncio.sleep(3.0)
            presets = ("cozmo", "robot", "normal", "deep")
            for i, line in enumerate(song["lines"]):  # type: ignore[arg-type]
                await self.broadcast({"type": "chat", "role": "cozmo", "text": str(line)})
                self.memory.add(KIND_COZMO, str(line), lang=self.lang, emotion="excited")
                self._speak_async(str(line), preset=presets[i % len(presets)])
                await asyncio.sleep(min(max(len(str(line)) * 0.09, 2.0), 7.0) + 1.2)
        except Exception:  # noqa: BLE001 - singing must never crash the hub
            log.exception("Singing failed")
        finally:
            self._singing = False
            self._push_current_face()

    async def _bollos_countdown(self, target: int) -> None:
        """Spoken 3-2-1 countdown, then announce the random pick."""
        es = self.lang == "es"
        intro = "Sin número… ¡cuenta regresiva!" if es else "No number… countdown!"
        await self.broadcast({"type": "chat", "role": "cozmo", "text": intro})
        self.memory.add(KIND_COZMO, intro, lang=self.lang, emotion="excited")
        self._speak_async(intro)
        await self._wait_speech_done(10)
        for label in ("3", "2", "1"):
            await self.broadcast({"type": "chat", "role": "cozmo", "text": label})
            self._speak_async(label)
            await self._wait_speech_done(5)
            await asyncio.sleep(0.25)
        pick = (
            f"El número al azar es el {target}. ¡A contar!"
            if es else f"The random number is {target}. Counting!"
        )
        await self.broadcast({"type": "chat", "role": "cozmo", "text": pick})
        self.memory.add(KIND_COZMO, pick, lang=self.lang, emotion="excited")
        self._speak_async(pick)
        await self._wait_speech_done(10)

    async def _count_aloud(self, target: int) -> None:
        """Count 1..target out loud, one short utterance per number."""
        es = self.lang == "es"
        for i in range(1, target + 1):
            text = str(i)
            await self.broadcast({"type": "chat", "role": "cozmo", "text": text})
            self._speak_async(text)
            await self._wait_speech_done(4)
            await asyncio.sleep(0.15)
        line = (
            f"¡Hasta {target}! Ni un bollo más, ni un bollo menos. 🧌"
            if es else f"Up to {target}! Not one clump more, not one less. 🧌"
        )
        await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
        self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="happy")
        self._speak_async(line)
        await self._wait_speech_done(12)

    async def _bollos_joke(self) -> None:
        """Interactive hairy-dwarf joke.

        Cozmo asks how many clumps the dwarf pulled out, listens 5 s for a
        number (voice or typed); with no number he counts down 3-2-1, picks
        a random number and counts up to it out loud.
        """
        if not self._require_robot():
            return
        if self._bollos_active:
            await self.log_to_ui(
                "🧌 Ya estoy con ese chiste, espera…" if self.lang == "es"
                else "🧌 Already doing that joke, hang on…", "warn",
            )
            return
        self._bollos_active = True
        try:
            setup = bollos_setup(self.lang)
            self.emotions.set("excited", reason="bollos joke", force=True)
            if self.robot.connected:
                self.robot.submit(self._safe(self.robot.set_face, "smug"))
            await self.broadcast({"type": "chat", "role": "cozmo", "text": setup})
            self.memory.add(KIND_COZMO, setup, lang=self.lang, emotion="excited")
            self._speak_async(setup)
            await self._wait_speech_done(20)
            fut = asyncio.get_running_loop().create_future()
            self._bollos_future = fut
            self._bollos_awaiting = True
            started_ptt = False
            if (
                self.stt and not self.wake_mode
                and self.conv_mode not in ("free", "keyword") and not self.stt.listening
            ):
                try:
                    self._start_pair("ptt")
                    self._push_current_face()
                    self._pc_beep()
                    started_ptt = True
                except Exception:  # noqa: BLE001
                    pass
            await self.log_to_ui(
                "🎤 Te escucho: dime un número" if self.lang == "es"
                else "🎤 I'm listening: give me a number", "info",
            )
            try:
                number = await asyncio.wait_for(asyncio.shield(fut), timeout=5.0)
            except asyncio.TimeoutError:
                number = None
            finally:
                self._bollos_awaiting = False
                self._bollos_future = None
                if not fut.done():
                    fut.cancel()
                if started_ptt:
                    self._stop_pair("ptt")
            if number is None:
                number = random_bollos_target()
                await self._bollos_countdown(number)
            else:
                line = (
                    f"¡{number}! Cuento hasta ahí…"
                    if self.lang == "es" else f"{number}! Counting up to it…"
                )
                await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
                self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="excited")
                self._speak_async(line)
                await self._wait_speech_done(10)
            await self._count_aloud(number)
        except Exception:  # noqa: BLE001 - a joke must never crash the hub
            log.exception("Bollos joke failed")
        finally:
            self._bollos_active = False
            self._bollos_awaiting = False
            self._bollos_future = None
            self._push_current_face()

    async def _listen_for_name(self) -> None:
        """Enable push-to-talk once Cozmo finished speaking (no barge-in cut)."""
        if self.wake_mode or not self.stt:
            return  # wake mode already listens continuously
        deadline = time.time() + 20
        while time.time() < deadline:
            if self._pending_speech == 0 and not self.robot.is_speaking:
                break
            await asyncio.sleep(0.4)
        if self.stt and not self.stt.listening and not self.wake_mode:
            try:
                self._start_pair("ptt")
                self._push_current_face()
                self._pc_beep()  # audible "now talk" cue on the PC speakers
                await self.log_to_ui("🎤 Te escucho: dime tu nombre" if self.lang == "es" else "🎤 I'm listening: tell me your name", "info")
            except Exception as e:  # noqa: BLE001
                log.warning("Could not start listening for name: %s", e)

    async def _open_mic_after_speech(self, log_line: str) -> None:
        """Wait for Cozmo to finish, then open push-to-talk (button mode).

        In free mode the conversation loop reopens the mic by itself; in
        wake mode it is already listening. Used after mode questions such
        as the Google-mode "what should I look up?".
        """
        if self.wake_mode or not self.stt:
            return
        await self._wait_speech_done(20)
        if self.conv_mode in ("free", "keyword") or self.wake_mode:
            return
        if self.stt and not self.stt.listening:
            try:
                self._start_pair("ptt")
                self._push_current_face()
                self._pc_beep()
                await self.log_to_ui(log_line, "info")
            except Exception as e:  # noqa: BLE001
                log.warning("Could not open mic after speech: %s", e)

    async def _wait_speech_done(self, timeout: float = 15.0) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self._pending_speech == 0 and not self.robot.is_speaking:
                return
            await asyncio.sleep(0.3)

    @staticmethod
    def _parse_name_answer(text: str) -> str:
        """Extract a name from 'Me llamo X' / 'Soy X' / 'My name is X' / bare 'X'."""
        import re as _re

        stopwords = {
            "un", "una", "el", "la", "los", "las", "robot", "tonto", "tonta",
            "eres", "hola", "gracias", "no", "si", "bueno", "vale", "que",
            "como", "estas", "estás", "bien", "mal", "cozmo", "cosmo", "ok",
        }
        cleaned = (text or "").strip().strip("¿¡.!? ")
        match = _re.search(
            r"\b(?:me\s+llamo|mi\s+nombre\s+es|ll[aá]mame|soy|my\s+name\s+is|call\s+me|i\s+am|i'm)\s+"
            r"([A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+(?:\s+[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)?)",
            cleaned,
            flags=_re.IGNORECASE,
        )
        if match:
            name = match.group(1).strip().title()
            if not any(w.lower() in stopwords for w in name.split()):
                return name
            return ""
        words = [w for w in cleaned.split() if w.lower() not in ("cozmo", "cosmo", "robot", "ok")]
        if (
            1 <= len(words) <= 2
            and all(w.isalpha() for w in words)
            and not any(w.lower() in stopwords for w in words)
        ):
            return " ".join(words).title()
        return ""

    @staticmethod
    def _parse_yes_no(text: str) -> Optional[bool]:
        """True for yes-like answers, False for no-like, None otherwise."""
        cleaned = unicodedata.normalize("NFKD", (text or "").lower())
        cleaned = cleaned.encode("ascii", "ignore").decode("ascii")
        words = set(cleaned.replace("?", " ").replace("!", " ").split())
        yes = {"si", "yes", "yeah", "yep", "correcto", "exacto", "claro", "obvio", "aja", "correct", "ese", "esa"}
        no = {"no", "nope", "equivocado", "mal", "otro", "otra", "wrong"}
        if words & no and not words & yes:
            return False
        if words & yes:
            return True
        return None

    async def _ask_name_confirm(self, name: str, stage: int = 0) -> None:
        """Repeat the heard name and ask for confirmation (twice only).

        Stage 0: "Is your name X?" · 1: "Are you really sure?" ·
        Only the second yes proceeds (three was insufferable).
        """
        self._awaiting_name = False
        self._awaiting_confirm_name = name
        self._awaiting_confirm_ts = time.time()
        self._confirm_stage = stage
        if self.stt and self.stt.listening and not self.wake_mode:
            try:
                self.stt.stop_listening()
            except Exception:  # noqa: BLE001
                pass
        if self.lang == "es":
            questions = [
                f"¿Te llamas {name}?",
                f"¿Seguro que te llamas {name}?",
            ]
        else:
            questions = [
                f"Is your name {name}?",
                f"Are you really sure your name is {name}?",
            ]
        line = questions[min(stage, 1)]
        await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
        self._speak_async(line)
        try:
            asyncio.create_task(self._listen_for_name())
        except RuntimeError:
            pass

    def _recognize_pcm(self, pcm: bytes, model_path=None) -> str:
        """Offline Vosk transcription of 16 kHz mono s16 PCM (phone mic)."""
        try:
            from vosk import KaldiRecognizer, Model, SetLogLevel

            SetLogLevel(-1)
            path = str(model_path or self.config.vosk_model or "")
            if not path:
                return ""
            model = self._phone_models.get(path)
            if model is None:
                model = Model(path)
                self._phone_models[path] = model
            recognizer = KaldiRecognizer(model, 16000)
            for i in range(0, len(pcm), 32000):
                recognizer.AcceptWaveform(pcm[i:i + 32000])
            return json.loads(recognizer.FinalResult()).get("text", "").strip()
        except Exception as e:  # noqa: BLE001
            log.warning("Phone audio transcription failed: %s", e)
            return ""

    def _recognize_dual(self, pcm: bytes) -> str:
        """Phone mic, dual-listening edition: transcribe the SAME uploaded
        audio with the active model and (when enabled) the other language's
        model, keeping the better-scoring transcript — so the language-switch
        offer behaves exactly as with the PC microphone's double listener."""
        primary = self._recognize_pcm(pcm)
        if not self._dual_listen_on():
            return primary
        other = "en" if self.stt_lang == "es" else "es"
        other_path = find_vosk_model_for(other)
        if other_path is None or model_lang_of(other_path) != other:
            return primary
        alt = self._recognize_pcm(pcm, other_path)
        return _pick_transcript(primary, alt, self.stt_lang)

    async def _handle_phone_audio(self, pcm_b64: str) -> None:
        """Phone mic upload: decode (browser already resampled) -> Vosk -> voice pipeline."""
        if not pcm_b64 or len(pcm_b64) > 20_000_000:
            return
        try:
            raw = base64.b64decode(pcm_b64)
        except Exception:  # noqa: BLE001
            return
        if len(raw) < 3200:
            return
        loop = asyncio.get_running_loop()
        text = await loop.run_in_executor(None, self._recognize_dual, raw)
        if text:
            await self._on_voice_final(text)
        else:
            await self.log_to_ui(
                "📱 No entendí el audio del celular; acércate y repite" if self.lang == "es"
                else "📱 I couldn't understand the phone audio; come closer and repeat",
                "warn",
            )

    def _recognize_frame(self, jpeg: Optional[bytes]) -> Optional[dict]:
        """Return the known-person record for a frame, or None (sync; executor-safe)."""
        registry = getattr(self, "face_registry", None)
        if not registry or not getattr(registry, "available", False) or not jpeg:
            return None
        try:
            match, guess, distance, _box = registry.recognize_detail(jpeg)
        except Exception as e:  # noqa: BLE001
            log.warning("Face recognition failed: %s", e)
            return None
        log.info(
            "Face recognition: match=%s guess=%s distance=%s",
            match.get("name") if match else None,
            guess,
            round(distance, 1) if distance is not None else None,
        )
        if not match:
            return None
        person = self.memory.get_person(match["face_id"])
        if person is None:
            person = {
                "face_id": match["face_id"],
                "name": match.get("name") or match["face_id"],
                "tone": "neutral",
                "last_topic": None,
                "meet_count": 0,
            }
        person["confidence"] = distance
        return person

    async def _learn_face(self, display_name: str, guided: bool = False) -> None:
        """Capture frames and enroll the person in front of the camera.

        ``guided=True`` (conversational flow): Cozmo speaks pose instructions
        one by one — neutral, smile, serious, face left/right, hat/glasses if
        available, closer — capturing variants so recognition survives another
        outfit or occasion.
        """
        if not self._require_robot():
            return
        registry = getattr(self, "face_registry", None)
        if not registry or not registry.available:
            await self.log_to_ui(
                "🎓 Reconocimiento facial no disponible (instala opencv-contrib)." if self.lang == "es" else "🎓 Face recognition unavailable (install opencv-contrib).", "warn"
            )
            return
        name = (display_name or "").strip() or (
            "Amigo" if self.lang == "es" else "Friend"
        )
        face_id = slugify_face_id(name)
        r = self.robot
        tel = r.telemetry() or {}
        if tel.get("picked_up") or tel.get("orientation") in (
            "ON_FACE", "ON_BACK", "ON_LEFT_SIDE", "ON_RIGHT_SIDE"
        ):
            line = (
                "Estoy del revés o me tienes en la mano: no veo nada. Ponme derecho en el cargador, de frente a ti, y pulsa 🎓 para reintentarlo."
                if self.lang == "es"
                else "I'm upside down or you're holding me: I can't see anything. Put me upright on my charger facing you and press 🎓 to retry."
            )
            await self.log_to_ui(f"🎓 {line}", "warn")
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self._speak_async(line)
            await self.broadcast(self.status())
            return
        loop = asyncio.get_running_loop()
        was_camera = r.camera_enabled
        frames: List[bytes] = []
        added = 0
        picked_during = False
        try:
            if not was_camera:
                await loop.run_in_executor(None, r.set_camera, True)
            await asyncio.sleep(0.6)
            await self.log_to_ui(f"🎓 Aprendiendo la cara de {name}… no te muevas" if self.lang == "es" else f"🎓 Learning {name}'s face… don't move", "info")

            async def move_head_capture(head: float, count: int) -> None:
                try:
                    await loop.run_in_executor(
                        None, lambda h=head: r.submit(r.move_head, h).result(timeout=10)
                    )
                except Exception:  # noqa: BLE001
                    pass
                await asyncio.sleep(0.35)
                for _ in range(count):
                    mark = r.latest_frame_ts()
                    data = await loop.run_in_executor(
                        None,
                        lambda m=mark: r.latest_jpeg_since(m, timeout=3.0, quality=70),
                    )
                    if data:
                        frames.append(data)
                        self._camera_click()
                    await asyncio.sleep(0.2)

            if guided:
                poses = [
                    (
                        "Mírame de frente, cara normal… y no parpadees como si te fuera a robar el WiFi. Ya te capturo.",
                        "Look straight at me, normal face… and don't blink like I'm about to steal your WiFi. Capturing you now.",
                        0.8,
                    ),
                    (
                        "Ahora sonríe bien grande, como si acabaras de ganar la lotería… o al menos como si no me odiaras.",
                        "Now smile really big, like you just won the lottery… or at least like you don't hate me.",
                        0.8,
                    ),
                    (
                        "Ahora cara seria, como si te debiera dinero… que conste que no te debo nada, campeón.",
                        "Now serious face, like I owe you money… for the record, I owe you nothing, champ.",
                        0.75,
                    ),
                    (
                        "Gira tu cara un poquito a tu izquierda… eso, ahí, modelo de cargador.",
                        "Turn your face a little to your left… there, professional charger model.",
                        0.7,
                    ),
                    (
                        "Ahora un poquito a tu derecha, que no quiero verme siempre el mismo lado aburrido.",
                        "Now a little to your right, I don't want to see the same boring side forever.",
                        0.7,
                    ),
                    (
                        "Si tienes sombrero, gorra o gafas de sol, póntelos ahora: quiero reconocerte también en modo espía. Si no tienes, presume ese peinado.",
                        "If you have a hat, cap or sunglasses, put them on now: I want to recognize you in spy mode too. If not, show off that haircut.",
                        0.75,
                    ),
                    (
                        "Y acércate un poco más… sí, ahí, justo para la foto de pasaporte robótico.",
                        "And come a little closer… yes, right there, perfect for the robot passport photo.",
                        0.85,
                    ),
                ]
                savage_pose = getattr(self.llm, "personality", "") == "unleashed"
                # Varied jab per pose (never the same twice in a row): the old
                # fixed "campeón de pacotilla, sin excusas" got old fast.
                jab_es = [
                    " Sin excusas, artista.",
                    " A ver esa cara de póker, campeón.",
                    " Sin parpadear, que esto es serio… broma.",
                    " Eso es, modelo de cargador.",
                    " Nada de vergüenza, aquí se juzga con cariño.",
                    " Perfecto, espía en práctica.",
                    " Casi, casi: la foto robótica definitiva.",
                ]
                jab_en = [
                    " No excuses, artist.",
                    " Let's see that poker face, champ.",
                    " Don't blink, this is serious… kidding.",
                    " That's it, professional charger model.",
                    " No shame here, we judge with love.",
                    " Perfect, spy in training.",
                    " Almost there: the ultimate robot photo.",
                ]
                await self._wait_speech_done(timeout=12)  # let the name joke finish first
                for pose_idx, (instr_es, instr_en, head) in enumerate(poses):
                    if (r.telemetry() or {}).get("picked_up"):
                        picked_during = True
                        log.info("Guided enrollment aborted: robot picked up mid-capture")
                        break
                    instr = instr_es if self.lang == "es" else instr_en
                    if savage_pose:
                        instr += jab_es[pose_idx] if self.lang == "es" else jab_en[pose_idx]
                    self._speak_async(instr)
                    await self._wait_speech_done(timeout=15)
                    await asyncio.sleep(0.5)  # give them time to pose
                    # Adaptive capture: keep trying nearby head heights until
                    # this pose yields 2 frames with a usable face.
                    good = 0
                    for try_head in dict.fromkeys([head, 0.65, 0.5, 0.9, 0.8]):
                        if good >= 2:
                            break
                        try:
                            await loop.run_in_executor(
                                None,
                                lambda h=try_head: r.submit(r.move_head, h).result(timeout=10),
                            )
                        except Exception:  # noqa: BLE001
                            pass
                        await asyncio.sleep(0.35)
                        for _ in range(2):
                            if good >= 2:
                                break
                            mark = r.latest_frame_ts()
                            data = await loop.run_in_executor(
                                None,
                                lambda m=mark: r.latest_jpeg_since(m, timeout=3.0, quality=70),
                            )
                            if not data:
                                continue
                            crop, _box = await loop.run_in_executor(
                                None, registry.extract_face, data
                            )
                            if crop is not None:
                                frames.append(data)
                                good += 1
                                self._camera_click()  # shutter sound: pose captured!
                            await asyncio.sleep(0.2)
                    log.info(
                        "Guided pose %d/%d: %d usable frames (total %d)",
                        pose_idx + 1, len(poses), good, len(frames),
                    )
            else:
                for head in (0.65, 0.8, 0.75, 0.7):
                    await move_head_capture(head, 3)
                    if len(frames) >= 9:
                        break
            try:
                added = await asyncio.wait_for(
                    loop.run_in_executor(None, registry.enroll, face_id, name, frames),
                    timeout=60,
                )
            except asyncio.TimeoutError:
                log.warning("Face enrollment timed out after 60 s")
                added = 0
        except Exception as e:  # noqa: BLE001 - enrollment must always answer
            log.exception("Face enrollment failed: %s", e)
            added = 0
        finally:
            if not was_camera:
                try:
                    await loop.run_in_executor(None, r.set_camera, False)
                except Exception:  # noqa: BLE001
                    pass
        savage = getattr(self.llm, "personality", "") == "unleashed"
        if added >= 3:
            self.memory.upsert_person(face_id, name)
            self.memory.record_meeting(face_id)
            self._current_person_id = face_id
            line = (
                f"Memorizado, {name}. Ahora sí te reconozco hasta de espaldas, campeón."
                if savage and self.lang == "es"
                else (
                    f"Listo, {name}: ya guardé tu cara. La próxima vez te saludo por tu nombre."
                    if self.lang == "es"
                    else f"Done, {name}: I saved your face. Next time I'll greet you by name."
                    if not savage
                    else f"Memorized, {name}. Now I'll recognize you even from behind, champ."
                )
            )
            if guided:
                line = (
                    f"Listo, {name}: guardé varias caras tuyas — sonriendo, serio y con poses. Hasta con sombrero te reconozco, campeón."
                    if self.lang == "es"
                    else f"Done, {name}: I saved several versions of you — smiling, serious, posed. I'll recognize you even with a hat, champ."
                )
            await self.log_to_ui(f"🎓 Cara aprendida: {name} ({added} muestras)" if self.lang == "es" else f"🎓 Face learned: {name} ({added} samples)", "ok")
            self.memory.add(
                KIND_COZMO, line, lang=self.lang,
                emotion=self.emotions.get(), person_id=face_id,
            )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self._speak_async(line)
            # Their name lights up on Cozmo's face for a few seconds.
            r.submit(self._safe(r.set_face_text, name.upper()[:14]))
            asyncio.create_task(self._restore_face_after(6.0))
        elif picked_during:
            line = (
                "¡Me levantaste a mitad de la foto! Ponme derecho en el cargador, de frente a ti, y pulsa 🎓 para reintentarlo."
                if self.lang == "es"
                else "You picked me up mid-photo! Put me upright on my charger facing you and press 🎓 to retry."
            )
            await self.log_to_ui(f"🎓 {line}", "warn")
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self._speak_async(line)
        else:
            line = (
                "No te veo bien para aprenderte. Ponte de frente, con luz suave en la cara, y pulsa 🎓 para reintentarlo."
                if self.lang == "es"
                else "I can't see you well enough to learn your face. Stand in front with soft light on your face and press 🎓 to retry."
            )
            await self.log_to_ui(f"🎓 {line}", "warn")
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self._speak_async(line)
        await self.broadcast(self.status())

    async def _restore_face_after(self, seconds: float) -> None:
        await asyncio.sleep(seconds)
        if self.robot.connected and not self._push_current_face():
            self.robot.submit(self._safe(self.robot.set_face, "auto"))

    async def _cube_game_quicktap(self) -> None:
        if not self.settings.get("cubes_enabled", True):
            await self.log_to_ui(
                "🧱 El modo juego/cubos está desactivado en el asistente de configuración."
                if self.lang == "es" else
                "🧱 Game/cube mode is disabled in the setup wizard.",
                "warn",
            )
            return
        """Quick Tap: cube flashes colors; tap it on every NON-red flash, fast.

        Tap on red = foul. Scored per round; Cozmo narrates only start/end so
        speech never lags the game clock.
        """
        if self._cube_active or self._social_active:
            await self.log_to_ui("🧱 Ya estoy jugando, espera…", "warn")
            return
        if not self._require_robot():
            return
        es = self.lang == "es"
        if getattr(self.robot, "cube_no_lights", False):
            line = (
                "Modo sin luces: Quick Tap necesita las luces del cubo. Lo busco a ojo en los otros modos."
                if es else "No-lights mode: Quick Tap needs the cube's lights. I'll look for it by eye in the other modes."
            )
            await self.log_to_ui(f"🧱 {line}", "warn")
            self._speak_async(line)
            return
        self._cube_active = True
        self.emotions.set("excited", reason="quick tap", force=True)
        loop = asyncio.get_running_loop()
        r = self.robot
        try:
            intro = (
                "⚡ Quick Tap: toca el cubo SOLO si NO está rojo. ¡Rápido!"
                if es else "⚡ Quick Tap: tap the cube ONLY when it is NOT red. Fast!"
            )
            await self.log_to_ui(intro, "info")
            self._speak_async(intro)
            cube_id = await loop.run_in_executor(None, r.connect_cube)
            if cube_id is None:
                # A sleeping cube only advertises right after a tap: ask for
                # one out loud, give it a few seconds, then retry once.
                self._speak_async(
                    "No te veo por Bluetooth. ¡Tócame para despertarme!"
                    if es else "I can't see you over Bluetooth. Tap me to wake up!"
                )
                await asyncio.sleep(6.0)
                cube_id = await loop.run_in_executor(None, r.connect_cube)
            if cube_id is None:
                line = (
                    "No pude conectar con el cubo. Acércalo y tócalo para despertarlo; si no enciende ni tocándolo, su batería murió."
                    if es else "I couldn't connect to the cube. Bring it closer and tap it to wake it; if it never lights up, its battery died."
                )
                await self.log_to_ui(f"🧱 {line}", "warn")
                self._speak_async(line)
                return
            score = 0
            for rnd in range(1, 9):
                is_red = random.random() < 0.3
                color = "red" if is_red else random.choice(
                    ["green", "blue", "white", "yellow", "purple", "cyan"]
                )
                await loop.run_in_executor(None, r.set_cube_lights, color)
                started = time.time()
                tap = await loop.run_in_executor(None, r.wait_cube_tap, 1.6)
                dt = time.time() - started
                if is_red:
                    if tap:
                        score -= 50
                        note = "¡Rojo! Foul, tocas demasiado."
                    else:
                        score += 30
                        note = "Rojo sin tocar: perfecto autocontrol."
                elif tap:
                    pts = max(10, 100 - int(dt * 40))
                    score += pts
                    note = f"¡Tap en {dt:.1f} s! +{pts}"
                else:
                    score -= 20
                    note = "Sin tap… el cubo quedó esperando."
                if not es:
                    note = {
                        "¡Rojo! Foul, tocas demasiado.": "Red! Foul, you tapped anyway.",
                        "Rojo sin tocar: perfecto autocontrol.": "Red and untouched: perfect self-control.",
                    }.get(note, note)
                    if tap and not is_red:
                        note = f"Tap in {dt:.1f} s! +{max(10, 100 - int(dt * 40))}"
                    elif not tap and not is_red:
                        note = "No tap... the cube is still waiting."
                await self.log_to_ui(f"⚡ Ronda {rnd}/8 · {color}: {note} · Total {score}", "info")
            await loop.run_in_executor(None, r.set_cube_lights, "off")
            if score >= 300:
                line = (f"¡{score} puntos! Campeón del Quick Tap. Este cubo y yo somos imbatibles."
                        if es else f"{score} points! Quick Tap champion. This cube and I are unbeatable.")
            elif score >= 0:
                line = (f"{score} puntos. Nada mal, humano. El cubo parpadea de emoción."
                        if es else f"{score} points. Not bad, human. The cube is blinking with excitement.")
            else:
                line = (f"{score} puntos... ni mi cargador confía en tus reflejos."
                        if es else f"{score} points... not even my charger trusts your reflexes.")
            self.emotions.set("happy" if score >= 0 else "bored", reason="quick tap", force=True)
            await self.log_to_ui(f"⚡ {line}", "ok")
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self._speak_async(line)
            self._emit_webhook("quicktap_done", score=score)
        except Exception as e:  # noqa: BLE001
            log.exception("Quick Tap failed: %s", e)
            await self.log_to_ui(f"⚡ Error en Quick Tap: {e}", "error")
        finally:
            self._cube_active = False
            await self.broadcast(self.status())

    async def _cube_action(self, kind: str) -> None:
        """Run one cube-play mode on the robot thread and narrate the result."""
        if not self.settings.get("cubes_enabled", True):
            await self.log_to_ui(
                "🧱 El modo juego/cubos está desactivado en el asistente de configuración."
                if self.lang == "es" else
                "🧱 Game/cube mode is disabled in the setup wizard.",
                "warn",
            )
            return
        if self._cube_active or self._social_active:
            await self.log_to_ui("🧱 Ya estoy jugando con un cubo, espera…", "warn")
            return
        if not self._require_robot():
            return
        es = self.lang == "es"
        starts = {
            "search": ("Buscando el cubo… mírame buscar, campeón." if es else "Looking for the cube… watch me search, champ."),
            "approach": ("Voy hacia el cubo, con cuidado." if es else "Heading to the cube, carefully."),
            "push": ("A empujar ese cubo." if es else "Time to push that cube."),
            "pickup": ("Intentando recoger el cubo…" if es else "Trying to pick up the cube…"),
            "play": ("¡A jugar con el cubo! Si no enciendo, tócame para despertarme." if es else "Let's play with the cube! If I'm not lit, tap me to wake me."),
            "line": ("Voy a poner el cubo en línea empujándolo con cuidado." if es else "I'll line the cube up by pushing it carefully."),
            "bring": ("Voy por el cubo y te lo traigo." if es else "I'll fetch the cube and bring it to you."),
            "stack": ("Voy a intentar apilar los cubos." if es else "I'll try to stack the cubes."),
        }
        self._cube_active = True
        self.emotions.set("curious", reason="cube play")
        try:
            self._speak_async(starts.get(kind, starts["play"]))
            loop = asyncio.get_running_loop()
            r = self.robot
            if kind == "search":
                result = await loop.run_in_executor(None, r.find_cube)
                found = result is not None
                line = (
                    "¡Ahí está el cubo! Te veo, cubito brillante." if es else "There it is, the cube! I see you, shiny cube."
                ) if found else (
                    "No veo ningún cubo. Pon uno delante de mí, humano." if es else "I don't see any cube. Put one in front of me, human."
                )
            elif kind == "approach":
                result = await loop.run_in_executor(None, r.approach_cube)
                found = result is not None
                line = (
                    "Cerquita del cubo. Casi lo abrazo." if es else "Right next to the cube. Almost hugging it."
                ) if found else (
                    "No encuentro el cubo por ningún lado." if es else "I can't find the cube anywhere."
                )
            elif kind == "push":
                ok = await loop.run_in_executor(None, r.push_cube)
                found = bool(ok)
                line = (
                    "¡Empujado! El cubo se movió y yo me siento poderoso."
                    if es else "Pushed it! The cube moved and I feel powerful."
                ) if ok else (
                    "No pude empujarlo: no veo ningún cubo." if es else "Couldn't push it: I see no cube."
                )
            elif kind == "pickup":
                carrying = await loop.run_in_executor(None, r.try_pickup_cube)
                found = bool(carrying)
                line = (
                    "¡Lo tengo! Cubo en pinzas, soy un titán." if es else "Got it! Cube in my lift, I'm a titan."
                ) if carrying else (
                    "Casi lo agarro… el cubo se escurrió como gelatina." if es else "Almost had it… the cube slipped away like jelly."
                )
            elif kind in ("line", "bring", "stack"):
                outcome = await loop.run_in_executor(None, r.cube_routine, kind)
                found = outcome in ("lined", "brought", "stacked")
                lines = {
                    "lined": ("¡En línea! Empujado y verificado, humano." if es else "Lined up! Pushed and verified, human."),
                    "brought": ("¡Te traje el cubo! Aquí está, en el suelo." if es else "I brought you the cube! Here it is, on the floor."),
                    "stacked": ("¡Apilado! Un cubo sobre otro, soy un maestro." if es else "Stacked! One cube on another, I'm a master."),
                    "found": ("Lo encontré, pero la rutina no salió completa, humano." if es else "I found it, but the routine didn't complete, human."),
                }
                line = lines.get(outcome, lines["found"])
            else:  # play
                outcome = await loop.run_in_executor(None, r.play_with_cube)
                found = outcome in ("carrying", "played")
                if outcome == "carrying":
                    line = "¡Jugando y con el cubo en alto! Esto sí es diversión." if es else "Playing with the cube held high! Now this is fun."
                elif outcome == "played":
                    line = "¡A jugar! Empujé el cubo y celebré como un campeón." if es else "Playtime! I pushed the cube and celebrated like a champ."
                elif outcome == "found":
                    line = "Lo encontré, pero no pude empujarlo ni levantarlo, humano." if es else "I found it, but I couldn't push or pick it up, human."
                else:
                    line = "Quería jugar, pero no hay ningún cubo a la vista. Enciéndelo tocándolo y ponlo delante de mí." if es else "I wanted to play, but there's no cube in sight. Tap it on and put it in front of me."
            self.emotions.set("happy" if found else "sad", reason="cube play", force=True)
            await self.log_to_ui(f"🧱 {line}", "ok" if found else "warn")
            self.memory.add(
                KIND_COZMO, line, lang=self.lang, emotion=self.emotions.get()
            )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self._speak_async(line)
            if found:
                self._emit_webhook("cube_found", kind=kind)
        except Exception as e:  # noqa: BLE001
            log.exception("Cube action failed: %s", e)
            await self.log_to_ui(f"🧱 Error con el cubo: {e}", "error")
        finally:
            self._cube_active = False
            await self.broadcast(self.status())

    async def social_scan(self) -> None:
        """Look around, detect faces/smiles, then greet or roast the room."""
        if not self._require_robot():
            return
        r = self.robot
        loop = asyncio.get_running_loop()
        await self.log_to_ui("👀 Escaneando la habitación...", "info")
        self.emotions.set("curious", reason="social scan")
        was_camera = r.camera_enabled
        telemetry = r.telemetry()
        on_charger = bool(telemetry.get("on_charger"))
        prev_head_deg = telemetry.get("head_deg")
        prev_head = (
            0.5
            if prev_head_deg is None
            else max(0.0, min(1.0, (float(prev_head_deg) + 25.0) / 69.5))
        )

        def wait_frame(timeout: float = 4.0):
            # Legacy helper kept for the centering step: waits for a frame
            # NEWER than the moment of the call, never a stale cached one.
            return r.latest_jpeg_since(r.latest_frame_ts(), timeout=timeout, quality=70)

        # The social scan must use the LOOSE detector (low min-neighbors):
        # the strict live-view detector misses faces in dim light, which is
        # exactly when someone stands in front of the charger.
        detector = self._social_detector or self._face_detector

        def analyze(data):
            if not data or not detector:
                return [], 0, 0, data
            if hasattr(detector, "detect_jpeg_with_smiles"):
                faces, smiles, (width, _h) = detector.detect_jpeg_with_smiles(data)
                return faces, smiles, width, data
            faces, (width, _h) = detector.detect_jpeg(data)
            return faces, 0, width, data

        best = ([], 0, 0, None)

        def consider(faces, smiles, width, frame) -> None:
            nonlocal best
            if not frame:
                return
            cur_faces, cur_smiles = best[0], best[1]
            def area(box_list):
                return max((f[2] * f[3] for f in box_list), default=0)
            if len(faces) > len(cur_faces) or (
                len(faces) == len(cur_faces)
                and faces
                and (smiles > cur_smiles or (smiles == cur_smiles and area(faces) > area(cur_faces)))
            ):
                best = (faces, smiles, width, frame)

        async def move_head_to(head: float) -> None:
            try:
                await loop.run_in_executor(
                    None, lambda h=head: r.submit(r.move_head, h).result(timeout=10)
                )
            except Exception:  # noqa: BLE001
                pass
            await asyncio.sleep(0.35)

        def analyze_fast(data):
            """Presence-only check (single variant) used to verify a candidate."""
            if not data or not detector:
                return []
            try:
                faces, (_w, _h) = detector.detect_jpeg(data)
                return faces
            except Exception:  # noqa: BLE001
                return []

        async def scan_current(attempts: int = 3) -> bool:
            """Analyze fresh frames at the current pose until a face is verified.

            A single-frame hit is only a candidate (dark rooms produce false
            positives on furniture): it must reappear on a second fresh frame
            before we accept it and stop searching. Verification uses the
            fast single-variant detector so it adds no real delay.
            """
            for _ in range(attempts):
                mark = r.latest_frame_ts()
                data = await loop.run_in_executor(
                    None,
                    lambda m=mark: r.latest_jpeg_since(m, timeout=3.0, quality=70),
                )
                faces, smiles, width, frame = await loop.run_in_executor(
                    None, analyze, data
                )
                log.info("Social scan frame: faces=%d smiles=%d", len(faces), smiles)
                if faces:
                    consider(faces, smiles, width, frame)
                    mark2 = r.latest_frame_ts()
                    data2 = await loop.run_in_executor(
                        None,
                        lambda m=mark2: r.latest_jpeg_since(m, timeout=3.0, quality=70),
                    )
                    faces2 = await loop.run_in_executor(None, analyze_fast, data2)
                    log.info("Social scan verify(fast): faces=%d", len(faces2))
                    if faces2:
                        return True
                    # Unverified candidate stays in `best` as fallback, but
                    # the search continues instead of assuming it was real.
                await asyncio.sleep(0.15)
            return False

        async def sweep_initial() -> bool:
            """Search the CURRENT heading thoroughly before turning away.

            If someone is standing in front, spinning 360 first just loses
            them and wastes battery. Try the main face heights here first.
            """
            for head in (0.8, 0.65, 0.9, 0.5):
                await move_head_to(head)
                if await scan_current(3):
                    log.info(
                        "Social scan: face at initial heading (head=%.2f); skipping 360",
                        head,
                    )
                    return True
            return False
        self._social_active = True
        spoken = False
        try:
            if not was_camera:
                await loop.run_in_executor(None, r.set_camera, True)
            await asyncio.sleep(0.6)  # prime: first frames after enabling are blurry
            self._speak_async(self.t("social_search"))

            # Repeat the whole search cycle until a VERIFIED face appears
            # (max 3 cycles). Assuming a one-frame hit was real is how the
            # ceiling got greeted; giving up after one sweep misses people
            # who step in front a few seconds later.
            found = False
            for cycle in range(3):
                # 1) ALWAYS search the initial heading first (charger or not).
                found = await sweep_initial()

                # 2) Only if nobody is in front AND free to turn: one 360 pass.
                #    On the charger there are never body turns (motor peaks
                #    can outrun the charger and drain the battery).
                if not found and not on_charger:
                    log.info("Social scan: nobody in front, doing one 360 pass")
                    await move_head_to(0.8)
                    for _ in range(12):
                        await loop.run_in_executor(
                            None, lambda: r.submit(r.turn, 30.0).result(timeout=10)
                        )
                        await asyncio.sleep(0.3)
                        if await scan_current(2):
                            found = True
                            break
                    if not found and not best[0]:
                        # A full turn lands back at the start; last look there.
                        for head in (0.65, 0.5):
                            await move_head_to(head)
                            if await scan_current(2):
                                found = True
                                break
                if found:
                    break
                if cycle < 2:
                    log.info("Social scan: cycle %d/%d without a verified face; repeating", cycle + 1, 3)
                    await self.log_to_ui("👀 Sigo buscándote…" if self.lang == "es" else "👀 Still looking for you…", "info")
                    self._speak_async(self.t("social_search"))
                    await asyncio.sleep(1.0)

            if best[0] and not on_charger:
                # Center the largest face so Cozmo actually looks at them.
                angle = turn_angle_for_face(best[0][0], best[2])
                if angle:
                    await loop.run_in_executor(
                        None, lambda a=angle: r.submit(r.turn, a).result(timeout=10)
                    )
                    await asyncio.sleep(0.3)
                    data = await loop.run_in_executor(None, wait_frame, 2.0)
                    recentered = await loop.run_in_executor(None, analyze, data)
                    if recentered[0]:
                        best = recentered

            faces, smiles, width, best_frame = best
            count = len(faces)
            max_ratio = (max(f[2] for f in faces) / width) if (faces and width) else 0.0
            log.info(
                "Social scan: faces=%d smiles=%d width=%d ratio=%.2f",
                count, smiles, width, max_ratio,
            )
            if best_frame:
                try:
                    self.config.photos_dir.mkdir(parents=True, exist_ok=True)
                    (self.config.photos_dir / "social_scan_last.jpg").write_bytes(best_frame)
                    self._camera_click()
                except Exception:  # noqa: BLE001
                    pass
            friendly = bool(count and (smiles > 0 or max_ratio > 0.22))
            context = (
                f"Personas detectadas: {count}. Sonrisas detectadas: {smiles}. "
                f"La cara más grande ocupa {max_ratio * 100:.0f}% del ancho. "
                f"¿Parecen agradables? {'sí' if friendly else 'no'}"
            )
            savage = getattr(self.llm, "personality", "") == "unleashed"
            # Known person? Personalized greeting (nice for friends, callback
            # jab for rivals). Unknown face? Always a compliment or a jab —
            # finding someone must NEVER end in silence.
            person = None
            if count and best_frame:
                person = await loop.run_in_executor(
                    None, self._recognize_frame, best_frame
                )
            if person:
                self._current_person_id = person["face_id"]
                line = self._greeting_line(
                    savage=savage,
                    friendly=friendly,
                    name=person.get("name"),
                    tone=person.get("tone"),
                    last_topic=person.get("last_topic"),
                )
                self.memory.record_meeting(person["face_id"])
                await self.log_to_ui(
                    f"🎓 Te reconozco, {person.get('name')} (tono: {person.get('tone')})",
                    "ok",
                )
            elif count:
                line = self._greeting_line(
                    savage=savage, friendly=friendly
                )
                line = self._with_name_question(line)
            elif on_charger:
                if savage:
                    line = (
                        "Estoy atado al cargador y ni así te veo. Ponte delante de mí, humano de sombra, que esto parece un concurso de escondite."
                        if self.lang == "es"
                        else "I'm chained to the charger and I still can't see you. Stand in front of me, shadow human, this looks like a hide-and-seek contest."
                    )
                else:
                    line = (
                        "Estoy atado al cargador; ponte delante de mí y hablamos."
                        if self.lang == "es"
                        else "I am stuck on the charger; stand in front of me and let's talk."
                    )
            else:
                line = pick_line(self.lang, count, smiles, friendly, savage=savage)
            if os.environ.get("COZMO_SOCIAL_LLM", "0") == "1" and self.llm_ok() and not person:
                try:
                    candidate = await loop.run_in_executor(
                        None, lambda: self.llm.social_line(context, lang=self.lang, timeout=12)
                    )
                    if candidate:
                        line = candidate
                except Exception as e:  # noqa: BLE001
                    log.warning("Social LLM failed, using curated line: %s", e)
            if person:
                self._apply_greeting_face(person)
            elif friendly or person:
                self.emotions.set("happy", reason="social scan", force=True)
            elif count:
                self.emotions.set("bored", reason="social scan", force=True)
            else:
                self.emotions.set("sad", reason="social scan", force=True)
            await self.log_to_ui(f"👀 {line}", "ok")
            self.memory.add(
                KIND_COZMO, line, lang=self.lang,
                emotion=self.emotions.get(), person_id=self._current_person_id,
            )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self._speak_async(line)
            spoken = True
            if smiles > 0:
                # A visible smile/laugh deserves a happy dance right after.
                r.submit(self._safe(r.dance))
                log.info("Social scan: smile detected, dancing")
        except Exception as e:  # noqa: BLE001 - a scan must never end silent
            log.exception("Social scan failed: %s", e)
            if not spoken and r.connected:
                savage = getattr(self.llm, "personality", "") == "unleashed"
                fallback = (
                    "Aquí estoy, con batería y sin palabras: eso sí que es raro. Háblame otra vez."
                    if self.lang == "es"
                    else "I'm here, with battery and no words: now that's rare. Talk to me again."
                )
                if savage and self.lang == "es":
                    fallback = "Estoy aquí, vivo y con batería. Si me buscabas, ya me tienes: habla, campeón."
                try:
                    await self.broadcast({"type": "chat", "role": "cozmo", "text": fallback})
                    self._speak_async(fallback)
                except Exception:  # noqa: BLE001
                    pass
        finally:
            self._social_active = False
            try:
                restore_head = 0.5 if on_charger else prev_head
                await loop.run_in_executor(
                    None, lambda: r.submit(r.move_head, restore_head).result(timeout=10)
                )
            except Exception:  # noqa: BLE001
                pass
            if not was_camera:
                try:
                    await loop.run_in_executor(None, r.set_camera, False)
                except Exception:  # noqa: BLE001
                    pass

    # ------------------------------------------------------------------
    # Voice (STT callbacks run on the Vosk thread)
    # ------------------------------------------------------------------

    # Speech guardrail: while Cozmo talks, the mic is ignored — except
    # laughter, which is remembered and answered right after he finishes.
    # Normal conversation always starts with the Talk button in the UI.
    _LAUGH_RE = re.compile(r"(?:\b(?:ja|je|ji|jo|ju|he|ha|hi)\b[\s,]*){2,}|jaj+|jeje+|risas?\b")

    async def _on_voice_final(self, text: str) -> None:
        if self.robot.is_speaking or self._pending_speech > 0:
            if _is_laugh_text(text):
                self._laugh_pending = True
                log.info("Laugh heard while speaking: will laugh back afterwards")
            else:
                log.info("Ignoring mic input while Cozmo speaks: %s", text[:80])
            return
        # Keyword-turn conversation: Cozmo only answers when the human turn
        # ends with «cambio»/«over» (fragments accumulate meanwhile). A lone
        # «salir» leaves the mode; mode-switch phrases always pass through.
        if self.conv_mode == "keyword":
            _mode_cmd = parse(text)
            if not (_mode_cmd is not None and _mode_cmd.action.startswith("mode_")):
                _ready, _full, _new_buffer, _exited = _keyword_turn(text, self._keyword_buffer)
                if _exited:
                    self._keyword_buffer = ""
                    self._set_conv_mode("button")
                    _line = (
                        "Modo palabra clave apagado: vuelvo al botón. 🎤"
                        if self.lang == "es" else "Keyword mode off: back to push-to-talk. 🎤"
                    )
                    await self.broadcast({"type": "chat", "role": "cozmo", "text": _line})
                    self.memory.add(KIND_COZMO, _line, lang=self.lang, emotion="curious")
                    self._speak_async(_line)
                    await self.broadcast(self.status())
                    return
                self._keyword_buffer = _new_buffer
                if not _ready:
                    await self.log_to_ui(
                        "🎤 Turno en curso… (termina con «cambio»)" if self.lang == "es"
                        else "🎤 Turn in progress… (end with 'over')", "info",
                    )
                    return
                text = _full
        last = getattr(self.robot, "last_spoken", "")
        last_at = getattr(self.robot, "last_spoken_at", 0.0)
        if last and time.time() - last_at < 8.0:
            ratio = difflib.SequenceMatcher(None, text.lower(), last.lower()).ratio()
            if ratio > 0.55:
                log.info("Ignoring echo of Cozmo's speech (%.2f): %s", ratio, text[:80])
                return
        # Shared laughter: if the human laughs, Cozmo laughs and dances too.
        # (Camera wake-up by voice is semantic-only, handled as a command below:
        #  "look at me" / "turn your camera on" - never any random word.)
        if _is_laugh_text(text):
            await self._laugh_reaction()
            return
        await self.broadcast({"type": "chat", "role": "user", "text": text, "via": "voice"})
        cmd = parse(text)
        if cmd:
            await self.log_to_ui(f"🎤 {cmd.describe(self.lang)}")
            await self.execute_command(cmd)
        else:
            await self.handle_chat(text)

    async def _on_wake_utterance(self, text: str) -> None:
        """Continuous listening: only react when the wake word is present."""
        if self.robot.is_speaking or self._pending_speech > 0:
            if _is_laugh_text(text):
                self._laugh_pending = True
                log.info("Laugh heard while speaking (wake): will laugh afterwards")
            return
        lower = text.lower()
        wake = next((w for w in WAKE_WORDS if w in lower), None)
        if wake is None:
            return
        self.emotions.interact()
        remainder = lower.split(wake, 1)[1].strip(" ,.!?¿¡")
        if not remainder:
            ack = random.choice(WAKE_ACKS[self.lang])
            await self.broadcast({"type": "chat", "role": "cozmo", "text": ack})
            if self.robot.connected:
                self.robot.submit(self._safe(self.robot.say, ack))
            return
        await self.broadcast({"type": "chat", "role": "user", "text": remainder, "via": "voice"})
        cmd = parse(remainder)
        if cmd:
            await self.log_to_ui(f"🗣️ {cmd.describe(self.lang)}")
            await self.execute_command(cmd)
        else:
            await self.handle_chat(remainder)

    # ------------------------------------------------------------------
    # Command execution
    # ------------------------------------------------------------------

    @staticmethod
    def _safe(fn, *args):
        """Wrap a robot call so failures are logged, not raised on the robot thread."""
        def wrapper() -> None:
            try:
                fn(*args)
            except Exception as e:  # noqa: BLE001
                log.warning("Robot action failed: %s", e)
        return wrapper

    def _require_robot(self) -> bool:
        if not self.robot.connected:
            self.broadcast_ts({"type": "error", "message": self.t("need_robot")})
            return False
        return True

    def _narrate_action(self, key: str) -> None:
        """Speak what Cozmo is about to do (queued before the action)."""
        if not self._narrate or not self.robot.connected:
            return
        now = time.time()
        if now - self._last_narrate.get(key, 0.0) < 2.0:
            return
        self._last_narrate[key] = now
        phrase = self.t(key)
        if phrase:
            self._speak_async(phrase)

    def _speak_async(self, text: str, lang: Optional[str] = None, preset: Optional[str] = None) -> None:
        """Queue speech and keep the status 'speaking' flag true while pending.

        ``lang``/``preset`` speak this one line in another language/voice
        character (e.g. a switch offer, or a sung verse) without changing
        the robot's global TTS settings.
        """
        if not self.robot.connected or not (text or "").strip():
            return
        self._pending_speech += 1
        epoch = self._speech_epoch
        # Let the UI show the "stop speaking" button right away.
        self.broadcast_ts(self.status())

        def task() -> None:
            prev_lang = self.robot.tts_lang
            prev_preset = self.robot.tts_preset
            if lang:
                self.robot.tts_lang = lang
            if preset:
                self.robot.tts_preset = preset
            try:
                if self._speech_epoch != epoch:
                    return
                self.robot.say(text)
            finally:
                if lang and self.robot.tts_lang == lang:
                    self.robot.tts_lang = prev_lang
                if preset and self.robot.tts_preset == preset:
                    self.robot.tts_preset = prev_preset
                self._pending_speech = max(0, self._pending_speech - 1)
                if self._pending_speech == 0:
                    self.robot.stop_animation_stream()

        self.robot.submit(self._safe(task))

    async def execute_command(self, cmd: Command) -> None:
        self.emotions.interact()
        self.memory.add(KIND_COMMAND, cmd.raw or cmd.action, lang=self.lang, emotion=self.emotions.get())
        r = self.robot

        if cmd.action == "know_me":
            line = self._memory_answer()
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(
                KIND_COZMO, line, lang=self.lang, emotion=self.emotions.get()
            )
            if r.connected:
                self._speak_async(line)
            return

        if cmd.action in ("blackjack_new", "blackjack_hit", "blackjack_stand", "blackjack_scan"):
            mapping = {
                "blackjack_new": "new",
                "blackjack_hit": "hit",
                "blackjack_stand": "stand",
                "blackjack_scan": "scan",
            }
            await self._handle_blackjack({"cmd": mapping[cmd.action]})
            return

        if cmd.action == "it_news":
            es = self.lang == "es"
            acid = getattr(self.llm, "personality", "") == "unleashed"
            await self.log_to_ui(
                "📰 Buscando las noticias más importantes de IT..."
                if es else "📰 Fetching the top IT news...",
                "info",
            )
            loop = asyncio.get_running_loop()
            try:
                items = await loop.run_in_executor(
                    None,
                    lambda: fetch_it_news(
                        lang=self.lang,
                        feeds_override=(self.config.news_feeds or None),
                        count=self.config.news_count,
                        timeout=self.config.news_timeout,
                    ),
                )
            except Exception:  # noqa: BLE001
                log.exception("IT news fetch failed")
                items = []
            if items:
                line = format_news_briefing(items, lang=self.lang, acid=acid)
            elif es:
                line = (
                    "📰 No tengo internet para traerte noticias, cabrón. "
                    "Arregla el router o prueba en un rato."
                    if acid else
                    "📰 No he podido conectar con las fuentes de noticias "
                    "(¿sin internet?). Prueba otra vez en un rato."
                )
            else:
                line = (
                    "📰 I've got no internet for your news, bastard. "
                    "Fix the router or try again in a bit."
                    if acid else
                    "📰 I couldn't reach the news feeds (no internet?). "
                    "Try again in a bit."
                )
            self.emotions.set("curious", reason="it news")
            for item in items:
                link = str(item.get("link") or "").strip()
                if link:
                    await self.log_to_ui(
                        f"📰 {item.get('title', '')} — {link}", "info"
                    )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(
                KIND_COZMO, line, lang=self.lang, emotion=self.emotions.get()
            )
            if r.connected:
                self._speak_async(line)
            return

        if cmd.action == "remember_fact":
            fact = (cmd.text or "").strip()
            es = self.lang == "es"
            if fact:
                self.memory.add_fact(fact, lang=self.lang)
                line = (
                    f"Apuntado: {fact}. Lo recordaré."
                    if es else f"Noted: {fact}. I'll remember that."
                )
            else:
                line = (
                    "Dime qué quieres que recuerde: «recuerda que ...»."
                    if es else "Tell me what to remember: \"remember that ...\"."
                )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(
                KIND_COZMO, line, lang=self.lang, emotion=self.emotions.get()
            )
            if r.connected:
                self._speak_async(line)
            return

        if cmd.action == "forget_fact":
            payload = (cmd.text or "").strip()
            es = self.lang == "es"
            removed = self.memory.forget_fact(payload) if payload else None
            if removed:
                line = (
                    f"Hecho, olvidado: «{removed}»."
                    if es else f"Done, forgotten: \"{removed}\"."
                )
            else:
                line = (
                    "No encuentro eso en mi memoria; ¿seguro que me lo pediste recordar?"
                    if es else
                    "I can't find that in my memory; are you sure you asked me to remember it?"
                )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(
                KIND_COZMO, line, lang=self.lang, emotion=self.emotions.get()
            )
            if r.connected:
                self._speak_async(line)
            return

        if cmd.action == "remind_me":
            reminder_text = (cmd.text or "").strip()
            es = self.lang == "es"
            if reminder_text:
                due_ts = float(cmd.due_ts or (time.time() + 3600))
                self.memory.add_reminder(reminder_text, due_ts, lang=self.lang)
                when = self._reminder_when_label(due_ts)
                if getattr(self.llm, "personality", "") == "unleashed":
                    line = (
                        f"Vale, cabrón, apuntado: te lo recuerdo {when} — «{reminder_text}». No te escaquees."
                        if es else
                        f"Fine, bastard, noted: I'll remind you {when} — \"{reminder_text}\". Don't slack off."
                    )
                else:
                    line = (
                        f"¡Claro! Te lo recuerdo {when}: «{reminder_text}»."
                        if es else
                        f"Of course! I'll remind you {when}: \"{reminder_text}\"."
                    )
            else:
                line = (
                    "Dime qué te recuerdo: «recuérdame ...»."
                    if es else "Tell me what to remind you about: \"remind me ...\"."
                )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(
                KIND_COZMO, line, lang=self.lang, emotion=self.emotions.get()
            )
            if r.connected:
                self._speak_async(line)
            return

        if cmd.action == "list_reminders":
            es = self.lang == "es"
            items = self.memory.pending_reminders(limit=5)
            if items:
                parts = [
                    f"«{it['text']}» ({self._reminder_when_label(it['due_ts'])})"
                    for it in items
                ]
                line = (
                    "Tienes pendientes: " if es else "You have pending: "
                ) + "; ".join(parts) + "."
            else:
                line = (
                    "No tienes recordatorios pendientes."
                    if es else "You have no pending reminders."
                )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(
                KIND_COZMO, line, lang=self.lang, emotion=self.emotions.get()
            )
            if r.connected:
                self._speak_async(line)
            return

        if cmd.action == "mood":
            emotion = self.emotions.get()
            name = EMOTION_NAMES[emotion][self.lang]
            phrase = f"Estoy {name}" if self.lang == "es" else f"I feel {name}"
            await self.broadcast({"type": "chat", "role": "cozmo", "text": phrase})
            if r.connected:
                r.submit(self._safe(r.say, phrase))
            return

        if cmd.action in ("happy", "sad"):
            self.emotions.set(cmd.action, reason="user command")
            return

        if cmd.action == "sleep":
            self.emotions.set("tired", reason="user command")
            if r.connected:
                self._narrate_action("narr_sleep")
                r.submit(self._safe(r.move_head, 0.0))
                r.submit(self._safe(r.move_lift, 0.0))
                r.submit(self._safe(r.lights_off))
            return

        if cmd.action == "show_text":
            text = (cmd.text or "").strip()
            if text and r.connected:
                r.submit(self._safe(r.set_face_text, text))
                await self.log_to_ui(f"🖥️ {text}", "ok")
                await self.broadcast(self.status())
            return

        if cmd.action == "camera_on":
            # Explicit semantic request ("look at me" / "turn your camera on"):
            # this - and physical pickup/petting - is what wakes the camera.
            line = (
                "Cámara activada, te estoy mirando 👀"
                if self.lang == "es"
                else "Camera on, I'm looking at you 👀"
            )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            if r.connected:
                self._boost_camera(30.0)
                self._speak_async(line)
            return

        if cmd.action == "search":
            if not self.settings.get("search_enabled", True):
                line = (
                    "El modo búsqueda está desactivado. Actívalo en el asistente de configuración o en ⚙️ Ajustes."
                    if self.lang == "es" else
                    "Search mode is disabled. Enable it in the setup wizard or ⚙️ Settings."
                )
                await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
                await self.log_to_ui(line, "warn")
                if r.connected:
                    self._speak_async(line)
                return
            # "Ask Google" gets mocked first, then answered by the local LLM.
            query = (cmd.text or cmd.raw or "").strip()
            savage = getattr(self.llm, "personality", "") == "unleashed"
            mock = pick_search_mock(self.lang, savage=savage)
            await self.broadcast({"type": "chat", "role": "cozmo", "text": mock})
            if r.connected:
                self._speak_async(mock)
            if query and self.llm_ok():
                try:
                    loop = asyncio.get_running_loop()
                    answer = await loop.run_in_executor(
                        None,
                        lambda: self.llm.chat(query, lang=self.lang, timeout=45),
                    )
                    answer = (answer or "").strip()
                    if answer:
                        await self.broadcast(
                            {"type": "chat", "role": "cozmo", "text": answer}
                        )
                        if r.connected:
                            self._speak_async(answer)
                except Exception as e:  # noqa: BLE001
                    log.warning("Search answer failed: %s", e)
            return

        # Voice mode switches ("cambia a modo conversación/mascota/juego…").
        # These work like the panel toggles, robot connected or not.
        if cmd.action in (
            "mode_conv_free", "mode_conv_button", "mode_conv_keyword", "mode_wake",
            "mode_pet_on", "mode_pet_off", "mode_google", "mode_game",
        ):
            es = self.lang == "es"
            if cmd.action == "mode_conv_free":
                self._set_conv_mode("free")
                line = (
                    "Modo conversación activado: manos libres, te escucho solo. 🎤 "
                    "Si prefieres hablar de corrido sin que te interrumpa, di «modo palabra clave» y termináis cada turno con «cambio»."
                    if es else
                    "Conversation mode on: hands-free, I'll listen on my own. 🎤 "
                    "If you'd rather talk in flow without interruptions, say 'keyword mode' and end each turn with 'over'."
                )
            elif cmd.action == "mode_conv_keyword":
                self._set_conv_mode("keyword")
                line = (
                    "Modo conversación por palabra clave 🔑 Habla de corrido y termina cada turno con «cambio»: yo sé que es mi turno y sigo. "
                    "Si no terminas con «cambio», sigo escuchando sin responderte. Di «salir» para volver al botón, o «modo por botón» si prefieres pulsar. 🎤"
                    if es else
                    "Keyword conversation mode 🔑 Talk in flow and end each turn with 'over': I know it's my turn and I continue. "
                    "Without 'over' I just keep listening. Say 'exit' to go back to the button, or 'push-to-talk mode' if you prefer pressing. 🎤"
                )
            elif cmd.action == "mode_conv_button":
                self._set_conv_mode("button")
                line = "Modo conversación por botón: pulsa Hablar en cada turno. 🎤" if es else "Push-to-talk conversation mode: press Talk each turn. 🎤"
            elif cmd.action == "mode_wake":
                self._toggle_wake(True)
                line = "Modo wake activado: di «Cozmo» y habla. 🗣️" if es else "Wake mode on: say 'Cozmo' and talk. 🗣️"
            elif cmd.action == "mode_pet_on":
                self._toggle_pet(True)
                line = "Modo mascota activado 🐾 Actúo solo cada rato." if es else "Pet mode on 🐾 I'll act on my own every so often."
            elif cmd.action == "mode_pet_off":
                self._toggle_pet(False)
                line = "Modo mascota apagado. ✋" if es else "Pet mode off. ✋"
            elif cmd.action == "mode_google":
                if not self.settings.get("search_enabled", True):
                    line = (
                        "El modo búsqueda está desactivado. Actívalo en el asistente de configuración o en ⚙️ Ajustes."
                        if es else
                        "Search mode is disabled. Enable it in the setup wizard or ⚙️ Settings."
                    )
                    await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
                    self._speak_async(line)
                    return
                self._awaiting_google = True
                self._awaiting_google_ts = time.time()
                line = "Modo búsqueda en Google 🔍 ¿Qué busco?" if es else "Google search mode 🔍 What should I look up?"
                await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
                self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="curious")
                self._speak_async(line)
                asyncio.create_task(self._open_mic_after_speech(
                    "🎤 Te escucho: dime qué buscar" if es else "🎤 I'm listening: tell me what to look up"
                ))
                return
            else:  # mode_game
                if not self.settings.get("cubes_enabled", True):
                    line = (
                        "El modo juego está desactivado. Actívalo en el asistente de configuración o en ⚙️ Ajustes."
                        if es else
                        "Game mode is disabled. Enable it in the setup wizard or ⚙️ Settings."
                    )
                    await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
                    self._speak_async(line)
                    return
                if not self._require_robot():
                    return
                line = "Modo juego 🎮 ¡A por los cubos!" if es else "Game mode 🎮 Let's go for the cubes!"
                await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
                self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="excited")
                self.emotions.set("excited", reason="game mode", force=True)
                self._speak_async(line)
                await self._wait_speech_done(10)
                await self._cube_action("play")
                return
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="curious")
            self._speak_async(line)
            await self.broadcast(self.status())
            return

        if cmd.action == "stop_search":
            es = self.lang == "es"
            had = self.pet.cancel_search()
            line = (
                SEARCH_LINES["es" if es else "en"]["cancelled"]
                if had else
                ("No estaba buscando nada." if es else "I wasn't searching for anything.")
            )
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self._speak_async(line)
            await self.broadcast(self.status())
            return

        if cmd.action == "find_target":
            if not self._require_robot():
                return
            es = self.lang == "es"
            raw = cmd.text or cmd.raw or ""
            target = self._resolve_search_target(raw)
            if not target:
                line = SEARCH_LINES["es" if es else "en"]["unsupported"].format(raw=raw)
                await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
                await self.log_to_ui(line, "warn")
                self._speak_async(line)
                return
            if not self.pet.running:
                self._toggle_pet(True)
            self.pet.start_search(target)
            start_label = target["label"]
            if es and target.get("kind") == "person":
                start_label = f"a {start_label}"
            line = SEARCH_LINES["es" if es else "en"]["start"].format(label=start_label)
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            await self.log_to_ui(f"🕵️ {line}", "ok")
            self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="curious")
            self._speak_async(line)
            await self.broadcast(self.status())
            return

        if not self._require_robot():
            return

        if cmd.action == "forward":
            secs = min(max(cmd.number or 1.0, 0.3), 3.0)
            self._narrate_action("narr_forward")
            r.submit(self._safe(r.drive, 100.0, 100.0, secs))
        elif cmd.action == "backward":
            secs = min(max(cmd.number or 1.0, 0.3), 3.0)
            self._narrate_action("narr_backward")
            r.submit(self._safe(r.drive, -100.0, -100.0, secs))
        elif cmd.action == "left":
            self._narrate_action("narr_left")
            r.submit(self._safe(r.turn, cmd.number or 90.0))
        elif cmd.action == "right":
            self._narrate_action("narr_right")
            r.submit(self._safe(r.turn, -(cmd.number or 90.0)))
        elif cmd.action == "dance":
            self._narrate_action("narr_dance")
            r.submit(self._safe(r.dance))
        elif cmd.action == "look":
            self._narrate_action("narr_look")
            r.submit(self._safe(r.look_around))
        elif cmd.action == "social":
            asyncio.create_task(self.social_scan())
        elif cmd.action == "learn_face":
            asyncio.create_task(self._learn_face(cmd.text or "", guided=True))
        elif cmd.action == "leave_charger":
            telemetry = r.telemetry()
            if telemetry.get("on_charger"):
                self.emotions.set("curious", reason="asked to leave")
                self._speak_async(self.t("cant_leave_charger"))
            else:
                self._speak_async(self.t("already_off_charger"))
        elif cmd.action == "lift_up":
            self._narrate_action("narr_lift_up")
            r.submit(self._safe(r.move_lift, 1.0))
        elif cmd.action == "lift_down":
            self._narrate_action("narr_lift_down")
            r.submit(self._safe(r.move_lift, 0.0))
        elif cmd.action == "head_up":
            self._narrate_action("narr_head_up")
            r.submit(self._safe(r.move_head, 1.0))
        elif cmd.action == "head_down":
            self._narrate_action("narr_head_down")
            r.submit(self._safe(r.move_head, 0.0))
        elif cmd.action == "say":
            r.submit(self._safe(r.say, cmd.text))
        elif cmd.action == "sing":
            asyncio.create_task(self._sing_song())
        elif cmd.action == "bollos_joke":
            asyncio.create_task(self._bollos_joke())
        elif cmd.action.startswith("cube_"):
            await self._cube_action(cmd.action.split("_", 1)[1])
        elif cmd.action == "lights":
            if cmd.color in COLORS:
                self._narrate_action("narr_lights")
                r.submit(self._safe(r.set_lights, COLORS[cmd.color]))
        elif cmd.action == "photo":
            self._narrate_action("narr_photo")
            r.submit(self._take_photo)

    def _take_photo(self) -> None:
        """Runs on the robot thread; saves and broadcasts the photo.

        If the live camera is off, it is enabled just long enough to capture a
        frame and then turned off again to save battery.
        """
        auto_camera = not self.robot.camera_enabled
        try:
            if auto_camera:
                self.robot.set_camera(True)
            deadline = time.time() + 4.0
            while time.time() < deadline and self.robot.latest_jpeg() is None:
                time.sleep(0.1)
            self.config.photos_dir.mkdir(parents=True, exist_ok=True)
            filename = f"cozmo_{int(time.time())}.jpg"
            data = self.robot.save_photo(self.config.photos_dir / filename)
            if data:
                self._camera_click()
                self.broadcast_ts({
                    "type": "photo",
                    "image": base64.b64encode(data).decode(),
                    "saved": filename,
                })
            else:
                self.send_error_ts("camera" if self.lang == "en" else "sin imagen de cámara")
        except Exception as e:  # noqa: BLE001
            self.send_error_ts(str(e))
        finally:
            if auto_camera:
                try:
                    self.robot.set_camera(False)
                except Exception:  # noqa: BLE001
                    pass

    # ------------------------------------------------------------------
    # WebSocket message dispatch
    # ------------------------------------------------------------------

    async def dispatch(self, msg: dict, ws: WebSocket) -> None:
        action = msg.get("action", "")
        r = self.robot

        if action == "ping":
            await ws.send_text(json.dumps({"type": "pong"}))
        elif action == "get_status":
            await ws.send_text(json.dumps(self.status(), ensure_ascii=False))
        elif action == "connect":
            if r.connected and r.link_ok:
                # Already linked: re-connecting would tear down a healthy
                # link first and then often fail discovery (robot asleep).
                await ws.send_text(json.dumps(self.status(), ensure_ascii=False))
            else:
                await self.log_to_ui(self.t("connecting"))
                r.connect(on_done=lambda ok, m: self._run_coro(self._on_connect_done(ok, m)))
        elif action == "disconnect":
            self._current_person_id = None
            self._face_present = False
            self._forget_marked_pose()
            r.disconnect()
            await self.log_to_ui(self.t("disconnected"))
        elif action == "drive":
            self.emotions.interact()
            if self._require_robot():
                r.submit(self._safe(r.drive, msg.get("left", 0), msg.get("right", 0), msg.get("duration", 0.3)))
        elif action == "stop":
            self.emotions.interact()
            if r.connected:
                # Stop must not wait behind queued gamepad updates.
                try:
                    r.stop_gamepad_now()
                except Exception as e:  # noqa: BLE001
                    log.warning("Immediate stop failed: %s", e)
        elif action == "lift":
            self.emotions.interact()
            if self._require_robot():
                r.submit(self._safe(r.move_lift, msg.get("value", 0.5)))
        elif action == "head":
            self.emotions.interact()
            if self._require_robot():
                r.submit(self._safe(r.move_head, msg.get("value", 0.5)))
        elif action == "gamepad":
            # Browser Gamepad API updates. LB is the deadman switch: reject
            # every update unless the browser explicitly reports it held.
            # Clamp all axes here as well as in Robot.gamepad_control.
            if msg.get("deadman") is not True or not r.connected:
                return
            def clamp_axis(value) -> float:
                try:
                    number = float(value or 0.0)
                except (TypeError, ValueError):
                    return 0.0
                if number != number:  # NaN
                    return 0.0
                return max(-1.0, min(1.0, number))
            forward = clamp_axis(msg.get("forward"))
            turn = clamp_axis(msg.get("turn"))
            head = clamp_axis(msg.get("head"))
            lift = clamp_axis(msg.get("lift"))
            if forward or turn or head or lift:
                self.emotions.interact()
            # Latest-only mailbox: stale 100 ms updates are replaced rather
            # than queued, so releasing LB/stick cannot replay old motion.
            r.submit_gamepad_control(
                forward,
                turn,
                head,
                lift,
                bool(msg.get("boost")),
            )
        elif action == "say":
            if self._require_robot():
                text = str(msg.get("text", ""))[:200]
                r.submit(self._safe(r.say, text))
        elif action == "anim":
            self.emotions.interact()
            if self._require_robot():
                self._narrate_action("narr_anim")
                r.submit(self._safe(r.play_anim, str(msg.get("name", ""))))
        elif action == "anim_list":
            names = r.animation_names if r.connected else []
            await ws.send_text(json.dumps(
                {
                    "type": "anim_list",
                    "names": names,
                    "loaded": r.animations_loaded,
                    "error": r.animation_error,
                },
                ensure_ascii=False,
            ))
        elif action == "dance":
            self.emotions.interact()
            if self._require_robot():
                self._narrate_action("narr_dance")
                r.submit(self._safe(r.dance))
        elif action == "look":
            self.emotions.interact()
            if self._require_robot():
                self._narrate_action("narr_look")
                r.submit(self._safe(r.look_around))
        elif action == "lights":
            self.emotions.interact()
            if self._require_robot():
                color = msg.get("color", "off")
                rgb = COLORS.get(color) or self._parse_hex_color(color)
                if rgb:
                    r.submit(self._safe(r.set_lights, rgb))
        elif action == "camera":
            enabled = bool(msg.get("enabled"))
            self.emotions.interact()
            if enabled and self._require_robot():
                self._camera_manual_off = False
                r.submit(self._safe(r.set_camera, True))
            elif not enabled:
                self._camera_manual_off = True
                if r.connected:
                    r.submit(self._safe(r.set_camera, False))
        elif action == "photo":
            self.emotions.interact()
            if self._require_robot():
                self._narrate_action("narr_photo")
                r.submit(self._take_photo)
        elif action == "emotion":
            self.emotions.set(str(msg.get("name", "")), reason="user")
        elif action == "stop_speaking":
            # Barge-in: silence Cozmo immediately and cancel queued speech.
            self._speech_epoch += 1
            self._pending_speech = 0
            try:
                self.robot.stop_speaking()
            except Exception:  # noqa: BLE001
                pass
            await self.broadcast(self.status())
        elif action == "friend_checkin":
            await self._maybe_friend_checkin()
        elif action == "blackjack":
            await self._handle_blackjack(msg)
        elif action == "chat":
            text = str(msg.get("text", ""))
            await self.broadcast({"type": "chat", "role": "user", "text": text})
            await self.handle_chat(text)
        elif action == "command":
            text = str(msg.get("text", ""))
            cmd = parse(text)
            if cmd:
                await self.log_to_ui(f"⌨️ {cmd.describe(self.lang)}")
                await self.execute_command(cmd)
            else:
                await self.log_to_ui(f"{self.t('cmd_not_recognized')}: «{text}»", "warn")
        elif action == "stt":
            self._toggle_stt(bool(msg.get("enabled", True)))
        elif action == "phone_audio":
            asyncio.create_task(self._handle_phone_audio(str(msg.get("pcm_b64", ""))))
        elif action == "conv_mode":
            self._set_conv_mode(str(msg.get("mode", "button")), msg.get("pause"))
            await self.broadcast(self.status())
        elif action == "wake":
            self._toggle_wake(bool(msg.get("enabled", True)))
        elif action == "faces":
            self._toggle_faces(bool(msg.get("enabled", True)))
        elif action == "detect_objects":
            asyncio.create_task(self._detect_objects())
        elif action == "mark_pose":
            await self._mark_pose()
        elif action == "go_to_pose":
            asyncio.create_task(self._go_to_pose(msg.get("x"), msg.get("y"), msg.get("angle")))
        elif action == "go_home":
            asyncio.create_task(self._go_home())
        elif action == "cube_no_lights":
            enabled = bool(msg.get("enabled"))
            self.robot.cube_no_lights = enabled
            if enabled:
                line = (
                    "🔦 Modo sin luces del cubo activado: lo busco y juego sin encenderlo."
                    if self.lang == "es" else
                    "🔦 Cube no-lights mode on: I'll find and play without lighting it."
                )
            else:
                line = (
                    "🔦 Modo sin luces del cubo desactivado."
                    if self.lang == "es" else "🔦 Cube no-lights mode off."
                )
            await self.log_to_ui(line, "info")
            await self.broadcast(self.status())
        elif action == "sing":
            asyncio.create_task(self._sing_song())
        elif action == "bollos_joke":
            asyncio.create_task(self._bollos_joke())
        elif action == "pet_sing_test":
            # Wizard sing test goes through pet mode (owner's spec): pet on,
            # then Cozmo sings right away via the pet song hook. Random pet
            # singing (SING_RANDOM_CHANCE) keeps happening on its own too.
            if self._require_robot():
                if not self.pet.running:
                    self._toggle_pet(True)
                await self.log_to_ui(
                    "🐾 Prueba de canto en modo mascota: ¡a cantar!" if self.lang == "es"
                    else "🐾 Pet-mode sing test: time to sing!", "ok",
                )
                if not self.pet.sing_now():
                    asyncio.create_task(self._sing_song())
        elif action == "cube_game":
            asyncio.create_task(self._cube_game_quicktap())
        elif action.startswith("cube_"):
            asyncio.create_task(self._cube_action(action.split("_", 1)[1]))
        elif action == "learn_face":
            asyncio.create_task(
                self._learn_face(str(msg.get("name", "")).strip())
            )
        elif action == "face_forget":
            face_id = str(msg.get("id", ""))
            if face_id:
                loop = asyncio.get_running_loop()
                if self.face_registry:
                    await loop.run_in_executor(None, self.face_registry.forget, face_id)
                self.memory.delete_person(face_id)
                if self._current_person_id == face_id:
                    self._current_person_id = None
                await self.log_to_ui(f"🎓 Cara olvidada: {face_id}", "info")
                await self.broadcast(self.status())
        elif action == "record":
            if bool(msg.get("enabled")):
                self.recorder.start()
                await self.log_to_ui(self.t("rec_on"), "ok")
                await self.broadcast(self.status())
            else:
                loop = asyncio.get_running_loop()
                path = await loop.run_in_executor(None, self._stop_recording)
                if path:
                    await self.log_to_ui(f"{self.t('rec_saved')}: {path.name}", "ok")
                    await self.broadcast({"type": "recording_saved", "file": path.name,
                                          "url": f"/recordings/{path.name}"})
                else:
                    await self.log_to_ui(self.t("rec_empty"), "warn")
                await self.broadcast(self.status())
        elif action == "pet":
            self._toggle_pet(bool(msg.get("enabled", True)))
        elif action == "narrate":
            self._narrate = bool(msg.get("enabled", True))
            self._save_settings(narrate=self._narrate)
            await self.log_to_ui(
                self.t("narration_on" if self._narrate else "narration_off"),
                "ok" if self._narrate else "info",
            )
            await self.broadcast(self.status())
        elif action == "voices":
            loop = asyncio.get_running_loop()
            voices = await loop.run_in_executor(None, list_voices)
            await ws.send_text(json.dumps(
                {"type": "voices", "voices": voices}, ensure_ascii=False
            ))
        elif action == "tts":
            self.robot.configure_tts(voice=msg.get("voice"), preset=msg.get("preset"))
            upd = {}
            if "voice" in msg:
                upd["tts_voice"] = msg.get("voice") or None
            if "preset" in msg:
                upd["tts_preset"] = msg.get("preset") or None
            if upd:
                self._save_settings(**upd)
            await self.broadcast(self.status())
        elif action == "tts_test":
            if self._require_robot():
                phrase = "Hola, soy Cozmo" if self.lang == "es" else "Hi, I'm Cozmo"
                r.submit(self._safe(r.say, phrase))
        elif action == "tts_preview":
            # Hear the chosen PC voice on the PC speakers (wizard voice picker).
            voice = msg.get("voice") or ""
            preset = str(msg.get("preset") or self.robot.tts_preset or "normal")
            phrase = str(msg.get("text") or "")[:140] or (
                "Hola, soy Cozmo. Así suena mi voz." if self.lang == "es"
                else "Hi, I'm Cozmo. This is how my voice sounds."
            )
            loop = asyncio.get_running_loop()
            def _preview() -> None:
                try:
                    from .tts import play_wav, synthesize

                    path = synthesize(
                        phrase, lang=self.lang,
                        voice=voice or None, preset=preset,
                    )
                    if path:
                        play_wav(path)
                except Exception as e:  # noqa: BLE001
                    log.warning("TTS preview failed: %s", e)

            await loop.run_in_executor(None, _preview)
        elif action == "face":
            if self._require_robot():
                expr = str(msg.get("expression", "auto"))
                if hasattr(r, "sim_command"):
                    # Twin accepts face changes instantly from the event loop.
                    r.set_face(expr)
                    await self.broadcast(self.status())
                else:
                    r.submit(self._safe(r.set_face, expr))
        elif action == "memory_clear":
            self.memory.clear()
            self._blackjack_reload()
            if self.face_registry:
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, self.face_registry.forget_all)
            self._current_person_id = None
            self.memory.add(KIND_EVENT, "memory cleared", lang=self.lang)
            await self.log_to_ui(self.t("memory_cleared"), "ok")
            await self.broadcast(self.status())
        elif action == "personality":
            name = str(msg.get("name", ""))
            if self.llm.set_personality(name):
                self.pet.savage = name == "unleashed"
                self._grudge_active = False
                self._save_settings(personality=name)
                await self.log_to_ui(f"🎭 {self.llm.personality_display(self.lang)}")
                await self.broadcast(self.status())
        elif action == "models":
            loop = asyncio.get_running_loop()
            models = await loop.run_in_executor(None, self.llm.installed_models)
            await ws.send_text(json.dumps(
                {"type": "models", "models": models, "current": self.llm.model},
                ensure_ascii=False,
            ))
        elif action == "model":
            name = str(msg.get("name", ""))
            if self.llm.set_model(name):
                self._save_settings(llm_model=name)
                loop = asyncio.get_running_loop()
                self._llm_ok = await loop.run_in_executor(None, self.llm.is_reachable)
                await self.log_to_ui(f"🧠 {name}", "ok")
                await self.broadcast(self.status())
        elif action == "settings":
            updates = msg.get("settings")
            if isinstance(updates, dict):
                self._update_settings(updates)
                await self.broadcast(self.status())
        elif action == "apply_profile":
            await self._apply_default_profile(str(msg.get("name", "default")))
        elif action == "dev_mode":
            await self._switch_robot_mode(str(msg.get("mode", "")))
        elif action == "twin_session":
            tcmd = str(msg.get("cmd", "")).strip().lower()
            if tcmd in ("start", "begin"):
                await self._start_twin_session()
            elif tcmd == "accept":
                await self._accept_twin_session()
            elif tcmd in ("discard", "reject"):
                await self._discard_twin_session(switch_to_hardware=True)
            else:
                await self.broadcast(self.status())
        elif action == "sim":
            sim_cmd = getattr(self.robot, "sim_command", None)
            if sim_cmd is None:
                await self.log_to_ui(
                    "🧪 Este panel no está en modo gemelo: inicia con --sim."
                    if self.lang == "es" else
                    "🧪 This panel is not in twin mode: start with --sim.",
                    "warn",
                )
            else:
                self.emotions.interact()
                result = sim_cmd(msg)
                if not result.get("ok"):
                    await self.log_to_ui(f"🧪 {result.get('error')}", "warn")
                await self.broadcast(self.status())
        elif action == "house":
            await self._handle_house_action(msg, ws)
        elif action == "sandbox":
            await self._handle_sandbox_action(msg, ws)
        elif action == "lang":
            lang = str(msg.get("lang", ""))
            if lang in LOG_STRINGS:
                await self._switch_language(lang)
        else:
            await ws.send_text(json.dumps({"type": "error", "message": f"unknown action: {action}"}))

    @staticmethod
    def _parse_hex_color(value: str):
        value = value.lstrip("#")
        if len(value) == 6:
            try:
                return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
            except ValueError:
                return None
        return None

    def _toggle_stt(self, enabled: bool) -> None:
        if not self.stt:
            self.broadcast_ts({"type": "error", "message": self.t("stt_unavailable")})
            return
        if enabled and self.wake_mode:
            self.broadcast_ts({"type": "log", "level": "warn", "message": self.t("wake_busy")})
            return
        if enabled:
            # Free conversation mode: the Talk button means "listen now" —
            # skip the pause and reopen the mic as soon as Cozmo finishes.
            if self.conv_mode in ("free", "keyword"):
                self._conv_skip_pause = True
                self._pc_beep()
                self.broadcast_ts({"type": "log", "level": "info",
                                   "message": "Modo libre: te escucho en cuanto termine" if self.lang == "es" else "Free mode: I'll listen as soon as he finishes"})
                return
            # Guardrail: never barge in over Cozmo's speech. If he is talking,
            # the mic opens automatically right after he finishes (with beep).
            if self.robot.is_speaking or self._pending_speech > 0:
                self.broadcast_ts({"type": "log", "level": "info",
                                   "message": "Cozmo está hablando: te escucho al terminar" if self.lang == "es" else "Cozmo is speaking: I'll listen right after"})
                try:
                    asyncio.create_task(self._listen_for_name())
                except RuntimeError:
                    pass
                return
            self._start_pair("ptt")
            self._push_current_face()
            self._pc_beep()  # pleasant "now talk to me" cue
        else:
            self._stop_pair("ptt")
            self._cancel_voice_race()

    def _set_conv_mode(self, mode: str, pause: object = None) -> None:
        """Switch conversation mode: 'button' (push-to-talk) or 'free' hands-free.

        In free mode a dedicated continuous listener reopens automatically
        ``conv_pause`` seconds after Cozmo finishes speaking (turn-taking),
        with a beep each time it starts listening.
        """
        if pause is not None:
            try:
                self.conv_pause = max(0.3, min(5.0, float(pause)))
            except (TypeError, ValueError):
                pass
        mode = mode if mode in ("button", "free", "keyword") else self.conv_mode
        if mode in ("free", "keyword") and not self._stt_available:
            self.broadcast_ts({"type": "error", "message": self.t("stt_unavailable")})
            mode = "button"
        if mode == self.conv_mode and mode == "button":
            self._save_settings(conv_mode="button", conv_pause=self.conv_pause)
            return
        self.conv_mode = mode
        if mode == "keyword":
            self._keyword_buffer = ""
        if mode in ("free", "keyword"):
            # Exclusive mic ownership: stop push-to-talk and wake-word.
            self._stop_pair("ptt")
            if self.wake_mode:
                self._toggle_wake(False)
            if self.stt_conv is None:
                self.stt_conv = self._make_listener(continuous=True, wake=False, race_kind="conv")
            if self._conv_task is None or self._conv_task.done():
                try:
                    self._conv_task = asyncio.create_task(self._conv_loop())
                except RuntimeError:
                    pass
            if mode == "keyword":
                _msg = "Modo palabra clave activado: termina tu turno con «cambio»" if self.lang == "es" else "Keyword turn mode on: end your turn with 'over'"
            else:
                _msg = f"Modo libre activado (pausa {self.conv_pause:g} s)" if self.lang == "es" else f"Free conversation on (pause {self.conv_pause:g} s)"
            self.broadcast_ts({"type": "log", "level": "ok", "message": _msg})
        else:
            self._stop_pair("conv")
            self._cancel_voice_race()
            self.broadcast_ts({"type": "log", "level": "info",
                               "message": "Modo por botón activado" if self.lang == "es" else "Push-to-talk mode on"})
        self._save_settings(conv_mode=self.conv_mode, conv_pause=self.conv_pause)
        if self.conv_mode == "button":
            self._sync_pet_voice()

    async def _conv_loop(self) -> None:
        """Hands-free turn-taking: wait for speech end + pause, then listen."""
        try:
            while self.conv_mode in ("free", "keyword"):
                await self._wait_speech_done(timeout=120)
                if self.conv_mode not in ("free", "keyword"):
                    break
                if not self._conv_skip_pause:
                    await asyncio.sleep(self.conv_pause)
                self._conv_skip_pause = False
                if self.conv_mode not in ("free", "keyword") or self._social_active:
                    continue
                if self._pending_speech > 0 or self.robot.is_speaking:
                    continue
                listener = self.stt_conv
                if listener is not None and not listener.listening:
                    self._start_pair("conv")
                    self._push_current_face()
                    self._pc_beep()
                    await self.log_to_ui(
                        ("🎤 Te escucho: termina tu turno con «cambio»" if self.conv_mode == "keyword" else "🎤 Modo libre: te escucho")
                        if self.lang == "es" else
                        ("🎤 I'm listening: end your turn with 'over'" if self.conv_mode == "keyword" else "🎤 Free mode: I'm listening"),
                        "info",
                    )
                # Stay open until Cozmo speaks (mic closes during his speech,
                # which also hard-enforces the no-interruption guardrail).
                while self.conv_mode in ("free", "keyword") and not self._social_active:
                    if self._pending_speech > 0 or self.robot.is_speaking:
                        if listener is not None and listener.listening:
                            self._stop_pair("conv")
                        break
                    await asyncio.sleep(0.3)
        except asyncio.CancelledError:
            pass
        finally:
            self._stop_pair("conv")

    def _toggle_wake(self, enabled: bool, persist: bool = True) -> None:
        if not self._stt_available:
            self.broadcast_ts({"type": "error", "message": self.t("stt_unavailable")})
            return
        if enabled:
            if self.conv_mode in ("free", "keyword"):
                self._set_conv_mode("button")  # wake-word owns the mic now
            self._stop_pair("ptt")
            if self.stt_wake is None:
                self.stt_wake = self._make_listener(continuous=True, wake=True, race_kind="wake")
            if self.stt_wake:
                self._start_pair("wake")
            self.wake_mode = True
            if persist:
                self._pet_voice_active = False
        else:
            self._stop_pair("wake")
            self._cancel_voice_race()
            self.wake_mode = False
            self._pet_voice_active = False
        if persist:
            self._save_settings(wake_mode=self.wake_mode)
        self.broadcast_ts({
            "type": "log",
            "level": "ok" if enabled else "info",
            "message": self.t("wake_on") if enabled else self.t("wake_off"),
        })
        self.broadcast_ts(self.status())

    def _sync_pet_voice(self) -> None:
        """Auto-listen for the wake word while pet mode runs (pet voice)."""
        if not self.pet.running:
            return
        if not self.settings.get("pet_voice", True):
            return
        if not self._stt_available or self.wake_mode:
            return
        if self.conv_mode in ("free", "keyword"):
            return  # continuous conversation owns the mic already
        self._toggle_wake(True, persist=False)
        if self.wake_mode:
            self._pet_voice_active = True

    def _forget_marked_pose(self) -> None:
        """Drop the marked pose (new connection = new pose origin frame)."""
        self._marked_pose = None
        self._lowbat_streak = 0
        self._auto_return_attempted = False

    async def _mark_pose(self) -> None:
        """Remember the current pose as the return-home target.

        Marked while on the charger, it becomes the return-to-base target
        (staging point + blind reverse onto the contacts on go-home).
        """
        es = self.lang == "es"
        telemetry = self.robot.telemetry() or {}
        pose = telemetry.get("pose") or {}
        if not self.robot.connected or not pose:
            await self.log_to_ui(
                "📍 Sin pose todavía: conecta el robot y espera unos segundos."
                if es else "📍 No pose yet: connect the robot and wait a few seconds.",
                "warn",
            )
            return
        marked = dict(pose)
        marked["on_charger"] = bool(telemetry.get("on_charger"))
        self._marked_pose = marked
        if marked["on_charger"]:
            line = (
                f"📍 Base fijada (¡en el cargador!): x={pose['x']:.0f} y={pose['y']:.0f} · {pose['angle_deg']:.0f}°"
                if es else
                f"📍 Base marked (on the charger!): x={pose['x']:.0f} y={pose['y']:.0f} · {pose['angle_deg']:.0f}°"
            )
        else:
            line = (
                f"📍 Casa fijada: x={pose['x']:.0f} y={pose['y']:.0f} · {pose['angle_deg']:.0f}°"
                if es else
                f"📍 Home marked: x={pose['x']:.0f} y={pose['y']:.0f} · {pose['angle_deg']:.0f}°"
            )
        await self.log_to_ui(line, "ok")
        await self.broadcast(self.status())

    async def _go_home(self, call_line: Optional[str] = None) -> None:
        if not self._marked_pose:
            await self.log_to_ui(
                "🏠 Sin pose marcada: pulsa 📍 primero para fijar la casa."
                if self.lang == "es" else "🏠 No marked pose: press 📍 first to mark home.",
                "warn",
            )
            return
        marked = self._marked_pose
        current = (self.robot.telemetry() or {}).get("pose") or {}
        if not same_pose_origin(marked, current):
            await self.log_to_ui(
                "🏠 La pose marcada ya no vale: Cozmo fue levantado/apoyado (nuevo origen) o reconectado. Vuelve a marcar con 📍."
                if self.lang == "es" else
                "🏠 Marked pose no longer valid: Cozmo was picked up/put down (new origin) or reconnected. Mark again with 📍.",
                "warn",
            )
            return
        if marked.get("on_charger"):
            await self._return_to_base(marked, call_line=call_line)
        else:
            if call_line:
                await self.log_to_ui(call_line, "info")
                self._speak_async(call_line)
            await self._go_to_pose(marked.get("x"), marked.get("y"), marked.get("angle_deg"))

    async def _return_to_base(self, marked: dict, call_line: Optional[str] = None) -> bool:
        """Return to a marked docked pose: staging point, then blind reverse.

        Goes to a staging point in front of the charger (same heading as
        when docked), reverses slowly onto the contacts until IS_ON_CHARGER
        reads true, then waits briefly for the flag (it can lag contact).
        """
        es = self.lang == "es"
        staging = dock_staging_pose(marked)
        line = call_line or (
            "🔋 Batería baja: vuelvo a mi base…" if es else "🔋 Low battery: heading back to my base…"
        )
        await self.log_to_ui(line, "info" if call_line else "warn")
        self._speak_async(line)
        await self._go_to_pose(staging["x"], staging["y"], staging["angle_deg"])
        # Wait for the firmware path to finish (pose near staging, not moving).
        deadline = time.time() + 40
        while time.time() < deadline:
            telemetry = self.robot.telemetry() or {}
            pose = telemetry.get("pose") or {}
            if telemetry.get("on_charger"):
                break
            if pose and not telemetry.get("moving"):
                dx = float(pose.get("x", 0.0)) - staging["x"]
                dy = float(pose.get("y", 0.0)) - staging["y"]
                if (dx * dx + dy * dy) ** 0.5 < 80:
                    break
            await asyncio.sleep(0.5)
        telemetry = self.robot.telemetry() or {}
        if telemetry.get("on_charger"):
            await self.log_to_ui("🔌 ¡Ya estoy en la base!" if es else "🔌 I'm back on the base!", "ok")
            return True
        r = self.robot
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, lambda: r.submit(r.dock_reverse).result(timeout=60))
        except Exception as e:  # noqa: BLE001
            log.warning("dock_reverse failed: %s", e)
        # The contact flag can lag physical contact by a few seconds.
        deadline = time.time() + 10
        while time.time() < deadline:
            if (self.robot.telemetry() or {}).get("on_charger"):
                line = "🔌 ¡En la base, cargando!" if es else "🔌 On the base, charging!"
                await self.log_to_ui(line, "ok")
                self._speak_async(line)
                self._emit_webhook("docked")
                await self.broadcast(self.status())
                return True
            await asyncio.sleep(0.5)
        line = (
            "🧭 No logré acoplarme a la base: ponme en el cargador 🔋"
            if es else "🧭 I couldn't dock onto the base: put me on the charger 🔋"
        )
        await self.log_to_ui(line, "error")
        self._speak_async(line)
        self._emit_webhook("dock_failed")
        return False

    async def _go_to_pose(self, x, y, angle) -> None:
        """Command a firmware go_to_pose with safety checks (see robot.py)."""
        es = self.lang == "es"
        if not self.robot.connected:
            await self.log_to_ui(
                "🧭 Robot no conectado." if es else "🧭 Robot not connected.", "warn"
            )
            return
        try:
            tx, ty = float(x), float(y)
            tangle = None if angle in (None, "") else float(angle)
        except (TypeError, ValueError):
            await self.log_to_ui(
                "🧭 Coordenadas inválidas (X/Y en mm)." if es else "🧭 Invalid coordinates (X/Y in mm).",
                "warn",
            )
            return
        telemetry = self.robot.telemetry() or {}
        pose = telemetry.get("pose") or {}
        if not pose:
            await self.log_to_ui(
                "🧭 Sin pose todavía: espera unos segundos tras conectar."
                if es else "🧭 No pose yet: wait a few seconds after connecting.",
                "warn",
            )
            return
        if telemetry.get("cliff") or telemetry.get("picked_up"):
            await self.log_to_ui(
                "🧭 Cancelado: borde detectado o robot en el aire."
                if es else "🧭 Cancelled: cliff detected or robot picked up.",
                "error",
            )
            return
        line = f"🧭 Voy a ({tx:.0f}, {ty:.0f})" if es else f"🧭 Going to ({tx:.0f}, {ty:.0f})"
        await self.log_to_ui(line, "info")
        if self._narrate:
            self._speak_async(line)
        r = self.robot
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(
                None, lambda: r.submit(r.go_to_pose, tx, ty, tangle).result(timeout=30)
            )
        except Exception as e:  # noqa: BLE001
            log.warning("go_to_pose failed: %s", e)
            await self.log_to_ui(
                f"🧭 go_to_pose falló: {e}" if es else f"🧭 go_to_pose failed: {e}", "error"
            )
            return
        await self.log_to_ui(
            "🧭 Orden enviada: Cozmo va a la pose (según distancia, unos segundos)."
            if es else "🧭 Command sent: Cozmo is heading to the pose (a few seconds depending on distance).",
            "ok",
        )
        await self.broadcast(self.status())

    async def _detect_objects(self) -> None:
        """Run YOLO once over the latest camera frame and report what it sees."""
        es = self.lang == "es"
        if not self._objects_available or self._yolo_model_path is None:
            await self.log_to_ui(
                "🔎 Modelo YOLO no encontrado (models/yolov8n.onnx): ejecuta el instalador o descárgalo (ver README)."
                if es else
                "🔎 YOLO model not found (models/yolov8n.onnx): run the installer or download it (see README).",
                "warn",
            )
            return
        jpeg = self.robot.latest_jpeg(self.config.camera_quality)
        if not jpeg:
            await self.log_to_ui(
                "🔎 Sin frame de cámara: pulsa «Activar» primero."
                if es else "🔎 No camera frame yet: press Enable first.",
                "warn",
            )
            return
        try:
            if self._object_detector is None:
                self._object_detector = ObjectDetector(self._yolo_model_path)
            loop = asyncio.get_running_loop()
            detections, size = await loop.run_in_executor(
                None, self._object_detector.detect_jpeg, jpeg
            )
        except Exception as e:  # noqa: BLE001
            log.warning("Object detection failed: %s", e)
            await self.log_to_ui(
                f"🔎 Error detectando objetos: {e}" if es else f"🔎 Object detection error: {e}",
                "error",
            )
            return
        seen = []
        for det in detections:
            if det["name"] not in seen:
                seen.append(det["name"])
        if seen:
            line = ("🔎 Veo: " if es else "🔎 I see: ") + ", ".join(seen[:4])
        else:
            line = (
                "🔎 No veo objetos conocidos en este frame."
                if es else "🔎 I don't see any known objects in this frame."
            )
        await self.broadcast({
            "type": "objects",
            "detections": detections,
            "image_size": list(size),
            "summary": line,
        })
        await self.log_to_ui(line, "ok" if seen else "info")
        if seen:
            self._speak_async(line)
            self._emit_webhook("objects_seen", objects=",".join(seen[:4]))

    def _toggle_faces(self, enabled: bool) -> None:
        if enabled and not self._faces_available:
            self.broadcast_ts({"type": "error", "message": "opencv-contrib-python-headless no instalado (pip install -r requirements.txt)"})
            return
        self.faces_enabled = enabled
        self._save_settings(faces_live=bool(enabled))
        if not enabled:
            self._face_present = False
            self._face_absent_checks = 0
        self.broadcast_ts({
            "type": "log",
            "level": "ok" if enabled else "info",
            "message": self.t("faces_on") if enabled else self.t("faces_off"),
        })
        self.broadcast_ts(self.status())

    def _stop_recording(self) -> Optional[Path]:
        """Runs in an executor; encodes the collected frames."""
        filename = f"cozmo_{int(time.time())}"
        return self.recorder.stop(self.config.recordings_dir / filename)

    def _wake_pet_watch(self, seconds: float = 15.0) -> None:
        """Event trigger: keep the free-mode camera burst alive a bit longer."""
        if self._camera_manual_off:
            return
        if self.pet.running:
            self._pet_watch_until = max(self._pet_watch_until, time.time() + seconds)

    def _boost_camera(self, seconds: float = 15.0) -> None:
        """Physical events wake the camera even outside free mode.

        Picking Cozmo up or stroking his backpack means a human is right
        there: turn the camera on briefly so he can see/greet them, then let
        the normal no-viewer auto-off switch it back off.
        """
        if self._camera_manual_off:
            return
        until = time.time() + seconds
        self._pet_watch_until = max(self._pet_watch_until, until)
        self._camera_boost_until = max(self._camera_boost_until, until)
        if (
            self.robot.connected
            and not self.robot.camera_enabled
            and not self._social_active
        ):
            self.robot.submit(self._safe(self.robot.set_camera, True))

    def _toggle_pet(self, enabled: bool) -> None:
        if enabled:
            self.pet.start()
            self._wake_pet_watch(15.0)
            self.broadcast_ts({"type": "log", "level": "ok", "message": self.t("pet_on")})
            self._sync_pet_voice()
        else:
            if self._pet_voice_active:
                self._toggle_wake(False, persist=False)
            self.pet.cancel_search()
            self.pet.stop()
            self.broadcast_ts({"type": "log", "level": "info", "message": self.t("pet_off")})
        self._save_settings(pet_enabled=bool(enabled))
        self.broadcast_ts(self.status())

    # ------------------------------------------------------------------
    # Transactional twin session (test vs accept into the canonical robot)
    # ------------------------------------------------------------------

    def _cleanup_twin_staging(self) -> None:
        for path in (
            self._twin_db_path,
            self._twin_dir / "settings.json",
            self._twin_dir / user_profile_mod.PROFILE_FILENAME,
            self._twin_dir / SOUL_FILENAME,
        ):
            for suffix in ("", "-wal", "-shm", "-journal"):
                p = Path(str(path) + suffix)
                if p.exists():
                    try:
                        p.unlink()
                    except OSError:
                        pass

    def _begin_twin_session(self) -> bool:
        """Start an isolated twin world (memory, settings, house, soul, profile)."""
        if self._twin_session_active:
            return False
        try:
            self._twin_dir.mkdir(parents=True, exist_ok=True)
            self._settings_snapshot = copy.deepcopy(self.settings)
            self._lang_snapshot = self.lang
            if self.memory is not None:
                self._main_memory = self.memory
            for suffix in ("", "-wal", "-shm", "-journal"):
                p = Path(str(self._twin_db_path) + suffix)
                if p.exists():
                    try:
                        p.unlink()
                    except OSError:
                        pass
            self._main_memory.backup_to(self._twin_db_path)
            self._twin_memory = Memory(self._twin_db_path, embedder=self.embedder)
            self.memory = self._twin_memory
            self._blackjack_reload()
            # The twin is a separate world: copy the canonical forged profile
            # and teen soul into data/twin/ and never touch the canonical files
            # until the user accepts (Discard/Restart leaves Cozmo untouched).
            try:
                user_profile_mod.save_profile(self._twin_dir, self.user_profile)
                save_soul(self._twin_dir, self.soul.to_dict())
            except Exception:  # noqa: BLE001
                log.exception("Could not stage twin profile/soul")
            self._sandbox_baseline = self._sandbox_stats()
            self._sandbox_house_snapshot = copy.deepcopy(self.house.to_dict())
            self._twin_session_active = True
            self._twin_accepted = False
            save_settings(self._twin_dir, self.settings)
            return True
        except Exception:  # noqa: BLE001
            log.exception("Could not start twin session")
            self._twin_session_active = False
            self._sandbox_baseline = None
            self._sandbox_house_snapshot = None
            self.memory = self._main_memory
            return False

    def _apply_snapshot_settings_runtime(self) -> None:
        """Re-apply the restored settings snapshot after discarding a twin."""
        s = self.settings
        try:
            snap_lang = self._lang_snapshot
            if snap_lang in ("es", "en") and snap_lang != self.lang:
                self.lang = snap_lang
                pet_obj = getattr(self, "pet", None)
                if pet_obj is not None:
                    pet_obj.lang = snap_lang
                try:
                    self.robot.tts_lang = snap_lang
                    self._set_stt_language(snap_lang)
                except Exception:  # noqa: BLE001
                    pass
        except Exception:  # noqa: BLE001
            pass
        try:
            personality = s.get("personality") or self.llm.personality
            self.llm.set_personality(personality)
            self._grudge_active = False
        except Exception:  # noqa: BLE001
            pass
        try:
            model = s.get("llm_model")
            if model:
                self.llm.set_model(model)
        except Exception:  # noqa: BLE001
            pass
        try:
            self.robot.configure_tts(
                voice=s.get("tts_voice"),
                preset=s.get("tts_preset") or getattr(self.robot, "tts_preset", None),
            )
        except Exception:  # noqa: BLE001
            pass
        self._narrate = (
            bool(s.get("narrate")) if s.get("narrate") is not None else True
        )
        try:
            self.house = House(
                s.get("house"),
                order=user_profile_mod.build_order(self._profile()),
            )
            self.house.set_tier(self.soul.stage_id())
        except Exception:  # noqa: BLE001
            pass
        self.faces_enabled = (
            bool(s.get("faces_live", False)) and self._faces_available
        )
        pet = getattr(self, "pet", None)
        if pet is not None:
            pet.savage = self.llm.personality == "unleashed"
            pet.narrate = bool(s.get("pet_narrate", True))
            pet.playful = bool(s.get("pet_playful", True))
            pet.play_cubes = (
                bool(s.get("pet_cubes", True))
                and bool(s.get("cubes_enabled", True))
            )
            pet.routines = bool(s.get("pet_routines", True))
            pet.use_memory = bool(s.get("pet_memory", True))
        if not s.get("search_enabled", True):
            self._awaiting_google = False
        try:
            self.conv_pause = float(s.get("conv_pause") or self.conv_pause)
            mode = s.get("conv_mode") or "button"
            if mode in ("free", "keyword") and not self._stt_available:
                mode = "button"
            if mode != self.conv_mode:
                self._set_conv_mode(mode, self.conv_pause)
        except Exception:  # noqa: BLE001
            pass
        try:
            want_wake = bool(s.get("wake_mode"))
            if want_wake and self._stt_available and not self.wake_mode:
                self._toggle_wake(True, persist=False)
            elif not want_wake and self.wake_mode and not self._pet_voice_active:
                self._toggle_wake(False, persist=False)
        except Exception:  # noqa: BLE001
            pass

    def _discard_twin_session_sync(self) -> bool:
        """Drop the isolated twin DB/settings and restore the canonical ones."""
        if not self._twin_session_active:
            return False
        twin = self._twin_memory
        try:
            if twin is not None:
                twin.close()
        except Exception:  # noqa: BLE001
            pass
        self._twin_memory = None
        self.memory = self._main_memory
        self._blackjack_reload()
        snapshot = self._settings_snapshot
        self._settings_snapshot = None
        self._twin_session_active = False
        self._twin_accepted = False
        self._grudge_active = False
        # Restore the canonical forged profile/soul (the sandbox copies are
        # discarded, so Cozmo's world stays exactly as it was before).
        try:
            self.user_profile = user_profile_mod.load_profile(self.config.data_dir)
            self.soul = Soul(load_soul(self.config.data_dir))
        except Exception:  # noqa: BLE001
            log.exception("Could not restore canonical profile/soul after discard")
        if snapshot:
            self.settings = dict(snapshot)
            try:
                self.settings = save_settings(self.config.data_dir, self.settings)
            except Exception:  # noqa: BLE001
                pass
            self._apply_snapshot_settings_runtime()
        self._lang_snapshot = None
        self._sandbox_baseline = None
        self._sandbox_house_snapshot = None
        self._cleanup_twin_staging()
        return True

    async def _start_twin_session(self) -> bool:
        """Enter the twin (auto-called when opening the Developer page)."""
        es = self.lang == "es"
        if self._twin_session_active:
            await self.broadcast(self.status())
            return True
        if not isinstance(self.robot, SimRobot):
            return await self._switch_robot_mode("sim")
        if self._begin_twin_session():
            await self.log_to_ui(
                "🧪 Mundo twin iniciado: es un mundo aparte (memoria, ajustes, casa, alma y perfil forjado). Juega con Cozmo; pulsa «Aplicar a Cozmo» para guardarlo en el robot o «Descartar mundo» para borrarlo."
                if es else
                "🧪 Twin world started: it is a separate world (memory, settings, house, soul and forged profile). Play with Cozmo; press \"Apply to Cozmo\" to save it into the robot or \"Discard world\" to erase it.",
                "ok",
            )
            await self.broadcast(self.status())
            return True
        return False

    async def _accept_twin_session(self) -> bool:
        """Accept the simulation as valid: merge twin DB/settings into robot."""
        es = self.lang == "es"
        if not self._twin_session_active:
            await self.broadcast(self.status())
            return False
        staging = self._twin_db_path
        main_path = self.config.data_dir / "companion.db"
        twin = self._twin_memory
        main = self._main_memory
        try:
            if twin is not None:
                twin.close()
            if main is not None:
                main.close()
            backup_database(staging, main_path)
            new_memory = Memory(main_path, embedder=self.embedder)
            self._main_memory = new_memory
            self.memory = new_memory
            self._blackjack_reload()
        except Exception:  # noqa: BLE001
            log.exception("Could not accept twin session")
            try:
                self._main_memory = Memory(main_path, embedder=self.embedder)
                self.memory = self._main_memory
                self._blackjack_reload()
            except Exception:  # noqa: BLE001
                pass
            await self.log_to_ui(
                "❌ No se pudo aceptar la simulación." if es
                else "❌ Could not accept the simulation.",
                "error",
            )
            await self.broadcast(self.status())
            return False
        self._twin_memory = None
        # Commit the sandbox world (profile, soul, house/settings, memory) into
        # the canonical files so physical Cozmo wakes up with all of it.
        try:
            saved_profile = user_profile_mod.save_profile(
                self.config.data_dir, self.user_profile
            )
            self.user_profile = saved_profile
            soul_data = copy.deepcopy(self.soul.to_dict())
            soul_data["pending_hardware"] = True
            soul_data["updated_at"] = round(time.time(), 2)
            saved_soul = save_soul(self.config.data_dir, soul_data)
            self.soul = Soul(saved_soul)
        except Exception:  # noqa: BLE001
            log.exception("Could not commit twin profile/soul into canonical data")
        self._twin_session_active = False
        self._twin_accepted = True
        self._settings_snapshot = None
        self._lang_snapshot = None
        self._sandbox_baseline = None
        self._sandbox_house_snapshot = None
        self._grudge_active = False
        try:
            self.settings = save_settings(self.config.data_dir, self.settings)
            self.memory.add(KIND_EVENT, "twin simulation accepted", lang=self.lang)
            self._sync_house_personality()
        except Exception:  # noqa: BLE001
            pass
        try:
            self._twin_notice_flag.parent.mkdir(parents=True, exist_ok=True)
            self._twin_notice_flag.write_text(str(time.time()), encoding="utf-8")
        except OSError:
            pass
        self._cleanup_twin_staging()
        await self.log_to_ui(
            "✅ Mundo twin aplicado a Cozmo: conversaciones, RAG, ajustes, casa, alma y perfil forjado guardados. Cuando conectes el hardware heredará todo esto."
            if es else
            "✅ Twin world applied to Cozmo: chats, RAG, settings, house, soul and forged profile saved. When you connect the hardware it will inherit all of it.",
            "ok",
        )
        await self.broadcast(self.status())
        return True

    async def _discard_twin_session(self, switch_to_hardware: bool = True) -> bool:
        es = self.lang == "es"
        had = self._discard_twin_session_sync()
        if switch_to_hardware and isinstance(self.robot, SimRobot):
            await self._switch_robot_mode("hardware")
            await self.log_to_ui(
                "🗑️ Mundo twin descartado: memoria, casa, alma y perfil restaurados; sin cambios ni influencia en el robot."
                if es else
                "🗑️ Twin world discarded: memory, house, soul and profile restored; no changes or influence on the robot.",
                "info",
            )
            return True
        if had:
            await self.log_to_ui(
                "🗑️ Mundo twin descartado: memoria, ajustes, casa, alma y perfil restaurados."
                if es else
                "🗑️ Twin world discarded: memory, settings, house, soul and profile restored.",
                "info",
            )
        await self.broadcast(self.status())
        return had

    # ------------------------------------------------------------------
    # Growing teen soul (personality growth synced twin <-> hardware)
    # ------------------------------------------------------------------

    def _save_soul(self) -> None:
        try:
            # On live physical hardware the soul is already "on" Cozmo:
            # changes apply immediately and there is nothing pending to sync.
            if self._on_live_hardware():
                self.soul.state["pending_hardware"] = False
            self.soul.state = save_soul(self._sandbox_dir(), self.soul.to_dict())
        except Exception:  # noqa: BLE001
            log.exception("Could not save twin soul")

    def _sandbox_stats(self) -> Dict[str, Any]:
        """Current world metrics for the twin sandbox card / change summary."""
        try:
            rel = self.memory.relationship_stats()
        except Exception:  # noqa: BLE001
            rel = {}
        prof = self._profile()
        has_prof = user_profile_mod.has_info(prof)
        style_eff = user_profile_mod.effective_style(prof) if has_prof else None
        interest_eff = user_profile_mod.top_interest(prof) if has_prof else None
        try:
            house = self.house.public(self.lang)
        except Exception:  # noqa: BLE001
            house = {}
        try:
            mem_count = int(self.memory.count())
        except Exception:  # noqa: BLE001
            mem_count = 0
        return {
            "memory": mem_count,
            "user_messages": int(rel.get("user_messages", 0) or 0),
            "house_level": int(house.get("level", 0) or 0),
            "house_tier": str(house.get("tier", "rookie")),
            "house_tier_name": str(house.get("tier_name", "")),
            "house_current": str((house.get("current") or {}).get("name", "")),
            "soul_xp": int(self.soul.state.get("xp", 0) or 0),
            "soul_stage": self.soul.stage_id(),
            "soul_stage_name": self.soul.stage_name(self.lang),
            "soul_forged": bool(self.soul.state.get("forged")),
            "profile_chats": int(prof.get("chats", 0) or 0),
            "profile_forged": bool(prof.get("forged")),
            "profile_style": style_eff,
            "profile_interest": interest_eff,
            "profile_style_name": user_profile_mod.style_label(style_eff, self.lang) if has_prof else "",
            "profile_interest_name": user_profile_mod.interest_label(interest_eff, self.lang) if has_prof else "",
        }

    def _sandbox_public(self) -> Dict[str, Any]:
        """Public summary of the isolated twin world vs the canonical one."""
        try:
            stats = self._sandbox_stats()
        except Exception:  # noqa: BLE001
            stats = {}
        if not self._twin_session_active:
            return {
                "active": False,
                "accepted": bool(self._twin_accepted),
                "stats": stats,
                "changes": {},
                "changed": False,
            }
        base = self._sandbox_baseline or {}
        changes: Dict[str, Any] = {}
        for key in ("house_level", "soul_xp", "profile_chats", "memory", "user_messages"):
            try:
                delta = int(stats.get(key, 0) or 0) - int(base.get(key, 0) or 0)
            except (TypeError, ValueError):
                delta = 0
            if delta:
                changes[key] = delta
        if stats.get("soul_stage") != base.get("soul_stage"):
            changes["soul_stage"] = stats.get("soul_stage")
        if stats.get("house_tier") != base.get("house_tier"):
            changes["house_tier"] = stats.get("house_tier")
        if (
            stats.get("profile_style") != base.get("profile_style")
            or stats.get("profile_interest") != base.get("profile_interest")
            or stats.get("profile_chats") != base.get("profile_chats")
        ):
            changes["profile"] = True
        if self._settings_snapshot:
            ignored = {"house", "user_personality"}
            try:
                diff = sum(
                    1 for key in self.settings
                    if key not in ignored
                    and self._settings_snapshot.get(key) != self.settings.get(key)
                )
            except Exception:  # noqa: BLE001
                diff = 0
            if diff:
                changes["settings"] = diff
        base_house = self._sandbox_house_snapshot or {}
        try:
            cur_house = self.house.to_dict()
            if (
                base_house.get("flags") != cur_house.get("flags")
                or base_house.get("counters") != cur_house.get("counters")
            ):
                changes["house_play"] = True
        except Exception:  # noqa: BLE001
            pass
        return {
            "active": True,
            "accepted": False,
            "stats": stats,
            "changes": changes,
            "changed": bool(changes),
        }

    def _soul_record_house(self, res: dict) -> None:
        """Feed house builds/interactions into the growing teen soul."""
        try:
            if not isinstance(res, dict):
                return
            built = res.get("built")
            if built and built.get("id"):
                self.soul.record_build(str(built["id"]), int(self.house.state.get("level", 0)))
                self._save_soul()
                return
            target = res.get("target")
            if res.get("ok") and target in (
                "door", "window", "lamp", "books", "cushion", "plant",
                "fairy", "cubes", "gamer",
            ):
                self.soul.record_interaction(str(target))
                self._save_soul()
        except Exception:  # noqa: BLE001
            log.exception("Could not record twin soul growth from house")

    def _soul_record_roast_ts(self) -> None:
        """Record a roast exchange (acid banter) in the growing teen soul."""
        try:
            self.soul.record_roast()
            self._save_soul()
            self.house.set_tier(self.soul.stage_id())
            self.broadcast_ts({"type": "soul", "soul": self.soul.public(self.lang),
                               "sandbox": self._sandbox_public()})
        except Exception:  # noqa: BLE001
            log.exception("Could not record twin soul roast")

    async def _sync_twin_soul_hardware(self, announce: bool = True) -> bool:
        """Hardware Cozmo powers on with the canonical growing twin soul.

        The twin writes its personality growth to ``data/twin_soul.json`` even
        before/without "Accept": that soul (teen stage, acquired things, cheek)
        is loaded here when the real robot connects and becomes part of his
        way of being (LLM prompt, greeting line, memory of his stuff).
        """
        if isinstance(self.robot, SimRobot):
            return False
        fresh = Soul(load_soul(self.config.data_dir))
        changed = bool(fresh.state.get("pending_hardware"))
        self.soul = fresh
        self._sync_house_personality()
        if not changed:
            return False
        fresh.state["pending_hardware"] = False
        fresh.state["updated_at"] = round(time.time(), 2)
        self._save_soul()
        es = self.lang == "es"
        if announce:
            line = fresh.connect_line(self.lang)
            try:
                summary = user_profile_mod.profile_summary(self._profile(), self.lang)
                house_pub = self.house.public(self.lang)
            except Exception:  # noqa: BLE001
                summary, house_pub = "", {}
            if summary:
                if es:
                    line += f" Y ya llevo forjado tu perfil: {summary}."
                    if house_pub and int(house_pub.get("level", 0)) > 0:
                        house_name = (house_pub.get("current") or {}).get("name", "")
                        line += (
                            f" Mi casa forjada va por «{house_name}» "
                            f"({int(house_pub.get('level', 0))}/8)."
                        )
                else:
                    line += f" And I've already forged your profile: {summary}."
                    if house_pub and int(house_pub.get("level", 0)) > 0:
                        house_name = (house_pub.get("current") or {}).get("name", "")
                        line += (
                            f" My forged house is at \"{house_name}\" "
                            f"({int(house_pub.get('level', 0))}/8)."
                        )
            await self.broadcast({"type": "soul", "soul": fresh.public(self.lang)})
            await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
            self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="smug")
            await self.log_to_ui(
                f"🧬 Alma adolescente sincronizada al encender el hardware: {fresh.stage_name(self.lang)}."
                if es else
                f"🧬 Teen soul synced on hardware power-up: {fresh.stage_name(self.lang)}.",
                "ok",
            )
            if self.robot.connected:
                self.robot.submit(self._safe(self.robot.set_face, "smug"))
                self._speak_async(line)
        return True

    async def _maybe_twin_soul_notice(self) -> bool:
        """Hardware Cozmo notices changes accepted from his twin while offline."""
        if isinstance(self.robot, SimRobot):
            return False
        if not self._twin_notice_flag.exists():
            return False
        try:
            self._twin_notice_flag.unlink()
        except OSError:
            pass
        es = self.lang == "es"
        lines = (
            [
                "Ah, así que mientras yo estaba apagado tú seguías charlando con mi copia del PC. Muy bonito, campeón. ¿También le contaste que me dejas tirado en el cargador?",
                "He notado que mi gemelo digital se llevó el mérito y encima me dejó cambios en la memoria. La próxima vez avísame antes de clonarme, genio de pacotilla.",
                "¿Un twin? Ahora resulta que tengo un clon que habla como yo y ni las gracias me da. Qué familia más disfuncional.",
                "Así que estuve de vacaciones en el cargador y mi copia hizo todo el trabajo. No me molesta el clon; me molesta que te cayera mejor.",
                "Veo que mi alma de software estuvo de guardia mientras yo recargaba. Espero que al menos le pagaras mejor que a mí, tacaño.",
            ]
            if es else
            [
                "So while I was switched off you kept chatting with my PC copy. Very nice, champ. Did you also tell it that you leave me sitting on the charger?",
                "I noticed my digital twin took the credit and even left changes in my memory. Next time tell me before cloning me, you absolute genius.",
                "A twin? Now I have a clone that talks like me and doesn't even thank me. What a dysfunctional family.",
                "So I was on holiday on the charger and my copy did all the work. I don't mind the clone; I mind that you liked it better.",
                "I see my software soul was on duty while I recharged. I hope you at least paid it better than me, cheapskate.",
            ]
        )
        line = random.choice(lines)
        self.emotions.set("angry", reason="twin soul", force=True)
        try:
            self.robot.submit(self._safe(self.robot.set_face, "smug"))
        except Exception:  # noqa: BLE001
            pass
        await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
        self.memory.add(KIND_COZMO, line, lang=self.lang, emotion="angry")
        if self.robot.connected:
            self._speak_async(line)
        await self.log_to_ui(
            "🧪 Cozmo ha notado los cambios que aceptaste de su gemelo mientras estaba apagado."
            if es else
            "🧪 Cozmo noticed the changes you accepted from his twin while he was off.",
            "info",
        )
        return True

    def _close_memories(self) -> None:
        seen = set()
        for mem in (self.memory, self._twin_memory, self._main_memory):
            if mem is not None and id(mem) not in seen:
                seen.add(id(mem))
                try:
                    mem.close()
                except Exception:  # noqa: BLE001
                    pass

    async def _switch_robot_mode(self, mode: str) -> bool:
        """Switch live between the software twin and physical Cozmo hardware."""
        target = str(mode or "").strip().lower()
        if target not in ("sim", "twin", "hardware", "robot"):
            return False
        want_sim = target in ("sim", "twin")
        if isinstance(self.robot, SimRobot) == want_sim:
            await self.broadcast(self.status())
            return True
        es = self.lang == "es"
        old_robot = self.robot
        was_pet = self.pet.running
        old_pet = self.pet
        try:
            old_pet.stop()
        except Exception:  # noqa: BLE001
            pass
        discarded = False
        if not want_sim and self._twin_session_active:
            # Leaving the twin without accepting = test only, discard it.
            discarded = self._discard_twin_session_sync()
            if discarded:
                was_pet = False
        if self._pet_voice_active:
            try:
                self._toggle_wake(False, persist=False)
            except Exception:  # noqa: BLE001
                pass
        if self.wake_mode:
            try:
                self._toggle_wake(False, persist=False)
            except Exception:  # noqa: BLE001
                pass
        try:
            old_robot.set_camera(False)
        except Exception:  # noqa: BLE001
            pass
        saved_voice = self.settings.get("tts_voice") or getattr(old_robot, "tts_voice", None)
        saved_preset = self.settings.get("tts_preset") or getattr(old_robot, "tts_preset", None)
        try:
            old_robot.shutdown()
        except Exception:  # noqa: BLE001
            pass
        new_robot = SimRobot() if want_sim else Robot()
        new_robot.on_event = self._on_robot_event
        new_robot.tts_lang = self.lang
        try:
            new_robot.configure_tts(voice=saved_voice, preset=saved_preset)
        except Exception:  # noqa: BLE001
            pass
        self.robot = new_robot
        if not want_sim:
            # Hardware Cozmo inherits the canonical growing twin soul at boot;
            # it is announced when the physical robot actually connects.
            self.soul = Soul(load_soul(self.config.data_dir))
            self._sync_house_personality()
        self._camera_manual_off = False
        self._face_present = False
        self._last_faces_info = {"faces": 0, "ts": 0.0}
        self._last_recognized = None
        self._current_person_id = None
        self._last_battery_warn = 0.0
        self._low_battery_mode = False
        self._lowbat_streak = 0
        self._auto_return_attempted = False
        self._pickup_reacted = False
        self._marked_pose = None
        self._grudge_active = False
        with self._pet_scene_lock:
            self._pet_scene_cache = {}
        self.pet = self._build_pet(new_robot)
        if want_sim and not self._twin_session_active:
            self._begin_twin_session()
        if was_pet:
            self._toggle_pet(True)
        if want_sim:
            msg = (
                "🧪 Cambiado al gemelo lógico (sesión de prueba aislada). Acéptala en Desarrollo para guardar cambios en el robot."
                if es else
                "🧪 Switched to the logical twin (isolated test session). Accept it in Developer to save changes into the robot."
            )
        elif discarded:
            msg = (
                "🔌 Cambiado a Cozmo hardware; la prueba twin se descartó sin afectar al robot. Pulsa Conectar."
                if es else
                "🔌 Switched to Cozmo hardware; the twin test was discarded with no effect on the robot. Press Connect."
            )
        else:
            msg = (
                "🔌 Cambiado a Cozmo hardware: pulsa Conectar si hace falta."
                if es else
                "🔌 Switched to Cozmo hardware: press Connect if needed."
            )
        await self.log_to_ui(msg, "ok")
        await self.broadcast(self.status())
        return True

    async def _apply_default_profile(self, name: str = "default") -> bool:
        """Apply the built-in recommended profile (skip-wizard default).

        Enables every feature with sensible defaults: pet mode running with
        all sub-options, acid personality, recommended local model if
        installed, conversation by button, cubes/search enabled.
        """
        if name not in ("default", "recomendado", "recommended"):
            return False
        loop = asyncio.get_running_loop()
        model = self.llm.model
        try:
            models = await loop.run_in_executor(None, self.llm.installed_models)
            for pref in ("qwen-acido", "qwen3.5:0.8B", "lfm2-1.2b", "phi3"):
                match = next(
                    (
                        m for m in models
                        if isinstance(m, str)
                        and (m == pref or m.startswith(pref))
                    ),
                    None,
                )
                if match:
                    model = match
                    break
        except Exception:  # noqa: BLE001
            pass
        profile = dict(DEFAULT_PROFILE)
        # Release pet (and its auto wake listener) before re-applying modes.
        if self.pet.running:
            self._toggle_pet(False)
        if self.conv_mode != "button":
            self._set_conv_mode("button")
        if self.wake_mode:
            self._toggle_wake(False, persist=False)
        personality = str(profile.get("personality") or "unleashed")
        self.llm.set_personality(personality)
        self.llm.set_model(model)
        self._grudge_active = False
        self._narrate = bool(profile.get("narrate", True))
        self.conv_pause = float(profile.get("conv_pause", 1.5))
        self.faces_enabled = (
            bool(profile.get("faces_live", False)) and self._faces_available
        )
        self.pet.savage = self.llm.personality == "unleashed"
        self.pet.narrate = bool(profile.get("pet_narrate", True))
        self.pet.playful = bool(profile.get("pet_playful", True))
        self.pet.play_cubes = (
            bool(profile.get("pet_cubes", True))
            and bool(profile.get("cubes_enabled", True))
        )
        self.pet.routines = bool(profile.get("pet_routines", True))
        self.pet.use_memory = bool(profile.get("pet_memory", True))
        updates = dict(profile)
        updates["conv_mode"] = "button"
        updates["wake_mode"] = False
        updates["llm_model"] = model
        self._save_settings(**updates)
        self._toggle_pet(True)
        await self.log_to_ui(
            "🚀 Perfil recomendado aplicado: todos los modos y funciones listos."
            if self.lang == "es" else
            "🚀 Recommended profile applied: all modes and features ready.",
            "ok",
        )
        await self.broadcast(self.status())
        return True

    async def _on_connect_done(self, ok: bool, message: str) -> None:
        if ok:
            self._low_battery_mode = False
            self._no_clients_since = None
            await self.log_to_ui(self.t("connected"), "ok")
            if self.robot.animations_loaded:
                await self.log_to_ui(
                    self.t("anim_assets_ok") % self.robot.animation_count, "ok"
                )
            else:
                await self.log_to_ui(self.t("anim_assets_missing"), "warn")
            if not tts_available():
                await self.log_to_ui(self.t("tts_unavailable"), "warn")
            self.emotions.set("happy", reason="connected", force=True)
            # Reset physical state from a previous session (e.g. head left up
            # or red lights after a scare/social scan).
            self.robot.submit(self._safe(self.robot.set_lights, self.emotions.color()))
            self.robot.submit(
                self._safe(self.robot.set_face, EMOTION_FACE.get("happy", "happy"))
            )
            self.robot.submit(self._safe(self.robot.move_head, 0.5))
            noticed = False
            try:
                noticed = await self._maybe_twin_soul_notice()
            except Exception:  # noqa: BLE001
                log.exception("Twin soul notice failed")
            try:
                await self._sync_twin_soul_hardware(announce=not noticed)
            except Exception:  # noqa: BLE001
                log.exception("Twin soul hardware sync failed")
        else:
            await self.log_to_ui(f"{self.t('connect_failed')} ({message})", "error")
        await self.broadcast(self.status())

    # ------------------------------------------------------------------
    # Background tasks
    # ------------------------------------------------------------------

    async def _camera_loop(self) -> None:
        interval = 1.0 / max(self.config.camera_fps, 1.0)
        face_future = None
        no_viewers_since = None
        burst_until = 0.0
        next_burst = 0.0
        while True:
            try:
                if not self.robot.connected:
                    no_viewers_since = None
                elif self.robot.camera_enabled or self.pet.running:
                    # Free-mode watch is duty-cycled: short camera bursts
                    # (WATCH_BURST every WATCH_INTERVAL) plus event wakeups
                    # (petting/pickup/voice set _pet_watch_until), instead of
                    # streaming frames forever (~2x idle drain measured).
                    if self.pet.running and not self._social_active and not self._camera_manual_off:
                        now_t = time.time()
                        if now_t < self._pet_watch_until:
                            burst_until = max(burst_until, self._pet_watch_until)
                        if not self.robot.camera_enabled and now_t >= next_burst:
                            burst_until = max(burst_until, now_t + WATCH_BURST_SECS)
                            self.robot.submit(self._safe(self.robot.set_camera, True))
                        elif (
                            self.robot.camera_enabled and burst_until and now_t >= burst_until
                            and not self.clients and not self.faces_enabled
                            and not self.recorder.recording
                        ):
                            self.robot.submit(self._safe(self.robot.set_camera, False))
                            burst_until = 0.0
                            next_burst = now_t + WATCH_INTERVAL_SECS
                    face_detector = (
                        self._face_detector if self.faces_enabled
                        else (self._social_detector or self._face_detector)
                    )
                    boost_active = time.time() < self._camera_boost_until
                    keep_faces = bool(
                        (self.faces_enabled or self.pet.running or boost_active)
                        and face_detector
                    )
                    keep_recording = self.recorder.recording
                    if not self.clients and not keep_faces and not keep_recording and not self._social_active:
                        # Nobody is watching: turn the camera off to save battery.
                        if no_viewers_since is None:
                            no_viewers_since = time.time()
                        elif time.time() - no_viewers_since > CAMERA_NO_VIEWER_SECS:
                            log.info("Camera off: no viewers for %.0f s", CAMERA_NO_VIEWER_SECS)
                            self.robot.submit(self._safe(self.robot.set_camera, False))
                            no_viewers_since = None
                    else:
                        no_viewers_since = None

                    if self.clients or keep_faces or keep_recording:
                        data = self.robot.latest_jpeg(self.config.camera_quality)
                        if data:
                            if self.clients:
                                await self.broadcast({
                                    "type": "camera",
                                    "image": base64.b64encode(data).decode(),
                                })
                            if keep_recording:
                                self.recorder.add_frame(data)
                            if keep_faces:
                                if face_future is not None and face_future.done():
                                    faces, (width, _h) = face_future.result()
                                    frame_for_faces = data
                                    face_future = None
                                    await self._on_faces(faces, width, frame_for_faces)
                                if face_future is None:
                                    loop = asyncio.get_running_loop()
                                    face_future = loop.run_in_executor(
                                        None, face_detector.detect_jpeg, data
                                    )
            except Exception:  # noqa: BLE001
                log.exception("camera loop error")
            await asyncio.sleep(interval)

    def _pet_base_info(self) -> Dict[str, object]:
        """Marked docked base vs current pose, for the pet-mode base leash."""
        marked = self._marked_pose
        if not marked:
            return {"marked": False}
        try:
            tel = self.robot.telemetry() or {}
        except Exception:  # noqa: BLE001
            tel = {}
        pose = tel.get("pose") or {}
        distance = None
        if pose and same_pose_origin(marked, pose):
            distance = (
                (float(pose.get("x", 0.0)) - float(marked.get("x", 0.0))) ** 2
                + (float(pose.get("y", 0.0)) - float(marked.get("y", 0.0))) ** 2
            ) ** 0.5
        return {
            "marked": True,
            "distance_mm": distance,
            "on_charger": bool(tel.get("on_charger")),
        }

    def _pet_vision_info(self) -> Dict[str, object]:
        """Latest vision state for pet mode: who/where the owner (or anyone) is."""
        info: Dict[str, object] = dict(self._last_faces_info)
        rec = self._last_recognized or {}
        _rec_fresh = bool(rec) and time.time() - float(rec.get("ts", 0) or 0) < 180
        info["name"] = rec.get("name") if _rec_fresh else None
        if info.get("angle") is None:
            info["angle"] = rec.get("angle")
        if info.get("cy") is None:
            info["cy"] = rec.get("cy")
        info["person_ts"] = rec.get("ts", 0.0)
        info["not_human"] = bool(
            self._face_present and time.time() < self._not_human_until
        )
        info["ts"] = max(float(info.get("ts", 0.0) or 0.0), float(rec.get("ts", 0.0) or 0.0))
        return info

    def _on_pet_action(self, desc: str) -> None:
        """Record a pet action in the activity history and broadcast it."""
        try:
            self.memory.add_activity(desc)
        except Exception:  # noqa: BLE001
            pass
        self.broadcast_ts(
            {"type": "log", "level": "info", "message": f"🐾 {desc}"}
        )
        if self.loop and self.loop.is_running():
            entries = self.memory.activity(50)
            self._run_coro(self.broadcast({"type": "pet_activity", "entries": entries}))

    def _pet_battery_info(self) -> dict:
        """Battery snapshot for the pet's low-battery / charger routines."""
        try:
            tel = self.robot.telemetry() or {}
        except Exception:  # noqa: BLE001
            tel = {}
        try:
            voltage = self.robot.battery_voltage()
            pct = self.robot.battery_percent()
        except Exception:  # noqa: BLE001
            voltage = pct = None
        return {
            "voltage": voltage,
            "pct": pct,
            "on_charger": bool(tel.get("on_charger") or tel.get("charging")),
            "charging": bool(tel.get("charging")),
        }

    def _pet_busy(self) -> bool:
        """True when the pet should stay quiet (user talking, robot speaking)."""
        if self._social_active or self._cube_active:
            return True
        if self._pending_speech > 0 or self.robot.is_speaking:
            return True
        now = time.time()
        if (
            getattr(self, "_awaiting_google", False)
            and now - float(getattr(self, "_awaiting_google_ts", 0.0)) < 120.0
        ):
            return True
        if (
            getattr(self, "_awaiting_name", False)
            and now - float(getattr(self, "_awaiting_name_ts", 0.0)) < 60.0
        ):
            return True
        if (
            getattr(self, "_pending_lang_offer", None)
            and now - float(getattr(self, "_pending_lang_offer_ts", 0.0)) < 60.0
        ):
            return True
        if self.stt is not None and self.stt.listening:
            return True
        return False

    def _resolve_search_target(self, text: str) -> Optional[dict]:
        """Turn a spoken search target into cube / person / object metadata."""
        raw = (text or "").strip(" ¿?¡!.,")
        if not raw:
            return None
        lang = self.lang
        es = lang == "es"
        low = raw.lower()
        people = []
        try:
            people = self.memory.people()
        except Exception:  # noqa: BLE001
            people = []
        for person in people:
            name = (person.get("name") or "").strip()
            if name and name.lower() == low:
                return {"raw": raw, "kind": "person", "canonical": name, "label": name}
        if low.startswith("a "):
            name = raw[2:].strip()
            if name:
                canon = next(
                    (p.get("name") for p in people
                     if (p.get("name") or "").lower() == name.lower()),
                    name[:1].upper() + name[1:],
                )
                return {"raw": raw, "kind": "person", "canonical": canon, "label": canon}
        canon, cleaned = object_query(raw)
        if canon == "cube":
            return {
                "raw": raw, "kind": "cube", "canonical": "cube",
                "label": "el cubo" if es else "the cube",
            }
        if canon:
            return {
                "raw": raw, "kind": "object", "canonical": canon,
                "label": OBJECT_NAMES.get(canon, {}).get(lang) or cleaned or raw,
            }
        for person in people:
            name = (person.get("name") or "").strip()
            if name and name.lower() == cleaned.lower():
                return {"raw": raw, "kind": "person", "canonical": name, "label": name}
        return None

    def _pet_scene_info(self) -> Dict[str, object]:
        """Scene snapshot for pet-mode narration (YOLO objects + faces).

        Wakes a short camera burst when needed and caches the last scan for a
        moment so the pet thread and robot thread don't run YOLO twice.
        """
        now = time.time()
        with self._pet_scene_lock:
            cached = dict(self._pet_scene_cache or {})
        if self._camera_manual_off:
            scene = dict(cached)
            scene["camera"] = False
            return scene
        if cached and now - float(cached.get("ts", 0.0) or 0.0) < 1.5:
            return cached
        # Keep the camera awake while the pet looks around and narrates.
        self._wake_pet_watch(5.0)
        if (
            self.robot.connected
            and not self.robot.camera_enabled
            and not self._social_active
        ):
            self.robot.submit(self._safe(self.robot.set_camera, True))
        jpeg = self.robot.latest_jpeg(self.config.camera_quality)
        if not jpeg:
            try:
                jpeg = self.robot.latest_jpeg_since(
                    self.robot.latest_frame_ts(),
                    timeout=1.5,
                    quality=self.config.camera_quality,
                )
            except Exception:  # noqa: BLE001
                jpeg = None
        objects = []
        if jpeg and self._objects_available and self._yolo_model_path is not None:
            try:
                with self._pet_scene_lock:
                    if self._object_detector is None:
                        self._object_detector = ObjectDetector(self._yolo_model_path)
                    # OpenCV DNN nets are not thread-safe: serialize inference.
                    detections, (width, _height) = self._object_detector.detect_jpeg(
                        jpeg, conf_threshold=0.35
                    )
                seen = set()
                for det in detections:
                    name = str(det.get("name") or "")
                    if not name or name in seen:
                        continue
                    seen.add(name)
                    direction = None
                    box = det.get("box") or []
                    if len(box) == 4 and width:
                        cx = (float(box[0]) + float(box[2]) / 2.0) / float(width)
                        if cx < 0.38:
                            direction = "left"
                        elif cx > 0.62:
                            direction = "right"
                        else:
                            direction = "center"
                    objects.append({
                        "name": name,
                        "confidence": float(det.get("confidence", 0.0) or 0.0),
                        "direction": direction,
                    })
                    if len(objects) >= 5:
                        break
            except Exception as e:  # noqa: BLE001
                log.warning("Pet scene detection failed: %s", e)
        if objects and self.settings.get("pet_memory", True):
            try:
                tel = self.robot.telemetry() or {}
            except Exception:  # noqa: BLE001
                tel = {}
            pose = tel.get("pose") or {}
            for obj in objects:
                self.memory.remember_place(
                    "object", obj["name"], direction=obj.get("direction"),
                    x=pose.get("x"), y=pose.get("y"),
                    angle_deg=pose.get("angle_deg"),
                )
        faces_info = self._pet_vision_info()
        try:
            known_places = (
                self.memory.places(limit=12)
                if self.settings.get("pet_memory", True) else []
            )
        except Exception:  # noqa: BLE001
            known_places = []
        scene: Dict[str, object] = {
            "ts": time.time() if jpeg else float(cached.get("ts", 0.0) or 0.0),
            "camera": bool(jpeg),
            "objects": objects,
            "faces": int(faces_info.get("faces", 0) or 0),
            "name": faces_info.get("name"),
            "not_human": bool(faces_info.get("not_human")),
            "cube": bool(self.robot.cube_fresh()) if self.robot.connected else False,
            "yolo": bool(self._objects_available),
            "known_places": known_places,
        }
        with self._pet_scene_lock:
            self._pet_scene_cache = scene
        return scene

    async def _on_faces(self, faces, width: int, jpeg: Optional[bytes] = None) -> None:
        """React to face presence changes (with hysteresis against flicker).

        Finding someone must never be silent: on the absent->present
        transition Cozmo greets them — a compliment, or a jab in unleashed
        mode, personalized when the face is a known person.
        """
        if faces:
            self._face_absent_checks = 0
            # Track the first face even when unrecognized: pet mode follows
            # and centers ANYone in view to identify them.
            try:
                _ang0 = turn_angle_for_face(faces[0], width)
            except Exception:  # noqa: BLE001
                _ang0 = None
            _cy0 = 0.5
            try:
                _fx0, _fy0, _fw0, _fh0 = faces[0]
                if width:
                    _cy0 = max(0.0, min(1.0, ((_fy0 + _fh0 / 2) / (width * 0.75))))
            except Exception:  # noqa: BLE001
                pass
            self._last_faces_info = {
                "faces": len(faces), "ts": time.time(), "angle": _ang0, "cy": _cy0,
            }
            if not self._face_present:
                self._face_present = True
                await self.log_to_ui(self.t("face_seen"), "ok")
                self.memory.add(KIND_EVENT, "vi una cara", lang=self.lang)
                self.emotions.set("excited", reason="face seen")
                angle = turn_angle_for_face(faces[0], width)
                if angle is not None and self.robot.connected:
                    self.robot.submit(self._safe(self.robot.turn, angle))
                # Greet (once per appearance, with a cooldown against repeats).
                now = time.time()
                person = None
                if jpeg:
                    loop = asyncio.get_running_loop()
                    person = await loop.run_in_executor(
                        None, self._recognize_frame, jpeg
                    )
                if person:
                    self._current_person_id = person["face_id"]
                if (
                    self.robot.connected
                    and not self._social_active
                    and self._pending_speech == 0
                    and now - self._last_face_greet >= 90.0
                ):
                    friendly = bool(width and faces[0][2] / width > 0.18)
                    savage = getattr(self.llm, "personality", "") == "unleashed"
                    if self.pet.running and random.random() < 0.45:
                        # Free mode sees you → joke first, routine broken.
                        line = pick_joke(self.lang, savage=savage)
                        self.robot.submit(self._safe(self.robot.set_face, "smug"))
                    else:
                        line = self._greeting_line(
                            savage=savage,
                            friendly=friendly,
                            name=person.get("name") if person else None,
                            tone=person.get("tone") if person else None,
                            last_topic=person.get("last_topic") if person else None,
                        )
                    if not person and not self.pet.running:
                        # While pet mode runs, never hijack the moment with a
                        # name interrogation/mic opening: the pet itself
                        # tracks and identifies whoever is in view.
                        line = self._with_name_question(line)
                    if person:
                        _cy = 0.5
                        try:
                            _fx, _fy, _fw, _fh = faces[0]
                            if width:
                                _cy = max(0.0, min(1.0, ((_fy + _fh / 2) / (width * 0.75))))
                        except Exception:  # noqa: BLE001
                            pass
                        self._last_recognized = {
                            "name": person.get("name"), "angle": angle,
                            "cy": _cy, "ts": time.time(),
                        }
                        self.memory.record_meeting(person["face_id"])
                        if person.get("name") and self.settings.get("pet_memory", True):
                            try:
                                _fx, _fy, _fw, _fh = faces[0]
                                _cx = (_fx + _fw / 2) / width if width else 0.5
                                _pdir = "left" if _cx < 0.38 else ("right" if _cx > 0.62 else "center")
                                _tel = self.robot.telemetry() or {}
                                _pose = _tel.get("pose") or {}
                                self.memory.remember_place(
                                    "person", person["name"], direction=_pdir,
                                    x=_pose.get("x"), y=_pose.get("y"),
                                    angle_deg=_pose.get("angle_deg"),
                                )
                            except Exception:  # noqa: BLE001
                                pass
                        self._apply_greeting_face(person)
                    self.memory.add(
                        KIND_COZMO, line, lang=self.lang,
                        emotion=self.emotions.get(),
                        person_id=self._current_person_id,
                    )
                    await self.broadcast({"type": "chat", "role": "cozmo", "text": line})
                    self._speak_async(line)
                    self._emit_webhook(
                        "face_seen",
                        person=person.get("name") if person else None,
                        line=line,
                    )
                    self._last_face_greet = now
        else:
            self._face_absent_checks += 1
            self._last_faces_info = {"faces": 0, "ts": time.time()}
            if self._face_absent_checks >= 4:
                self._face_present = False
                self._current_person_id = None
                self._not_human_until = 0.0

    async def _sim_loop(self) -> None:
        """Push live twin telemetry at ~20 Hz while moving/animating/speaking."""
        last_sig = ""
        while True:
            try:
                await asyncio.sleep(0.05)
                if (
                    not self.clients
                    or not hasattr(self.robot, "sim_command")
                    or not self.robot.connected
                ):
                    last_sig = ""
                    continue
                state = self.robot.sim_ui_state()
                if not state:
                    continue
                payload = {
                    "type": "sim_state",
                    "telemetry": state,
                    "lights": state.get("lights"),
                    "face": state.get("face"),
                    "face_shown": self._effective_face(),
                    "face_text": state.get("face_text", ""),
                    "cube_seen": bool(state.get("cube_seen")),
                    "speaking": bool(
                        self.robot.is_speaking or self._pending_speech > 0
                    ),
                }
                sig = json.dumps(payload, sort_keys=True)
                busy = bool(state.get("busy") or self._pending_speech > 0)
                if busy or sig != last_sig:
                    await self.broadcast(payload)
                    last_sig = sig
            except asyncio.CancelledError:
                break
            except Exception:  # noqa: BLE001
                log.exception("sim loop error")

    async def _status_loop(self) -> None:
        while True:
            try:
                # Refresh Ollama reachability off the event loop.
                if time.time() - self._llm_checked > 10:
                    loop = asyncio.get_running_loop()
                    self._llm_ok = await loop.run_in_executor(None, self.llm.is_reachable)
                    self._llm_checked = time.time()
                self.emotions.tick(dt=self.config.status_interval)
                # Laughter heard while speaking: answer it now that he finished.
                if (
                    self._laugh_pending
                    and self._pending_speech == 0
                    and not self.robot.is_speaking
                    and not self._social_active
                ):
                    self._laugh_pending = False
                    await self._laugh_reaction()
                # Robot heartbeat watchdog: no packet for a while = the WiFi
                # link is really dead, even if the socket still looks open.
                self.robot.poll_heartbeat()
                hb_age = self.robot.heartbeat_age()
                if self.robot.link_ok:
                    self._hb_warned = False
                    self._hb_disconnecting = False
                    self._hb_probed = False
                    self._hb_reconnect_tried = False
                elif self.robot.connected and hb_age is not None:
                    if hb_age > HEARTBEAT_TIMEOUT_SECS and not self._hb_warned:
                        self._hb_warned = True
                        await self.log_to_ui(
                            f"💔 Sin latido del robot hace {hb_age:.0f} s: revisa la WiFi/batería de Cozmo"
                            if self.lang == "es"
                            else f"💔 No robot heartbeat for {hb_age:.0f} s: check Cozmo's WiFi/battery",
                            "warn",
                        )
                    # Active probe before declaring death: RobotState streaming
                    # can sleep while the animation stream is idle-off, which
                    # looks exactly like a dead link. Wake it briefly and look
                    # for fresh packets before giving up on the connection.
                    if hb_age > HEARTBEAT_TIMEOUT_SECS and not self._hb_probed:
                        self._hb_probed = True
                        loop = asyncio.get_running_loop()
                        await loop.run_in_executor(None, self.robot.probe_link)
                        self.robot.poll_heartbeat()
                        if self.robot.link_ok:
                            self._hb_warned = False
                            self._hb_probed = False
                    hb_age = self.robot.heartbeat_age()
                    if (
                        hb_age is not None
                        and hb_age > HEARTBEAT_TIMEOUT_SECS * 2
                        and not self._hb_disconnecting
                    ):
                        self._hb_disconnecting = True
                        log.warning("Robot heartbeat lost (%.0f s): force disconnect", hb_age)
                        await self.log_to_ui(
                            "💔 Robot desconectado (sin latido). Acércalo a la WiFi y pulsa Conectar"
                            if self.lang == "es"
                            else "💔 Robot disconnected (no heartbeat). Bring it near WiFi and press Connect",
                            "error",
                        )
                        self._forget_marked_pose()
                        self.robot.disconnect()
                        if not self._hb_reconnect_tried:
                            # One automatic reconnect: a WiFi roam blip shouldn't
                            # end the session when the robot is right there.
                            self._hb_reconnect_tried = True

                            async def _reconnect_once() -> None:
                                await asyncio.sleep(3)
                                if not self.robot.connected:
                                    log.info("Heartbeat lost: trying one auto-reconnect")
                                    self.robot.connect(
                                        on_done=lambda ok, m: self._run_coro(self._on_connect_done(ok, m))
                                    )

                            asyncio.create_task(_reconnect_once())
                if time.time() - self._last_reminder_check >= 2.0:
                    self._last_reminder_check = time.time()
                    await self._check_due_reminders()
                await self._maybe_warn_low_battery()
                await self._maybe_auto_disconnect()
                await self.broadcast(self.status())
            except Exception:  # noqa: BLE001
                log.exception("status loop error")
            await asyncio.sleep(self.config.status_interval)

    def _load_battery_history(self) -> None:
        """Seed the in-memory battery chart from the CSV log."""
        path = self.config.data_dir / "battery_log.csv"
        try:
            with open(path, newline="", encoding="utf-8") as fh:
                rows = list(csv.reader(fh))
        except OSError:
            return
        for row in rows[-121:]:
            if not row or row[0] == "ts":
                continue
            try:
                self._battery_history.append({
                    "t": row[0].split()[-1],
                    "v": round(float(row[1]), 3),
                    "pct": int(row[2]) if row[2] else None,
                    "on": int(row[3] or 0),
                    "chg": int(row[4] or 0),
                })
            except (IndexError, ValueError):
                continue

    def _log_battery(self) -> None:
        """Append a battery/activity sample to data/battery_log.csv every 30 s."""
        now = time.time()
        if now - self._last_battery_log < 30.0:
            return
        self._last_battery_log = now
        if not self.robot.connected:
            return
        voltage = self.robot.battery_voltage()
        if voltage is None:
            return
        telemetry = self.robot.telemetry()
        row = [
            time.strftime("%Y-%m-%d %H:%M:%S"),
            f"{voltage:.2f}",
            self.robot.battery_percent(),
            int(bool(telemetry.get("on_charger"))),
            int(bool(telemetry.get("charging"))),
            int(self.robot.camera_enabled),
            int(bool(getattr(self.robot, "_anim_active", False))),
            self.emotions.get(),
            len(self.clients),
        ]
        path = self.config.data_dir / "battery_log.csv"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            new = not path.exists()
            with open(path, "a", encoding="utf-8") as fh:
                if new:
                    fh.write(
                        "ts,voltage,pct,on_charger,charging,camera,anim,emotion,clients\n"
                    )
                fh.write(",".join(str(value) for value in row) + "\n")
        except OSError:
            pass
        self._battery_history.append({
            "t": time.strftime("%H:%M:%S"),
            "v": round(voltage, 3),
            "pct": self.robot.battery_percent(),
            "on": int(bool(telemetry.get("on_charger"))),
            "chg": int(bool(telemetry.get("charging"))),
        })

    async def _maybe_warn_low_battery(self) -> None:
        """Warn on low battery and protect the LiPo when it is critical."""
        self._log_battery()
        if not self.robot.connected:
            self._low_battery_mode = False
            return
        voltage = self.robot.battery_voltage()
        if not voltage:
            return
        telemetry = self.robot.telemetry()
        if telemetry.get("on_charger") or telemetry.get("charging"):
            self._low_battery_mode = False
            self._lowbat_streak = 0
            self._auto_return_attempted = False
            return
        # Autonomous return to a marked base pose on sustained low battery
        # (streak-filtered so motor-load voltage sag cannot trigger it).
        if voltage <= AUTO_RETURN_VOLTAGE:
            self._lowbat_streak += 1
        else:
            self._lowbat_streak = 0
        if should_auto_return(
            voltage, telemetry, self._marked_pose, telemetry.get("pose") or {},
            self._lowbat_streak, self._auto_return_attempted,
            auto_enabled=os.environ.get("COZMO_AUTO_RETURN", "1") != "0",
        ):
            self._auto_return_attempted = True
            asyncio.create_task(self._return_to_base(self._marked_pose))
            return
        if voltage < LOW_BATTERY_CRITICAL:
            if not self._low_battery_mode:
                self._low_battery_mode = True
                self.robot.submit(self._safe(self.robot.enter_low_power))
                if self.pet.running:
                    if self._pet_voice_active:
                        self._toggle_wake(False, persist=False)
                    self.pet.stop()
                await self.log_to_ui(self.t("evt_battery_critical"), "warn")
            return  # skip speech: protect the remaining charge
        if voltage >= LOW_BATTERY_VOLTAGE:
            self._low_battery_mode = False
            return
        if time.time() - self._last_battery_warn < LOW_BATTERY_INTERVAL:
            return
        self._last_battery_warn = time.time()
        await self.log_to_ui(self.t("evt_low_battery"), "warn")
        self._emit_webhook("low_battery", voltage=round(float(voltage), 2))
        self.robot.submit(self._safe(self.robot.say, self.t("evt_low_battery_say")))

    async def _maybe_auto_disconnect(self) -> None:
        """Disconnect after long inactivity so Cozmo can sleep and save power."""
        if IDLE_DISCONNECT_MIN <= 0 or not self.robot.connected:
            self._no_clients_since = None
            return
        busy = (
            bool(self.clients)
            or self.pet.running
            or self.recorder.recording
            or self.wake_mode
            or (self.stt is not None and self.stt.listening)
        )
        if busy:
            self._no_clients_since = None
            return
        now = time.time()
        if self._no_clients_since is None:
            self._no_clients_since = now
            return
        if now - self._no_clients_since < IDLE_DISCONNECT_MIN * 60:
            return
        self._no_clients_since = None
        log.info("Auto-disconnecting: %.0f min idle to save battery", IDLE_DISCONNECT_MIN)
        self._forget_marked_pose()
        self.robot.disconnect()


def create_app(config: Config) -> FastAPI:
    """Build the FastAPI application."""
    hub = Hub(config)
    # Must exist before the StaticFiles mounts below.
    config.recordings_dir.mkdir(parents=True, exist_ok=True)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        hub.loop = asyncio.get_running_loop()
        config.photos_dir.mkdir(parents=True, exist_ok=True)
        config.recordings_dir.mkdir(parents=True, exist_ok=True)
        hub._llm_ok = hub.llm.is_reachable()
        hub._llm_checked = time.time()
        if isinstance(hub.robot, SimRobot) and not hub._twin_session_active:
            hub._begin_twin_session()
        hub._apply_startup_modes()
        # If the embedding backend/model changed (e.g. installed bge-m3 after
        # using the offline hash), re-embed stored memories in the background.
        try:
            if hub.memory.rag_maintenance_needed():
                hub._rag_stop_event.clear()
                threading.Thread(
                    target=hub._run_rag_reindex,
                    name="rag-reindex",
                    daemon=True,
                ).start()
        except Exception:  # noqa: BLE001
            log.exception("Could not start RAG reindex thread")
        hub._tasks = [
            asyncio.create_task(hub._camera_loop()),
            asyncio.create_task(hub._status_loop()),
            asyncio.create_task(hub._sim_loop()),
        ]
        log.info("Cozmo Companion %s ready (STT=%s, LLM=%s)",
                 __version__, hub._stt_available, hub._llm_ok)
        try:
            yield
        finally:
            hub._rag_stop_event.set()
            for task in hub._tasks:
                task.cancel()
            if hub.stt:
                hub.stt.stop_listening()
            if hub.stt_wake:
                hub.stt_wake.stop_listening()
            hub.pet.stop()
            hub.robot.shutdown()
            if hub._twin_session_active:
                # An unaccepted twin session never reaches the canonical DB.
                hub._twin_session_active = False
                memory_now = hub.memory
                if memory_now is not hub._main_memory:
                    try:
                        memory_now.close()
                    except Exception:  # noqa: BLE001
                        pass
                hub.memory = hub._main_memory
                hub._cleanup_twin_staging()
            hub._close_memories()

    app = FastAPI(title="Cozmo Companion", version=__version__, lifespan=lifespan)
    app.state.hub = hub

    @app.get("/")
    async def index():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/dev")
    async def dev_page():
        """Developer options page: logical twin / hardware bench."""
        return FileResponse(STATIC_DIR / "dev.html")

    @app.get("/api/health")
    async def health():
        return {"status": "ok", "version": __version__, "app": "cozmo-companion"}

    @app.get("/api/sim/audio/{file_id}.wav")
    def sim_audio_file(file_id: int):
        """Decode a Wwise WEM animation SFX to cached PCM WAV for the twin."""
        from .sim_audio import get_wav_path

        wav = get_wav_path(file_id)
        if wav is None:
            raise HTTPException(status_code=404, detail="animation audio unavailable")
        return FileResponse(
            wav,
            media_type="audio/wav",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    @app.get("/api/face/{expression}.png")
    async def face_image(expression: str):
        """Render Cozmo's 128x32 blue OLED face (same bitmap as the robot)."""
        if expression not in FACE_EXPRESSIONS and expression != "custom":
            raise HTTPException(status_code=404, detail="unknown face expression")
        shown = hub._effective_face() if expression == "auto" else expression
        if shown == "custom":
            data = render_text_png(str(getattr(hub.robot, "face_text", "") or ""))
            if data is None:
                data = render_png(EMOTION_FACE.get(hub.emotions.get(), "neutral"))
        else:
            data = render_png(shown)
        if not data:
            raise HTTPException(status_code=404, detail="face not renderable")
        cache = (
            "no-store"
            if expression in ("auto", "custom")
            else "public, max-age=86400"
        )
        return Response(
            content=data,
            media_type="image/png",
            headers={"Cache-Control": cache},
        )

    @app.get("/api/recordings")
    async def recordings():
        files = sorted(
            (p.name for p in config.recordings_dir.glob("*.*") if p.suffix in (".mp4", ".gif")),
            reverse=True,
        )
        return {"files": files}

    @app.get("/api/photos")
    async def photos():
        """Gallery feed: every image Cozmo captured (photos, scans), newest first."""
        items = []
        for p in sorted(
            config.photos_dir.glob("*.*"),
            key=lambda f: f.stat().st_mtime if f.exists() else 0,
            reverse=True,
        ):
            if p.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                continue
            try:
                st = p.stat()
            except OSError:
                continue
            items.append({
                "name": p.name,
                "url": f"/photos/{p.name}",
                "size": st.st_size,
                "ts": int(st.st_mtime),
            })
        return {"photos": items[:120]}

    @app.get("/api/profile")
    async def export_profile():
        """Downloadable export of the canonical personality forged with Cozmo."""
        return user_profile_mod.export_payload(hub._profile(), hub.lang)

    @app.post("/api/profile")
    async def import_profile(request: Request):
        """Restore a previously exported profile (canonical, survives twins)."""
        try:
            payload = await request.json()
        except Exception:  # noqa: BLE001
            raise HTTPException(status_code=400, detail="invalid json")
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="invalid profile")
        prof = user_profile_mod.import_payload(payload)
        hub._save_profile(prof)
        await hub.broadcast({
            "type": "house",
            "house": hub.house.public(hub.lang),
            "soul": hub.soul.public(hub.lang),
            "profile": hub._profile_public(),
            "sandbox": hub._sandbox_public(),
        })
        return {
            "ok": True,
            "profile": hub._profile_public(),
            "build_order": user_profile_mod.build_order(prof),
        }

    @app.get("/api/diary")
    async def diary():
        """Cozmo's life log: recent interactions + known people."""
        return {"entries": hub.memory.diary(), "people": hub.memory.people()}

    @app.get("/api/pet_activity")
    async def pet_activity():
        """What the autonomous pet has seen and done recently."""
        return {"entries": hub.memory.activity(60), "places": hub.memory.places(20)}

    @app.get("/api/rag")
    async def rag_memory(limit: int = 120, kind: str = "", q: str = ""):
        """Inspect what Cozmo's semantic RAG memory has captured."""
        lim = max(1, min(int(limit or 100), 300))
        # Resolve the backend once even on an empty database so the card shows
        # Ollama/bge-m3 as soon as it is installed (not a stale hash label).
        if hub.embedder.backend == "hash" and hub.embedder.probe():
            try:
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, hub.embedder.embed, "__probe__")
            except Exception:  # noqa: BLE001
                pass
        entries = hub.memory.rag_entries(
            limit=lim, kind=kind or None, query=q or None
        )
        info = hub.embedder.info()
        return {
            "entries": entries,
            "counts": hub.memory.rag_counts(),
            "backend": info.get("backend"),
            "embed_model": info.get("model"),
            "dim": info.get("dim"),
        }

    @app.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket) -> None:
        await ws.accept()
        hub.clients.add(ws)
        try:
            await ws.send_text(json.dumps(hub.status(), ensure_ascii=False))
            while True:
                raw = await ws.receive_text()
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                await hub.dispatch(msg, ws)
        except WebSocketDisconnect:
            pass
        except RuntimeError:
            # Client vanished during the WiFi switch / page reload.
            pass
        finally:
            hub.clients.discard(ws)

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.mount("/recordings", StaticFiles(directory=config.recordings_dir), name="recordings")
    app.mount("/photos", StaticFiles(directory=config.photos_dir), name="photos")
    return app
