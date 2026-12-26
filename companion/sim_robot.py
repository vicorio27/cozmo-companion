"""Software twin of Cozmo's hardware (logical model for simulation).

Implements the same high-level surface as :class:`companion.robot.Robot`
(threaded executor, telemetry, motion, camera, battery, charger, events,
face, lights, speech, cubes…) so every hub/pet/UI feature can be exercised
against the twin **before** flashing or trusting the physical robot.

Run the whole app against the twin with::

    python run.py --sim        # or COZMO_SIM=1

What is modelled:
- Differential-drive kinematics + pose (x/y/angle) in mm/degrees, 100 mm/s
  and 130 deg/s calibrated like the real firmware wrapper.
- Charger zone at the origin (mark pose on the dock, drive away, come back
  with go_to_pose + dock_reverse works end-to-end).
- Battery voltage/percentage, charging, low-battery conditions.
- Lift/head normalized positions, backpack lights, OLED face expression,
  speech timing/emotion-free sentence faces, animations, dances/scan.
- Camera stream (synthetic room rendered with PIL, or a real image via
  ``COZMO_SIM_SCENE_IMAGE``) at ~5 fps; timestamps/JPEG API identical.
- Physical events (picked up, cliff, falling, on_charger, petted) triggered
  from the twin control card / ``{"action":"sim", ...}`` messages.
- Light cube presence/taps/lights/routines (simplified visual routines).
"""
from __future__ import annotations

import io
import logging
import math
import os
import queue
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, List, Optional, Tuple

from PIL import Image, ImageDraw

from .face import EXPRESSIONS
from .robot import (
    BATTERY_EMPTY_V,
    BATTERY_FULL_V,
    GOTO_MAX_DISTANCE_MM,
    MAX_DRIVE_DURATION,
    SAY_ANGRY_FACE_CYCLE,
    SAY_FACE_CYCLE,
    SPEAK_SECS_PER_CHAR,
    TURN_DEG_PER_SEC,
    gamepad_wheel_speeds,
    split_sentences,
    wrap_degrees,
)

log = logging.getLogger("companion.sim")

SIM_ANIMATIONS = [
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
]

# Objects rendered in the synthetic twin room (world mm relative to origin).
_SIM_SCENE_OBJECTS = [
    ("chair", 320, 170, (180, 120, 60), 30),
    ("cup", 220, -70, (230, 230, 240), 12),
    ("laptop", 390, 60, (95, 145, 205), 26),
    ("plant", 470, -120, (70, 165, 95), 24),
    ("book", 250, 130, (190, 80, 90), 14),
]


class SimRobot:
    """Thread-safe software twin implementing Cozmo Companion's Robot API."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._exec = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sim-cozmo")
        self.on_event: Optional[Callable[[str, object], None]] = None

        self.tts_lang = "es"
        self.tts_voice = os.environ.get("COZMO_TTS_VOICE") or None
        self.tts_preset = os.environ.get("COZMO_TTS_PRESET", "cozmo")
        self.cube_no_lights = os.environ.get("COZMO_CUBE_NO_LIGHTS", "0") == "1"
        self.last_spoken = ""
        self.last_spoken_at = 0.0
        self._speaking_until = 0.0
        self._speech_cancel = threading.Event()
        self._speech_lock = threading.Lock()
        self._speech_active = False
        self._speech_gen = 0
        # Audible twin voice: synthesize the same WAV the physical robot would
        # receive and play it on the PC speakers for its real duration.
        # COZMO_SIM_AUDIO=0 mutes the twin (fast timing-only mode for tests).
        self._audio_enabled = os.environ.get("COZMO_SIM_AUDIO", "1") != "0"
        self._audio_warned = False
        self._last_audio_file = ""
        self._last_audio_seconds = 0.0
        self._audio_plays = 0
        try:
            self._speech_factor = max(
                0.0, float(os.environ.get("COZMO_SIM_SPEECH_FACTOR", "0.2") or 0.2)
            )
        except ValueError:
            self._speech_factor = 0.2
        try:
            self._camera_fps = max(1.0, float(os.environ.get("COZMO_SIM_FPS", "5") or 5))
        except ValueError:
            self._camera_fps = 5.0

        self._connected = False
        self._camera_enabled = False
        # Use the real pycozmo animation bundle (993 clips) when installed;
        # fall back to the small built-in list when assets are missing.
        try:
            from .sim_animations import available_animations

            all_anims = list(available_animations())
        except Exception:  # noqa: BLE001
            all_anims = list(SIM_ANIMATIONS)
        self._all_anim_names: List[str] = all_anims or list(SIM_ANIMATIONS)
        self._anims_loaded = True
        self._anim_names: List[str] = list(self._all_anim_names)
        self._anim_error = ""
        self._heartbeat_count = 0
        self._last_heartbeat_ts = 0.0
        self._stop = threading.Event()
        self._moving = False
        self._anim_cancel = threading.Event()
        self._anim_active = False
        self._anim_name = ""
        self._anim_started_at = 0.0
        self._anim_ends_at = 0.0

        # Physical state.
        self._x = 0.0
        self._y = 0.0
        self._angle = 0.0
        self._origin_id = 1
        self._frame_id = 0
        self._head = 0.5
        self._lift = 0.5
        self._gamepad_driving = False
        self._gamepad_lock = threading.Lock()
        self._gamepad_pending = None
        self._gamepad_scheduled = False
        self._gamepad_generation = 0
        self._battery = 4.02
        self._on_charger = True
        self._charging = True
        self._picked_up = False
        self._falling = False
        self._cliff = False
        self._carrying_block = False
        self._orientation = "ON_THREADS"
        self._lights = (0, 255, 0)
        self._face_expression = "auto"
        self._face_text = ""
        self._say_face_idx = 0

        # Cube.
        self._cube_present = False
        self._cube_seen_ts = 0.0
        self._cube_id: Optional[int] = None
        self._cube_color = "off"
        self._tap_queue: "queue.Queue" = queue.Queue(maxsize=64)

        # Camera.
        self._latest_frame = None
        self._latest_frame_ts = 0.0
        self._next_frame_at = 0.0
        self._scene_image = None
        scene_path = os.environ.get("COZMO_SIM_SCENE_IMAGE") or ""
        if scene_path and os.path.isfile(scene_path):
            try:
                self._scene_image = Image.open(scene_path).convert("RGB")
            except Exception as e:  # noqa: BLE001
                log.warning("Sim scene image failed to load: %s", e)

        self._tick_thread = threading.Thread(
            target=self._tick_loop, name="sim-cozmo-tick", daemon=True
        )
        self._tick_thread.start()

        if os.environ.get("COZMO_SIM_AUTOCONNECT", "1") != "0":
            self._connect_now()

    # ------------------------------------------------------------------
    # Lifecycle / heartbeat
    # ------------------------------------------------------------------

    def _connect_now(self) -> None:
        with self._lock:
            self._connected = True
            self._anims_loaded = True
            self._anim_names = list(self._all_anim_names)
            self._anim_error = ""
            self._last_heartbeat_ts = time.time()
            self._heartbeat_count += 1
            self._frame_id += 1

    @property
    def available(self) -> bool:
        return True

    @property
    def connected(self) -> bool:
        with self._lock:
            return self._connected

    @property
    def link_ok(self) -> bool:
        return self.connected

    @property
    def heartbeat_count(self) -> int:
        with self._lock:
            return self._heartbeat_count

    def heartbeat_age(self) -> Optional[float]:
        with self._lock:
            ts = self._last_heartbeat_ts
        return None if ts <= 0 else time.time() - ts

    def poll_heartbeat(self) -> None:
        with self._lock:
            if not self._connected:
                return
            self._last_heartbeat_ts = time.time()
            self._heartbeat_count += 1

    def probe_link(self) -> bool:
        if not self.connected:
            return False
        self.poll_heartbeat()
        return True

    def connect(self, on_done: Optional[Callable[[bool, str], None]] = None) -> None:
        def run() -> None:
            time.sleep(0.15)
            self._connect_now()
            if on_done:
                try:
                    on_done(True, "simulated")
                except Exception:  # noqa: BLE001
                    log.exception("sim connect callback failed")

        self._exec.submit(run)

    def disconnect(self) -> None:
        self._exec.submit(self._disconnect_blocking)

    def _disconnect_blocking(self) -> None:
        self._set_camera_locked(False)
        self._anim_cancel.set()
        with self._lock:
            self._connected = False
            self._moving = False
            self._anim_names = []
            self._anims_loaded = False
            self._last_heartbeat_ts = 0.0
            self._speaking_until = 0.0
            self._anim_active = False
            self._anim_name = ""

    def shutdown(self) -> None:
        if self._stop.is_set():
            return
        try:
            self.stop_speaking()
        except Exception:  # noqa: BLE001
            pass
        self._stop.set()
        try:
            self._exec.submit(self._disconnect_blocking)
        except RuntimeError:
            pass  # already shut down
        try:
            self._exec.shutdown(wait=False)
        except Exception:  # noqa: BLE001
            pass

    def submit(self, fn: Callable, *args, **kwargs):
        return self._exec.submit(fn, *args, **kwargs)

    def submit_gamepad_control(self, *args) -> None:
        """Keep only the newest gamepad update; never build a backlog."""
        with self._gamepad_lock:
            self._gamepad_pending = args
            if self._gamepad_scheduled:
                return
            self._gamepad_scheduled = True
            generation = self._gamepad_generation
        try:
            self._exec.submit(self._run_latest_gamepad, generation)
        except RuntimeError:
            with self._gamepad_lock:
                self._gamepad_scheduled = False
                self._gamepad_pending = None
            raise

    def _run_latest_gamepad(self, generation: int) -> None:
        while True:
            with self._gamepad_lock:
                if generation != self._gamepad_generation:
                    self._gamepad_pending = None
                    self._gamepad_scheduled = False
                    return
                args = self._gamepad_pending
                self._gamepad_pending = None
                if args is None:
                    self._gamepad_scheduled = False
                    return
            try:
                self.gamepad_control(*args, _generation=generation)
            except Exception as e:  # noqa: BLE001
                log.warning("Gamepad action failed: %s", e)

    def stop_gamepad_now(self) -> None:
        """Discard pending gamepad work and stop immediately."""
        with self._gamepad_lock:
            self._gamepad_generation += 1
            self._gamepad_pending = None
        self._gamepad_driving = False
        if self.connected:
            self.stop_all_motors()

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def camera_enabled(self) -> bool:
        with self._lock:
            return self._camera_enabled

    @property
    def animations_loaded(self) -> bool:
        with self._lock:
            return self._anims_loaded

    @property
    def animation_error(self) -> str:
        with self._lock:
            return self._anim_error

    @property
    def animation_names(self) -> List[str]:
        with self._lock:
            return list(self._anim_names)

    @property
    def animation_count(self) -> int:
        with self._lock:
            return len(self._anim_names)

    @property
    def is_speaking(self) -> bool:
        with self._lock:
            return time.time() < self._speaking_until

    @property
    def sim_audio(self) -> bool:
        """True when twin speech is audible on the PC speakers right now."""
        if not self._audio_enabled:
            return False
        try:
            from .tts import audio_output_available, tts_available

            return bool(audio_output_available() and tts_available())
        except Exception:  # noqa: BLE001
            return False

    @property
    def sim_audio_backend(self) -> str:
        """Playback backend for the twin voice (winsound, afplay, paplay…)."""
        if not self._audio_enabled:
            return "off"
        try:
            from .tts import audio_output_backend

            return audio_output_backend() or "none"
        except Exception:  # noqa: BLE001
            return "none"

    @property
    def face_expression(self) -> str:
        with self._lock:
            return self._face_expression

    @property
    def face_text(self) -> str:
        with self._lock:
            return self._face_text

    @property
    def lights_rgb(self) -> Tuple[int, int, int]:
        with self._lock:
            return tuple(self._lights)

    # ------------------------------------------------------------------
    # Internal tick: heartbeat, battery, camera frames
    # ------------------------------------------------------------------

    def _emit(self, name: str, value: object) -> None:
        cb = self.on_event
        if cb is None:
            return
        try:
            cb(name, value)
        except Exception:  # noqa: BLE001
            log.exception("sim event callback failed (%s)", name)

    def _tick_loop(self) -> None:
        last = time.monotonic()
        while not self._stop.wait(0.1):
            now_m = time.monotonic()
            dt = min(0.5, max(0.0, now_m - last))
            last = now_m
            frame_state = None
            with self._lock:
                if not self._connected:
                    continue
                self._last_heartbeat_ts = time.time()
                self._heartbeat_count += 1
                if self._on_charger or self._charging:
                    self._battery = min(4.2, self._battery + dt * 0.001)
                else:
                    self._battery = max(3.4, self._battery - dt * 0.00005)
                if self._cube_present:
                    self._cube_seen_ts = time.time()
                if self._camera_enabled and time.time() >= self._next_frame_at:
                    self._next_frame_at = time.time() + 1.0 / self._camera_fps
                    frame_state = self._frame_snapshot_locked()
            if frame_state is not None:
                frame = self._render_frame(frame_state)
                with self._lock:
                    if self._camera_enabled:
                        self._latest_frame = frame
                        self._latest_frame_ts = time.time()

    def _frame_snapshot_locked(self) -> dict:
        return {
            "x": self._x, "y": self._y, "angle": self._angle,
            "head": self._head, "lift": self._lift, "battery": self._battery,
            "on_charger": self._on_charger, "picked_up": self._picked_up,
            "cliff": self._cliff, "moving": self._moving,
            "cube": self._cube_present, "carrying": self._carrying_block,
            "lights": self._lights, "face": self._face_expression,
        }

    def _render_frame(self, st: dict) -> Image.Image:
        base = self._scene_image
        if base is not None:
            im = base.copy()
            im.thumbnail((320, 240))
        else:
            w, h = 320, 240
            im = Image.new("RGB", (w, h), (24, 30, 44))
            d = ImageDraw.Draw(im)
            # Wall / floor split.
            horizon = int(h * 0.42)
            d.rectangle((0, 0, w, horizon), fill=(30, 38, 58))
            d.rectangle((0, horizon, w, h), fill=(48, 44, 52))
            for i in range(-4, 5):
                y = horizon + int((h - horizon) * (i + 4) / 8.0)
                if 0 <= y < h:
                    d.line((0, y, w, y), fill=(70, 64, 76))
            x0, y0 = st["x"], st["y"]
            ang = math.radians(st["angle"])
            fov = math.radians(70.0)
            for name, wx, wy, color, size in _SIM_SCENE_OBJECTS:
                dx, dy = wx - x0, wy - y0
                if math.hypot(dx, dy) < 40:
                    continue
                bearing = math.atan2(dy, dx) - ang
                while bearing > math.pi:
                    bearing -= 2 * math.pi
                while bearing < -math.pi:
                    bearing += 2 * math.pi
                if abs(bearing) > fov / 2:
                    continue
                u = 0.5 + math.tan(bearing) / math.tan(fov / 2) * 0.5
                dist = max(60.0, math.hypot(dx, dy))
                scale = min(1.0, 220.0 / dist)
                bw = max(14, int(size * 2.2 * scale + 12))
                bh = max(16, int(size * 2.8 * scale + 12))
                px = int(u * w - bw / 2)
                py = int(horizon + (h - horizon) * 0.45 - bh / 2 + size * scale)
                d.rectangle((px, py, px + bw, py + bh), fill=color, outline=(235, 235, 245))
                d.text((px + 2, max(0, py - 11)), name, fill=(240, 240, 250))
            if st["cube"]:
                cx = w // 2 + (40 if st["carrying"] else 0)
                cy = int(h * 0.68)
                d.rectangle((cx - 13, cy - 13, cx + 13, cy + 13), fill=(220, 60, 60), outline=(255, 255, 255))
                d.text((cx + 16, cy - 6), "cube", fill=(255, 230, 230))
            d.rectangle((0, 0, w, 16), fill=(10, 14, 22))
            d.text((4, 2), "COZMO TWIN  x=%.0f y=%.0f a=%.0f" % (x0, y0, st["angle"]), fill=(140, 210, 255))
            d.text((w - 88, 2), "SIM  %.2fV" % st["battery"], fill=(180, 240, 180))
            if st["on_charger"]:
                d.text((w - 78, h - 14), "ON CHARGER", fill=(120, 255, 160))
            if st["picked_up"]:
                d.text((6, h - 14), "PICKED UP", fill=(255, 180, 90))
            if st["cliff"]:
                d.text((w // 2 - 18, h - 14), "CLIFF!", fill=(255, 80, 80))
            im = im.resize((w, h))
        return im

    def _set_camera_locked(self, enabled: bool) -> None:
        self._camera_enabled = bool(enabled)
        if not enabled:
            self._latest_frame = None
            self._latest_frame_ts = 0.0
        else:
            self._next_frame_at = 0.0

    # ------------------------------------------------------------------
    # Camera API
    # ------------------------------------------------------------------

    def set_camera(self, enabled: bool) -> None:
        with self._lock:
            if enabled and not self._connected:
                return
            self._set_camera_locked(enabled)
            if enabled:
                st = self._frame_snapshot_locked()
            else:
                st = None
        if enabled and st is not None:
            frame = self._render_frame(st)
            with self._lock:
                self._latest_frame = frame
                self._latest_frame_ts = time.time()

    def latest_frame_ts(self) -> float:
        with self._lock:
            return self._latest_frame_ts

    def latest_jpeg(self, quality: int = 60) -> Optional[bytes]:
        with self._lock:
            if not self._camera_enabled:
                return None
            frame = self._latest_frame
            if frame is None:
                st = self._frame_snapshot_locked()
            else:
                st = None
        if frame is None and st is not None:
            frame = self._render_frame(st)
            with self._lock:
                if self._camera_enabled:
                    self._latest_frame = frame
                    self._latest_frame_ts = time.time()
        if frame is None:
            return None
        try:
            buf = io.BytesIO()
            frame.save(buf, format="JPEG", quality=int(quality))
            return buf.getvalue()
        except Exception:  # noqa: BLE001
            return None

    def latest_jpeg_since(
        self, since_ts: float, timeout: float = 3.0, quality: int = 70
    ) -> Optional[bytes]:
        deadline = time.time() + max(0.05, timeout)
        fallback_at = time.time() + min(1.2, timeout)
        while time.time() < deadline:
            with self._lock:
                ts = self._latest_frame_ts
            if ts > since_ts:
                data = self.latest_jpeg(quality)
                if data:
                    return data
            if time.time() >= fallback_at:
                data = self.latest_jpeg(quality)
                if data:
                    return data
            time.sleep(0.05)
        return self.latest_jpeg(quality)

    def save_photo(self, path) -> Optional[bytes]:
        data = self.latest_jpeg(quality=85)
        if data is None:
            return None
        try:
            with open(path, "wb") as fh:
                fh.write(data)
        except OSError as e:
            log.warning("Sim could not save photo: %s", e)
        return data

    # ------------------------------------------------------------------
    # Motion / pose / telemetry
    # ------------------------------------------------------------------

    @staticmethod
    def _clamp(value: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, float(value)))

    def _pose_dict_locked(self) -> dict:
        return {
            "x": round(self._x, 1),
            "y": round(self._y, 1),
            "angle_deg": round(self._angle, 1),
            "origin_id": self._origin_id,
            "frame_id": self._frame_id,
            "fresh": bool(self._connected),
        }

    def _head_deg_locked(self) -> float:
        return round(-25.0 + self._head * 69.5, 1)

    def _lift_mm_locked(self) -> float:
        return round(32.0 + self._lift * 60.0, 1)

    def telemetry(self) -> dict:
        with self._lock:
            if not self._connected:
                return {}
            return {
                "pose": self._pose_dict_locked(),
                "head_deg": self._head_deg_locked(),
                "lift": round(self._lift, 2),
                "lift_mm": self._lift_mm_locked(),
                "lift_raw": self._lift_mm_locked(),
                "on_charger": bool(self._on_charger),
                "charging": bool(self._charging),
                "picked_up": bool(self._picked_up),
                "carrying_block": bool(self._carrying_block),
                "falling": bool(self._falling),
                "cliff": bool(self._cliff),
                "moving": bool(self._moving),
                "orientation": self._orientation,
            }

    def sim_ui_state(self) -> dict:
        """Extended live telemetry pushed at ~20 Hz to the web twin viewer."""
        state = self.telemetry()
        if not state:
            return {}
        with self._lock:
            state["lights"] = [int(c) for c in self._lights]
            state["face"] = self._face_expression
            state["face_text"] = self._face_text
            state["cube_seen"] = bool(self._cube_present)
            state["anim"] = self._anim_name if self._anim_active else ""
            state["anim_active"] = bool(self._anim_active)
            state["busy"] = bool(
                self._moving
                or self._anim_active
                or time.time() < self._speaking_until
            )
        return state

    def drive(self, left: float, right: float, duration: float = 0.3) -> None:
        """Simulate differential-drive motion for ``duration`` seconds."""
        if not self.connected:
            return
        duration = self._clamp(duration, 0.05, MAX_DRIVE_DURATION)
        left = self._clamp(left, -150.0, 150.0)
        right = self._clamp(right, -150.0, 150.0)
        with self._lock:
            self._moving = abs(left) > 0.5 or abs(right) > 0.5
        end = time.monotonic() + duration
        while True:
            rem = end - time.monotonic()
            if rem <= 0:
                break
            dt = min(0.05, rem)
            time.sleep(dt)
            event = None
            with self._lock:
                if not self._connected:
                    break
                if self._picked_up or self._falling or self._cliff:
                    break
                v = ((left + right) / 2.0) / 100.0 * 100.0  # mm/s (firmware-like)
                omega = ((right - left) / 200.0) * TURN_DEG_PER_SEC  # deg/s
                ang = math.radians(self._angle)
                self._x += v * math.cos(ang) * dt
                self._y += v * math.sin(ang) * dt
                self._angle = wrap_degrees(self._angle + omega * dt)
                self._frame_id += 1
                dist = math.hypot(self._x, self._y)
                if self._on_charger and (dist > 25.0 or abs(self._angle) > 18.0):
                    self._on_charger = False
                    self._charging = False
                    event = ("on_charger", False)
                elif (
                    not self._on_charger
                    and (left + right) < -1.0
                    and dist <= 72.0
                    and abs(wrap_degrees(self._angle)) <= 35.0
                ):
                    self._x = 0.0
                    self._y = 0.0
                    self._angle = 0.0
                    self._on_charger = True
                    self._charging = True
                    event = ("on_charger", True)
            if event:
                self._emit(*event)
        with self._lock:
            self._moving = False
            self._frame_id += 1

    def stop(self) -> None:
        self._anim_cancel.set()
        with self._lock:
            self._moving = False
            self._frame_id += 1

    def stop_all_motors(self) -> None:
        with self._lock:
            self._moving = False
            self._frame_id += 1

    def turn(self, degrees: float) -> None:
        speed = 100.0
        duration = self._clamp(abs(float(degrees)) / TURN_DEG_PER_SEC, 0.1, 2.0)
        left = speed if degrees > 0 else -speed
        self.drive(left, -left, duration)
        time.sleep(duration + 0.05)

    def go_to_pose(self, x_mm: float, y_mm: float, angle_deg: Optional[float] = None) -> bool:
        with self._lock:
            if not self._connected:
                raise RuntimeError("sim robot not connected")
            sx, sy, sang = self._x, self._y, self._angle
            was_charger = self._on_charger
        tx, ty = float(x_mm), float(y_mm)
        distance = math.hypot(tx - sx, ty - sy)
        if distance > GOTO_MAX_DISTANCE_MM:
            raise ValueError(
                f"Destino a {distance:.0f} mm: supera el máximo de "
                f"{GOTO_MAX_DISTANCE_MM:.0f} mm por seguridad"
            )
        final_angle = sang if angle_deg is None else wrap_degrees(float(angle_deg))
        if was_charger and distance > 1.0:
            with self._lock:
                self._on_charger = False
                self._charging = False
            self._emit("on_charger", False)
        with self._lock:
            self._moving = True
        duration = max(0.05, distance / 100.0)
        start = time.monotonic()
        while True:
            elapsed = time.monotonic() - start
            frac = min(1.0, elapsed / duration)
            with self._lock:
                self._x = sx + (tx - sx) * frac
                self._y = sy + (ty - sy) * frac
                if frac >= 1.0:
                    self._angle = final_angle
                self._frame_id += 1
            if frac >= 1.0:
                break
            time.sleep(0.05)
        with self._lock:
            self._moving = False
            self._x = tx
            self._y = ty
            self._angle = final_angle
            self._frame_id += 1
        return True

    def go_relative(self, dx_mm: float, dy_mm: float, angle_deg: Optional[float] = None) -> bool:
        with self._lock:
            tx = self._x + float(dx_mm)
            ty = self._y + float(dy_mm)
        return self.go_to_pose(tx, ty, angle_deg=angle_deg)

    def dock_reverse(
        self,
        max_reverse_mm: float = 280.0,
        speed_mmps: float = 60.0,
        burst_s: float = 0.25,
    ) -> bool:
        step_mm = abs(float(speed_mmps)) * float(burst_s)
        travelled = 0.0
        while travelled <= float(max_reverse_mm):
            tel = self.telemetry()
            if tel.get("on_charger"):
                self.stop()
                return True
            if tel.get("picked_up") or tel.get("cliff"):
                self.stop()
                return False
            self.drive(-abs(float(speed_mmps)), -abs(float(speed_mmps)), burst_s)
            travelled += step_mm
            time.sleep(0.05)
        self.stop()
        return bool(self.telemetry().get("on_charger"))

    def move_lift(self, value: float) -> None:
        with self._lock:
            self._lift = self._clamp(value, 0.0, 1.0)
            self._frame_id += 1

    def move_head(self, value: float) -> None:
        with self._lock:
            self._head = self._clamp(value, 0.0, 1.0)
            self._frame_id += 1


    def gamepad_control(
        self,
        forward: float = 0.0,
        turn: float = 0.0,
        head: float = 0.0,
        lift: float = 0.0,
        boost: bool = False,
        _generation: int = None,
    ) -> dict:
        """Apply one Xbox/gamepad update to the twin."""
        if _generation is not None:
            with self._gamepad_lock:
                if _generation != self._gamepad_generation:
                    return {"left": 0.0, "right": 0.0, "cancelled": True}
        forward = self._clamp(float(forward or 0.0), -1.0, 1.0)
        turn = self._clamp(float(turn or 0.0), -1.0, 1.0)
        head = self._clamp(float(head or 0.0), -1.0, 1.0)
        lift = self._clamp(float(lift or 0.0), -1.0, 1.0)
        left, right = gamepad_wheel_speeds(forward, turn, bool(boost))
        if abs(left) > 0.5 or abs(right) > 0.5:
            self.drive(left, right, duration=0.11)
        elif getattr(self, "_gamepad_driving", False):
            self.stop()
        self._gamepad_driving = abs(left) > 0.5 or abs(right) > 0.5
        if head:
            self.move_head(self._head + head * 0.0233)
        if lift:
            self.move_lift(self._lift + lift * 0.03)
        return {
            "left": left,
            "right": right,
            "head": self._head,
            "lift": self._lift,
            "boost": bool(boost),
        }

    # ------------------------------------------------------------------
    # Speech / animations / lights / face
    # ------------------------------------------------------------------

    def stop_speaking(self) -> None:
        self._anim_cancel.set()
        with self._lock:
            self._speech_gen += 1
            self._speaking_until = 0.0
            self.last_spoken_at = 0.0
            if self._speech_active:
                self._speech_cancel.set()
            else:
                self._speech_cancel.clear()

    def stop_animation_stream(self) -> None:
        pass

    def idle_tick(self) -> None:
        pass

    def enter_low_power(self) -> None:
        self.lights_off()
        self.move_head(0.0)

    def _next_sentence_face(self) -> str:
        with self._lock:
            current = self._face_expression
            idx = self._say_face_idx
            self._say_face_idx += 1
        cycle = SAY_ANGRY_FACE_CYCLE if current == "angry" else SAY_FACE_CYCLE
        return cycle[idx % len(cycle)]

    def _say_sentence(self, sentence: str) -> bool:
        sentence = (sentence or "").strip()
        if not sentence:
            return False
        with self._lock:
            self.last_spoken_at = time.time()
            self._speaking_until = time.time() + 30.0
        if self._audio_enabled:
            path = None
            try:
                from .tts import (
                    audio_output_available,
                    play_wav,
                    synthesize,
                    wav_duration,
                )

                if audio_output_available():
                    path = synthesize(
                        sentence,
                        lang=self.tts_lang,
                        voice=self.tts_voice,
                        preset=self.tts_preset,
                    )
            except Exception as e:  # noqa: BLE001
                log.warning("Twin TTS synthesis failed: %s", e)
                path = None
            if path is not None:
                duration = max(0.05, wav_duration(path))
                with self._lock:
                    self._last_audio_file = str(path)
                    self._last_audio_seconds = duration
                    self._speaking_until = time.time() + duration + 1.0
                if self._speech_cancel.is_set():
                    with self._lock:
                        self._speaking_until = 0.0
                    return False
                if audio_output_available():
                    played = False
                    try:
                        played = play_wav(
                            path,
                            cancel_event=self._speech_cancel,
                            duration=duration,
                        )
                    except Exception as e:  # noqa: BLE001
                        log.warning("Twin audio playback failed: %s", e)
                    if self._speech_cancel.is_set():
                        with self._lock:
                            self._speaking_until = 0.0
                        return False
                    if played:
                        with self._lock:
                            self._audio_plays += 1
                        return True
                    # No usable audio device: silent timing fallback.
                    fallback = max(
                        0.05,
                        len(sentence) * SPEAK_SECS_PER_CHAR * self._speech_factor,
                    )
                    if self._speech_cancel.wait(fallback):
                        with self._lock:
                            self._speaking_until = 0.0
                        return False
                    return True
                # Headless / no player installed: silent timing fallback.
                fallback = max(
                    0.05, len(sentence) * SPEAK_SECS_PER_CHAR * self._speech_factor
                )
                if self._speech_cancel.wait(fallback):
                    with self._lock:
                        self._speaking_until = 0.0
                    return False
                return True
        # Silent fallback (COZMO_SIM_AUDIO=0, no TTS engine or error):
        # timed speech scaled by COZMO_SIM_SPEECH_FACTOR just like before.
        dur = max(0.05, len(sentence) * SPEAK_SECS_PER_CHAR * self._speech_factor)
        with self._lock:
            self._speaking_until = time.time() + dur + 0.5
        canceled = self._speech_cancel.wait(dur)
        with self._lock:
            self._speaking_until = 0.0 if canceled else time.time() + 1.0
        return not canceled

    def say(self, text: str) -> bool:
        sentences = split_sentences(text)
        if not sentences:
            return False
        gen = self._speech_gen
        spoken = False
        with self._speech_lock:
            with self._lock:
                if gen != self._speech_gen:
                    return False
                self._speech_active = True
                self._speech_cancel.clear()
                self.last_spoken = " ".join(sentences)
                self.last_spoken_at = time.time()
                self._frame_id += 1
            try:
                for i, sentence in enumerate(sentences):
                    if self._speech_cancel.is_set():
                        break
                    if i > 0:
                        try:
                            self.set_face(self._next_sentence_face())
                        except Exception:  # noqa: BLE001
                            pass
                    spoken = self._say_sentence(sentence) or spoken
                    if self._speech_cancel.is_set():
                        break
            finally:
                with self._lock:
                    self._speech_active = False
                    self._speaking_until = 0.0
                    self._speech_cancel.clear()
        return spoken

    @staticmethod
    def _sample_anim_track(track: List[dict], t_ms: float, initial: float) -> float:
        prev = float(initial)
        if not track:
            return prev
        for kf in track:
            kt = float(kf.get("t", 0))
            if t_ms < kt:
                break
            kd = float(kf.get("d", 0))
            target = float(kf.get("v", prev))
            if kd <= 0 or t_ms >= kt + kd:
                prev = target
                continue
            frac = max(0.0, min(1.0, (t_ms - kt) / kd))
            return prev + (target - prev) * frac
        return prev

    @staticmethod
    def _sample_anim_lights(lights: List[dict], t_ms: float):
        if not lights:
            return None
        for kf in lights:
            kt = float(kf.get("t", 0))
            kd = float(kf.get("d", 0))
            if kt <= t_ms < kt + kd:
                rgb = kf.get("rgb") or [0, 0, 0]
                return tuple(int(max(0, min(255, c))) for c in rgb[:3])
        return (0, 0, 0)

    def _apply_anim_body(self, body: List[dict], prev_ms: float, now_ms: float) -> bool:
        """Integrate overlapping body-motion keyframes into the twin pose."""
        moved = False
        for kf in body:
            kt = float(kf.get("t", 0))
            kd = float(kf.get("d", 0))
            start = max(prev_ms, kt)
            end = min(now_ms, kt + kd)
            if end <= start:
                continue
            dt = (end - start) / 1000.0
            speed = float(kf.get("speed", 0) or 0)
            radius = kf.get("r", "STRAIGHT")
            with self._lock:
                if self._on_charger or self._picked_up or self._falling or self._cliff:
                    continue
                ang = math.radians(self._angle)
                if radius == "STRAIGHT":
                    v = self._clamp(speed * 0.1, -200.0, 200.0)  # mm/s (clip tenths)
                    self._x += v * math.cos(ang) * dt
                    self._y += v * math.sin(ang) * dt
                    moved = True
                elif radius == "TURN_IN_PLACE":
                    omega = self._clamp(speed * 0.5, -240.0, 240.0)  # deg/s
                    self._angle = wrap_degrees(self._angle + omega * dt)
                    moved = True
                else:
                    v = self._clamp(speed * 0.1, -200.0, 200.0)
                    r_mm = float(radius) if radius not in (None, "") else 0.0
                    omega = 0.0
                    if abs(r_mm) > 1e-3:
                        omega = self._clamp(math.degrees(v / r_mm), -240.0, 240.0)
                    self._x += v * math.cos(ang) * dt
                    self._y += v * math.sin(ang) * dt
                    self._angle = wrap_degrees(self._angle + omega * dt)
                    moved = True
        if moved:
            with self._lock:
                self._moving = True
                self._frame_id += 1
        return moved

    def play_anim(self, name: str) -> bool:
        """Play a real pycozmo clip: head, lift, body motion, lights + OLED face."""
        if not self.connected:
            return False
        name = str(name or "").strip()
        from .sim_animations import get_clip, public_clip

        clip = get_clip(name)
        if clip is None:
            return False
        duration_ms = max(33, int(clip.get("duration_ms", 400)))
        head_track = clip.get("head") or []
        lift_track = clip.get("lift") or []
        body_track = clip.get("body") or []
        lights_track = clip.get("lights") or []
        with self._lock:
            self._anim_cancel.clear()
            self._anim_active = True
            self._anim_name = name
            self._anim_started_at = time.time()
            self._anim_ends_at = self._anim_started_at + duration_ms / 1000.0
            start_head = self._head_deg_locked()
            start_lift = self._lift
            start_lights = tuple(self._lights)
            start_frame = self._frame_id
            self._frame_id += 1
        clip_payload = public_clip(clip)
        try:
            from .sim_audio import enrich_clip

            rich = enrich_clip(clip_payload)
            if rich.get("audio_events"):
                clip_payload = rich
        except Exception as e:  # noqa: BLE001
            log.debug("Twin animation audio skipped for %s: %s", name, e)
        self._emit("sim_anim", {"name": name, "clip": clip_payload})
        prev_ms = 0.0
        t0 = time.monotonic()
        try:
            while not self._anim_cancel.is_set():
                elapsed = (time.monotonic() - t0) * 1000.0
                done = elapsed >= duration_ms
                t_ms = min(elapsed, float(duration_ms))
                if head_track or lift_track or lights_track or body_track:
                    head_val = self._sample_anim_track(head_track, t_ms, start_head) if head_track else None
                    lift_val = self._sample_anim_track(lift_track, t_ms, start_lift) if lift_track else None
                    rgb = self._sample_anim_lights(lights_track, t_ms) if lights_track else None
                    with self._lock:
                        if head_val is not None:
                            self._head = self._clamp((head_val + 25.0) / 69.5, 0.0, 1.0)
                        if lift_val is not None:
                            self._lift = self._clamp(lift_val, 0.0, 1.0)
                        if rgb is not None:
                            self._lights = rgb
                        self._frame_id += 1
                if body_track and t_ms > prev_ms:
                    self._apply_anim_body(body_track, prev_ms, t_ms)
                prev_ms = t_ms
                if done:
                    break
                self._anim_cancel.wait(0.033)
        finally:
            with self._lock:
                self._lights = start_lights
                self._anim_active = False
                self._anim_name = ""
                self._moving = False
                self._frame_id = max(self._frame_id, start_frame + 1)
            self._emit("sim_anim_end", {"name": name})
        return True

    def set_lights(self, rgb: Tuple[int, int, int]) -> None:
        with self._lock:
            self._lights = tuple(int(c) for c in rgb[:3])
            self._frame_id += 1

    def lights_off(self) -> None:
        self.set_lights((0, 0, 0))

    def dance(self) -> None:
        if not self.connected:
            return
        palette = [
            (255, 0, 0), (0, 255, 0), (0, 80, 255), (255, 140, 0),
            (180, 0, 255), (0, 220, 255), (255, 220, 0), (255, 255, 255),
        ]
        stop = threading.Event()

        def cycle() -> None:
            while not stop.wait(0.18):
                try:
                    self.set_lights(random.choice(palette))
                except Exception:  # noqa: BLE001
                    pass

        th = threading.Thread(target=cycle, daemon=True)
        th.start()
        try:
            for _ in range(2):
                self.move_head(0.65)
                time.sleep(0.12)
                self.move_head(0.35)
                time.sleep(0.12)
            self.move_lift(0.15)
            time.sleep(0.1)
            self.move_lift(0.0)
        finally:
            stop.set()
            th.join(timeout=0.4)

    def look_around(self) -> None:
        for angle in (35, -70, 35, -30):
            self.turn(float(angle))
            time.sleep(0.1)

    def react_petted(self) -> None:
        self.set_lights((255, 105, 180))
        self.move_head(1.0)
        for _ in range(2):
            self.move_lift(1.0)
            time.sleep(0.08)
            self.move_lift(0.0)
            time.sleep(0.08)
        self.play_anim("anim_pounce_success_01")
        self.move_head(0.5)

    def set_face(self, expression: str) -> bool:
        if expression == "auto":
            with self._lock:
                self._face_expression = "auto"
                self._face_text = ""
            return True
        if expression not in EXPRESSIONS:
            return False
        with self._lock:
            self._face_expression = expression
            self._face_text = ""
            self._frame_id += 1
        return True

    def set_face_text(self, text: str) -> bool:
        clean = "".join(ch for ch in (text or "").upper() if ch.isprintable()).strip()[:14]
        if not clean:
            return False
        with self._lock:
            self._face_expression = "custom"
            self._face_text = clean
            self._frame_id += 1
        return True

    def configure_tts(self, voice: Optional[str] = None, preset: Optional[str] = None) -> None:
        if voice is not None:
            self.tts_voice = voice or None
        if preset is not None:
            from .tts import PRESETS

            if preset in PRESETS:
                self.tts_preset = preset

    # ------------------------------------------------------------------
    # Battery / misc
    # ------------------------------------------------------------------

    def battery_voltage(self) -> Optional[float]:
        with self._lock:
            if not self._connected:
                return None
            return round(self._battery, 2)

    def battery_percent(self) -> Optional[int]:
        voltage = self.battery_voltage()
        if not voltage:
            return None
        span = BATTERY_FULL_V - BATTERY_EMPTY_V
        pct = (voltage - BATTERY_EMPTY_V) / span * 100.0
        return int(max(0, min(100, round(pct))))

    def firmware_info(self) -> dict:
        return {"version": "sim-twin-1.0", "build": "sim", "serial": "SIM-COZMO-0001"}

    # ------------------------------------------------------------------
    # Cubes
    # ------------------------------------------------------------------

    def cube_info(self) -> dict:
        with self._lock:
            age = None if self._cube_seen_ts <= 0 else time.time() - self._cube_seen_ts
            seen = bool(self._cube_present and age is not None and age <= 30)
            return {
                "seen": seen,
                "age_s": round(age, 1) if age is not None else None,
                "area_ratio": 0.08 if seen else None,
                "cx": 0.5 if seen else None,
                "carrying": bool(self._carrying_block),
            }

    def cube_fresh(self, max_age: float = 30.0) -> bool:
        with self._lock:
            return bool(
                self._cube_present
                and self._cube_seen_ts > 0
                and (time.time() - self._cube_seen_ts) <= max_age
            )

    def _cube_candidate_dict(self) -> dict:
        return {
            "cx": 0.5, "cy": 0.68, "area_ratio": 0.08,
            "box": (130, 120, 60, 60), "lit": not self.cube_no_lights,
        }

    def find_cube(self, timeout: float = 35.0) -> Optional[dict]:
        time.sleep(0.15)
        with self._lock:
            if not self._cube_present:
                return None
            self._cube_seen_ts = time.time()
        return self._cube_candidate_dict()

    def approach_cube(self) -> Optional[dict]:
        if not self.cube_fresh():
            if self.find_cube() is None:
                return None
        time.sleep(0.15)
        with self._lock:
            self._x += 40.0 * math.cos(math.radians(self._angle))
            self._y += 40.0 * math.sin(math.radians(self._angle))
            self._cube_seen_ts = time.time()
        return self._cube_candidate_dict()

    def push_cube(self) -> bool:
        if not self.cube_fresh():
            return False
        time.sleep(0.2)
        return True

    def try_pickup_cube(self) -> bool:
        if not self.cube_fresh():
            return False
        time.sleep(0.2)
        with self._lock:
            self._carrying_block = True
        return True

    def play_with_cube(self) -> str:
        if not self.cube_fresh():
            return "not_found"
        time.sleep(0.2)
        ok = self.push_cube()
        return "played" if ok else "found"

    def cube_routine(self, kind: str) -> str:
        if not self.cube_fresh():
            return "not_found"
        time.sleep(0.25)
        if kind == "line":
            return "lined"
        if kind == "bring":
            with self._lock:
                self._carrying_block = True
            return "brought"
        if kind == "stack":
            return "stacked"
        return self.play_with_cube()

    def connect_cube(self, timeout: float = 10.0) -> Optional[int]:
        with self._lock:
            if not self._cube_present:
                return None
            self._cube_id = 1
            self._cube_seen_ts = time.time()
            return 1

    def set_cube_lights(self, color_name: str) -> bool:
        with self._lock:
            if not self._cube_present:
                return False
            self._cube_color = color_name
            return True

    def wait_cube_tap(self, timeout: float = 2.0) -> Optional[Tuple[float, int]]:
        time.sleep(min(max(0.05, timeout), 0.15))
        if self._cube_present and random.random() < 0.5:
            return (1, 1)
        return None

    # ------------------------------------------------------------------
    # Twin control API ({"action":"sim", ...} / twin card / tests)
    # ------------------------------------------------------------------

    def sim_status(self) -> dict:
        with self._lock:
            return {
                "x": round(self._x, 1), "y": round(self._y, 1),
                "angle_deg": round(self._angle, 1),
                "on_charger": bool(self._on_charger),
                "charging": bool(self._charging),
                "picked_up": bool(self._picked_up),
                "cliff": bool(self._cliff),
                "cube_present": bool(self._cube_present),
                "battery_v": round(self._battery, 2),
                "battery_pct": self.battery_percent(),
                "camera": bool(self._camera_enabled),
                "connected": bool(self._connected),
            }

    def sim_command(self, msg: dict) -> dict:
        """Apply a twin-only state command and emit the corresponding events."""
        cmd = str(msg.get("cmd") or "").strip()
        events: List[tuple] = []
        with self._lock:
            if cmd == "place_on_charger":
                was_picked = self._picked_up
                was_charger = self._on_charger
                self._x = 0.0
                self._y = 0.0
                self._angle = 0.0
                self._on_charger = True
                self._charging = True
                self._picked_up = False
                self._falling = False
                self._cliff = False
                self._moving = False
                self._orientation = "ON_THREADS"
                self._frame_id += 1
                if was_picked:
                    events.append(("picked_up", False))
                    events.append(("orientation", "ON_THREADS"))
                if not was_charger:
                    events.append(("on_charger", True))
            elif cmd == "take_off_charger":
                was = self._on_charger
                self._on_charger = False
                self._charging = False
                self._frame_id += 1
                if was:
                    events.append(("on_charger", False))
            elif cmd == "pickup":
                value = bool(msg.get("value", True))
                was = self._picked_up
                self._picked_up = value
                self._moving = False
                self._orientation = "ON_SIDE" if value else "ON_THREADS"
                self._frame_id += 1
                if value != was:
                    events.append(("picked_up", value))
                    events.append(("orientation", self._orientation))
            elif cmd == "cliff":
                value = bool(msg.get("value", True))
                was = self._cliff
                self._cliff = value
                self._frame_id += 1
                if value != was and value:
                    events.append(("cliff", True))
            elif cmd == "falling":
                value = bool(msg.get("value", True))
                was = self._falling
                self._falling = value
                self._frame_id += 1
                if value != was and value:
                    events.append(("falling", True))
            elif cmd == "pet":
                events.append(("petted", 99999))
            elif cmd == "battery":
                if msg.get("pct") is not None:
                    pct = self._clamp(msg.get("pct"), 0.0, 100.0)
                    self._battery = BATTERY_EMPTY_V + pct / 100.0 * (
                        BATTERY_FULL_V - BATTERY_EMPTY_V
                    )
                elif msg.get("voltage") is not None:
                    self._battery = self._clamp(msg.get("voltage"), 3.35, 4.2)
                self._on_charger = False
                self._charging = False
                self._frame_id += 1
            elif cmd == "cube":
                value = bool(msg.get("value", True))
                self._cube_present = value
                self._cube_seen_ts = time.time() if value else 0.0
                self._carrying_block = False if not value else self._carrying_block
                self._cube_id = 1 if value else None
                self._frame_id += 1
            elif cmd == "pose":
                if msg.get("x") is not None:
                    self._x = float(msg["x"])
                if msg.get("y") is not None:
                    self._y = float(msg["y"])
                if msg.get("angle_deg") is not None:
                    self._angle = wrap_degrees(float(msg["angle_deg"]))
                self._frame_id += 1
            elif cmd == "reset":
                self._x = 0.0
                self._y = 0.0
                self._angle = 0.0
                self._head = 0.5
                self._lift = 0.5
                self._battery = 4.02
                self._on_charger = True
                self._charging = True
                self._picked_up = False
                self._falling = False
                self._cliff = False
                self._carrying_block = False
                self._moving = False
                self._orientation = "ON_THREADS"
                self._lights = (0, 255, 0)
                self._face_expression = "auto"
                self._face_text = ""
                self._cube_present = False
                self._cube_seen_ts = 0.0
                self._frame_id += 1
                self._origin_id += 1
                self._battery = 4.02
                if not self._connected:
                    self._connect_now()
            else:
                return {"ok": False, "error": f"unknown sim cmd: {cmd}"}
        for name, value in events:
            self._emit(name, value)
        return {"ok": True, "state": self.sim_status()}
