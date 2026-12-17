"""User personality profile (setup quiz + chats) and Cozmo's self-built house."""
import asyncio
import os
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

os.environ.setdefault("COZMO_SIM_AUDIO", "0")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion import user_profile as up  # noqa: E402
from companion.config import Config  # noqa: E402
from companion.house import MAX_LEVEL, House, sanitize_state  # noqa: E402
from companion.server import create_app  # noqa: E402


def make_config(root: Path) -> Config:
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
    cfg.sim_mode = True
    return cfg


class TestUserProfileUnit(unittest.TestCase):
    def test_blank_profile_has_no_prompt_context(self):
        prof = up.default_profile()
        self.assertFalse(up.has_info(prof))
        self.assertEqual(up.prompt_context(prof, "es"), "")
        self.assertEqual(up.prompt_context(prof, "en"), "")

    def test_quiz_seeds_style_interest_banter_and_prompt(self):
        prof = up.apply_quiz(
            None,
            style="gentle",
            interest="gaming",
            banter="care",
            note="Me gustan los videojuegos y el cafe",
        )
        self.assertEqual(prof["style"], "gentle")
        self.assertEqual(prof["interest"], "gaming")
        self.assertEqual(prof["banter"], "care")
        self.assertTrue(prof["quiz_done"])
        self.assertEqual(prof["traits"]["warm"], 4)  # gentle + care
        self.assertGreaterEqual(prof["traits"]["gaming"], 2)
        self.assertTrue(up.has_info(prof))
        es = up.prompt_context(prof, "es")
        self.assertIn("CÓMO ES EL USUARIO", es)
        self.assertIn("cercano", es.lower())
        self.assertIn("videojuegos", es.lower())
        en = up.prompt_context(prof, "en")
        self.assertIn("WHAT THE USER IS LIKE", en)
        self.assertIn("warm", en.lower())
        self.assertIn("gaming", en.lower())

    def test_chats_forge_profile_and_first_talk_line(self):
        prof = up.merge_text(up.default_profile(), "me encantan los videojuegos y las bromas", "es")
        self.assertTrue(prof["forged"])
        self.assertEqual(prof["chats"], 1)
        self.assertEqual(prof["interest"], "gaming")
        self.assertGreaterEqual(prof["traits"]["gaming"], 1)
        self.assertGreaterEqual(prof["traits"]["humor"], 1)
        first = up.first_talk_line(prof, "es")
        self.assertIn("Primera charla", first)
        self.assertIn("forjo mi personalidad", first)
        self.assertIn("videojuegos", first.lower())
        prof = up.merge_text(prof, "eres un tonto", "es")
        self.assertEqual(prof["chats"], 2)
        self.assertGreaterEqual(prof["traits"]["banter"], 1)
        self.assertEqual(prof["banter"], "banter")
        en_first = up.first_talk_line(prof, "en")
        self.assertIn("First chat", en_first)
        self.assertEqual(up.topic_phrase("me encantan los videojuegos", "es"), "los videojuegos")
        self.assertEqual(up.topic_phrase("eres un tonto", "en"), "our banter")

    def test_sanitize_rejects_garbage(self):
        clean = up.sanitize_profile({
            "style": "evil", "interest": "nope", "banter": 5, "note": "x" * 500,
            "traits": {"banter": -3, "warm": "4", "bogus": 99},
            "chats": "7", "forged": 1,
        })
        self.assertIsNone(clean["style"])
        self.assertIsNone(clean["interest"])
        self.assertIsNone(clean["banter"])
        self.assertEqual(clean["traits"]["banter"], 0)
        self.assertEqual(clean["traits"]["warm"], 4)
        self.assertNotIn("bogus", clean["traits"])
        self.assertEqual(clean["chats"], 7)
        self.assertEqual(len(clean["note"]), 180)
        self.assertTrue(clean["forged"])


class TestSelfBuiltHouseUnit(unittest.TestCase):
    def test_self_ideas_build_on_their_own_and_are_marked(self):
        h = House(None)
        r1 = h.add_self_idea("Me inspiré hablando de los videojuegos")
        self.assertTrue(r1["counted"])
        self.assertTrue(r1["self"])
        self.assertIsNone(r1["built"])
        self.assertEqual(h.state["progress"], 1)
        pub = h.public("es")
        self.assertEqual(pub["ideas"][-1]["source"], "cozmo")
        r2 = h.add_self_idea("Me inspiré hablando de los videojuegos otra vez")
        self.assertEqual(r2["built"]["id"], "door")
        self.assertEqual(h.state["level"], 1)
        line = h.self_build_reply(r2, "es", reason="los videojuegos")
        self.assertIn("Puerta blindada", line)
        self.assertIn("yo solo", line)
        self.assertIn("videojuegos", line)
        en = h.self_build_reply(r2, "en", reason="gaming")
        self.assertIn("Armoured door", en)
        self.assertIn("all by myself", en)

        full = House({"level": MAX_LEVEL})
        r = full.add_self_idea("otra idea")
        self.assertTrue(r.get("complete"))
        self.assertFalse(r["counted"])
        self.assertEqual(full.state["level"], MAX_LEVEL)

    def test_sanitize_keeps_idea_source(self):
        s = sanitize_state({"ideas": [
            {"text": "idea de cozmo", "source": "cozmo", "stage": "door"},
            {"text": "idea mía"},
            "texto suelto",
        ]})
        sources = [i["source"] for i in s["ideas"]]
        self.assertEqual(sources, ["cozmo", "user", "user"])


class TestPersonalityForgeServer(unittest.TestCase):
    def test_first_chats_forge_profile_and_cozmo_builds_his_house_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = create_app(make_config(root))
            hub = app.state.hub
            sent = []

            async def fake_broadcast(msg):
                sent.append(msg)

            orig_broadcast = hub.broadcast
            hub.broadcast = fake_broadcast
            try:
                with unittest.mock.patch.object(hub, "llm_ok", return_value=False):
                    # House is completely empty before the first talk.
                    self.assertEqual(hub.house.state["level"], 0)
                    self.assertIsNone(hub.settings.get("user_personality"))
                    asyncio.run(hub.handle_chat("me encantan los videojuegos y las bromas"))
                    prof = hub.settings["user_personality"]
                    self.assertTrue(prof["forged"])
                    self.assertEqual(prof["chats"], 1)
                    self.assertEqual(prof["interest"], "gaming")
                    self.assertTrue(hub.soul.state["forged"])
                    self.assertEqual(hub.soul.state["talks"], 1)
                    self.assertEqual(hub.house.state["level"], 0)
                    self.assertEqual(hub.house.state["progress"], 1)
                    chat_lines = [m["text"] for m in sent if m.get("type") == "chat"]
                    self.assertTrue(any("Primera charla" in t for t in chat_lines), chat_lines)
                    house_msgs = [m for m in sent if m.get("type") == "house" and m.get("profile")]
                    self.assertTrue(house_msgs and house_msgs[-1]["profile"]["chats"] == 1)
                    # The profile is persisted in settings.json.
                    from companion.settings import load_settings
                    stored = load_settings(root / "data")
                    self.assertEqual(stored["user_personality"]["chats"], 1)

                    # Second chat -> Cozmo builds the first upgrade on his own.
                    sent.clear()
                    asyncio.run(hub.handle_chat("eres un tonto"))
                    self.assertEqual(hub.house.state["level"], 1)
                    self.assertEqual(hub.settings["user_personality"]["chats"], 2)
                    self.assertEqual(hub.soul.state["talks"], 2)
                    chat_lines = [m["text"] for m in sent if m.get("type") == "chat"]
                    self.assertTrue(any("Puerta blindada" in t and "yo solo" in t for t in chat_lines), chat_lines)
                    self.assertEqual(hub.house.public("es")["ideas"][-1]["source"], "cozmo")
                    stored = load_settings(root / "data")
                    self.assertEqual(stored["house"]["level"], 1)
            finally:
                hub.broadcast = orig_broadcast
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_quiz_settings_shape_prompt_and_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = create_app(make_config(root))
            hub = app.state.hub
            try:
                hub._update_settings({"user_personality": {
                    "style": "gentle", "interest": "music", "banter": "care",
                    "note": "Me relaja la música", "quiz_done": True,
                }})
                prof = hub.settings["user_personality"]
                self.assertEqual(prof["style"], "gentle")
                self.assertEqual(prof["interest"], "music")
                self.assertTrue(prof["quiz_done"])
                status = hub.status()
                self.assertEqual(status["user_personality"]["style_effective"], "gentle")
                self.assertEqual(status["user_personality"]["interest_effective"], "music")

                hub.llm.set_personality("unleashed")
                hub._llm_ok = True
                hub._llm_checked = time.time()
                captured = {}

                def fake_chat(text, **kwargs):
                    captured.update(kwargs)
                    return (None, "Respuesta de prueba")

                with unittest.mock.patch.object(hub, "llm_ok", return_value=True), \
                        unittest.mock.patch.object(hub.llm, "chat", side_effect=fake_chat):
                    asyncio.run(hub.handle_chat("hola de nuevo"))
                knowledge = captured.get("knowledge", "")
                self.assertIn("CÓMO ES EL USUARIO", knowledge)
                self.assertIn("cercano", knowledge.lower())
                self.assertIn("música", knowledge.lower())
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_ui_exposes_setup_quiz_and_forge_line(self):
        from fastapi.testclient import TestClient

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(make_config(Path(tmp)))
            hub = app.state.hub
            try:
                client = TestClient(app)
                html = client.get("/").text
                self.assertIn('id="house-forge"', html)
                js = client.get("/static/app.js").text
                self.assertIn("Cozmo quiere conocerte", js)
                for needle in ("wz-style", "wz-interest", "wz-banter", "wz-user-note",
                               "quizPreview", "const WZ_SETUP_STEPS = 9;",
                               "renderProfileLine", "house_forge_line", "user_personality"):
                    self.assertIn(needle, js)
                js3d = client.get("/static/twin3d.js").text
                # Square-ish head visor/face + empty level 0 (plaque only appears with the door).
                self.assertIn("PlaneGeometry(0.80, 0.20)", js3d)
                self.assertIn("gDoor.add(plaqueBoard);", js3d)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()


if __name__ == "__main__":
    unittest.main()
