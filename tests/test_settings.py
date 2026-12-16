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
        config.ollama_url = ""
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
                # Saved keyword mode is restored... unless no Vosk is available.
                self.assertEqual(hub.settings["conv_mode"], "keyword")
                self.assertEqual(hub.conv_mode, "button")
                self.assertEqual(hub.conv_pause, 2.0)
                self.assertFalse(hub.pet.narrate)
                self.assertFalse(hub.pet.playful)
                self.assertFalse(hub.pet.play_cubes)
                self.assertTrue(hub.pet.routines)
                self.assertTrue(hub.pet.use_memory)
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
                    "pet_voice": False,
                    "pet_routines": False,
                    "pet_memory": False,
                    "search_enabled": False,
                    "cubes_enabled": False,
                    "bogus": 1,
                })
                self.assertFalse(hub.pet.narrate)
                self.assertFalse(hub.pet.playful)
                self.assertFalse(hub.pet.play_cubes)
                self.assertFalse(hub.pet.routines)
                self.assertFalse(hub.pet.use_memory)
                self.assertFalse(hub.settings["pet_voice"])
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

    def test_faces_live_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub._faces_available = True
                hub._toggle_faces(True)
                self.assertTrue(hub.faces_enabled)
                self.assertTrue(settings_mod.load_settings(root / "data")["faces_live"])
                hub._toggle_faces(False)
                self.assertFalse(settings_mod.load_settings(root / "data")["faces_live"])
            finally:
                hub.memory.close()
                hub.pet.stop()

    def test_apply_default_profile(self):
        import asyncio
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub._faces_available = True
                hub.llm.installed_models = mock.MagicMock(
                    return_value=[
                        "phi3:latest", "lfm2-1.2b:latest",
                        "qwen3.5:0.8B", "qwen-acido:latest",
                    ]
                )
                hub.llm.set_personality("default")
                hub.settings["personality"] = "default"
                hub.settings["pet_enabled"] = False

                async def run():
                    hub.loop = asyncio.get_running_loop()
                    return await hub._apply_default_profile("default")

                self.assertTrue(asyncio.run(run()))
                stored = settings_mod.load_settings(root / "data")
                self.assertTrue(hub.pet.running)
                self.assertEqual(hub.llm.personality, "unleashed")
                self.assertEqual(hub.llm.model, "qwen-acido:latest")
                self.assertEqual(stored["llm_model"], "qwen-acido:latest")
                self.assertEqual(stored["personality"], "unleashed")
                self.assertEqual(stored["conv_mode"], "button")
                self.assertTrue(stored["pet_enabled"])
                self.assertTrue(stored["pet_voice"])
                self.assertTrue(stored["pet_routines"])
                self.assertTrue(stored["pet_memory"])
                self.assertTrue(stored["search_enabled"])
                self.assertTrue(stored["cubes_enabled"])
                self.assertTrue(hub.pet.narrate)
                self.assertTrue(hub.pet.playful)
                self.assertTrue(hub.pet.play_cubes)
                # Unknown profile name is rejected.
                self.assertFalse(asyncio.run(hub._apply_default_profile("nope")))
            finally:
                hub.pet.stop()
                hub.memory.close()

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


class TestHubPetVoiceSearchActivity(unittest.TestCase):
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

    def test_resolve_search_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                cup = hub._resolve_search_target("la taza")
                self.assertEqual(cup["kind"], "object")
                self.assertEqual(cup["canonical"], "cup")
                cube = hub._resolve_search_target("el cubo")
                self.assertEqual(cube["kind"], "cube")
                self.assertIsNone(hub._resolve_search_target("las llaves"))
                hub.memory.upsert_person("f1", "Alejo")
                person = hub._resolve_search_target("alejo")
                self.assertEqual(person["kind"], "person")
                self.assertEqual(person["canonical"], "Alejo")
                person2 = hub._resolve_search_target("a marta")
                self.assertEqual(person2["kind"], "person")
                self.assertEqual(person2["label"], "Marta")
            finally:
                hub.memory.close()
                hub.pet.stop()

    def test_pet_activity_history_and_endpoint(self):
        from fastapi.testclient import TestClient
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = create_app(self._config(root))
            hub = app.state.hub
            try:
                hub.memory.add_activity("narra lo que ve: «Veo una taza»")
                hub.memory.remember_place("object", "cup", direction="left")
                client = TestClient(app)
                body = client.get("/api/pet_activity").json()
                self.assertEqual(body["entries"][0]["text"], "narra lo que ve: «Veo una taza»")
                self.assertEqual(body["places"][0]["name"], "cup")
            finally:
                hub.memory.close()
                hub.pet.stop()

    def test_find_target_command_starts_pet_search(self):
        import asyncio
        from companion.commands import Command

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub.robot._connected = True  # simulate a live robot link
                hub._speak_async = lambda *a, **kw: None

                async def run(cmd):
                    hub.loop = asyncio.get_running_loop()
                    await hub.execute_command(cmd)

                asyncio.run(run(Command("find_target", text="la taza", raw="busca la taza")))
                self.assertTrue(hub.pet.running)
                self.assertEqual(hub.pet.search_target, "la taza")
                self.assertEqual(hub.pet._search["canonical"], "cup")
                asyncio.run(run(Command("stop_search", raw="para de buscar")))
                self.assertIsNone(hub.pet.search_target)
                # Unsupported object: no search started, friendly warning.
                asyncio.run(run(Command("find_target", text="las llaves", raw="busca las llaves")))
                self.assertIsNone(hub.pet.search_target)
            finally:
                hub.pet.stop()
                hub.memory.close()
                hub.robot.shutdown()

    def test_manual_camera_off_blocks_pet_camera_wakeups(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub._camera_manual_off = True
                hub.pet._running = True
                hub._pet_watch_until = 0.0
                hub._camera_boost_until = 0.0
                hub._wake_pet_watch(10.0)
                self.assertEqual(hub._pet_watch_until, 0.0)
                hub.robot._connected = True
                hub._boost_camera(10.0)
                self.assertEqual(hub._camera_boost_until, 0.0)
                snap = hub._pet_scene_info()
                self.assertFalse(snap.get("camera"))
            finally:
                hub.robot._connected = False
                hub.memory.close()
                hub.pet.stop()

    def test_pet_voice_auto_wake_sync(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub._stt_available = True
                hub.conv_mode = "button"
                hub.wake_mode = False
                hub.settings["pet_voice"] = True
                hub.pet._running = True  # simulate running pet without thread

                def fake_toggle(enabled, persist=True):
                    hub.wake_mode = enabled
                    hub._pet_voice_active = enabled

                with mock.patch.object(hub, "_toggle_wake", side_effect=fake_toggle) as m:
                    hub._sync_pet_voice()
                    m.assert_called_once_with(True, persist=False)
                    self.assertTrue(hub._pet_voice_active)
                    # Disabling pet voice stops the auto wake listener.
                    hub._update_settings({"pet_voice": False})
                    self.assertFalse(hub._pet_voice_active)
            finally:
                hub.memory.close()
                hub.pet.stop()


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
    def test_pet_narrate_off_disables_scene_narration(self):
        from unittest import mock
        robot = FakeRobot()
        scene = {"objects": [{"name": "chair"}], "faces": 0, "ts": time.time()}
        pet = PetMode(
            robot, FakeEmotions(), lang="es", narrate=False,
            routines=False, play_cubes=False,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
            scene_hook=lambda: scene,
        )
        self.assertFalse(pet.narrate)
        self.assertIsNone(pet._narrate_scene(scene=scene))
        self.assertEqual(robot.said, [])
        with mock.patch("companion.pet_mode.random.random", return_value=0.99):
            desc = pet._choose_and_run()
        self.assertFalse(desc and desc.startswith("narra lo que ve"))

    def test_pet_cubes_off_skips_cube_routine(self):
        from unittest import mock
        robot = FakeRobot()
        pet = PetMode(
            robot, FakeEmotions(), lang="es", play_cubes=False, routines=False,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
        )
        with mock.patch("companion.pet_mode.random.random", return_value=0.99):
            pet._choose_and_run()
        self.assertEqual(robot.cube_routines, [])

    def test_pet_cubes_on_runs_cube_routine(self):
        robot = FakeRobot()
        pet = PetMode(
            robot, FakeEmotions(), lang="es", play_cubes=True, routines=False,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
        )
        desc = pet._choose_and_run()
        self.assertEqual(len(robot.cube_routines), 1)
        self.assertIn("cubo", desc)


class TestPetSearchRoutinesMemory(unittest.TestCase):
    def test_object_query_and_time_slot(self):
        from companion.pet_mode import _time_slot, object_query
        self.assertEqual(object_query("la silla")[0], "chair")
        self.assertEqual(object_query("una taza")[0], "cup")
        self.assertEqual(object_query("the keys")[0], None)
        self.assertEqual(object_query("el cubo")[0], "cube")
        self.assertEqual(_time_slot(23), "night")
        self.assertEqual(_time_slot(3), "night")
        self.assertEqual(_time_slot(9), "morning")
        self.assertEqual(_time_slot(16), "afternoon")
        self.assertEqual(_time_slot(21), "evening")

    def test_find_target_commands_parse(self):
        from companion.commands import parse
        cmd = parse("busca las llaves")
        self.assertEqual(cmd.action, "find_target")
        self.assertEqual(cmd.text, "las llaves")
        cmd = parse("encuentra a Alejo")
        self.assertEqual(cmd.action, "find_target")
        self.assertEqual(cmd.text, "a alejo")
        self.assertEqual(parse("find the cup").action, "find_target")
        # Existing specific commands stay intact.
        self.assertEqual(parse("busca el cubo").action, "cube_search")
        self.assertEqual(parse("busca caras").action, "social")
        self.assertEqual(parse("para de buscar").action, "stop_search")

    def test_search_finds_object_and_stops(self):
        from companion.pet_mode import _time_slot
        scene = {"objects": [{"name": "cup", "direction": "left"}], "faces": 0, "ts": time.time()}
        robot = FakeRobot()
        pet = PetMode(
            robot, FakeEmotions(), lang="es", routines=False, play_cubes=False,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
            scene_hook=lambda: scene,
        )
        pet.start_search({"raw": "la taza", "kind": "object", "canonical": "cup", "label": "una taza"})
        pet._search_step({})
        self.assertIsNone(pet._search)
        self.assertTrue(any("taza" in s for s in robot.said))
        self.assertTrue(any("izquierda" in s for s in robot.said))

    def test_search_finds_person_by_name(self):
        robot = FakeRobot()
        pet = PetMode(
            robot, FakeEmotions(), lang="en", routines=False, play_cubes=False,
            owner_info=lambda: {"faces": 1, "name": "Alejo", "ts": time.time()},
        )
        pet.start_search({"raw": "a alejo", "kind": "person", "canonical": "Alejo", "label": "Alejo"})
        desc = pet._search_step({})
        self.assertIsNone(pet._search)
        self.assertIn("encontró", desc)
        self.assertTrue(any("Found you, Alejo" in s for s in robot.said))

    def test_search_gives_up_after_timeout(self):
        robot = FakeRobot()
        pet = PetMode(
            robot, FakeEmotions(), lang="es", routines=False, play_cubes=False,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
            scene_hook=lambda: {"objects": [], "faces": 0, "ts": time.time()},
        )
        pet.start_search({"raw": "la taza", "kind": "object", "canonical": "cup", "label": "una taza"})
        pet._search_steps = 16
        desc = pet._search_step({})
        self.assertIsNone(pet._search)
        self.assertIn("no encontró", desc)

    def test_night_routine_sleeps_on_charger(self):
        from unittest import mock
        robot = FakeRobot()
        robot_online = FakeRobot()

        class ChargerRobot(FakeRobot):
            def telemetry(self):
                return {"orientation": "ON_THREADS", "on_charger": True}

        pet = PetMode(
            ChargerRobot(), FakeEmotions(), lang="es",
            owner_info=lambda: {"faces": 0, "ts": 0.0},
        )
        with mock.patch("companion.pet_mode._time_slot", return_value="night"):
            desc = pet._choose_and_run()
        self.assertIn("duerme", desc)

    def test_night_routine_heads_to_base_off_charger(self):
        from unittest import mock
        robot = FakeRobot()
        homes = []
        pet = PetMode(
            robot, FakeEmotions(), lang="es",
            owner_info=lambda: {"faces": 0, "ts": 0.0},
            base_info=lambda: {"marked": True, "on_charger": False, "distance_mm": 100},
            home_hook=lambda: homes.append(True),
        )
        with mock.patch("companion.pet_mode._time_slot", return_value="night"):
            desc = pet._choose_and_run()
        self.assertTrue(homes)
        self.assertIn("base", desc)

    def test_low_battery_heads_home_or_rests(self):
        from unittest import mock
        robot = FakeRobot()
        homes = []
        pet = PetMode(
            robot, FakeEmotions(), lang="es", routines=False, play_cubes=True,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
            base_info=lambda: {"marked": True, "on_charger": False, "distance_mm": 50},
            home_hook=lambda: homes.append(True),
            battery_info=lambda: {"voltage": 3.65, "pct": 18, "on_charger": False},
        )
        desc = pet._choose_and_run()
        self.assertTrue(homes)
        self.assertIn("batería baja", desc)
        # Off charger with no base: rest pose + low battery line.
        robot2 = FakeRobot()
        pet2 = PetMode(
            robot2, FakeEmotions(), lang="es", routines=False, play_cubes=False,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
            battery_info=lambda: {"voltage": 3.65, "pct": 18, "on_charger": False},
        )
        with mock.patch("companion.pet_mode.random.random", return_value=0.99):
            desc2 = pet2._choose_and_run()
        self.assertIn("batería baja", desc2)
        self.assertTrue(any("batería" in s.lower() for s in robot2.said))

    def test_place_memory_line(self):
        robot = FakeRobot()
        scene = {
            "objects": [], "faces": 0, "ts": time.time(),
            "known_places": [
                {"kind": "object", "name": "cup", "direction": "left",
                 "ts": time.time() - 60},
            ],
        }
        pet = PetMode(
            robot, FakeEmotions(), lang="es", routines=False,
            scene_hook=lambda: scene,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
        )
        line = pet._say_memory(scene)
        self.assertIsNotNone(line)
        self.assertIn("taza", line)
        self.assertIn("izquierda", line)
        self.assertTrue(robot.said)

    def test_search_uses_place_memory_hint(self):
        robot = FakeRobot()
        scene = {
            "objects": [], "faces": 0, "ts": time.time(),
            "known_places": [
                {"kind": "object", "name": "cup", "direction": "right",
                 "ts": time.time() - 60},
            ],
        }
        pet = PetMode(
            robot, FakeEmotions(), lang="es", routines=False,
            scene_hook=lambda: scene,
            owner_info=lambda: {"faces": 0, "ts": 0.0},
        )
        pet.start_search({"raw": "la taza", "kind": "object", "canonical": "cup", "label": "una taza"})
        desc = pet._search_step({})
        self.assertIn("recuerda", desc)
        self.assertTrue(any("Creo que vi" in s for s in robot.said))


class TestMemoryExtras(unittest.TestCase):
    def test_places_and_activity_roundtrip(self):
        from companion.memory import Memory
        with tempfile.TemporaryDirectory() as tmp:
            mem = Memory(Path(tmp) / "m.db")
            try:
                mem.remember_place("object", "cup", direction="left", x=10, y=20, angle_deg=30)
                mem.remember_place("object", "cup", direction="right", x=11, y=22, angle_deg=31)
                place = mem.last_place("object", "cup")
                self.assertEqual(place["direction"], "right")
                mem.remember_place("person", "Alejo", direction="center")
                self.assertEqual(len(mem.places()), 2)
                mem.add_activity("narra lo que ve: «Veo una taza»")
                mem.add_activity("explora moviéndose")
                entries = mem.activity()
                self.assertEqual(len(entries), 2)
                self.assertEqual(entries[0]["text"], "explora moviéndose")
                self.assertIn("time", entries[0])
                mem.clear()
                self.assertEqual(mem.places(), [])
                self.assertEqual(mem.activity(), [])
            finally:
                mem.close()


if __name__ == "__main__":
    unittest.main()
