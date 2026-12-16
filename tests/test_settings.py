"""Persisted robot setup/modes tests (settings.json + Hub wiring)."""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion import settings as settings_mod  # noqa: E402
from companion.config import Config  # noqa: E402
from companion.pet_mode import PetMode  # noqa: E402
from companion.server import create_app  # noqa: E402


class TestSettingsModule(unittest.TestCase):
    def test_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = settings_mod.load_settings(tmp)
            self.assertEqual(data["conv_mode"], "button")
            self.assertFalse(data["wake_mode"])
            self.assertFalse(data["pet_enabled"])
            self.assertTrue(data["pet_narrate"])
            self.assertTrue(data["search_enabled"])
            self.assertTrue(data["cubes_enabled"])
            self.assertIsNone(data["lang"])
            self.assertIsNone(data["personality"])

    def test_sanitize_rejects_junk(self):
        clean = settings_mod.sanitize({
            "lang": "fr",
            "conv_mode": "nope",
            "conv_pause": 99,
            "pet_narrate": 0,
            "tts_voice": "  ",
            "unknown": "ignored",
        })
        self.assertIsNone(clean["lang"])
        self.assertEqual(clean["conv_mode"], "button")
        self.assertEqual(clean["conv_pause"], 5.0)
        self.assertFalse(clean["pet_narrate"])
        self.assertIsNone(clean["tts_voice"])
        self.assertNotIn("unknown", clean)

    def test_save_load_roundtrip_and_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = settings_mod.save_settings(tmp, {
                "lang": "en",
                "conv_mode": "keyword",
                "conv_pause": 2.0,
                "wake_mode": True,
                "pet_enabled": True,
                "pet_narrate": False,
                "personality": "pirate",
                "llm_model": "lfm2",
                "tts_voice": "Voice A",
                "tts_preset": "deep",
                "search_enabled": False,
                "cubes_enabled": False,
            })
            self.assertEqual(saved["conv_mode"], "keyword")
            on_disk = json.loads(
                (Path(tmp) / "settings.json").read_text(encoding="utf-8")
            )
            self.assertEqual(on_disk["lang"], "en")
            self.assertTrue(on_disk["wake_mode"])
            # Partial update keeps previous values.
            saved2 = settings_mod.save_settings(tmp, {"conv_mode": "free"})
            self.assertEqual(saved2["conv_mode"], "free")
            self.assertEqual(saved2["personality"], "pirate")
            self.assertFalse(saved2["cubes_enabled"])

    def test_corrupt_file_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "settings.json").write_text("{broken", encoding="utf-8")
            data = settings_mod.load_settings(tmp)
            self.assertEqual(data["conv_mode"], "button")


class TestHubPersistedSetup(unittest.TestCase):
    def _config(self, tmp: Path) -> Config:
        (tmp / "photos").mkdir(exist_ok=True)
        (tmp / "recordings").mkdir(exist_ok=True)
        config = Config()
        config.photos_dir = tmp / "photos"
        config.recordings_dir = tmp / "recordings"
        config.data_dir = tmp / "data"
        config.vosk_model = None
        return config

    def test_saved_defaults_are_applied_at_startup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings_mod.save_settings(root / "data", {
                "lang": "en",
                "conv_mode": "keyword",
                "conv_pause": 2.0,
                "narrate": False,
                "personality": "pirate",
                "llm_model": "lfm2-test",
                "tts_voice": "TestVoice",
                "tts_preset": "deep",
                "pet_narrate": False,
                "pet_playful": False,
                "pet_cubes": False,
                "search_enabled": False,
                "cubes_enabled": False,
            })
            hub = create_app(self._config(root)).state.hub
            try:
                self.assertEqual(hub.lang, "en")
                self.assertEqual(hub.llm.personality, "pirate")
                self.assertEqual(hub.llm.model, "lfm2-test")
                self.assertEqual(hub.robot.tts_voice, "TestVoice")
                self.assertEqual(hub.robot.tts_preset, "deep")
                self.assertFalse(hub._narrate)
                self.assertEqual(hub.conv_mode, "keyword")
                self.assertEqual(hub.conv_pause, 2.0)
                self.assertFalse(hub.pet.narrate)
                self.assertFalse(hub.pet.playful)
                self.assertFalse(hub.pet.play_cubes)
                self.assertFalse(hub.settings["search_enabled"])
                self.assertFalse(hub.settings["cubes_enabled"])
                status = hub.status()
                self.assertIn("settings", status)
                self.assertFalse(status["settings"]["search_enabled"])
            finally:
                hub.memory.close()
                hub.pet.stop()

    def test_update_settings_persists_and_applies_pet_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub._update_settings({
                    "pet_narrate": False,
                    "pet_playful": False,
                    "pet_cubes": False,
                    "search_enabled": False,
                    "cubes_enabled": False,
                    "bogus": 1,
                })
                self.assertFalse(hub.pet.narrate)
                self.assertFalse(hub.pet.playful)
                self.assertFalse(hub.pet.play_cubes)
                stored = settings_mod.load_settings(root / "data")
                self.assertFalse(stored["search_enabled"])
                self.assertFalse(stored["pet_narrate"])
                self.assertFalse(stored["cubes_enabled"])
                # Enabling cubes without pet_cubes still keeps pet cube play off.
                hub._update_settings({"cubes_enabled": True})
                self.assertFalse(hub.pet.play_cubes)
                hub._update_settings({"pet_cubes": True})
                self.assertTrue(hub.pet.play_cubes)
            finally:
                hub.memory.close()
                hub.pet.stop()

    def test_conv_mode_and_pet_toggles_persist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub._set_conv_mode("button", 2.5)
                stored = settings_mod.load_settings(root / "data")
                self.assertEqual(stored["conv_mode"], "button")
                self.assertEqual(stored["conv_pause"], 2.5)
                # No Vosk available: free mode falls back to button.
                hub._stt_available = False
                hub.stt = None
                hub._set_conv_mode("free")
                self.assertEqual(hub.conv_mode, "button")
                hub._toggle_pet(True)
                self.assertTrue(hub.pet.running)
                self.assertTrue(settings_mod.load_settings(root / "data")["pet_enabled"])
                hub._toggle_pet(False)
                self.assertFalse(hub.pet.running)
                self.assertFalse(settings_mod.load_settings(root / "data")["pet_enabled"])
            finally:
                hub.memory.close()
                hub.pet.stop()

    def test_language_switch_persists(self):
        import asyncio
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                async def run():
                    hub.loop = asyncio.get_running_loop()
                    await hub._switch_language("en")
                asyncio.run(run())
                self.assertEqual(hub.lang, "en")
                self.assertEqual(settings_mod.load_settings(root / "data")["lang"], "en")
            finally:
                hub.memory.close()
                hub.pet.stop()

    def test_startup_restores_pet_enabled_mode(self):
        from fastapi.testclient import TestClient

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings_mod.save_settings(root / "data", {
                "pet_enabled": True,
                "conv_mode": "button",
                "wake_mode": False,
            })
            app = create_app(self._config(root))
            hub = app.state.hub
            with TestClient(app) as client:
                resp = client.get("/api/health")
                self.assertEqual(resp.status_code, 200)
                self.assertTrue(hub.pet.running)
                self.assertTrue(hub.status()["pet_mode"])
                self.assertTrue(hub.status()["settings"]["pet_enabled"])
            # Shutdown stops the pet thread.
            self.assertFalse(hub.pet.running)


class FakeRobot:
    connected = True
    camera_enabled = True

    def __init__(self):
        self.said = []
        self.cube_routines = []

    def say(self, text):
        self.said.append(text)
        return True

    def telemetry(self):
        return {"orientation": "ON_THREADS", "on_charger": False}

    def cube_fresh(self):
        return True

    def cube_routine(self, kind):
        self.cube_routines.append(kind)

    def submit(self, fn, *args, **kwargs):
        fn(*args, **kwargs)

    def move_head(self, pos):
        pass

    def drive(self, *a):
        pass

    def turn(self, *a):
        pass

    def look_around(self):
        pass

    def dance(self):
        pass

    def set_lights(self, rgb):
        pass

    def lights_off(self):
        pass

    def play_anim(self, name):
        pass

    def move_lift(self, value):
        pass


class FakeEmotions:
    def __init__(self):
        self._emotion = "happy"
        self.last_interaction = time.time() - 999

    def get(self):
        return self._emotion


class TestPetModeOptions(unittest.TestCase):
    def test_pet_narrate_off_disables_scene_hook(self):
        robot = FakeRobot()
        scene = {"objects": [{"name": "chair"}], "faces": 0, "ts": time.time()}
        pet = PetMode(
            robot, FakeEmotions(), lang="es", narrate=False,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
            scene_hook=lambda: scene,
        )
        self.assertFalse(pet.narrate)
        self.assertIsNone(pet._get_scene())
        self.assertEqual(robot.said, [])

    def test_pet_cubes_off_skips_cube_routine(self):
        robot = FakeRobot()
        pet = PetMode(
            robot, FakeEmotions(), lang="es", play_cubes=False,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
        )
        pet._choose_and_run()
        self.assertEqual(robot.cube_routines, [])

    def test_pet_cubes_on_runs_cube_routine(self):
        robot = FakeRobot()
        pet = PetMode(
            robot, FakeEmotions(), lang="es", play_cubes=True,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
        )
        desc = pet._choose_and_run()
        self.assertEqual(len(robot.cube_routines), 1)
        self.assertIn("cubo", desc)


if __name__ == "__main__":
    unittest.main()
