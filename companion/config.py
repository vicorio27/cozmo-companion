"""Configuration for Cozmo Companion.

Values can be overridden with environment variables (COZMO_*) or CLI flags
in run.py. CLI flags win over environment variables.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Places to look for a Vosk model, in priority order.
_VOSK_SEARCH_DIRS = [
    PROJECT_ROOT / "models",
    PROJECT_ROOT.parent / "Cozmo-Voice-Commands" / "cvc" / "models" / "vosk",
]


_VOSK_MODEL_LANG_HINTS = {"es": ("-es-", "spanish"), "en": ("-en-", "english")}


def _vosk_model_dirs() -> list:
    """All installed Vosk model directories (each contains 'am' or 'conf')."""
    found = []
    for base in _VOSK_SEARCH_DIRS:
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir()):
            if child.is_dir() and ((child / "am").exists() or (child / "conf").exists()):
                found.append(child)
    return found


def model_lang_of(path) -> Optional[str]:
    """Language a Vosk model directory is for ('es'/'en') by its name, or None."""
    if not path:
        return None
    name = Path(path).name.lower()
    for lang, hints in _VOSK_MODEL_LANG_HINTS.items():
        if any(hint in name for hint in hints):
            return lang
    return None


def find_vosk_model_for(lang: str) -> Optional[Path]:
    """Best Vosk model for ``lang``: env override, matching model, else any."""
    env = os.environ.get("COZMO_VOSK_MODEL")
    if env:
        p = Path(env)
        return p if p.is_dir() else None
    dirs = _vosk_model_dirs()
    for child in dirs:
        if model_lang_of(child) == lang:
            return child
    return dirs[0] if dirs else None


def find_vosk_model() -> Optional[Path]:
    """Default Vosk model (Spanish-preferred, backwards compatible)."""
    return find_vosk_model_for("es")


def installed_stt_languages() -> list:
    """Languages with an installed Vosk model, e.g. ['en', 'es']."""
    langs = []
    for child in _vosk_model_dirs():
        lang = model_lang_of(child)
        if lang and lang not in langs:
            langs.append(lang)
    return sorted(langs)


def find_yolo_model() -> Optional[Path]:
    """Return the YOLOv8 ONNX model path if present, else None.

    Priority: ``COZMO_YOLO_MODEL`` env override, then ``models/yolov8n.onnx``
    in the project (the installer can download it there; models are optional).
    """
    env = os.environ.get("COZMO_YOLO_MODEL")
    if env:
        p = Path(env)
        return p if p.is_file() else None
    candidate = PROJECT_ROOT / "models" / "yolov8n.onnx"
    return candidate if candidate.is_file() else None


@dataclass
class Config:
    """Runtime configuration."""

    host: str = field(default_factory=lambda: os.environ.get("COZMO_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.environ.get("COZMO_PORT", "8000")))
    language: str = field(default_factory=lambda: os.environ.get("COZMO_LANG", "es"))

    ollama_url: str = field(
        default_factory=lambda: os.environ.get("COZMO_OLLAMA_URL", "http://localhost:11434")
    )
    ollama_model: str = field(default_factory=lambda: os.environ.get("COZMO_OLLAMA_MODEL", "phi3"))
    personality: str = field(
        default_factory=lambda: os.environ.get("COZMO_PERSONALITY", "unleashed")
    )
    news_count: int = field(
        default_factory=lambda: int(os.environ.get("COZMO_NEWS_COUNT", "5") or 5)
    )
    news_timeout: float = field(
        default_factory=lambda: float(os.environ.get("COZMO_NEWS_TIMEOUT", "8") or 8)
    )
    news_feeds: str = field(
        default_factory=lambda: os.environ.get("COZMO_NEWS_FEEDS", "")
    )
    # Local Ollama vision model used by Blackjack's real-card scanner.
    vision_model: str = field(
        default_factory=lambda: os.environ.get("COZMO_VISION_MODEL", "qwen3.5:0.8B")
    )
    vision_timeout: float = field(
        default_factory=lambda: float(os.environ.get("COZMO_VISION_TIMEOUT", "40") or 40)
    )

    vosk_model: Optional[Path] = field(default_factory=find_vosk_model)
    yolo_model: Optional[Path] = field(default_factory=find_yolo_model)
    # Software twin mode: run the whole app against the logical Cozmo model
    # (companion/sim_robot.py) instead of physical robot hardware.
    sim_mode: bool = field(
        default_factory=lambda: os.environ.get("COZMO_SIM", "0").strip().lower()
        in ("1", "true", "yes", "on")
    )

    photos_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "photos")
    recordings_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "recordings")
    data_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data")
    camera_fps: float = 5.0
    camera_quality: int = 60
    status_interval: float = 2.0

    @property
    def ollama_generate_url(self) -> str:
        return self.ollama_url.rstrip("/") + "/api/generate"
