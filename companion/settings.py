"""Persisted robot setup: modes, language, voice and AI defaults.

Stored in ``data/settings.json`` so the setup wizard configures the robot
itself (not just one browser): on every launch the hub restores the saved
language, conversation mode, wake-word, pet mode options, voice and AI.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict

log = logging.getLogger("companion.settings")

SETTINGS_FILENAME = "settings.json"

# None means "not chosen in setup yet": fall back to env/CLI defaults.
DEFAULTS: Dict[str, Any] = {
    "lang": None,
    "conv_mode": "button",
    "conv_pause": None,
    "wake_mode": False,
    "pet_enabled": False,
    "pet_narrate": True,
    "pet_playful": True,
    "pet_cubes": True,
    "pet_voice": True,
    "pet_routines": True,
    "pet_memory": True,
    "faces_live": False,
    "narrate": None,
    "personality": None,
    "llm_model": None,
    "tts_voice": None,
    "tts_preset": None,
    "search_enabled": True,
    "cubes_enabled": True,
    "house": None,
    "user_personality": None,
}

_BOOL_KEYS = (
    "wake_mode", "pet_enabled", "pet_narrate", "pet_playful", "pet_cubes",
    "pet_voice", "pet_routines", "pet_memory", "faces_live",
    "search_enabled", "cubes_enabled",
)

# Built-in "recommended / complete" profile: one-click setup for people who
# skip the wizard. Language, voice and API keys stay as configured by env.
DEFAULT_PROFILE: Dict[str, Any] = {
    "conv_mode": "button",
    "conv_pause": 1.5,
    "wake_mode": False,
    "pet_enabled": True,
    "pet_narrate": True,
    "pet_playful": True,
    "pet_cubes": True,
    "pet_voice": True,
    "pet_routines": True,
    "pet_memory": True,
    "faces_live": False,
    "narrate": True,
    "search_enabled": True,
    "cubes_enabled": True,
    "personality": "unleashed",
}
_TEXT_KEYS = ("personality", "llm_model", "tts_voice", "tts_preset")


def sanitize(data: Dict[str, Any]) -> Dict[str, Any]:
    """Return a validated copy of ``data`` merged over the defaults."""
    out: Dict[str, Any] = dict(DEFAULTS)
    if isinstance(data, dict):
        for key in DEFAULTS:
            if key in data:
                out[key] = data[key]
    lang = out.get("lang")
    out["lang"] = lang if lang in ("es", "en") else None
    if out.get("conv_mode") not in ("button", "free", "keyword"):
        out["conv_mode"] = "button"
    pause = out.get("conv_pause")
    if pause is None:
        out["conv_pause"] = None
    else:
        try:
            out["conv_pause"] = round(max(0.3, min(5.0, float(pause))), 2)
        except (TypeError, ValueError):
            out["conv_pause"] = None
    for key in _BOOL_KEYS:
        out[key] = bool(out.get(key))
    narrate = out.get("narrate")
    out["narrate"] = None if narrate is None else bool(narrate)
    for key in _TEXT_KEYS:
        value = out.get(key)
        if isinstance(value, str):
            value = value.strip()
            out[key] = value or None
        else:
            out[key] = None
    house = out.get("house")
    out["house"] = dict(house) if isinstance(house, dict) else None
    profile = out.get("user_personality")
    if isinstance(profile, dict) and profile:
        from .user_profile import sanitize_profile

        out["user_personality"] = sanitize_profile(profile)
    else:
        out["user_personality"] = None
    return out


def load_settings(data_dir) -> Dict[str, Any]:
    """Read ``data_dir/settings.json`` (validated), or defaults if absent."""
    path = Path(data_dir) / SETTINGS_FILENAME
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return sanitize(raw)
    except FileNotFoundError:
        pass
    except Exception as e:  # noqa: BLE001
        log.warning("Could not read settings %s: %s", path, e)
    return sanitize({})


def save_settings(data_dir, updates: Dict[str, Any]) -> Dict[str, Any]:
    """Merge ``updates`` into the stored settings and return the result."""
    path = Path(data_dir) / SETTINGS_FILENAME
    current = load_settings(data_dir)
    merged = dict(current)
    for key, value in (updates or {}).items():
        if key in DEFAULTS:
            merged[key] = value
    merged = sanitize(merged)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    except OSError as e:
        log.warning("Could not save settings %s: %s", path, e)
    return merged
