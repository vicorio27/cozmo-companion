"""Software twin (SimRobot) tests: hardware model + app in --sim mode."""
import asyncio
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import wave
from pathlib import Path
from unittest import mock

# Tests run the twin with silent fast timings; audible playback is covered
# explicitly below with mocked synthesis/playback so CI never emits sound.
os.environ.setdefault("COZMO_SIM_AUDIO", "0")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion.config import Config  # noqa: E402
from companion.robot import Robot  # noqa: E402
from companion.server import create_app  # noqa: E402
from companion.sim_robot import SimRobot  # noqa: E402


class TestSimRobotHardwareModel(unittest.TestCase):
    def setUp(self):
        self.robot = SimRobot()
        self.events = []
        self.robot.on_event = lambda name, value: self.events.append((name, value))

    def tearDown(self):
        self.robot.shutdown()

    def test_auto_connected_on_charger_telemetry(self):
        self.assertTrue(self.robot.connected)
        self.assertTrue(self.robot.link_ok)
        self.assertTrue(self.robot.available)
        self.assertLess(self.robot.heartbeat_age(), 1.0)
        tel = self.robot.telemetry()
        self.assertTrue(tel["on_charger"])
        self.assertTrue(tel["charging"])
        self.assertEqual(tel["orientation"], "ON_THREADS")
        self.assertEqual(tel["pose"]["origin_id"], 1)
        self.assertTrue(tel["pose"]["fresh"])
        self.assertEqual(self.robot.battery_voltage(), 4.02)
        self.assertEqual(self.robot.animation_count, len(self.robot.animation_names))
        self.assertTrue(self.robot.animations_loaded)

    def test_drive_turn_off_and_back_onto_charger(self):
        self.robot.drive(100.0, 100.0, 0.4)
        tel = self.robot.telemetry()
        self.assertFalse(tel["on_charger"])
        self.assertFalse(tel["charging"])
        self.assertGreater(tel["pose"]["x"], 25)
        self.assertIn(("on_charger", False), self.events)
        # Turn in place (130 deg/s -> ~1s for 130°, keep small).
        x0 = tel["pose"]["x"]
        self.robot.turn(45.0)
        tel2 = self.robot.telemetry()
        self.assertAlmostEqual(tel2["pose"]["x"], x0, delta=2.0)
        self.assertGreater(abs(tel2["pose"]["angle_deg"]), 10.0)
        # Drive off and stage + reverse docking from known pose.
        self.robot.sim_command({"cmd": "reset"})
        self.robot.sim_command({"cmd": "pose", "x": 150.0, "y": 0.0, "angle_deg": 0.0})
        self.robot.sim_command({"cmd": "take_off_charger"})
        self.assertTrue(self.robot.dock_reverse())
        self.assertTrue(self.robot.telemetry()["on_charger"])

    def test_go_to_pose_and_home_flow(self):
        self.robot.drive(80.0, 80.0, 0.3)
        with self.assertRaises(ValueError):
            self.robot.go_to_pose(2000.0, 0.0)
        self.assertTrue(self.robot.go_to_pose(120.0, 40.0, 30.0))
        pose = self.robot.telemetry()["pose"]
        self.assertAlmostEqual(pose["x"], 120.0, places=1)
        self.assertAlmostEqual(pose["y"], 40.0, places=1)
        self.assertAlmostEqual(pose["angle_deg"], 30.0, places=1)
        with self.assertRaises(RuntimeError):
            self.robot.disconnect()
            time.sleep(0.1)
            self.robot.go_to_pose(0.0, 0.0)

    def test_camera_toggle_frames_and_photo(self):
        self.assertFalse(self.robot.camera_enabled)
        self.assertIsNone(self.robot.latest_jpeg())
        self.robot.set_camera(True)
        self.assertTrue(self.robot.camera_enabled)
        jpeg = self.robot.latest_jpeg(70)
        self.assertIsNotNone(jpeg)
        self.assertTrue(jpeg.startswith(b"\xff\xd8"))
        ts = self.robot.latest_frame_ts()
        self.assertGreater(ts, 0)
        jpeg2 = self.robot.latest_jpeg_since(ts, timeout=1.5, quality=70)
        self.assertIsNotNone(jpeg2)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "shot.jpg"
            saved = self.robot.save_photo(path)
            self.assertIsNotNone(saved)
            self.assertTrue(path.is_file())
        self.robot.set_camera(False)
        self.assertFalse(self.robot.camera_enabled)
        self.assertIsNone(self.robot.latest_jpeg())
        self.assertEqual(self.robot.latest_frame_ts(), 0.0)

    def test_actuators_face_lights_speech_and_anim(self):
        self.robot.move_head(0.9)
        self.robot.move_lift(0.2)
        tel = self.robot.telemetry()
        self.assertGreater(tel["head_deg"], 20)
        self.assertLess(tel["lift"], 0.3)
        self.assertTrue(self.robot.set_face("happy"))
        self.assertFalse(self.robot.set_face("not-a-face"))
        self.assertEqual(self.robot.face_expression, "happy")
        self.assertTrue(self.robot.set_face("auto"))
        self.assertEqual(self.robot.face_expression, "auto")
        self.assertTrue(self.robot.set_face_text("HOLA"))
        self.assertEqual(self.robot.face_expression, "custom")
        self.assertEqual(self.robot.face_text, "HOLA")
        self.assertFalse(self.robot.set_face_text("   "))
        self.assertTrue(self.robot.set_face("happy"))
        self.assertEqual(self.robot.face_text, "")
        self.assertTrue(self.robot.play_anim("anim_pounce_success_01"))
        self.robot.set_lights((10, 20, 30))
        self.robot.lights_off()
        self.assertTrue(self.robot.say("Hola. ¿Qué tal?"))
        self.assertTrue(self.robot.last_spoken.startswith("Hola"))
        self.assertFalse(self.robot.is_speaking)
        self.robot.dance()
        self.robot.look_around()

    def test_sim_commands_events_and_syringes(self):
        self.events.clear()
        res = self.robot.sim_command({"cmd": "pickup", "value": True})
        self.assertTrue(res["ok"])
        self.assertTrue(self.robot.telemetry()["picked_up"])
        self.assertIn(("picked_up", True), self.events)
        self.robot.sim_command({"cmd": "pickup", "value": False})
        self.robot.sim_command({"cmd": "pet"})
        self.assertIn("petted", [e[0] for e in self.events])
        self.robot.sim_command({"cmd": "cliff", "value": True})
        self.assertTrue(self.robot.telemetry()["cliff"])
        self.robot.sim_command({"cmd": "cliff", "value": False})
        self.robot.sim_command({"cmd": "battery", "pct": 15})
        self.assertLess(self.robot.battery_voltage(), 3.6)
        self.robot.sim_command({"cmd": "place_on_charger"})
        self.assertTrue(self.robot.telemetry()["on_charger"])
        self.robot.sim_command({"cmd": "cube", "value": True})
        self.assertTrue(self.robot.cube_fresh())
        self.assertTrue(self.robot.cube_info()["seen"])
        self.assertTrue(self.robot.find_cube())
        self.assertEqual(self.robot.cube_routine("line"), "lined")
        self.assertEqual(self.robot.connect_cube(), 1)
        self.assertTrue(self.robot.set_cube_lights("cyan"))
        self.robot.sim_command({"cmd": "cube", "value": False})
        self.assertFalse(self.robot.cube_fresh())
        bad = self.robot.sim_command({"cmd": "nope"})
        self.assertFalse(bad["ok"])

    def test_disconnect_and_reconnect(self):
        done = []
        self.robot.disconnect()
        deadline = time.time() + 2
        while time.time() < deadline and self.robot.connected:
            time.sleep(0.02)
        self.assertFalse(self.robot.connected)
        self.assertIsNone(self.robot.battery_voltage())
        self.robot.connect(on_done=lambda ok, msg: done.append((ok, msg)))
        deadline = time.time() + 2
        while time.time() < deadline and not self.robot.connected:
            time.sleep(0.02)
        self.assertTrue(self.robot.connected)
        self.assertTrue(done and done[0][0])


class TestSimRobotAudio(unittest.TestCase):
    @staticmethod
    def _make_wav(path: Path, seconds: float = 0.3) -> None:
        rate = 22050
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(b"\x00\x00" * int(rate * seconds))

    def test_audio_disabled_uses_fast_silent_timings(self):
        from companion import tts

        with mock.patch.object(tts, "synthesize") as synth:
            robot = SimRobot()
            try:
                self.assertFalse(robot.sim_audio)
                self.assertEqual(robot.sim_audio_backend, "off")
                started = time.monotonic()
                self.assertTrue(robot.say("Hola. ¿Qué tal?"))
                self.assertLess(time.monotonic() - started, 2.0)
                synth.assert_not_called()
                self.assertFalse(robot.is_speaking)
            finally:
                robot.shutdown()

    def test_twin_synthesizes_and_plays_audible_tts(self):
        from companion import tts

        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "line.wav"
            self._make_wav(wav, 0.30)
            calls = []
            speaking_during = []

            def fake_play(path, cancel_event=None, duration=None):
                calls.append((str(path), duration))
                speaking_during.append(robot.is_speaking)
                if cancel_event is not None:
                    return not cancel_event.wait(duration or 0.3)
                time.sleep(duration or 0.3)
                return True

            with mock.patch.dict(os.environ, {"COZMO_SIM_AUDIO": "1"}), \
                    mock.patch.object(tts, "synthesize", return_value=wav) as synth, \
                    mock.patch.object(tts, "audio_output_available", return_value=True), \
                    mock.patch.object(tts, "tts_available", return_value=True), \
                    mock.patch.object(tts, "play_wav", side_effect=fake_play):
                robot = SimRobot()
                try:
                    self.assertTrue(robot.sim_audio)
                    self.assertTrue(robot.say("Hola, soy Cozmo."))
                    synth.assert_called_once()
                    self.assertEqual(len(calls), 1)
                    self.assertEqual(calls[0][0], str(wav))
                    self.assertAlmostEqual(calls[0][1], 0.30, places=2)
                    self.assertTrue(speaking_during[0])
                    self.assertEqual(robot._audio_plays, 1)
                    self.assertEqual(robot._last_audio_file, str(wav))
                    self.assertFalse(robot.is_speaking)
                finally:
                    robot.shutdown()

    def test_twin_stop_speaking_cancels_audio_immediately(self):
        from companion import tts

        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "line.wav"
            self._make_wav(wav, 4.0)
            entered = threading.Event()

            def fake_play(path, cancel_event=None, duration=None):
                entered.set()
                return not (cancel_event.wait(5.0) if cancel_event else False)

            with mock.patch.dict(os.environ, {"COZMO_SIM_AUDIO": "1"}), \
                    mock.patch.object(tts, "synthesize", return_value=wav), \
                    mock.patch.object(tts, "audio_output_available", return_value=True), \
                    mock.patch.object(tts, "tts_available", return_value=True), \
                    mock.patch.object(tts, "play_wav", side_effect=fake_play):
                robot = SimRobot()
                try:
                    result = {}
                    th = threading.Thread(
                        target=lambda: result.setdefault("ok", robot.say("Una frase muy larga."))
                    )
                    th.start()
                    self.assertTrue(entered.wait(2.0))
                    self.assertTrue(robot.is_speaking)
                    robot.stop_speaking()
                    th.join(2.0)
                    self.assertFalse(th.is_alive())
                    self.assertFalse(result["ok"])
                    self.assertFalse(robot.is_speaking)
                finally:
                    robot.shutdown()


class TestSimAnimations(unittest.TestCase):
    def test_clip_sampling(self):
        from companion.sim_animations import sample_face_index, sample_lights, sample_track

        track = [{"t": 0, "d": 100, "v": 10.0}, {"t": 100, "d": 100, "v": 20.0}]
        self.assertAlmostEqual(sample_track(track, 50, 0.0), 5.0, places=2)
        self.assertAlmostEqual(sample_track(track, 150, 0.0), 15.0, places=2)
        self.assertAlmostEqual(sample_track(track, 500, 0.0), 20.0, places=2)
        lights = [{"t": 0, "d": 100, "rgb": [255, 0, 0]}, {"t": 100, "d": 50, "rgb": [0, 0, 0]}]
        self.assertEqual(sample_lights(lights, 50), [255, 0, 0])
        self.assertEqual(sample_lights(lights, 120), [0, 0, 0])
        faces = [{"t": 0, "f": 0}, {"t": 100, "f": 2}]
        self.assertEqual(sample_face_index(faces, 50), 0)
        self.assertEqual(sample_face_index(faces, 150), 2)

    def test_real_animation_library_parses(self):
        from companion import sim_animations as sa

        if not sa.has_animations():
            self.skipTest("pycozmo animation assets are not installed")
        names = sa.available_animations()
        self.assertGreater(len(names), 100)
        self.assertIn("anim_pounce_success_01", names)
        clip = sa.get_clip("anim_pounce_success_01")
        self.assertEqual(clip["source"], "pycozmo")
        self.assertGreater(clip["duration_ms"], 1000)
        self.assertTrue(clip["head"])
        self.assertTrue(clip["lift"])
        self.assertTrue(clip["body"])
        self.assertTrue(clip["face_tracks"])
        self.assertTrue(clip["face_frames"])
        pub = sa.public_clip(clip)
        json.dumps(pub)
        self.assertTrue(pub["face_frames"][0].startswith("data:image/png;base64,"))
        self.assertIsNone(sa.get_clip("definitely_not_a_cozmo_animation"))

    def test_play_anim_updates_twin_pose_head_lift_and_emits_clip(self):
        clip = {
            "name": "anim_test_clip",
            "duration_ms": 220,
            "source": "test",
            "head": [{"t": 0, "d": 100, "v": 40.0}],
            "lift": [{"t": 0, "d": 100, "v": 1.0}],
            "body": [{"t": 0, "d": 150, "speed": 100, "r": "STRAIGHT"}],
            "lights": [{"t": 0, "d": 150, "rgb": [255, 0, 0]}],
            "face_tracks": [],
            "face_frames": [],
            "audio_events": [],
        }
        events = []
        with mock.patch("companion.sim_animations.get_clip", return_value=clip):
            robot = SimRobot()
            robot.on_event = lambda name, value: events.append((name, value))
            try:
                robot.sim_command({"cmd": "take_off_charger"})
                events.clear()
                started = time.monotonic()
                self.assertTrue(robot.play_anim("anim_test_clip"))
                self.assertGreaterEqual(time.monotonic() - started, 0.18)
                names = [e[0] for e in events]
                self.assertIn("sim_anim", names)
                self.assertIn("sim_anim_end", names)
                anim_payload = next(v for n, v in events if n == "sim_anim")
                self.assertEqual(anim_payload["name"], "anim_test_clip")
                self.assertEqual(anim_payload["clip"]["head"][0]["v"], 40.0)
                tel = robot.telemetry()
                self.assertAlmostEqual(tel["head_deg"], 40.0, delta=1.0)
                self.assertGreaterEqual(tel["lift"], 0.99)
                self.assertGreater(tel["pose"]["x"], 0.5)
                self.assertFalse(robot._anim_active)
                # Animation lights are restored after the clip ends.
                self.assertEqual(robot.lights_rgb, (0, 255, 0))
            finally:
                robot.shutdown()


class TestServerSimMode(unittest.TestCase):
    def _config(self, tmp: Path) -> Config:
        (tmp / "photos").mkdir(exist_ok=True)
        (tmp / "recordings").mkdir(exist_ok=True)
        config = Config()
        config.photos_dir = tmp / "photos"
        config.recordings_dir = tmp / "recordings"
        config.data_dir = tmp / "data"
        config.vosk_model = None
        config.ollama_url = ""
        config.sim_mode = True
        return config

    def test_hub_uses_sim_robot_and_handles_sim_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                self.assertIsInstance(hub.robot, SimRobot)
                status = hub.status()
                self.assertTrue(status["sim_mode"])
                self.assertTrue(status["connected"])
                self.assertTrue(status["robot_link_ok"])
                self.assertIn("sim_audio", status)
                self.assertIn("sim_audio_backend", status)
                self.assertEqual(status["telemetry"]["orientation"], "ON_THREADS")

                async def run():
                    hub.loop = asyncio.get_running_loop()
                    await hub.dispatch({"action": "sim", "cmd": "pickup", "value": True}, None)
                    await asyncio.sleep(0.1)

                asyncio.run(run())
                self.assertTrue(hub.robot.telemetry()["picked_up"])
                # Camera via the normal websocket action works on the twin.
                async def cam():
                    hub.loop = asyncio.get_running_loop()
                    await hub.dispatch({"action": "camera", "enabled": True}, None)
                asyncio.run(cam())
                self.assertTrue(hub.robot.camera_enabled)
                jpeg = hub.robot.latest_jpeg()
                self.assertIsNotNone(jpeg)
            finally:
                hub.memory.close()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_sim_mode_defaults_and_env(self):
        with mock.patch.dict(os.environ, {"COZMO_SIM": "1"}):
            self.assertTrue(Config().sim_mode)
        with mock.patch.dict(os.environ, {"COZMO_SIM": "0"}):
            self.assertFalse(Config().sim_mode)

    def test_dev_page_route(self):
        from fastapi.testclient import TestClient
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "photos").mkdir()
            (root / "recordings").mkdir()
            config = Config()
            config.photos_dir = root / "photos"
            config.recordings_dir = root / "recordings"
            config.data_dir = root / "data"
            config.vosk_model = None
            config.ollama_url = ""
            app = create_app(config)
            hub = app.state.hub
            try:
                client = TestClient(app)
                resp = client.get("/dev")
                self.assertEqual(resp.status_code, 200)
                self.assertIn("dev.js", resp.text)
                self.assertIn("dev-use-sim", resp.text)
                html = client.get("/").text
                self.assertIn("btn-dev-page", html)
                self.assertIn("voz audible por los altavoces del PC", html)
                self.assertIn('id="sim-face-img"', html)
                self.assertIn('id="sim-face-gallery"', html)
                self.assertIn('id="sim-avatar-svg"', html)
                self.assertIn('id="sim-avatar-arms"', html)
                self.assertIn('id="sim-avatar-head"', html)
                self.assertIn('id="sim-avatar-3d"', html)
                self.assertIn('type="importmap"', html)
                self.assertIn('twin3d.js', html)
                js = client.get("/static/app.js").text
                self.assertIn("sim_audio_on", js)
                self.assertIn("sim_audio_off", js)
                self.assertIn("s.sim_audio", js)
                self.assertIn("function renderSimFace", js)
                self.assertIn("function renderSimAvatar", js)
                self.assertIn("CozmoTwin3D", js)
                self.assertIn("__cozmoTwin3DState", js)
                js3d = client.get("/static/twin3d.js").text
                self.assertIn("GLTFLoader", js3d)
                self.assertIn("cozmo_twin.glb", js3d)
                self.assertIn("OrbitControls", js3d)
                self.assertIn("window.CozmoTwin3D", js3d)
                self.assertEqual(client.get("/static/vendor/three.module.min.js").status_code, 200)
                glb = client.get("/static/assets/cozmo_twin.glb")
                self.assertEqual(glb.status_code, 200)
                self.assertTrue(glb.content.startswith(b"glTF"))
                self.assertGreater(len(glb.content), 10000)
            finally:
                hub.memory.close()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_face_png_endpoint_and_oled_state(self):
        from fastapi.testclient import TestClient
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(self._config(Path(tmp)))
            hub = app.state.hub
            try:
                client = TestClient(app)
                face_png = client.get("/api/face/happy.png")
                self.assertEqual(face_png.status_code, 200)
                self.assertEqual(face_png.headers.get("content-type"), "image/png")
                self.assertTrue(face_png.content.startswith(b"\x89PNG"))
                self.assertEqual(client.get("/api/face/nope.png").status_code, 404)
                hub.robot.set_face("love")
                self.assertEqual(hub.status()["face_shown"], "love")
                hub.robot.set_face_text("ALEJO")
                self.assertEqual(hub.status()["face_shown"], "custom")
                self.assertEqual(hub.status()["face_text"], "ALEJO")
                custom_png = client.get("/api/face/custom.png")
                self.assertEqual(custom_png.status_code, 200)
                self.assertEqual(custom_png.headers.get("cache-control"), "no-store")
                self.assertNotEqual(custom_png.content, face_png.content)
                # Animation SFX endpoint serves decoded PCM WAV when assets exist.
                from companion import sim_audio

                if sim_audio.available():
                    with tempfile.TemporaryDirectory() as cache_tmp:
                        sim_audio.set_cache_dir(Path(cache_tmp))
                        try:
                            wav = client.get("/api/sim/audio/75505944.wav")
                            self.assertEqual(wav.status_code, 200)
                            self.assertEqual(wav.headers.get("content-type"), "audio/wav")
                            self.assertTrue(wav.content.startswith(b"RIFF"))
                            self.assertEqual(client.get("/api/sim/audio/1.wav").status_code, 404)
                        finally:
                            sim_audio.set_cache_dir(None)
            finally:
                hub.memory.close()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_dev_mode_switch_between_twin_and_hardware(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "photos").mkdir()
            (root / "recordings").mkdir()
            config = Config()
            config.photos_dir = root / "photos"
            config.recordings_dir = root / "recordings"
            config.data_dir = root / "data"
            config.vosk_model = None
            config.ollama_url = ""
            hub = create_app(config).state.hub
            try:
                self.assertIsInstance(hub.robot, Robot)
                self.assertFalse(hub.status()["sim_mode"])

                async def run(mode):
                    hub.loop = asyncio.get_running_loop()
                    await hub.dispatch({"action": "dev_mode", "mode": mode}, None)

                asyncio.run(run("sim"))
                self.assertIsInstance(hub.robot, SimRobot)
                self.assertTrue(hub.status()["sim_mode"])
                self.assertTrue(hub.robot.connected)
                self.assertIs(hub.pet._robot, hub.robot)
                # Twin controls work through the normal sim action.
                asyncio.run(run("hardware"))
                self.assertIsInstance(hub.robot, Robot)
                self.assertFalse(hub.status()["sim_mode"])
                self.assertIs(hub.pet._robot, hub.robot)
            finally:
                hub.memory.close()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_lifecycle_sim_server(self):
        from fastapi.testclient import TestClient
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "photos").mkdir()
            (root / "recordings").mkdir()
            config = Config()
            config.photos_dir = root / "photos"
            config.recordings_dir = root / "recordings"
            config.data_dir = root / "data"
            config.vosk_model = None
            config.ollama_url = ""
            config.sim_mode = True
            app = create_app(config)
            hub = app.state.hub
            try:
                with TestClient(app) as client:
                    self.assertEqual(client.get("/api/health").status_code, 200)
                    self.assertIsInstance(hub.robot, SimRobot)
                    self.assertTrue(hub.robot.connected)
                    self.assertTrue(hub.status()["twin_session"])
                    self.assertTrue(hub._twin_session_active)
                # Unaccepted twin session is discarded on shutdown.
                self.assertFalse(hub._twin_db_path.exists())
            finally:
                hub.memory.close()
                hub.pet.stop()
                hub.robot.shutdown()


class TestTwinSessionTransactions(unittest.TestCase):
    def _config(self, tmp: Path) -> Config:
        (tmp / "photos").mkdir(exist_ok=True)
        (tmp / "recordings").mkdir(exist_ok=True)
        config = Config()
        config.photos_dir = tmp / "photos"
        config.recordings_dir = tmp / "recordings"
        config.data_dir = tmp / "data"
        config.vosk_model = None
        config.ollama_url = ""
        return config

    def test_start_isolated_and_discard_leaves_robot_untouched(self):
        from companion import settings as settings_mod
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub.memory.add("user", "recuerdo canonico")
                hub.memory.add_fact("dato canonico")
                main_mem = hub.memory

                async def run(cmd):
                    hub.loop = asyncio.get_running_loop()
                    await hub.dispatch({"action": "twin_session", "cmd": cmd}, None)

                asyncio.run(run("start"))
                self.assertIsInstance(hub.robot, SimRobot)
                self.assertTrue(hub._twin_session_active)
                self.assertIs(hub.memory, hub._twin_memory)
                self.assertTrue(hub._twin_db_path.exists())
                hub.memory.add("user", "secreto solo del twin")
                hub.memory.add_fact("dato solo del twin")
                hub._update_settings({"pet_narrate": False})
                self.assertFalse(hub.pet.narrate)
                # Canonical memory and settings file untouched.
                self.assertFalse(any("secreto solo del twin" in e["text"] for e in main_mem.recent(50)))
                self.assertTrue(settings_mod.load_settings(root / "data")["pet_narrate"])

                asyncio.run(run("discard"))
                self.assertIsInstance(hub.robot, Robot)
                self.assertFalse(hub._twin_session_active)
                self.assertIs(hub.memory, hub._main_memory)
                self.assertFalse(hub._twin_db_path.exists())
                self.assertTrue(hub.pet.narrate)
                self.assertTrue(settings_mod.load_settings(root / "data")["pet_narrate"])
                self.assertFalse(any("secreto solo del twin" in e["text"] for e in hub.memory.recent(80)))
                facts = [f["text"] for f in hub.memory.facts()]
                self.assertIn("dato canonico", facts)
                self.assertNotIn("dato solo del twin", facts)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_accept_merges_into_rag_settings_and_notifies_hardware(self):
        from companion import settings as settings_mod
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub.memory.add("user", "recuerdo canonico")
                hub.memory.add_fact("dato canonico")

                async def run(cmd):
                    hub.loop = asyncio.get_running_loop()
                    await hub.dispatch({"action": "twin_session", "cmd": cmd}, None)

                asyncio.run(run("start"))
                hub.memory.add("user", "secreto aceptado del twin")
                hub.memory.add_fact("dato aceptado del twin")
                hub._update_settings({"pet_narrate": False})

                asyncio.run(run("accept"))
                self.assertTrue(hub._twin_accepted)
                self.assertFalse(hub._twin_session_active)
                self.assertIs(hub.memory, hub._main_memory)
                self.assertFalse(hub._twin_db_path.exists())
                texts = [e["text"] for e in hub.memory.recent(80)]
                self.assertIn("recuerdo canonico", texts)
                self.assertIn("secreto aceptado del twin", texts)
                facts = [f["text"] for f in hub.memory.facts()]
                self.assertIn("dato aceptado del twin", facts)
                self.assertFalse(settings_mod.load_settings(root / "data")["pet_narrate"])
                self.assertGreaterEqual(hub.memory.rag_counts()["fact"], 2)
                self.assertTrue(hub._twin_notice_flag.exists())

                # Switching to hardware keeps accepted data and pending notice.
                hub._switch_robot_mode  # bound method exists
                asyncio.run(hub._switch_robot_mode("hardware"))
                self.assertIsInstance(hub.robot, Robot)
                self.assertFalse(hub._twin_session_active)
                self.assertTrue(hub._twin_notice_flag.exists())

                async def notice():
                    hub.loop = asyncio.get_running_loop()
                    return await hub._maybe_twin_soul_notice()

                self.assertTrue(asyncio.run(notice()))
                self.assertFalse(hub._twin_notice_flag.exists())
                self.assertFalse(asyncio.run(notice()))
                cozmo_msgs = hub.memory.recent(20, kinds=("cozmo",))
                self.assertTrue(cozmo_msgs)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_dev_html_has_session_controls_and_auto_start(self):
        from fastapi.testclient import TestClient
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "photos").mkdir()
            (root / "recordings").mkdir()
            config = self._config(root)
            app = create_app(config)
            hub = app.state.hub
            try:
                client = TestClient(app)
                html = client.get("/dev").text
                self.assertIn("dev-accept-session", html)
                self.assertIn("dev-discard-session", html)
                js = client.get("/static/dev.js").text
                self.assertIn('action: "twin_session", cmd: "start"', js)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()


if __name__ == "__main__":
    unittest.main()
