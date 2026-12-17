"""Twin <-> hardware alignment: same house, soul, profile and reactions."""
import asyncio
import os
import sys
import tempfile
import time
import unittest
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("COZMO_SIM_AUDIO", "0")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion.config import Config  # noqa: E402
from companion.house import sanitize_state  # noqa: E402
from companion.robot import Robot  # noqa: E402
from companion.server import create_app  # noqa: E402
from companion.sim_robot import SimRobot  # noqa: E402
from companion.soul import load_soul  # noqa: E402


def make_config(root: Path, sim: bool = False) -> Config:
    (root / "photos").mkdir(parents=True, exist_ok=True)
    (root / "recordings").mkdir(parents=True, exist_ok=True)
    cfg = Config()
    cfg.host = "127.0.0.1"
    cfg.port = 0
    cfg.language = cfg.lang = "es"
    cfg.photos_dir = root / "photos"
    cfg.recordings_dir = root / "recordings"
    cfg.data_dir = root / "data"
    cfg.vosk_model = None
    cfg.ollama_url = "http://127.0.0.1:9"
    cfg.sim_mode = sim
    return cfg


class FakeHardwareRobot(Robot):
    """Physical Robot interface fake (not SimRobot) with recorded reactions."""

    def __init__(self, *, on_charger: bool = False) -> None:
        super().__init__()
        self._connected = True
        self._last_heartbeat_ts = time.time()
        self._heartbeat_count = 1
        self._anims_loaded = True
        self._on_charger = bool(on_charger)
        self._pose = {
            "x": 12.0, "y": 4.0, "angle_deg": 0.0,
            "origin_id": 1, "frame_id": 7, "fresh": True,
        }
        self.faces = []
        self.anims = []
        self.said = []
        self.lights = []
        self.go_to_pose_calls = []

    def telemetry(self):
        return {
            "pose": dict(self._pose),
            "head_deg": 0.0,
            "lift": 0.5,
            "lift_mm": 32.0,
            "lift_raw": 32.0,
            "on_charger": self._on_charger,
            "charging": self._on_charger,
            "picked_up": False,
            "carrying_block": False,
            "falling": False,
            "cliff": False,
            "moving": False,
            "orientation": "ON_THREADS",
        }

    def submit(self, fn, *args, **kwargs):
        fut = Future()
        try:
            fut.set_result(fn(*args, **kwargs))
        except Exception as exc:  # noqa: BLE001
            fut.set_exception(exc)
        return fut

    def set_face(self, expression):
        self.faces.append(expression)
        return True

    def play_anim(self, name):
        self.anims.append(name)
        return True

    def say(self, text):
        self.said.append(text)
        return True

    def configure_tts(self, **kwargs):
        pass

    def set_lights(self, rgb):
        self.lights.append(tuple(rgb))

    def move_head(self, value):
        pass

    def stop_animation_stream(self):
        pass

    def stop(self):
        pass

    def stop_all_motors(self):
        pass

    def drive(self, *args, **kwargs):
        pass

    def go_to_pose(self, x_mm, y_mm, angle_deg=None):
        self.go_to_pose_calls.append((x_mm, y_mm, angle_deg))
        self._on_charger = True
        return True

    def dock_reverse(self, *args, **kwargs):
        self._on_charger = True
        return True

    def battery_voltage(self):
        return 4.0

    def battery_percent(self):
        return 80

    def cube_info(self):
        return {"seen": False, "age_s": None, "carrying": False}

    def shutdown(self):
        self._idle_stop.set()
        try:
            self._exec.shutdown(wait=False)
        except Exception:  # noqa: BLE001
            pass


class FakeAnimClient:
    def __init__(self):
        self.played = []
        self.anim_controller = SimpleNamespace(
            last_image_pkt=None,
            _clear_last_image_pkt=lambda: None,
        )

    def play_anim(self, name):
        self.played.append(name)

    def wait_for(self, _event, timeout=None):
        return None

    def enable_animations(self, on):
        pass


class TestHardwareAlignment(unittest.TestCase):
    def test_hardware_animation_playback_emits_twin_audio_clip(self):
        robot = Robot()
        try:
            client = FakeAnimClient()
            robot._client = client
            robot._connected = True
            robot._anims_loaded = True
            robot._anim_active = True
            events = []
            robot.on_event = lambda name, value: events.append((name, value))
            self.assertTrue(robot.play_anim("anim_pounce_success_01"))
            self.assertEqual(client.played, ["anim_pounce_success_01"])
            names = [e[0] for e in events]
            self.assertEqual(names, ["sim_anim", "sim_anim_end"])
            payload = events[0][1]
            self.assertEqual(payload["name"], "anim_pounce_success_01")
            self.assertEqual(payload["clip"]["name"], "anim_pounce_success_01")
            self.assertGreater(int(payload["clip"].get("duration_ms", 0)), 0)
            self.assertEqual(events[1][1]["name"], "anim_pounce_success_01")
        finally:
            robot.shutdown()

    def test_profile_changes_flag_hardware_and_connect_announces_profile_house(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = create_app(make_config(root, sim=False))
            hub = app.state.hub
            try:
                hub._update_settings({"user_personality": {
                    "style": "gentle", "interest": "music", "banter": "care",
                    "note": "Me relaja la música", "quiz_done": True,
                }})
                stored = load_soul(root / "data")
                self.assertTrue(stored["pending_hardware"])
                self.assertEqual(stored["xp"], 0)
                # Soul growth from the twin + a built house upgrade.
                hub.soul.state["acquired"] = ["cubes"]
                hub.soul.state["traits"]["gamer"] = 1
                hub._save_soul()
                hub.house.state = sanitize_state({"built": ["door"]})
                hub._save_settings(house=hub.house.to_dict())

                sent = []
                orig_broadcast = hub.broadcast

                async def fake_bcast(msg):
                    sent.append(msg)

                hub.broadcast = fake_bcast
                try:
                    self.assertTrue(asyncio.run(hub._sync_twin_soul_hardware()))
                finally:
                    hub.broadcast = orig_broadcast
                line = [m["text"] for m in sent if m.get("type") == "chat"][-1]
                self.assertIn("Power Cubes", line)
                self.assertIn("música", line.lower())
                self.assertIn("Puerta blindada", line)
                self.assertIn("1/8", line)
                self.assertFalse(load_soul(root / "data")["pending_hardware"])
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_hardware_house_interactions_and_builds_react_like_twin(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(make_config(Path(tmp), sim=False))
            hub = app.state.hub
            real_robot = hub.robot
            fake = FakeHardwareRobot(on_charger=True)
            hub.robot = fake
            try:
                self.assertNotIsInstance(fake, SimRobot)
                self.assertFalse(hub.status()["sim_mode"])
                # Successful interaction -> same face + wiggle animation + voice.
                asyncio.run(hub._house_publish(
                    {"ok": True, "target": "door"},
                    "¡Puerta abierta!", "es", speak=True, face="happy", changed=False,
                ))
                self.assertEqual(fake.faces[-1], "happy")
                self.assertIn("anim_pounce_success_01", fake.anims)
                self.assertIn("¡Puerta abierta!", fake.said)
                # Built upgrade -> celebration animation (same as twin).
                asyncio.run(hub._house_publish(
                    {"ok": True, "built": {"id": "door", "name": {"es": "Puerta blindada"}}},
                    "¡Puerta instalada!", "es", speak=False, face="excited", changed=False,
                ))
                self.assertIn("anim_celebrate_01", fake.anims)
                # Forge / self-build lines reach the physical robot too.
                fake.anims.clear()
                asyncio.run(hub._emit_forge_lines(
                    {"lines": ["Me he construido yo solo una puerta."], "built": {"id": "door"}},
                    "es", speak=True,
                ))
                self.assertEqual(fake.faces[-1], "happy")
                self.assertIn("anim_celebrate_01", fake.anims)
                self.assertIn("Me he construido yo solo una puerta.", fake.said)
                # While physical hardware is connected, changes are live: the
                # soul/profile must not stay "pending hardware sync".
                hub._update_settings({"user_personality": {
                    "style": "chaotic", "interest": "tech", "banter": "laugh",
                    "quiz_done": True,
                }})
                self.assertFalse(load_soul(Path(tmp) / "data")["pending_hardware"])
                hub.soul.state["pending_hardware"] = True
                hub._save_soul()
                self.assertFalse(load_soul(Path(tmp) / "data")["pending_hardware"])
            finally:
                hub.robot = real_robot
                try:
                    fake.shutdown()
                except Exception:  # noqa: BLE001
                    pass
                hub._close_memories()
                hub.pet.stop()
                real_robot.shutdown()

    def test_hardware_go_home_uses_marked_pose_instead_of_teleport(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(make_config(Path(tmp), sim=False))
            hub = app.state.hub
            real_robot = hub.robot
            fake = FakeHardwareRobot(on_charger=False)
            hub.robot = fake
            try:
                sent = []
                orig_broadcast = hub.broadcast

                async def fake_bcast(msg):
                    sent.append(msg)

                hub.broadcast = fake_bcast
                try:
                    # No marked home pose -> warning chat, no movement.
                    asyncio.run(hub._handle_house_action({"cmd": "go_home"}, None))
                    line = [m["text"] for m in sent if m.get("type") == "chat"][-1]
                    self.assertIn("marca la pose", line.lower())
                    self.assertEqual(fake.go_to_pose_calls, [])

                    # Marked docked pose -> same chat reply + real navigation.
                    sent.clear()
                    hub._marked_pose = {
                        "x": 0.0, "y": 0.0, "angle_deg": 0.0,
                        "origin_id": 1, "on_charger": True,
                    }
                    asyncio.run(hub._handle_house_action({"cmd": "go_home"}, None))
                    chat = [m["text"] for m in sent if m.get("type") == "chat"]
                    self.assertTrue(any("Vuelvo a casa" in t for t in chat), chat)
                    self.assertEqual(len(fake.go_to_pose_calls), 1)
                    self.assertTrue(fake._on_charger)
                    self.assertTrue(any("Vuelvo a casa" in t for t in fake.said))
                finally:
                    hub.broadcast = orig_broadcast
            finally:
                hub.robot = real_robot
                try:
                    fake.shutdown()
                except Exception:  # noqa: BLE001
                    pass
                hub._close_memories()
                hub.pet.stop()
                real_robot.shutdown()

    def test_house_card_visible_in_hardware_ui(self):
        from fastapi.testclient import TestClient

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(make_config(Path(tmp), sim=False))
            hub = app.state.hub
            try:
                client = TestClient(app)
                js = client.get("/static/app.js").text
                self.assertIn('if (houseCard) houseCard.style.display = "";', js)
                self.assertNotIn('houseCard.style.display = s.sim_mode ? "" : "none"', js)
                self.assertNotIn('if (card && state.sim_mode) card.style.display = "";', js)
                self.assertIn("tanto en el gemelo como con el Cozmo físico", js)
                robot_py = (Path(__file__).resolve().parents[1] / "companion" / "robot.py").read_text(encoding="utf-8")
                self.assertIn('self._emit("sim_anim", {"name": name, "clip": clip_payload})', robot_py)
                self.assertIn('self._emit("sim_anim_end", {"name": name})', robot_py)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()


if __name__ == "__main__":
    unittest.main()
