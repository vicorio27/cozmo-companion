"""Cozmo's growing teen soul: progression, prompts and twin -> hardware sync."""
import asyncio
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("COZMO_SIM_AUDIO", "0")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion.config import Config  # noqa: E402
from companion.server import create_app  # noqa: E402
from companion.sim_robot import SimRobot  # noqa: E402
from companion.soul import (  # noqa: E402
    Soul,
    default_soul,
    load_soul,
    sanitize_soul,
    save_soul,
    soul_path,
)


def make_config(root: Path, sim: bool = True) -> Config:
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


class TestSoulUnit(unittest.TestCase):
    def test_defaults_and_stage_progression(self):
        s = Soul(None)
        pub = s.public("es")
        self.assertEqual(pub["xp"], 0)
        self.assertEqual(pub["stage_id"], "rookie")
        self.assertEqual(pub["stage"], "Adolescente novato")
        self.assertFalse(pub["pending_hardware"])
        self.assertEqual(pub["acquired"], [])

        r1 = s.record_build("door", 1)
        self.assertEqual(r1["xp"], 12)
        self.assertFalse(r1["leveled_up"])
        self.assertEqual(r1["added_item"], "door")
        self.assertEqual(s.state["traits"]["builder"], 1)
        self.assertTrue(s.state["pending_hardware"])

        r2 = s.record_build("window", 2)
        self.assertEqual(r2["xp"], 24)
        self.assertTrue(r2["leveled_up"])
        self.assertEqual(r2["old_stage"], "rookie")
        self.assertEqual(r2["new_stage"], "sassy")
        self.assertEqual(s.stage_name("es"), "Adolescente burlón")
        self.assertEqual(s.stage_name("en"), "Sassy teen")

        r3 = s.record_build("cubes", 7)
        self.assertEqual(s.state["traits"]["prankster"], 1)
        self.assertIn("cubes", s.state["acquired"])
        s.record_build("teen", 8)
        self.assertEqual(s.state["traits"]["gamer"], 1)
        s.record_interaction("cubes")
        self.assertEqual(s.state["cubes_played"], 1)
        s.record_interaction("gamer")
        self.assertEqual(s.state["traits"]["gamer"], 2)
        s.record_roast()
        self.assertEqual(s.state["traits"]["roaster"], 1)
        pub = s.public("es")
        self.assertEqual(pub["xp"], 54)
        self.assertEqual(pub["stage_id"], "rebel")
        self.assertEqual([i["id"] for i in pub["acquired"]], ["door", "window", "cubes", "teen"])
        self.assertEqual(pub["next_xp"], 90)

    def test_prompt_context_and_connect_line_are_teen_voiced(self):
        s = Soul({"xp": 60, "acquired": ["cubes", "teen"], "traits": {"gamer": 2, "roaster": 1}})
        es = s.prompt_context("es")
        en = s.prompt_context("en")
        self.assertIn("ALMA ADOLESCENTE", es)
        self.assertIn("Adolescente rebelde", es)
        self.assertIn("Power Cubes", es)
        self.assertIn("consola", es.lower())
        self.assertIn("tocarle la cara", es)
        self.assertIn("TEENAGE SOUL", en)
        self.assertIn("Rebellious teen", en)
        self.assertIn("console", en.lower())
        line_es = s.connect_line("es")
        line_en = s.connect_line("en")
        self.assertTrue("hardware" in line_es.lower() or "alma" in line_es.lower())
        self.assertIn("Power Cubes", line_es)
        self.assertTrue("hardware" in line_en.lower() or "soul" in line_en.lower())
        self.assertIn("console", line_en.lower())

    def test_persistence_and_sanitize(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertFalse(soul_path(root).exists())
            raw = load_soul(root)
            self.assertEqual(raw, default_soul())
            soul = Soul(
                {
                    "xp": 24,
                    "traits": {"roaster": 3, "prankster": 2, "unknown": 9},
                    "acquired": ["door", "cubes", "bogus", "cubes"],
                    "house_level": 99,
                    "cubes_played": 5,
                    "pending_hardware": True,
                }
            )
            saved = save_soul(root, soul.to_dict())
            loaded = load_soul(root)
            self.assertTrue(soul_path(root).exists())
            self.assertEqual(loaded["xp"], 24)
            self.assertEqual(loaded["traits"], {"roaster": 3, "prankster": 2, "gamer": 0, "builder": 0})
            self.assertEqual(loaded["acquired"], ["door", "cubes"])
            self.assertEqual(loaded["house_level"], 8)
            self.assertEqual(loaded["cubes_played"], 5)
            self.assertTrue(loaded["pending_hardware"])
            clean = sanitize_soul({"xp": -5, "acquired": "bad"})
            self.assertEqual(clean["xp"], 0)
            self.assertEqual(clean["acquired"], [])
            self.assertEqual(saved["acquired"], ["door", "cubes"])


class TestSoulServerIntegration(unittest.TestCase):
    def test_twin_growth_is_sandboxed_until_accepted_then_syncs_to_hardware(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = create_app(make_config(root, sim=True))
            hub = app.state.hub
            try:
                hub._begin_twin_session()
                res_door = {
                    "ok": True,
                    "built": {"id": "door", "name": {"es": "Puerta blindada", "en": "Armoured door"}},
                }
                asyncio.run(hub._house_publish(res_door, "line", "es", speak=False))
                res_cubes = {
                    "ok": True,
                    "built": {"id": "cubes", "name": {"es": "Sus tres Power Cubes", "en": "His three Power Cubes"}},
                }
                hub.house.state["level"] = 7
                asyncio.run(hub._house_publish(res_cubes, "line", "es", speak=False))
                res_interact = {"ok": True, "target": "cubes", "flags": {}, "counters": {"cubes": 1}}
                asyncio.run(hub._house_publish(res_interact, "line", "es", speak=False, changed=True))
                twin_soul_file = root / "data" / "twin" / "twin_soul.json"
                canonical_soul_file = root / "data" / "twin_soul.json"
                self.assertTrue(twin_soul_file.exists())
                self.assertFalse(canonical_soul_file.exists())
                sandbox_saved = load_soul(root / "data" / "twin")
                self.assertIn("door", sandbox_saved["acquired"])
                self.assertIn("cubes", sandbox_saved["acquired"])
                self.assertTrue(sandbox_saved["pending_hardware"])
                self.assertGreaterEqual(sandbox_saved["xp"], 26)
                self.assertEqual(sandbox_saved["cubes_played"], 1)
                self.assertEqual(sandbox_saved["traits"]["prankster"], 2)
                # Canonical world and soul stay untouched while playing in the twin.
                self.assertEqual(load_soul(root / "data")["acquired"], [])
                self.assertIsNone(
                    __import__("companion.settings", fromlist=["load_settings"])
                    .load_settings(root / "data").get("house")
                )
                self.assertTrue(hub._discard_twin_session_sync())
                self.assertEqual(hub.house.state["level"], 0)
                self.assertEqual(load_soul(root / "data")["acquired"], [])
                self.assertFalse(twin_soul_file.exists())
                self.assertFalse(canonical_soul_file.exists())
                self.assertFalse(hub.status()["sandbox"]["active"])

                # New twin world: Accept commits the sandbox soul for hardware.
                self.assertTrue(hub._begin_twin_session())
                asyncio.run(hub._house_publish(res_door, "line", "es", speak=False))
                hub.house.state["level"] = 7
                asyncio.run(hub._house_publish(res_cubes, "line", "es", speak=False))
                asyncio.run(hub._house_publish(res_interact, "line", "es", speak=False, changed=True))
                self.assertTrue(asyncio.run(hub._accept_twin_session()))
                self.assertTrue(canonical_soul_file.exists())
                persisted = load_soul(root / "data")
                self.assertIn("cubes", persisted["acquired"])
                self.assertTrue(persisted["pending_hardware"])
                self.assertFalse(twin_soul_file.exists())
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

            # Physical Cozmo powers on later with the same canonical data folder.
            app2 = create_app(make_config(root, sim=False))
            hub2 = app2.state.hub
            try:
                self.assertNotIsInstance(hub2.robot, SimRobot)
                self.assertEqual(hub2.soul.stage_id(), "sassy")
                self.assertIn("cubes", hub2.soul.state["acquired"])
                self.assertTrue(hub2.soul.state["pending_hardware"])
                self.assertTrue(asyncio.run(hub2._sync_twin_soul_hardware()))
                self.assertFalse(load_soul(root / "data")["pending_hardware"])
                self.assertFalse(asyncio.run(hub2._sync_twin_soul_hardware()))
                msgs = hub2.memory.recent(10, kinds=("cozmo",))
                self.assertTrue(msgs)
                self.assertIn("Power Cubes", msgs[-1]["text"])
                # The synced soul is part of his prompt on hardware.
                ctx = hub2.soul.prompt_context("es")
                self.assertIn("Power Cubes", ctx)
                self.assertIn("Adolescente burlón", ctx)
                self.assertIn("hardware", ctx.lower())
            finally:
                hub2._close_memories()
                hub2.pet.stop()
                hub2.robot.shutdown()

    def test_chat_injects_soul_and_roasts_feed_the_soul(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = create_app(make_config(root, sim=True))
            hub = app.state.hub
            try:
                hub.soul.record_build("cubes", 7)
                hub._save_soul()
                hub.llm.set_personality("unleashed")
                hub._llm_ok = True
                hub._llm_checked = time.time()
                captured = {}

                def fake_chat(text, **kwargs):
                    captured.update(kwargs)
                    return (None, "Respuesta de prueba")

                with mock.patch.object(hub.llm, "chat", side_effect=fake_chat):
                    asyncio.run(hub.handle_chat("hola cozmo", speak=False))
                knowledge = captured.get("knowledge", "")
                self.assertIn("ALMA ADOLESCENTE", knowledge)
                self.assertIn("Power Cubes", knowledge)
                self.assertIn("TU CASA VIRTUAL", knowledge)
                # An acid roast exchange grows his roaster trait and saves it.
                before = hub.soul.state["traits"]["roaster"]
                asyncio.run(hub.handle_chat("eres un tonto", speak=False))
                self.assertEqual(hub.soul.state["traits"]["roaster"], before + 1)
                self.assertGreaterEqual(load_soul(root / "data")["traits"]["roaster"], before + 1)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_ui_exposes_teen_items_and_soul_sync_line(self):
        from fastapi.testclient import TestClient

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(make_config(Path(tmp), sim=True))
            hub = app.state.hub
            try:
                client = TestClient(app)
                html = client.get("/").text
                self.assertIn('id="house-act-cubes"', html)
                self.assertIn('id="house-act-gamer"', html)
                self.assertIn('id="house-soul"', html)
                appjs = client.get("/static/app.js").text
                self.assertIn("house_act_cubes", appjs)
                self.assertIn("house_act_gamer", appjs)
                self.assertIn("soul_line", appjs)
                self.assertIn("renderSoul", appjs)
                js3d = client.get("/static/twin3d.js").text
                self.assertIn("makeTwinCube", js3d)
                self.assertIn("tvOnTex", js3d)
                self.assertIn("COZMO", js3d)
                self.assertIn("skate", js3d)
                self.assertIn("hoodie", js3d)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()


if __name__ == "__main__":
    unittest.main()
