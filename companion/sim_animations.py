"""Real pycozmo animation clips for the logical twin.

The physical Cozmo plays 993 clips from the pycozmo asset bundle: head angle,
lift height, wheel/body motion, backpack-light keyframes, procedural OLED
faces and audio events. The twin parses those same FlatBuffer clips on demand
so the 3D viewer and SimRobot can reproduce them without hardware.

Public API:
- available_animations() -> list[str] (falls back to a small built-in list)
- has_animations() -> bool
- get_clip(name) -> dict | None (cached, JSON-serializable for the web UI)
- sample_track(track, t_ms, initial, default)
"""
from __future__ import annotations

import base64
import hashlib
import io
import logging
import threading
from typing import Dict, List, Optional

log = logging.getLogger("companion.sim_anim")

# Fallback names used only when pycozmo animation assets are not installed.
FALLBACK_ANIMATIONS = (
    "anim_bored_01",
    "anim_pounce_success_01",
    "anim_reacttoblock_frustrated_01",
    "anim_knowledgegraph_getin_01",
    "anim_dizzy_pickup_02",
    "anim_gotosleep_sleeping_01",
    "anim_memorymatch_failhand_01",
    "anim_speedtap_wingame_intensity02_01",
    "anim_fistbump_success_01",
    "anim_celebrate_01",
    "anim_happy_01",
    "anim_sad_01",
    "anim_angry_01",
    "anim_lookaround_01",
    "anim_cube_spin_01",
    "anim_pet_react_01",
)

_lock = threading.Lock()
_meta_loaded = False
_meta_ok = False
_meta: Dict[str, str] = {}
_cache: Dict[str, dict] = {}


def _load_meta() -> bool:
    global _meta_loaded, _meta_ok, _meta
    if _meta_loaded:
        return _meta_ok
    with _lock:
        if _meta_loaded:
            return _meta_ok
        _meta_loaded = True
        try:
            import pycozmo.anim_encoder as ae
            import pycozmo.util as util

            anim_dir = util.get_cozmo_anim_dir()
            if not anim_dir.is_dir():
                raise FileNotFoundError(f"animation dir missing: {anim_dir}")
            meta = ae.get_clip_metadata(str(anim_dir))
            _meta = {str(k): str(v.fspec) for k, v in meta.items()}
            _meta_ok = bool(_meta)
        except Exception as e:  # noqa: BLE001
            log.debug("pycozmo animation assets unavailable: %s", e)
            _meta = {}
            _meta_ok = False
        return _meta_ok


def has_animations() -> bool:
    return _load_meta()


def available_animations() -> List[str]:
    if _load_meta():
        return sorted(_meta)
    return list(FALLBACK_ANIMATIONS)


def _fallback_clip(name: str, duration_ms: int = 900) -> dict:
    """Small generated clip when pycozmo assets are missing."""
    return {
        "name": name,
        "duration_ms": duration_ms,
        "source": "fallback",
        "head": [
            {"t": 0, "d": 120, "v": -12.0},
            {"t": 180, "d": 160, "v": 26.0},
            {"t": 420, "d": 180, "v": 6.0},
            {"t": 620, "d": 200, "v": 14.0},
        ],
        "lift": [
            {"t": 0, "d": 150, "v": 0.05},
            {"t": 240, "d": 180, "v": 0.65},
            {"t": 520, "d": 220, "v": 0.1},
        ],
        "body": [],
        "lights": [],
        "face_tracks": [],
        "face_frames": [],
        "audio_events": [],
    }


def _png_data_url(mono_img) -> str:
    from .face import colorize_oled

    rgb = colorize_oled(mono_img)
    buf = io.BytesIO()
    rgb.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _light_rgb(kf) -> List[int]:
    parts = (
        getattr(kf, "left", None),
        getattr(kf, "front", None),
        getattr(kf, "middle", None),
        getattr(kf, "back", None),
        getattr(kf, "right", None),
    )
    rgb = []
    for ch in ("red", "green", "blue"):
        vals = [int(getattr(p, ch, 0) or 0) for p in parts if p is not None]
        rgb.append(max(vals) if vals else 0)
    if rgb and max(rgb) <= 1:
        rgb = [min(255, v * 255) for v in rgb]
    return [max(0, min(255, int(v))) for v in rgb]


def _parse_clip(name: str, fspec: str) -> Optional[dict]:
    import pycozmo.anim as anim
    import pycozmo.anim_encoder as ae

    clips = ae.AnimClips.from_fb_file(fspec).clips
    if not clips:
        return None
    clip = next((c for c in clips if c.name == name), clips[0])
    head: List[dict] = []
    lift: List[dict] = []
    body: List[dict] = []
    lights: List[dict] = []
    face_tracks: List[dict] = []
    face_frames: List[str] = []
    face_index: Dict[str, int] = {}
    audio_events: List[dict] = []
    end_ms = 0

    for kf in clip.keyframes:
        t = int(getattr(kf, "trigger_time_ms", 0) or 0)
        d = int(getattr(kf, "duration_ms", 0) or 0)
        end_ms = max(end_ms, t + d)
        if isinstance(kf, ae.AnimHeadAngle):
            head.append({"t": t, "d": d, "v": float(kf.angle_deg)})
        elif isinstance(kf, ae.AnimLiftHeight):
            # Firmware clips use 0..92 mm; map to 0..1 lift ratio for the twin.
            lift.append({"t": t, "d": max(d, 33), "v": max(0.0, min(1.0, float(kf.height_mm) / 92.0))})
        elif isinstance(kf, ae.AnimBodyMotion):
            radius = kf.radius_mm
            if isinstance(radius, str):
                r_value = radius
            else:
                r_value = float(radius)
            body.append({
                "t": t,
                "d": max(0, d),
                "speed": float(kf.speed),
                "r": r_value,
            })
        elif isinstance(kf, ae.AnimBackpackLights):
            lights.append({"t": t, "d": d, "rgb": _light_rgb(kf)})
            end_ms = max(end_ms, t + d)
        elif isinstance(kf, ae.AnimProceduralFace):
            try:
                im = anim.PreprocessedClip.keyframe_to_im(kf)
                url = _png_data_url(im)
            except Exception as e:  # noqa: BLE001
                log.debug("Could not render face frame for %s: %s", name, e)
                continue
            digest = hashlib.sha1(url.encode("ascii")).hexdigest()
            idx = face_index.get(digest)
            if idx is None:
                idx = len(face_frames)
                face_index[digest] = idx
                face_frames.append(url)
            face_tracks.append({"t": t, "f": idx})
            end_ms = max(end_ms, t)
        elif isinstance(kf, ae.AnimRobotAudio):
            audio_events.append({
                "t": t,
                "ids": [int(x) for x in getattr(kf, "audio_event_ids", ()) or ()],
                "volume": float(getattr(kf, "volume", 1.0) or 1.0),
            })
        elif isinstance(kf, ae.AnimEvent):
            pass
        elif isinstance(kf, ae.AnimFaceAnimation):
            # Only two clips use named face animations; procedural frames cover
            # the rest. Keep their motion/body tracks and leave the current face.
            pass

    head.sort(key=lambda k: k["t"])
    lift.sort(key=lambda k: k["t"])
    body.sort(key=lambda k: k["t"])
    lights.sort(key=lambda k: k["t"])
    face_tracks.sort(key=lambda k: k["t"])
    audio_events.sort(key=lambda k: k["t"])
    duration_ms = max(100, end_ms)
    return {
        "name": name,
        "duration_ms": duration_ms,
        "source": "pycozmo",
        "head": head,
        "lift": lift,
        "body": body,
        "lights": lights,
        "face_tracks": face_tracks,
        "face_frames": face_frames,
        "audio_events": audio_events,
    }


def get_clip(name: str) -> Optional[dict]:
    """Return the parsed clip for *name* (cached), or None if unknown."""
    name = str(name or "").strip()
    if not name:
        return None
    with _lock:
        if name in _cache:
            return _cache[name]
    if _load_meta():
        fspec = _meta.get(name)
        if not fspec:
            return None
        try:
            clip = _parse_clip(name, fspec)
        except Exception as e:  # noqa: BLE001
            log.warning("Could not parse animation %s: %s", name, e)
            return None
        if clip is None:
            return None
    else:
        if name not in FALLBACK_ANIMATIONS:
            return None
        clip = _fallback_clip(name)
    with _lock:
        _cache[name] = clip
    return clip


def public_clip(clip: dict) -> dict:
    """Compact copy safe to send over WebSocket/JSON (drops audio internals)."""
    return {
        "name": clip.get("name", ""),
        "duration_ms": int(clip.get("duration_ms", 0)),
        "source": clip.get("source", "pycozmo"),
        "head": clip.get("head", []),
        "lift": clip.get("lift", []),
        "body": clip.get("body", []),
        "lights": clip.get("lights", []),
        "face_tracks": clip.get("face_tracks", []),
        "face_frames": clip.get("face_frames", []),
        "audio_events": clip.get("audio_events", []),
    }


def sample_track(
    track: List[dict],
    t_ms: float,
    initial: float,
    value_key: str = "v",
    *,
    hold_initial: bool = True,
) -> float:
    """Sample a keyframe track at t_ms the way firmware applies Anim keyframes.

    Each keyframe starts from the previous target value at ``t`` and reaches
    ``v`` over ``d`` milliseconds.
    """
    prev = float(initial)
    current = float(initial)
    if not track:
        return current
    for kf in track:
        kt = float(kf.get("t", 0))
        if t_ms < kt:
            break
        kd = float(kf.get("d", 0))
        target = float(kf.get(value_key, prev))
        if kd <= 0 or t_ms >= kt + kd:
            prev = target
            current = target
            continue
        frac = max(0.0, min(1.0, (t_ms - kt) / kd))
        current = prev + (target - prev) * frac
        return current
    if track and t_ms >= float(track[-1].get("t", 0)) and hold_initial:
        return prev
    return prev if track else current


def sample_face_index(track: List[dict], t_ms: float) -> int:
    idx = -1
    for kf in track:
        if float(kf.get("t", 0)) <= t_ms:
            idx = int(kf.get("f", -1))
        else:
            break
    return idx


def sample_lights(track: List[dict], t_ms: float) -> Optional[List[int]]:
    """Return the backpack RGB active at t_ms, or None if no light is active."""
    if not track:
        return None
    for kf in track:
        kt = float(kf.get("t", 0))
        kd = float(kf.get("d", 0))
        if kt <= t_ms < kt + kd:
            rgb = kf.get("rgb") or [0, 0, 0]
            if max(rgb) > 0:
                return list(rgb)
            return [0, 0, 0]
    return [0, 0, 0]
