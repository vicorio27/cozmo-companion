"""Thread-safe pycozmo wrapper for Cozmo Companion.

All robot actions are serialized through a single-thread executor so commands
never overlap on the wire. pycozmo is imported lazily: the server can run
(UI, chat, STT) even when pycozmo or the robot is unavailable.

Connection protocol (from pycozmo 0.8):
    client = pycozmo.Client()
    client.start()
    client.connect()
    client.wait_for_robot(timeout=...)
"""
from __future__ import annotations

import io
import logging
import os
import queue
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, List, Optional, Tuple

log = logging.getLogger("companion.robot")

try:
    import pycozmo
    from pycozmo import util as _cozmo_util

    HAS_PYCOZMO = True
except ImportError:
    pycozmo = None  # type: ignore
    _cozmo_util = None  # type: ignore
    HAS_PYCOZMO = False

# Calibrated in Cozmo Voice Commands: at wheel speed 100 Cozmo turns ~130 deg/s.
TURN_DEG_PER_SEC = 130.0
MAX_DRIVE_DURATION = 3.0
# Safety cap for firmware go_to_pose: never command a pose further than this
# from the current one (table-edge protection; the panel can chain hops).
GOTO_MAX_DISTANCE_MM = 800.0


def wrap_degrees(angle_deg: float) -> float:
    """Normalize an angle in degrees to [-180, 180)."""
    return (float(angle_deg) + 180.0) % 360.0 - 180.0


def _env_float(name: str, default: float, lo: float, hi: float) -> float:
    try:
        value = float(os.environ.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(lo, min(hi, value))


def gamepad_wheel_speeds(
    forward: float,
    turn: float,
    boost: bool = False,
    turn_scale: float = None,
):
    """Map normalized gamepad drive axes to capped wheel speeds.

    ``forward`` and ``turn`` are -1..1. Positive turn means turn right, so
    the left tread runs faster than the right. Normal speed is capped at
    110 mm/s; holding boost raises the cap to 150 mm/s. Turning is scaled
    to 50% by default so left/right movement is less abrupt; set
    ``COZMO_GAMEPAD_TURN_SCALE`` between 0.1 and 1.0 to tune it.
    """
    forward = max(-1.0, min(1.0, float(forward or 0.0)))
    turn = max(-1.0, min(1.0, float(turn or 0.0)))
    if turn_scale is None:
        turn_scale = _env_float("COZMO_GAMEPAD_TURN_SCALE", 0.5, 0.1, 1.0)
    turn *= max(0.1, min(1.0, float(turn_scale)))
    left = forward + turn
    right = forward - turn
    scale = max(1.0, abs(left), abs(right))
    max_speed = 150.0 if boost else 110.0
    return left / scale * max_speed, right / scale * max_speed


# Autonomous return-to-base (low battery -> marked docked pose). Pycozmo has
# no charger-marker vision, so the base pose is whatever pose was marked
# while docked, in the same origin frame (a pick-up/put-down resets it).
AUTO_RETURN_VOLTAGE = 3.55   # volts, sustained (see streak below)
AUTO_RETURN_STREAK = 3       # consecutive low readings (~6 s in the status loop)
DOCK_STAGING_MM = 180.0      # staging point in front of the charger
DOCK_REVERSE_MAX_MM = 280.0  # blind reverse budget onto the contacts


def same_pose_origin(a, b) -> bool:
    """True if two pose snapshots share a frame origin (comparable coords)."""
    if not a or not b:
        return False
    oa, ob = a.get("origin_id"), b.get("origin_id")
    return oa is not None and ob is not None and int(oa) == int(ob)


def dock_staging_pose(marked_pose: dict, staging_mm: float = DOCK_STAGING_MM) -> dict:
    """Staging point in front of the marked docked pose, same heading.

    ``marked_pose`` is the pose recorded while docked (nose facing outward,
    away from the charger back). The staging point sits ``staging_mm`` ahead
    of it along that heading, from where a blind reverse (``dock_reverse``)
    backs onto the contacts.
    """
    import math

    ang = math.radians(float(marked_pose.get("angle_deg", 0.0)))
    return {
        "x": float(marked_pose.get("x", 0.0)) + staging_mm * math.cos(ang),
        "y": float(marked_pose.get("y", 0.0)) + staging_mm * math.sin(ang),
        "angle_deg": wrap_degrees(float(marked_pose.get("angle_deg", 0.0))),
    }


def should_auto_return(voltage, telemetry, marked_pose, current_pose,
                       streak, attempted, auto_enabled=True) -> bool:
    """Pure trigger policy for autonomous low-battery return to base."""
    if not auto_enabled or attempted or streak < AUTO_RETURN_STREAK:
        return False
    if voltage is None or float(voltage) > AUTO_RETURN_VOLTAGE:
        return False
    telemetry = telemetry or {}
    if telemetry.get("on_charger") or telemetry.get("charging"):
        return False
    if telemetry.get("picked_up") or telemetry.get("cliff"):
        return False
    if not marked_pose or not marked_pose.get("on_charger"):
        return False
    if not same_pose_origin(marked_pose, current_pose):
        return False
    distance = (
        (float(current_pose.get("x", 0.0)) - float(marked_pose.get("x", 0.0))) ** 2
        + (float(current_pose.get("y", 0.0)) - float(marked_pose.get("y", 0.0))) ** 2
    ) ** 0.5
    return distance <= GOTO_MAX_DISTANCE_MM
SAY_FACE_CYCLE = ("smug", "happy", "excited", "focused")
SAY_ANGRY_FACE_CYCLE = ("angry", "focused", "smug", "confused")


def split_sentences(text: str):
    """Split speech into sentences at . ! ? boundaries (keeps punctuation)."""
    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return [p.strip() for p in parts if p and p.strip()]


SPEAK_SECS_PER_CHAR = 0.08

# Cozmo's speaker volume (0..65535). SAPI TTS tends to be quiet at the default.
VOLUME = max(0, min(65535, int(os.environ.get("COZMO_VOLUME", "60000"))))

# Animation playback may take longer than this only if the robot is stuck.
ANIM_TIMEOUT = 6.0

# Battery saving: stop the 30 fps animation/audio stream when idle.
ANIM_IDLE_SECS = float(os.environ.get("COZMO_ANIM_IDLE_SECS", "3") or 0)

# Robot heartbeat: RobotState packets (and camera frames) refresh the pulse.
# No packet for this long means the WiFi link is really dead, even if the
# socket still believes it is connected. Double it to force a clean disconnect.
HEARTBEAT_TIMEOUT_SECS = float(os.environ.get("COZMO_HEARTBEAT_SECS", "8") or 8)

# Camera resolution: qqvga (160x120) saves battery/bandwidth, qvga is 320x240.
CAMERA_RESOLUTION = os.environ.get("COZMO_CAMERA_RESOLUTION", "qvga").strip().lower()

# Approximate LiPo voltage window for the battery percentage estimate.
BATTERY_EMPTY_V = 3.4
BATTERY_FULL_V = 4.2

# Backpack touch sensor: raw capacitive delta that counts as a "pet".
# Set COZMO_TOUCH_THRESHOLD=0 to disable.
TOUCH_THRESHOLD = int(os.environ.get("COZMO_TOUCH_THRESHOLD", "3000") or 0)
TOUCH_COOLDOWN = 1.5  # seconds between detected pets

# Physical limits (pycozmo 0.8): head -25°..+44.5°, lift 32..92 mm.
FALLBACK_HEAD_RANGE = (-0.44, 0.78)  # radians
FALLBACK_LIFT_RANGE = (32.0, 92.0)  # mm


def assets_available() -> bool:
    """True if the pycozmo resource bundle (animations) is downloaded."""
    if not HAS_PYCOZMO:
        return False
    try:
        from pycozmo import util

        return (util.get_cozmo_asset_dir() / "resources.txt").exists()
    except Exception:  # noqa: BLE001
        return False


def _head_range() -> Tuple[float, float]:
    try:
        return (
            pycozmo.robot.MIN_HEAD_ANGLE.radians,
            pycozmo.robot.MAX_HEAD_ANGLE.radians,
        )
    except Exception:  # noqa: BLE001
        return FALLBACK_HEAD_RANGE


def _lift_range() -> Tuple[float, float]:
    try:
        return (
            pycozmo.robot.MIN_LIFT_HEIGHT.mm,
            pycozmo.robot.MAX_LIFT_HEIGHT.mm,
        )
    except Exception:  # noqa: BLE001
        return FALLBACK_LIFT_RANGE


def _make_light(rgb: Tuple[int, int, int]):
    """Build a pycozmo LightState for the backpack LEDs."""
    color = pycozmo.lights.Color(rgb=tuple(int(c) for c in rgb))
    value = color.to_int16()
    return pycozmo.protocol_encoder.LightState(on_color=value, off_color=value)


class Robot:
    """High-level, thread-safe interface to a physical Cozmo via pycozmo."""

    def __init__(self) -> None:
        self._client = None
        self._connected = False
        self._lock = threading.RLock()
        self._exec = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cozmo")
        self._camera_enabled = False

        # Animations are only usable once pycozmo's asset bundle is loaded.
        self._anims_loaded = False
        self._anim_names: List[str] = []
        self._anim_error = ""

        # Event bridge: on_event(name, value) is called from pycozmo's threads.
        self.on_event: Optional[Callable[[str, object], None]] = None

        # Speech synthesis language (updated by the server when the UI changes).
        self.tts_lang = "es"
        self.tts_voice = os.environ.get("COZMO_TTS_VOICE") or None
        self.tts_preset = os.environ.get("COZMO_TTS_PRESET", "cozmo")
        # No-lights cube mode: skip BLE wake/lights entirely and play by eye
        # only (for cubes whose LEDs/battery won't light up).
        self.cube_no_lights = os.environ.get("COZMO_CUBE_NO_LIGHTS", "0") == "1"
        self._tts_warned = False
        # Echo guard: while Cozmo is speaking, ignore microphone input.
        self._speaking_until = 0.0
        self.last_spoken = ""
        self.last_spoken_at = 0.0
        self._speech_cancel = threading.Event()

        # Backpack touch ("petting") edge detection.
        self._last_touch_raw: Optional[int] = None
        self._last_touch_ts = 0.0

        # Heartbeat: refreshed by every RobotState packet / camera frame.
        self._last_heartbeat_ts = 0.0
        self._heartbeat_count = 0
        self._hb_snapshot = None

        # Xbox/gamepad incremental head/lift targets. They resync from the
        # robot after inactivity so panel sliders remain authoritative.
        self._gamepad_head_target: Optional[float] = None
        self._gamepad_lift_target: Optional[float] = None
        self._gamepad_last_ts = 0.0
        self._gamepad_driving = False
        # Latest-only gamepad mailbox. Browser updates arrive every 100 ms;
        # queueing every one on the single robot thread lets stale drive,
        # head, and lift commands run after the controls are released.
        self._gamepad_lock = threading.Lock()
        self._gamepad_pending = None
        self._gamepad_scheduled = False
        self._gamepad_generation = 0
        self._gamepad_watchdog = None

        # Last visually detected cube (pycozmo exposes no cube pose).
        self._cube_seen_ts = 0.0
        self._cube_cand: Optional[dict] = None
        # BLE cube connection (lights + tap events), via protocol packets.
        self._cube_id: Optional[int] = None
        self._cube_factory_id: Optional[int] = None
        self._tap_queue: "queue.Queue" = queue.Queue(maxsize=64)
        self._tap_handler_on = False

        # Latest camera frame, cached from EvtNewRawCameraImage (PIL Image).
        self._latest_frame = None
        self._latest_frame_ts = 0.0

        # Custom eye expression (1-bit display; color is fixed by the panel).
        self._face_pkt = None
        self._face_sent_at = 0.0
        self._face_expression = "auto"
        self._say_face_idx = 0

        # Raw lift value from RobotState. Firmware 2458 reports the lift ANGLE
        # in radians under the "lift_height_mm" field, unlike older builds.
        self._lift_raw: Optional[float] = None

        # Battery-saving state: the animation stream runs at 30 fps by default.
        self._anim_active = True
        self._last_anim_activity = time.time()
        self._idle_stop = threading.Event()
        self._idle_thread = threading.Thread(
            target=self._idle_loop, name="cozmo-idle", daemon=True
        )
        self._idle_thread.start()

    def _idle_loop(self) -> None:
        """Periodically run idle_tick on the robot executor."""
        while not self._idle_stop.wait(2.0):
            if not self.connected:
                continue
            try:
                self.submit(self.idle_tick)
            except RuntimeError:  # executor already shut down
                break

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    @property
    def available(self) -> bool:
        """True if the pycozmo package is installed."""
        return HAS_PYCOZMO

    @property
    def connected(self) -> bool:
        with self._lock:
            return self._connected

    @property
    def heartbeat_count(self) -> int:
        with self._lock:
            return self._heartbeat_count

    def heartbeat_age(self) -> Optional[float]:
        """Seconds since the last robot packet (None if never heard from it)."""
        with self._lock:
            ts = self._last_heartbeat_ts
        return None if ts <= 0 else time.time() - ts

    def poll_heartbeat(self) -> None:
        """Refresh the heartbeat from the client's pose frame counter.

        This pycozmo fork does not reliably deliver RobotState packets to
        handlers registered by packet class, so packet-arrival handlers alone
        can go stale while the robot is perfectly alive (frames arrive via
        the client's internal image cache). ``pose_frame_id`` increments on
        every RobotState packet the client itself processes, and the latest
        camera image object changes per frame — either change is a beat.
        """
        with self._lock:
            client = self._client
        if client is None:
            return
        try:
            frame_id = getattr(client, "pose_frame_id", None)
            image = getattr(client, "_latest_image", None)
            snapshot = (frame_id, id(image) if image is not None else 0)
        except Exception:  # noqa: BLE001
            return
        with self._lock:
            if snapshot != self._hb_snapshot:
                self._hb_snapshot = snapshot
                self._last_heartbeat_ts = time.time()
                self._heartbeat_count += 1

    def probe_link(self) -> bool:
        """Actively probe liveness: wake the stream briefly and watch for packets.

        RobotState streaming can sleep while the animation stream is idle-off,
        which would look exactly like a dead link. Enabling animations for a
        moment forces fresh packets; if the pose frame advances, Cozmo is
        alive. The stream is put back to sleep afterwards when it was off.
        """
        with self._lock:
            client = self._client
            was_active = self._anim_active
        if client is None:
            return False
        before = (getattr(client, "pose_frame_id", None), id(getattr(client, "_latest_image", None)))
        try:
            client.enable_animations(True)
        except Exception:  # noqa: BLE001
            return False
        time.sleep(1.2)
        after = (getattr(client, "pose_frame_id", None), id(getattr(client, "_latest_image", None)))
        if not was_active:
            try:
                self.stop_animation_stream()
            except Exception:  # noqa: BLE001
                pass
        return after != before

    @property
    def link_ok(self) -> bool:
        """True only if connected AND the heartbeat is fresh (real WiFi link)."""
        with self._lock:
            connected = self._connected
            ts = self._last_heartbeat_ts
        return bool(connected and ts > 0 and (time.time() - ts) <= HEARTBEAT_TIMEOUT_SECS)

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
        """True while Cozmo's own TTS is playing (used to ignore mic echo)."""
        with self._lock:
            return time.time() < self._speaking_until

    def submit(self, fn: Callable, *args, **kwargs):
        """Queue an action on the robot thread."""
        return self._exec.submit(fn, *args, **kwargs)

    def submit_gamepad_control(self, *args) -> None:
        """Keep only the newest gamepad update; never build a backlog."""
        with self._gamepad_lock:
            self._gamepad_pending = args
            generation = self._gamepad_generation
            if self._gamepad_watchdog is not None:
                self._gamepad_watchdog.cancel()
                self._gamepad_watchdog = None
            # Dead-man watchdog: if browser/controller updates stop for
            # 300 ms, brake even if the explicit Stop message is delayed.
            if any(args[:4]):
                self._gamepad_watchdog = threading.Timer(
                    0.3, self._gamepad_watchdog_stop, args=(generation,)
                )
                self._gamepad_watchdog.daemon = True
                self._gamepad_watchdog.start()
            if self._gamepad_scheduled:
                return
            self._gamepad_scheduled = True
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

    def _gamepad_watchdog_stop(self, generation: int) -> None:
        with self._gamepad_lock:
            if generation != self._gamepad_generation:
                return
            self._gamepad_generation += 1
            self._gamepad_pending = None
            self._gamepad_watchdog = None
        self._gamepad_driving = False
        if self.connected:
            try:
                self.stop_all_motors()
            except Exception as e:  # noqa: BLE001
                log.warning("Gamepad watchdog stop failed: %s", e)

    def stop_gamepad_now(self) -> None:
        """Discard pending gamepad work and brake without joining its queue."""
        with self._gamepad_lock:
            self._gamepad_generation += 1
            self._gamepad_pending = None
            if self._gamepad_watchdog is not None:
                self._gamepad_watchdog.cancel()
                self._gamepad_watchdog = None
        self._gamepad_driving = False
        if self.connected:
            # StopAllMotors is the firmware emergency brake. A zero-speed
            # DriveWheels command can wait behind earlier drive commands.
            self.stop_all_motors()

    def connect(self, on_done: Optional[Callable[[bool, str], None]] = None) -> None:
        """Connect to Cozmo in the background; calls on_done(ok, message)."""
        self._exec.submit(self._connect_blocking, on_done)

    def _connect_blocking(self, on_done: Optional[Callable[[bool, str], None]]) -> None:
        ok, msg = False, ""
        try:
            if not HAS_PYCOZMO:
                raise RuntimeError("pycozmo no está instalado (pip install pycozmo)")
            log.info("Connecting to Cozmo over WiFi...")
            client = pycozmo.Client()
            client.start()
            client.connect()
            try:
                client.wait_for_robot(timeout=10.0)
            except TypeError:  # older pycozmo without timeout arg
                client.wait_for_robot()
            try:
                client.set_volume(VOLUME)
            except Exception:  # noqa: BLE001 - volume is best effort
                pass
            try:
                # We never use generated procedural faces; disabling the
                # generator saves CPU and display refresh traffic.
                client.enable_procedural_face(False)
            except Exception:  # noqa: BLE001
                pass
            with self._lock:
                self._anim_active = True
                self._last_anim_activity = time.time()
            with self._lock:
                self._client = client
                self._connected = True
                self._last_heartbeat_ts = time.time()  # grace period from now
            try:
                self._register_handlers(client)
            except Exception as e:  # noqa: BLE001 - older pycozmo event names
                log.warning("Could not register robot event handlers: %s", e)
            self._load_animations(client)
            ok, msg = True, "connected"
            log.info("Connected to Cozmo")
        except Exception as e:  # noqa: BLE001 - report any failure to the UI
            msg = str(e) or e.__class__.__name__
            log.warning("Connection failed: %s", msg)
        if on_done:
            try:
                on_done(ok, msg)
            except Exception:  # noqa: BLE001
                log.exception("connect callback failed")

    def _register_handlers(self, client) -> None:
        """Bridge pycozmo robot events to the on_event callback."""
        event = pycozmo.event

        def bridge(name: str):
            def handler(_cli, value):
                self._emit(name, value)

            return handler

        events = {
            event.EvtRobotPickedUpChange: "picked_up",
            event.EvtRobotFallingChange: "falling",
            event.EvtCliffDetectedChange: "cliff",
            event.EvtRobotOnChargerChange: "on_charger",
            event.EvtRobotChargingChange: "charging",
            event.EvtRobotCarryingBlockChange: "carrying_block",
            event.EvtRobotOrientationChange: "orientation",
        }
        for event_cls, name in events.items():
            client.add_handler(event_cls, bridge(name))

        # Camera frames (PIL images) for the live view, recorder and photos.
        client.add_handler(pycozmo.event.EvtNewRawCameraImage, self._on_camera_image)

        # Raw state packets carry the lift angle and the backpack touch sensor.
        client.add_handler(pycozmo.protocol_encoder.RobotState, self._on_state_packet)

    def _on_camera_image(self, _cli, image) -> None:
        with self._lock:
            self._latest_frame = image
            self._latest_frame_ts = time.time()
            self._last_heartbeat_ts = self._latest_frame_ts
            self._heartbeat_count += 1

    def _emit(self, name: str, value: object) -> None:
        cb = self.on_event
        if cb is None:
            return
        try:
            cb(name, value)
        except Exception:  # noqa: BLE001 - never break the packet thread
            log.exception("robot event callback failed (%s)", name)

    def _on_state_packet(self, _cli, pkt) -> None:
        """Cache the lift reading and detect backpack touches (petting)."""
        try:
            lift_raw = float(getattr(pkt, "lift_height_mm", 0.0) or 0.0)
            with self._lock:
                self._lift_raw = lift_raw
                self._last_heartbeat_ts = time.time()
                self._heartbeat_count += 1
        except Exception:  # noqa: BLE001
            pass

        if TOUCH_THRESHOLD <= 0:
            return
        try:
            raw = int(getattr(pkt, "backpack_touch_sensor_raw", 0) or 0)
        except Exception:  # noqa: BLE001
            return
        prev = self._last_touch_raw
        self._last_touch_raw = raw
        if prev is None:
            return
        now = time.time()
        if abs(raw - prev) < TOUCH_THRESHOLD:
            return
        if now - self._last_touch_ts < TOUCH_COOLDOWN:
            return
        self._last_touch_ts = now
        self._emit("petted", raw)

    def _load_animations(self, client) -> None:
        """Load the animation bundle if the pycozmo assets are present."""
        if not assets_available():
            with self._lock:
                self._anims_loaded = False
                self._anim_error = "assets_missing"
            log.warning(
                "pycozmo animation assets are missing: animations disabled. "
                "Run: pycozmo_resources.py download"
            )
            return
        try:
            client.load_anims()
            names = sorted(client.get_anim_names())
            with self._lock:
                self._anims_loaded = True
                self._anim_names = names
                self._anim_error = ""
            log.info("Loaded %d Cozmo animations", len(names))
        except Exception as e:  # noqa: BLE001
            with self._lock:
                self._anims_loaded = False
                self._anim_error = str(e) or "load_failed"
            log.warning("Could not load animations: %s", e)

    def disconnect(self) -> None:
        self._exec.submit(self._disconnect_blocking)

    def _disconnect_blocking(self) -> None:
        with self._lock:
            client, self._client = self._client, None
            self._connected = False
            self._camera_enabled = False
            self._anims_loaded = False
            self._anim_names = []
            self._last_touch_raw = None
            self._last_heartbeat_ts = 0.0
            self._heartbeat_count = 0
            self._latest_frame = None
            self._lift_raw = None
            self._anim_active = False
            self._face_pkt = None
            self._face_expression = "auto"
        if client is not None:
            for name in ("disconnect", "stop"):
                method = getattr(client, name, None)
                if method is None:
                    continue
                try:
                    method()
                except Exception:  # noqa: BLE001
                    pass

    def shutdown(self) -> None:
        self._idle_stop.set()
        self._disconnect_blocking()
        self._exec.shutdown(wait=False)

    # ------------------------------------------------------------------
    # Low-level helpers
    # ------------------------------------------------------------------

    def _get_client(self):
        with self._lock:
            if not self._connected or self._client is None:
                raise RuntimeError("Cozmo no está conectado")
            return self._client

    @staticmethod
    def _clamp(value: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, value))

    # ------------------------------------------------------------------
    # Battery saving
    # ------------------------------------------------------------------

    def _wake_animations(self, client) -> None:
        """Enable the animation/audio stream before using it."""
        with self._lock:
            active = self._anim_active
            self._last_anim_activity = time.time()
        if active:
            return
        try:
            client.enable_animations(True)
        except Exception:  # noqa: BLE001
            return
        with self._lock:
            self._anim_active = True

    def idle_tick(self) -> None:
        """Stop the 30 fps animation/audio stream after a period of inactivity.

        Runs on the robot executor so it never races with speech/animation.
        """
        # Keep a custom eye expression alive with one cheap packet every 20 s.
        with self._lock:
            face_pkt = self._face_pkt
            face_sent = self._face_sent_at
            face_client = self._client
        if face_pkt is not None and face_client is not None and time.time() - face_sent > 20.0:
            try:
                face_client.conn.send(face_pkt)
                time.sleep(0.05)
                face_client.conn.send(face_pkt)
                try:
                    face_client.anim_controller.last_image_pkt = face_pkt
                except Exception:  # noqa: BLE001
                    pass
                with self._lock:
                    self._face_sent_at = time.time()
            except Exception:  # noqa: BLE001
                pass

        if ANIM_IDLE_SECS <= 0:
            return
        with self._lock:
            client = self._client
            active = self._anim_active
            last = self._last_anim_activity
        if client is None or not active:
            return
        if time.time() - last < ANIM_IDLE_SECS:
            return
        try:
            client.enable_animations(False)
        except Exception:  # noqa: BLE001
            return
        with self._lock:
            self._anim_active = False
        log.debug("Animation stream idle: disabled to save battery")

    def stop_animation_stream(self) -> None:
        """Immediately stop the 30 fps animation/audio stream after speech."""
        with self._lock:
            client = self._client
        if client is None:
            return
        try:
            client.enable_animations(False)
        except Exception:  # noqa: BLE001
            return
        with self._lock:
            self._anim_active = False

    def enter_low_power(self) -> None:
        """Disable the most power-hungry features to protect the battery."""
        client = self._get_client()
        try:
            client.enable_camera(enable=False)
        except Exception:  # noqa: BLE001
            pass
        try:
            client.enable_animations(False)
        except Exception:  # noqa: BLE001
            pass
        for fn in (lambda: self.move_head(0.0), self.lights_off):
            try:
                fn()
            except Exception:  # noqa: BLE001
                pass
        with self._lock:
            self._anim_active = False
            self._camera_enabled = False
            self._latest_frame = None

    def _camera_resolution(self):
        try:
            res = pycozmo.protocol_encoder.ImageResolution
            return {
                "qqvga": res.QQVGA,
                "qvga": res.QVGA,
                "cvga": res.CVGA,
                "vga": res.VGA,
            }.get(CAMERA_RESOLUTION, res.QVGA)
        except Exception:  # noqa: BLE001
            return None

    # ------------------------------------------------------------------
    # Movement (run on the robot thread via submit)
    # ------------------------------------------------------------------

    def drive(self, left: float, right: float, duration: float = 0.3) -> None:
        """Drive wheels at given speeds for a clamped duration."""
        client = self._get_client()
        duration = self._clamp(float(duration), 0.05, MAX_DRIVE_DURATION)
        client.drive_wheels(lwheel_speed=float(left), rwheel_speed=float(right), duration=duration)

    def stop(self) -> None:
        client = self._get_client()
        client.drive_wheels(lwheel_speed=0.0, rwheel_speed=0.0, duration=0.1)

    def stop_all_motors(self) -> None:
        """Emergency brake: stop wheels, head and lift."""
        client = self._get_client()
        try:
            client.stop_all_motors()
        except Exception:  # noqa: BLE001
            client.drive_wheels(lwheel_speed=0.0, rwheel_speed=0.0, duration=0.1)

    def turn(self, degrees: float) -> None:
        """Turn in place; positive = left, negative = right."""
        speed = 100.0
        duration = self._clamp(abs(degrees) / TURN_DEG_PER_SEC, 0.1, 2.0)
        left = speed if degrees > 0 else -speed
        self.drive(left, -left, duration)
        time.sleep(duration + 0.05)

    @staticmethod
    def _pose_snapshot(client) -> dict:
        """Current pycozmo pose (mm/degrees) as plain dict, {} if unknown."""
        try:
            pose = getattr(client, "pose", None)
            if pose is None:
                return {}
            return {
                "x": round(float(pose.position.x), 1),
                "y": round(float(pose.position.y), 1),
                "angle_deg": round(float(pose.rotation.angle_z.degrees), 1),
                "origin_id": int(getattr(pose, "origin_id", 0) or 0),
                "frame_id": int(getattr(client, "pose_frame_id", 0) or 0),
            }
        except Exception:  # noqa: BLE001
            return {}

    def go_to_pose(self, x_mm: float, y_mm: float, angle_deg: Optional[float] = None) -> bool:
        """Drive to an absolute pose (mm, world frame) via firmware path seg.

        pycozmo's ``go_to_pose`` appends a straight-line segment plus a final
        point turn and executes the path at 100 mm/s. The target must be
        within ``GOTO_MAX_DISTANCE_MM`` of the current pose (table-edge
        safety); pass ``angle_deg=None`` to keep the current heading.
        Blocks (robot thread) until pycozmo reports the path started.
        """
        if _cozmo_util is None:
            raise RuntimeError("pycozmo no disponible")
        client = self._get_client()
        current = self._fresh_pose(client)
        if not current or not current.get("fresh"):
            raise RuntimeError(
                "Sin pose fresca del robot todavía (espera a los primeros paquetes RobotState)"
            )
        tx, ty = float(x_mm), float(y_mm)
        distance = ((tx - current["x"]) ** 2 + (ty - current["y"]) ** 2) ** 0.5
        if distance > GOTO_MAX_DISTANCE_MM:
            raise ValueError(
                f"Destino a {distance:.0f} mm: supera el máximo de "
                f"{GOTO_MAX_DISTANCE_MM:.0f} mm por seguridad"
            )
        final_angle = current["angle_deg"] if angle_deg is None else wrap_degrees(float(angle_deg))
        target = _cozmo_util.Pose(
            tx, ty, 0.0, angle_z=_cozmo_util.Angle(degrees=final_angle)
        )
        client.go_to_pose(target)
        return True

    def _current_pose(self, client) -> dict:
        """Pose snapshot enriched with heartbeat-based freshness.

        ``client.pose_frame_id`` stays 0 on firmware 2458 (verified live), so
        freshness must come from our own heartbeat (RobotState packets and
        camera frames via poll_heartbeat), never from that counter.
        """
        pose = self._pose_snapshot(client)
        if pose:
            age = self.heartbeat_age()
            pose["fresh"] = bool(age is not None and age <= HEARTBEAT_TIMEOUT_SECS)
        return pose

    def _fresh_pose(self, client) -> dict:
        """Current pose, probing the link once if the heartbeat went stale
        (animation stream idle-off can freeze pose updates while idle)."""
        pose = self._current_pose(client)
        if pose and pose.get("fresh"):
            return pose
        try:
            self.probe_link()
        except Exception:  # noqa: BLE001
            pass
        self.poll_heartbeat()
        return self._current_pose(client)

    def go_relative(self, dx_mm: float, dy_mm: float, angle_deg: Optional[float] = None) -> bool:
        """Drive by a world-frame delta from the current pose (see go_to_pose)."""
        client = self._get_client()
        current = self._fresh_pose(client)
        if not current or not current.get("fresh"):
            raise RuntimeError(
                "Sin pose fresca del robot todavía (espera a los primeros paquetes RobotState)"
            )
        return self.go_to_pose(
            current["x"] + float(dx_mm), current["y"] + float(dy_mm), angle_deg=angle_deg
        )

    def dock_reverse(self, max_reverse_mm: float = DOCK_REVERSE_MAX_MM,
                     speed_mmps: float = 60.0, burst_s: float = 0.25) -> bool:
        """Reverse slowly until the charger contacts read as engaged.

        Blind final docking: short backward bursts (~15 mm each), polling
        the IS_ON_CHARGER flag between bursts, up to ``max_reverse_mm``.
        The contact flag can lag a little after physical contact, so the
        caller should also wait briefly for it after this returns False.
        Runs on the robot thread (via submit). Returns True if docked.
        """
        self._get_client()
        step_mm = abs(float(speed_mmps)) * float(burst_s)
        travelled = 0.0
        while travelled <= float(max_reverse_mm):
            telemetry = self.telemetry()
            if telemetry.get("on_charger"):
                self.stop()
                return True
            if telemetry.get("picked_up") or telemetry.get("cliff"):
                self.stop()
                return False
            self.drive(-abs(float(speed_mmps)), -abs(float(speed_mmps)), burst_s)
            travelled += step_mm
            time.sleep(0.05)
        self.stop()
        return bool(self.telemetry().get("on_charger"))

    def move_lift(self, value: float) -> None:
        """Move lift to an absolute position, 0.0 (down) to 1.0 (up)."""
        lo, hi = _lift_range()
        height = lo + self._clamp(float(value), 0.0, 1.0) * (hi - lo)
        self._get_client().set_lift_height(height)

    def move_head(self, value: float) -> None:
        """Move head to an absolute position, 0.0 (down) to 1.0 (up)."""
        lo, hi = _head_range()
        angle = lo + self._clamp(float(value), 0.0, 1.0) * (hi - lo)
        self._get_client().set_head_angle(angle)

    # ------------------------------------------------------------------
    # Speech / animations / lights
    # ------------------------------------------------------------------

    def stop_speaking(self) -> None:
        """Barge-in: cancel Cozmo's current speech/animation immediately."""
        with self._lock:
            client = self._client
            self._speaking_until = 0.0
            self.last_spoken_at = 0.0
            self._speech_cancel.set()
        if client is not None:
            try:
                client.anim_controller.cancel_anim()
            except Exception:  # noqa: BLE001
                pass

    def _next_sentence_face(self) -> str:
        """Next expression for sentence-by-sentence speech (per '.' change)."""
        with self._lock:
            current = self._face_expression
            idx = self._say_face_idx
            self._say_face_idx += 1
        cycle = SAY_ANGRY_FACE_CYCLE if current == "angry" else SAY_FACE_CYCLE
        return cycle[idx % len(cycle)]

    def say(self, text: str) -> bool:
        """Speak sentence by sentence, changing expression at every point.

        Each '.' (or !/?) boundary rotates the OLED expression — playful
        smug/happy/excited/focused normally, angrier variants while the
        current face is angry — so long replies are acted, not flat.
        """
        sentences = split_sentences(text)
        if not sentences:
            return False
        spoken = False
        for i, sentence in enumerate(sentences):
            if i > 0:
                try:
                    self.set_face(self._next_sentence_face())
                except Exception:  # noqa: BLE001 - a face must never stop speech
                    pass
            spoken = self._say_one(sentence) or spoken
        return spoken

    def _say_one(self, text: str) -> bool:
        """Speak text through Cozmo's speaker (blocks until speech ends).

        Uses ``say_text`` when the pycozmo build provides it; otherwise
        synthesizes a WAV locally and plays it with ``play_audio``. Returns
        True when the audio completed (or timed out after playing) and False
        when no audio could be generated/played.
        """
        text = (text or "").strip()
        if not text:
            return False
        with self._lock:
            self.last_spoken = text
            self.last_spoken_at = time.time()
            # Set the guard early: TTS synthesis itself takes 1-2 s, and the
            # status loop / test must know Cozmo is about to speak.
            self._speaking_until = time.time() + 30.0
        client = self._get_client()
        say_text = getattr(client, "say_text", None)
        if callable(say_text):
            duration = max(1.0, len(text) * SPEAK_SECS_PER_CHAR)
            with self._lock:
                self._speaking_until = time.time() + duration + 1.0
            say_text(text)
            time.sleep(duration)
            return True
        from .tts import synthesize, wav_duration

        path = synthesize(
            text, lang=self.tts_lang, voice=self.tts_voice, preset=self.tts_preset
        )
        if path is None:
            with self._lock:
                self._speaking_until = 0.0
            log.warning("No TTS audio generated for: %s", text[:60])
            if not self._tts_warned:
                log.warning(
                    "Cozmo cannot speak: no offline TTS engine found. "
                    "Install pyttsx3 (pip install pyttsx3)."
                )
                self._tts_warned = True
            return False
        duration = wav_duration(path)
        if self._speech_cancel.is_set():
            with self._lock:
                self._speaking_until = 0.0
            self._speech_cancel.clear()
            log.info("Speech canceled during synthesis")
            return False
        log.debug("TTS %.2f s -> %s", duration, text[:60])
        with self._lock:
            self._speaking_until = time.time() + duration + 1.0
        handler = None
        completed = False
        canceled = False
        try:
            done = threading.Event()
            self._speech_cancel.clear()
            self._wake_animations(client)
            time.sleep(0.3)  # let the audio stream warm up before the first phoneme
            handler = client.add_handler(
                pycozmo.event.EvtAudioCompleted, lambda *_a: done.set(), one_shot=True
            )
            start = time.perf_counter()
            client.play_audio(str(path))
            deadline = time.time() + duration + 3.0
            while not done.wait(0.1):
                if self._speech_cancel.is_set():
                    canceled = True
                    log.info("Speech canceled by user (barge-in)")
                    break
                if time.time() >= deadline:
                    break
            completed = done.is_set() and not canceled
            elapsed = time.perf_counter() - start
            # A stale/early completion event must not let the next action cut
            # the phrase: always give the audio its full duration.
            if not canceled:
                remaining = duration + 0.2 - elapsed
                if remaining > 0:
                    time.sleep(remaining)
            log.debug(
                "TTS wait %.2f s / %.2f s (completed=%s canceled=%s)",
                elapsed, duration, completed, canceled,
            )
            if not completed and not canceled:
                log.warning(
                    "TTS completion timeout after %.1f s: %s", duration + 3.0, text[:60]
                )
        except Exception as e:  # noqa: BLE001
            log.warning("Could not play TTS audio: %s", e)
        finally:
            if handler is not None:
                try:
                    client.del_handler(pycozmo.event.EvtAudioCompleted, handler)
                except Exception:  # noqa: BLE001
                    pass
            with self._lock:
                self._last_anim_activity = time.time()
                self._speaking_until = 0.0 if canceled else time.time() + 1.0
            self._speech_cancel.clear()
        return completed

    def play_anim(self, name: str) -> bool:
        """Play a named animation and block until it finishes.

        Returns False when the animation bundle is unavailable or the name is
        unknown, instead of raising (composite behaviors tolerate that).
        """
        client = self._get_client()
        if not self.animations_loaded:
            log.debug("Animation %s skipped: assets not loaded", name)
            return False
        # Mirror the twin behaviour on the physical robot: emit the same
        # enriched clip (motion + original SFX events) so the web panel plays
        # animation audio on the PC speakers in sync with the hardware.
        clip_payload = None
        try:
            from .sim_animations import get_clip, public_clip

            clip = get_clip(name)
            if clip is not None:
                clip_payload = public_clip(clip)
                try:
                    from .sim_audio import enrich_clip

                    rich = enrich_clip(clip_payload)
                    if rich.get("audio_events"):
                        clip_payload = rich
                except Exception as e:  # noqa: BLE001
                    log.debug("Hardware animation audio skipped for %s: %s", name, e)
        except Exception as e:  # noqa: BLE001
            log.debug("Hardware animation clip lookup skipped for %s: %s", name, e)
        try:
            self._wake_animations(client)
            client.play_anim(name)
        except ValueError:
            log.warning("Unknown animation: %s", name)
            return False
        except Exception as e:  # noqa: BLE001
            log.warning("Animation %s failed: %s", name, e)
            time.sleep(0.3)
            return False
        if clip_payload is not None:
            self._emit("sim_anim", {"name": name, "clip": clip_payload})
        try:
            client.wait_for(pycozmo.event.EvtAnimationCompleted, timeout=ANIM_TIMEOUT)
        except Exception:  # noqa: BLE001 - timeout on very long clips
            time.sleep(0.5)
        with self._lock:
            self._last_anim_activity = time.time()
            face_pkt = self._face_pkt
        # pycozmo clears its last image when an animation ends; restore ours.
        # Without a stored face (auto mode), clear the last anim frame instead
        # of leaving it frozen on the OLED (e.g. dizzy-star eyes after pickup).
        if face_pkt is not None:
            try:
                client.anim_controller.last_image_pkt = face_pkt
            except Exception:  # noqa: BLE001
                pass
        else:
            try:
                client.anim_controller._clear_last_image_pkt()
            except Exception:  # noqa: BLE001
                pass
        if clip_payload is not None:
            self._emit("sim_anim_end", {"name": name})
        return True

    def set_lights(self, rgb: Tuple[int, int, int]) -> None:
        self._get_client().set_all_backpack_lights(_make_light(rgb))

    def lights_off(self) -> None:
        try:
            self._get_client().set_backpack_lights_off()
        except Exception:  # noqa: BLE001
            self.set_lights((0, 0, 0))


    def gamepad_control(
        self,
        forward: float = 0.0,
        turn: float = 0.0,
        head: float = 0.0,
        lift: float = 0.0,
        boost: bool = False,
        _generation: int = None,
    ) -> dict:
        """Apply one short Xbox/gamepad control update.

        Axes are normalized to -1..1. ``head`` and ``lift`` are rates:
        positive raises, negative lowers. The browser only sends this
        while LB is held; each drive command lasts 0.11 seconds so losing
        the controller or browser cannot leave Cozmo driving indefinitely.
        """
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
            self._gamepad_driving = True
        elif self._gamepad_driving:
            self.stop_all_motors()
            self._gamepad_driving = False

        now = time.time()
        if (
            self._gamepad_head_target is None
            or self._gamepad_lift_target is None
            or now - self._gamepad_last_ts > 2.0
        ):
            client = self._get_client()
            try:
                head_deg = float(client.head_angle.degrees)
                self._gamepad_head_target = self._clamp(
                    (head_deg + 25.0) / 69.5, 0.0, 1.0
                )
            except Exception:  # noqa: BLE001
                self._gamepad_head_target = 0.5
            try:
                self._gamepad_lift_target = self._clamp(
                    float(client.lift_position.ratio), 0.0, 1.0
                )
            except Exception:  # noqa: BLE001
                self._gamepad_lift_target = 0.5
        self._gamepad_last_ts = now

        if head:
            self._gamepad_head_target = self._clamp(
                self._gamepad_head_target + head * 0.0233, 0.0, 1.0
            )
            self.move_head(self._gamepad_head_target)
        if lift:
            self._gamepad_lift_target = self._clamp(
                self._gamepad_lift_target + lift * 0.03, 0.0, 1.0
            )
            self.move_lift(self._gamepad_lift_target)

        return {
            "left": left,
            "right": right,
            "head": self._gamepad_head_target,
            "lift": self._gamepad_lift_target,
            "boost": bool(boost),
        }

    # ------------------------------------------------------------------
    # Composite behaviors
    # ------------------------------------------------------------------

    def dance(self) -> None:
        """Little victory dance: random party lights + lift wiggle.

        No wheel spins anymore: spinning in place tips him over (and the
        lift excursion stays low so his arms never cross the face camera).
        The stored face is restored afterwards so a dizzy anim frame never
        sticks.
        """
        client = self._get_client()
        on_charger = bool((self.telemetry() or {}).get("on_charger"))
        stop = threading.Event()
        rng = random.Random()
        palette = [
            (255, 0, 0), (0, 255, 0), (0, 80, 255), (255, 140, 0),
            (180, 0, 255), (0, 220, 255), (255, 220, 0), (255, 255, 255),
        ]

        def cycle_lights() -> None:
            while not stop.is_set():
                try:
                    self.set_lights(rng.choice(palette))
                except Exception:  # noqa: BLE001
                    pass
                stop.wait(0.35)

        th = threading.Thread(target=cycle_lights, daemon=True)
        th.start()
        try:
            # Head groove + a small low lift bob: arms stay below the camera.
            for _ in range(2):
                try:
                    self.move_head(0.65)
                    time.sleep(0.3)
                    self.move_head(0.35)
                    time.sleep(0.3)
                except Exception:  # noqa: BLE001
                    pass
            try:
                self.move_lift(0.15)
                time.sleep(0.25)
                self.move_lift(0.0)
            except Exception:  # noqa: BLE001
                pass
        finally:
            stop.set()
            th.join(timeout=1.0)
            with self._lock:
                face_pkt = self._face_pkt
            try:
                if face_pkt is not None:
                    client.anim_controller.last_image_pkt = face_pkt
                else:
                    client.anim_controller._clear_last_image_pkt()
            except Exception:  # noqa: BLE001
                pass

    def look_around(self) -> None:
        """Scan the surroundings turning left and right."""
        for angle in (35, -70, 35, -30):
            self.turn(float(angle))
            time.sleep(0.2)

    # -- Cube play -----------------------------------------------------
    # pycozmo reports cube *identity* (ObjectAvailable) but no pose, so the
    # cube is located visually: bright lit faces in the camera feed.

    def cube_info(self) -> dict:
        age = None if self._cube_seen_ts <= 0 else time.time() - self._cube_seen_ts
        carrying = False
        try:
            carrying = bool(self.telemetry().get("carrying_block"))
        except Exception:  # noqa: BLE001
            pass
        cand = self._cube_cand or {}
        return {
            "seen": bool(age is not None and age <= 30 and cand),
            "age_s": round(age, 1) if age is not None else None,
            "area_ratio": cand.get("area_ratio"),
            "cx": cand.get("cx"),
            "carrying": carrying,
        }

    def cube_fresh(self, max_age: float = 30.0) -> bool:
        return bool(
            self._cube_seen_ts > 0 and (time.time() - self._cube_seen_ts) <= max_age
        )

    def _cube_candidate(self, jpeg: Optional[bytes] = None) -> Optional[dict]:
        if jpeg is None:
            jpeg = self.latest_jpeg(70)
        if not jpeg:
            return None
        try:
            from .perception import detect_cube_jpeg

            return detect_cube_jpeg(jpeg)
        except Exception:  # noqa: BLE001
            return None

    def _cube_fresh_frame(self) -> Optional[bytes]:
        mark = self.latest_frame_ts()
        return self.latest_jpeg_since(mark, timeout=3.0, quality=70)

    def find_cube(self, timeout: float = 35.0) -> Optional[dict]:
        """Turn-scan with the camera until a cube is visually verified."""
        if not self.connected:
            return None
        was_camera = self._camera_enabled
        deadline = time.time() + timeout
        try:
            if not was_camera:
                self.set_camera(True)
                time.sleep(0.6)
            try:
                self.move_head(0.45)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.3)
            for step in range(13):
                if step > 0:
                    if time.time() > deadline:
                        break
                    self.turn(30.0)
                    time.sleep(0.4)
                    if step in (4, 8):
                        # Gaze sweep at other heights (cube may sit low/high).
                        try:
                            self.move_head(0.3 if step == 4 else 0.65)
                        except Exception:  # noqa: BLE001
                            pass
                        time.sleep(0.2)
                tel = self.telemetry()
                if tel.get("cliff") or tel.get("picked_up"):
                    return None
                for _attempt in range(2):
                    cand = self._cube_candidate(self._cube_fresh_frame())
                    if not cand:
                        continue
                    # Verify on a second fresh frame before believing it.
                    cand2 = self._cube_candidate(self._cube_fresh_frame())
                    if not cand2:
                        continue
                    with self._lock:
                        self._cube_seen_ts = time.time()
                        self._cube_cand = cand2
                    offset = (cand2["cx"] - 0.5) * 2  # -1..1
                    if abs(offset) > 0.2:
                        try:
                            self.turn(max(-30.0, min(30.0, -offset * 30.0)))
                        except Exception:  # noqa: BLE001
                            pass
                    return cand2
            return None
        finally:
            if not was_camera:
                try:
                    self.set_camera(False)
                except Exception:  # noqa: BLE001
                    pass

    def approach_cube(self) -> Optional[dict]:
        """Drive gently toward the cube until it fills a good part of view."""
        cand = self._cube_cand if self.cube_fresh() else self.find_cube()
        if not cand:
            return None
        deadline = time.time() + 30
        while time.time() < deadline:
            tel = self.telemetry()
            if tel.get("cliff") or tel.get("picked_up"):
                break
            offset = (cand["cx"] - 0.5) * 2
            if abs(offset) > 0.25:
                self.turn(max(-25.0, min(25.0, -offset * 25.0)))
                time.sleep(0.3)
            if cand.get("area_ratio", 0) > 0.16:
                break
            self.drive(70.0, 70.0, 1.1 if cand.get("area_ratio", 0) < 0.08 else 0.7)
            time.sleep(0.4)
            nxt = self._cube_candidate(self._cube_fresh_frame())
            if nxt:
                cand = nxt
                with self._lock:
                    self._cube_seen_ts = time.time()
                    self._cube_cand = cand
        return cand

    def push_cube(self) -> bool:
        """Nudge the cube forward; True only if it verifiably moved/stayed tracked."""
        cand = self.approach_cube()
        if not cand:
            return False
        before_cx = cand.get("cx", 0.5)
        before_area = cand.get("area_ratio", 0) or 0
        try:
            self.move_lift(0.12)
        except Exception:  # noqa: BLE001
            pass
        self.drive(55.0, 55.0, 0.9)
        time.sleep(0.3)
        try:
            self.move_lift(0.5)
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.3)
        after = self._cube_candidate(self._cube_fresh_frame())
        if not after:
            return False
        moved = abs(after.get("cx", 0.5) - before_cx) > 0.05 or (
            before_area > 0
            and abs((after.get("area_ratio", 0) or 0) - before_area) / before_area > 0.15
        )
        return bool(moved)

    def try_pickup_cube(self) -> bool:
        """Best-effort pickup: forks down, ease in, lift; report carrying."""
        cand = self.approach_cube()
        if not cand:
            return False
        try:
            self.move_lift(0.0)
            time.sleep(0.3)
            self.drive(45.0, 45.0, 0.8)
            time.sleep(0.3)
            self.move_lift(0.9)
            time.sleep(0.5)
        except Exception:  # noqa: BLE001
            return False
        return bool(self.telemetry().get("carrying_block"))

    def play_with_cube(self) -> str:
        """Combo play: wake cube lights (BLE) -> gaze-find -> approach ->
        verified push/pickup -> celebrate. Outcomes: carrying | played |
        found (seen but not verifiably moved) | not_found."""
        if not self.cube_no_lights:
            try:
                if self._cube_id is None:
                    self.connect_cube(timeout=6.0)
                if self._cube_id is not None:
                    self.set_cube_lights("cyan")
                    time.sleep(0.4)
            except Exception:  # noqa: BLE001
                pass
        cand = self.find_cube()
        if not cand and not self.cube_no_lights:
            # Maybe it was asleep when we looked: retry BLE wake + lights, then look again.
            try:
                if self._cube_id is None:
                    self.connect_cube(timeout=8.0)
                if self._cube_id is not None:
                    self.set_cube_lights("cyan")
                    time.sleep(0.4)
            except Exception:  # noqa: BLE001
                pass
            cand = self.find_cube(timeout=25.0)
        if not cand:
            return "not_found"
        self.approach_cube()
        carrying = bool(self.telemetry().get("carrying_block"))
        played = False
        if not carrying:
            if self.try_pickup_cube():
                carrying = True
                played = True
            elif self.push_cube():
                played = True
        if not carrying and not played:
            return "found"
        for anim in ("anim_energy_cubereact_02", "anim_launch_reacttocube", "anim_energy_cubeshake_lv2"):
            try:
                if self.play_anim(anim):
                    break
            except Exception:  # noqa: BLE001
                continue
        else:
            try:
                self.dance()
            except Exception:  # noqa: BLE001
                pass
        return "carrying" if carrying else "played"

    def cube_routine(self, kind: str) -> str:
        """Useful cube routines. Returns an outcome token for narration:

        - ``line``: push the cube forward repeatedly (verified nudges).
        - ``bring``: pick the cube up and carry it back toward the start.
        - ``stack``: pick one cube up and place it on another seen cube.
        - anything else falls back to :meth:`play_with_cube`.
        """
        if kind not in ("line", "bring", "stack"):
            return self.play_with_cube()
        if not self.cube_no_lights:
            try:
                if self._cube_id is None:
                    self.connect_cube(timeout=8.0)
                if self._cube_id is not None:
                    self.set_cube_lights("cyan")
                    time.sleep(0.4)
            except Exception:  # noqa: BLE001
                pass
        if kind == "line":
            pushes = 0
            for _ in range(3):
                if not self.find_cube(timeout=25.0):
                    break
                if self.push_cube():
                    pushes += 1
                else:
                    break
            if pushes >= 2:
                return "lined"
            return "found" if pushes == 1 or self._cube_cand else "not_found"
        if kind == "bring":
            cand = self.find_cube()
            if not cand:
                return "not_found"
            self.approach_cube()
            if not self.try_pickup_cube():
                return "found"
            self.turn(180.0)
            time.sleep(0.3)
            self.drive(-60.0, -60.0, 1.2)
            time.sleep(0.3)
            try:
                self.move_lift(0.0)
                time.sleep(0.4)
                self.drive(-50.0, -50.0, 0.5)
            except Exception:  # noqa: BLE001
                pass
            return "brought"
        # stack: carry one cube onto another visible cube.
        cand = self.find_cube()
        if not cand:
            return "not_found"
        self.approach_cube()
        if not self.try_pickup_cube():
            return "found"
        target = None
        for _ in range(10):
            c = self._cube_candidate(self._cube_fresh_frame())
            if c and c.get("cy", 1) < 0.72:  # ignore the carried cube low in frame
                target = c
                break
            self.turn(30.0)
            time.sleep(0.4)
        if not target:
            try:
                self.move_lift(0.0)
                time.sleep(0.4)
                self.drive(-50.0, -50.0, 0.5)
            except Exception:  # noqa: BLE001
                pass
            return "found"
        for _ in range(4):
            off = (target["cx"] - 0.5) * 2
            if abs(off) > 0.25:
                self.turn(max(-20.0, min(20.0, -off * 20.0)))
                time.sleep(0.25)
            if target.get("area_ratio", 0) > 0.14:
                break
            self.drive(45.0, 45.0, 0.6)
            time.sleep(0.3)
            nxt = self._cube_candidate(self._cube_fresh_frame())
            if nxt and nxt.get("cy", 1) < 0.72:
                target = nxt
        try:
            self.move_lift(0.0)
            time.sleep(0.6)
            self.drive(-55.0, -55.0, 0.8)
            time.sleep(0.3)
            self.move_lift(0.4)
        except Exception:  # noqa: BLE001
            pass
        after = self._cube_candidate(self._cube_fresh_frame())
        stacked = bool(
            after and after.get("box") and after["box"][3] >= after["box"][2] * 1.15
        )
        return "stacked" if stacked else "found"

    # -- Cube lights & taps (BLE via protocol packets) -----------------

    def _on_cube_tap_packet(self, _cli, pkt) -> None:
        try:
            intensity = int(getattr(pkt, "tap_pos", 0) or 0) - int(getattr(pkt, "tap_neg", 0) or 0)
            taps = int(getattr(pkt, "num_taps", 1) or 1)
        except Exception:  # noqa: BLE001
            intensity, taps = 1, 1
        try:
            self._tap_queue.put_nowait((time.time(), intensity, taps))
        except queue.Full:
            try:
                self._tap_queue.get_nowait()
                self._tap_queue.put_nowait((time.time(), intensity, taps))
            except Exception:  # noqa: BLE001
                pass

    def connect_cube(self, timeout: float = 10.0) -> Optional[int]:
        """Connect the first available light cube over BLE; return its object id."""
        client = self._get_client()
        with self._lock:
            if self._cube_id is not None:
                try:
                    if self._cube_id in getattr(client, "connected_objects", {}):
                        return self._cube_id
                except Exception:  # noqa: BLE001
                    pass
                self._cube_id = None
        deadline = time.time() + timeout
        factory_id = None
        while time.time() < deadline:
            for fid, obj in dict(getattr(client, "available_objects", {})).items():
                if "LIGHTCUBE" in str(getattr(obj, "object_type", "")):
                    factory_id = fid
                    break
            if factory_id is not None:
                break
            time.sleep(0.25)
        if factory_id is None:
            return None
        pe = pycozmo.protocol_encoder
        try:
            client.conn.send(pe.ObjectConnect(factory_id=factory_id, connect=True))
        except Exception as e:  # noqa: BLE001
            log.warning("Cube connect send failed: %s", e)
            return None
        cube_id = None
        while time.time() < deadline:
            connected = getattr(client, "connected_objects", {})
            if connected:
                cube_id = next(iter(connected.keys()))
                break
            time.sleep(0.25)
        if cube_id is None:
            return None
        with self._lock:
            self._cube_id = int(cube_id)
            self._cube_factory_id = int(factory_id)
        # Wake the cube's own tap events + accel stream (best effort).
        try:
            client.conn.send(pe.StreamObjectAccel(object_id=int(cube_id), enable=True))
        except Exception:  # noqa: BLE001
            pass
        if not self._tap_handler_on:
            try:
                client.add_handler(pe.ObjectTapped, self._on_cube_tap_packet)
                self._tap_handler_on = True
            except Exception as e:  # noqa: BLE001
                log.warning("Could not register cube tap handler: %s", e)
        log.info("Cube connected: factory=0x%08x object=%s", int(factory_id), cube_id)
        return int(cube_id)

    @staticmethod
    def _cube_light_state(color_name: str):
        import pycozmo.lights as L

        presets = {
            "red": L.red_light, "green": L.green_light, "blue": L.blue_light,
            "white": L.white_light, "off": L.off_light,
        }
        if color_name in presets:
            return presets[color_name]
        rgb = {
            "yellow": (255, 200, 0), "purple": (160, 0, 255),
            "pink": (255, 80, 180), "orange": (255, 120, 0), "cyan": (0, 220, 255),
        }.get(color_name, (255, 255, 255))
        pe = pycozmo.protocol_encoder
        return pe.LightState(
            on_color=L.Color(rgb=rgb).to_int16(), off_color=0,
            on_frames=0, off_frames=0, transition_on_frames=0,
            transition_off_frames=0, offset=0,
        )

    def set_cube_lights(self, color_name: str) -> bool:
        """Set all 4 LEDs of the connected cube (connects first if needed)."""
        client = self._get_client()
        cube_id = self._cube_id or self.connect_cube()
        if cube_id is None:
            return False
        pe = pycozmo.protocol_encoder
        light = self._cube_light_state(color_name)
        try:
            client.conn.send(pe.CubeId(object_id=int(cube_id)))
            client.conn.send(pe.CubeLights(states=(light, light, light, light)))
            return True
        except Exception as e:  # noqa: BLE001
            log.warning("Cube lights failed: %s", e)
            return False

    def wait_cube_tap(self, timeout: float = 2.0) -> Optional[Tuple[float, int]]:
        """Block (robot thread) waiting for a cube tap; returns (intensity, taps)."""
        try:
            _ts, intensity, taps = self._tap_queue.get(timeout=timeout)
            return intensity, taps
        except queue.Empty:
            return None

    def react_petted(self) -> None:
        """Happy wiggle when someone pets the backpack sensor."""
        self.set_lights((255, 105, 180))
        try:
            self.move_head(1.0)
            for _ in range(2):
                self.move_lift(1.0)
                time.sleep(0.2)
                self.move_lift(0.0)
                time.sleep(0.2)
            self.play_anim("anim_pounce_success_01")
        finally:
            try:
                self.move_head(0.5)
            except Exception:  # noqa: BLE001
                pass

    def set_face(self, expression: str) -> bool:
        """Change the eye expression (shape only; the panel is monochrome).

        Sends a single 1-bit DisplayImage packet. The idle loop refreshes it
        every 20 s so it survives the display's burn-in timeout, even with the
        animation stream disabled.
        """
        from pycozmo.image_encoder import ImageEncoder

        from .face import EXPRESSIONS, render

        if expression not in EXPRESSIONS:
            return False
        with self._lock:
            client = self._client
        if client is None:
            return False
        if expression == "auto":
            with self._lock:
                self._face_pkt = None
                self._face_expression = "auto"
            try:
                client.anim_controller._clear_last_image_pkt()
            except Exception:  # noqa: BLE001
                pass
            return True
        image = render(expression)
        if image is None:
            return False
        try:
            packet = pycozmo.protocol_encoder.DisplayImage(
                image=bytes(ImageEncoder(image).encode())
            )
            # Send twice: the OLED interlaces half the rows per image update,
            # so two frames are needed to show the complete face.
            client.conn.send(packet)
            time.sleep(0.05)
            client.conn.send(packet)
            # Make the animation controller keep resending this frame instead
            # of overwriting it with its own default image at 30 fps.
            try:
                client.anim_controller.last_image_pkt = packet
            except Exception:  # noqa: BLE001
                pass
        except Exception as e:  # noqa: BLE001
            log.warning("Could not display face %s: %s", expression, e)
            return False
        with self._lock:
            self._face_pkt = packet
            self._face_sent_at = time.time()
            self._face_expression = expression
        return True

    def set_face_text(self, text: str) -> bool:
        """Show short text (e.g. a name) big on the OLED face panel."""
        from pycozmo.image_encoder import ImageEncoder

        from .face import render_text

        with self._lock:
            client = self._client
        if client is None:
            return False
        image = render_text(text)
        if image is None:
            return False
        try:
            packet = pycozmo.protocol_encoder.DisplayImage(
                image=bytes(ImageEncoder(image).encode())
            )
            client.conn.send(packet)
            time.sleep(0.05)
            client.conn.send(packet)
            try:
                client.anim_controller.last_image_pkt = packet
            except Exception:  # noqa: BLE001
                pass
        except Exception as e:  # noqa: BLE001
            log.warning("Could not display face text %r: %s", text, e)
            return False
        with self._lock:
            self._face_pkt = packet
            self._face_sent_at = time.time()
            self._face_expression = "custom"
        return True

    @property
    def face_expression(self) -> str:
        with self._lock:
            return self._face_expression

    # ------------------------------------------------------------------
    # Camera
    # ------------------------------------------------------------------

    def set_camera(self, enabled: bool) -> None:
        client = self._get_client()
        if enabled:
            resolution = self._camera_resolution()
            pkt = pycozmo.protocol_encoder.EnableCamera(
                image_send_mode=pycozmo.protocol_encoder.ImageSendMode.Stream,
                image_resolution=resolution,
            )
            client.conn.send(pkt)
            client.conn.send(pycozmo.protocol_encoder.EnableColorImages(enable=False))
        else:
            client.enable_camera(enable=False)
        with self._lock:
            self._camera_enabled = bool(enabled)
            if not enabled:
                self._latest_frame = None
                self._latest_frame_ts = 0.0

    def latest_frame_ts(self) -> float:
        """Timestamp of the newest cached camera frame (0.0 if none yet)."""
        with self._lock:
            return self._latest_frame_ts

    def latest_jpeg_since(
        self, since_ts: float, timeout: float = 3.0, quality: int = 70
    ) -> Optional[bytes]:
        """Return a JPEG whose frame arrived after ``since_ts``.

        Polls until a fresh frame lands. Falls back to whatever frame is
        cached after ~1.2 s so callers never hang when the camera stream is
        slow or the fallback ``_latest_image`` path has no timestamps.
        """
        deadline = time.time() + timeout
        fallback_at = time.time() + min(1.2, timeout)
        while time.time() < deadline:
            if self.latest_frame_ts() > since_ts:
                data = self.latest_jpeg(quality)
                if data:
                    return data
            if time.time() >= fallback_at:
                data = self.latest_jpeg(quality)
                if data:
                    return data
            time.sleep(0.08)
        return self.latest_jpeg(quality)

    def latest_jpeg(self, quality: int = 60) -> Optional[bytes]:
        """Return the latest camera frame as JPEG bytes, or None."""
        try:
            with self._lock:
                client = self._client
                img = self._latest_frame
            if img is None and client is not None:
                img = getattr(client, "_latest_image", None)
            if img is None:
                return None
            if hasattr(img, "raw_image"):  # older wrappers exposed a frame object
                img = img.raw_image
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=quality)
            return buf.getvalue()
        except Exception:  # noqa: BLE001
            return None

    def save_photo(self, path) -> Optional[bytes]:
        """Save the latest frame to disk; returns JPEG bytes or None."""
        data = self.latest_jpeg(quality=85)
        if data is None:
            return None
        try:
            with open(path, "wb") as fh:
                fh.write(data)
        except OSError as e:
            log.warning("Could not save photo: %s", e)
        return data

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------

    def battery_voltage(self) -> Optional[float]:
        try:
            with self._lock:
                client = self._client
            if client is None:
                return None
            voltage = getattr(client, "battery_voltage", None)
            return round(float(voltage), 2) if voltage else None
        except Exception:  # noqa: BLE001
            return None

    def firmware_info(self) -> dict:
        """Firmware/serial details reported by the robot, if any."""
        with self._lock:
            client = self._client
        if client is None:
            return {}
        sig = getattr(client, "robot_fw_sig", None) or {}
        return {
            "version": sig.get("version"),
            "build": sig.get("build"),
            "serial": getattr(client, "serial_number", None),
        }

    def battery_percent(self) -> Optional[int]:
        """Rough LiPo percentage from the reported voltage (3.4-4.2 V)."""
        voltage = self.battery_voltage()
        if not voltage:
            return None
        span = BATTERY_FULL_V - BATTERY_EMPTY_V
        pct = (voltage - BATTERY_EMPTY_V) / span * 100.0
        return int(max(0, min(100, round(pct))))

    def configure_tts(self, voice: Optional[str] = None, preset: Optional[str] = None) -> None:
        """Change the TTS voice/character. Empty voice means automatic."""
        if voice is not None:
            self.tts_voice = voice or None
        if preset is not None:
            from .tts import PRESETS

            if preset in PRESETS:
                self.tts_preset = preset

    def _lift_position(self) -> Tuple[float, float]:
        """Return (ratio 0..1, height_mm), tolerating firmware unit quirks.

        Some builds (e.g. firmware 2458) report the lift *angle in radians*
        under the `lift_height_mm` field. Values in [-0.7, 1.3] are treated as
        radians, which covers the physical range (≈ -0.20 .. +0.79 rad).
        """
        with self._lock:
            raw = self._lift_raw
            client = self._client
        lo, hi = _lift_range()
        if raw is not None:
            if -0.7 <= raw <= 1.3:
                try:
                    lift = pycozmo.robot.LiftPosition(
                        angle=pycozmo.util.Angle(radians=raw)
                    )
                    return self._clamp(lift.ratio, 0.0, 1.0), round(lift.height.mm, 1)
                except Exception:  # noqa: BLE001
                    pass
            return self._clamp((raw - lo) / (hi - lo), 0.0, 1.0), round(raw, 1)
        if client is not None:
            try:
                lift = client.lift_position
                ratio = self._clamp(lift.ratio, 0.0, 1.0)
                return ratio, round(lift.height.mm, 1)
            except Exception:  # noqa: BLE001
                pass
        return 0.0, lo

    def telemetry(self) -> dict:
        """Live pose/status snapshot for the UI (safe to call anytime)."""
        with self._lock:
            client = self._client
            lift_raw = self._lift_raw
        if client is None:
            return {}
        try:
            flags = pycozmo.robot.RobotStatusFlag
            status = int(getattr(client, "robot_status", 0) or 0)
            orientation = getattr(client, "robot_orientation", None)
            orientation_name = getattr(orientation, "name", "") if orientation else ""
            lift_ratio, lift_mm = self._lift_position()
            return {
                "pose": self._current_pose(client),
                "head_deg": round(client.head_angle.degrees, 1),
                "lift": round(lift_ratio, 2),
                "lift_mm": lift_mm,
                "lift_raw": lift_raw,
                "on_charger": bool(status & flags.IS_ON_CHARGER),
                "charging": bool(status & flags.IS_CHARGING),
                "picked_up": bool(status & flags.IS_PICKED_UP),
                "carrying_block": bool(status & flags.IS_CARRYING_BLOCK),
                "falling": bool(status & flags.IS_FALLING),
                "cliff": bool(status & flags.CLIFF_DETECTED),
                "moving": bool(status & flags.IS_MOVING),
                "orientation": orientation_name,
            }
        except Exception:  # noqa: BLE001
            return {}
