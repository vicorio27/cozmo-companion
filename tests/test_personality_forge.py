"""User personality profile (setup quiz + chats) and Cozmo's self-built house."""
import asyncio
import json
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
from companion.settings import load_settings  # noqa: E402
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

    def test_build_orders_follow_personality_profile(self):
        self.assertEqual(up.build_order(up.default_profile()), up.CANONICAL_ORDER)
        gaming = up.apply_quiz(None, style="sarcastic", interest="gaming", banter="banter")
        order = up.build_order(gaming)
        self.assertEqual(order[:3], ["door", "cubes", "teen"])
        self.assertEqual(sorted(order), sorted(up.CANONICAL_ORDER))
        sport = up.apply_quiz(None, style="direct", interest="sport")
        self.assertEqual(up.build_order(sport)[:2], ["door", "teen"])
        humor = up.apply_quiz(None, style="chaotic", interest="humor")
        self.assertEqual(up.build_order(humor)[:2], ["door", "garden"])
        gentle = up.apply_quiz(None, style="gentle")
        self.assertEqual(up.build_order(gentle), up.CANONICAL_ORDER)

    def test_canonical_profile_file_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertFalse(up.has_info(up.load_profile(root)))
            prof = up.merge_text(up.default_profile(), "me encantan los videojuegos", "es")
            saved = up.save_profile(root, prof)
            self.assertTrue(up.profile_path(root).exists())
            loaded = up.load_profile(root)
            self.assertEqual(loaded["chats"], 1)
            self.assertEqual(saved["interest"], "gaming")

    def test_export_import_payload_roundtrip(self):
        prof = up.apply_quiz(None, style="direct", interest="sport", banter="banter")
        payload = up.export_payload(prof, "es")
        self.assertEqual(payload["kind"], "user_personality")
        self.assertEqual(payload["profile"]["interest"], "sport")
        self.assertEqual(payload["build_order"], up.INTEREST_ORDERS["sport"])
        self.assertIn("deporte", payload["summary"].lower())
        restored = up.import_payload(payload)
        self.assertEqual(restored["style"], "direct")
        self.assertEqual(restored["interest"], "sport")
        self.assertEqual(up.import_payload(prof)["interest"], "sport")
        self.assertFalse(up.has_info(up.import_payload({"profile": {"style": "evil"}})))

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

    def test_personality_order_and_tier_in_house_unit(self):
        gaming_order = up.INTEREST_ORDERS["gaming"]
        h = House(None, order=gaming_order)
        self.assertEqual(h.public("es")["next"]["id"], "door")
        self.assertEqual(h.public("es")["order"], gaming_order)
        h.add_self_idea("idea 1")
        built = h.add_self_idea("idea 2")["built"]
        self.assertEqual(built["id"], "door")
        h.add_self_idea("idea 3")
        built = h.add_self_idea("idea 4")["built"]
        self.assertEqual(built["id"], "cubes")
        pub = h.public("es")
        self.assertEqual(pub["built"], ["door", "cubes"])
        self.assertEqual(pub["current"]["id"], "cubes")
        self.assertEqual(pub["next"]["id"], "teen")
        # Clicks/interactions unlock by built stage, not by numeric level.
        self.assertEqual(h.interact("cubes")["ok"], True)
        self.assertEqual(h.interact("gamer")["reason"], "locked")
        self.assertEqual(h.interact("window")["reason"], "locked")
        self.assertEqual(h.interact("gamer")["required_stage"], "teen")
        h.add_self_idea("idea 5")
        h.add_self_idea("idea 6")
        self.assertEqual(h.built_ids(), ["door", "cubes", "teen"])
        self.assertTrue(h.interact("gamer")["ok"])
        self.assertEqual(h.public("es")["tier"], "rookie")
        self.assertEqual(h.public("es")["tier_name"], "Casa ruda de garaje")
        h.set_tier("sassy")
        self.assertEqual(h.public("es")["tier"], "sassy")
        self.assertIn("COZMO'S GARAGE", h.public("es")["tier_desc"])
        h.set_tier("legend")
        self.assertEqual(h.public("es")["tier"], "legend")
        self.assertIn("LEGEND", h.public("en")["tier_desc"])
        h.set_tier("bogus")
        self.assertEqual(h.public("es")["tier"], "rookie")
        # Existing level-only states remain backward compatible (canonical order).
        legacy = House({"level": 2})
        self.assertEqual(legacy.built_ids(), ["door", "window"])
        self.assertEqual(legacy.public("es")["next"]["id"], "lamp")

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
                    prof = hub.user_profile
                    self.assertTrue(prof["forged"])
                    self.assertEqual(prof["chats"], 1)
                    self.assertEqual(prof["interest"], "gaming")
                    self.assertTrue(hub.soul.state["forged"])
                    self.assertEqual(hub.soul.state["talks"], 1)
                    self.assertEqual(hub.house.state["level"], 0)
                    self.assertEqual(hub.house.state["progress"], 1)
                    # Gaming profile -> Cozmo builds cubes/teen room before window.
                    self.assertEqual(hub.house.order[:3], ["door", "cubes", "teen"])
                    chat_lines = [m["text"] for m in sent if m.get("type") == "chat"]
                    self.assertTrue(any("Primera charla" in t for t in chat_lines), chat_lines)
                    house_msgs = [m for m in sent if m.get("type") == "house" and m.get("profile")]
                    self.assertTrue(house_msgs and house_msgs[-1]["profile"]["chats"] == 1)
                    # The profile is persisted canonically in data/user_personality.json.
                    stored = up.load_profile(root / "data")
                    self.assertEqual(stored["chats"], 1)
                    self.assertEqual(stored["interest"], "gaming")

                    # Second chat -> Cozmo builds the first upgrade on his own.
                    sent.clear()
                    asyncio.run(hub.handle_chat("eres un tonto"))
                    self.assertEqual(hub.house.state["level"], 1)
                    self.assertEqual(hub.house.built_ids(), ["door"])
                    self.assertEqual(hub.user_profile["chats"], 2)
                    self.assertEqual(hub.soul.state["talks"], 2)
                    chat_lines = [m["text"] for m in sent if m.get("type") == "chat"]
                    self.assertTrue(any("Puerta blindada" in t and "yo solo" in t for t in chat_lines), chat_lines)
                    self.assertEqual(hub.house.public("es")["ideas"][-1]["source"], "cozmo")
                    stored = load_settings(root / "data")
                    self.assertEqual(stored["house"]["level"], 1)

                    # Chats 3 and 4 -> next self-build follows the gaming order: Power Cubes!
                    asyncio.run(hub.handle_chat("me gusta la musica"))
                    self.assertEqual(hub.house.state["progress"], 1)
                    sent.clear()
                    asyncio.run(hub.handle_chat("que buen chiste jaja"))
                    self.assertEqual(hub.house.state["level"], 2)
                    self.assertEqual(hub.house.built_ids(), ["door", "cubes"])
                    self.assertEqual(hub.house.public("es")["next"]["id"], "teen")
                    self.assertEqual(hub.house.public("es")["current"]["id"], "cubes")
                    self.assertTrue(hub.house.interact("gamer")["reason"] == "locked")
                    self.assertTrue(hub.house.interact("cubes")["ok"])
                    built_line = [m["text"] for m in sent if m.get("type") == "chat"]
                    self.assertTrue(any("Power Cubes" in t for t in built_line), built_line)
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
                prof = hub.user_profile
                self.assertEqual(prof["style"], "gentle")
                self.assertEqual(prof["interest"], "music")
                self.assertTrue(prof["quiz_done"])
                self.assertTrue(up.profile_path(root / "data").exists())
                self.assertEqual(up.load_profile(root / "data")["style"], "gentle")
                self.assertEqual(hub.house.order, up.INTEREST_ORDERS["music"])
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

    def test_twin_profile_sandbox_discard_reverts_and_accept_commits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = create_app(make_config(root))
            hub = app.state.hub
            try:
                canonical_profile = up.profile_path(root / "data")
                twin_profile = root / "data" / "twin" / up.PROFILE_FILENAME
                self.assertFalse(canonical_profile.exists())
                self.assertTrue(hub._begin_twin_session())
                hub._update_settings({"user_personality": {
                    "style": "chaotic", "interest": "gaming", "banter": "laugh",
                    "note": "videojuegos y risas", "quiz_done": True,
                }})
                self.assertEqual(hub.user_profile["interest"], "gaming")
                self.assertTrue(twin_profile.exists())
                self.assertFalse(canonical_profile.exists())
                self.assertFalse(up.has_info(up.load_profile(root / "data")))
                self.assertEqual(hub.house.order[:3], ["door", "cubes", "teen"])
                hub.house.add_self_idea("idea 1")
                hub.house.add_self_idea("idea 2")
                hub._save_settings(house=hub.house.to_dict())
                self.assertEqual(hub.house.built_ids(), ["door"])
                sandbox = hub.status()["sandbox"]
                self.assertTrue(sandbox["active"])
                self.assertTrue(sandbox["changed"])
                self.assertTrue(sandbox["changes"].get("profile"))
                self.assertEqual(sandbox["changes"].get("house_level"), 1)

                # Discard the twin world: everything reverts, Cozmo untouched.
                self.assertTrue(hub._discard_twin_session_sync())
                self.assertEqual(hub.house.state["level"], 0)
                self.assertFalse(up.has_info(hub.user_profile))
                self.assertFalse(canonical_profile.exists())
                self.assertFalse(twin_profile.exists())
                self.assertEqual(hub.house.order, up.CANONICAL_ORDER)
                self.assertFalse(up.has_info(up.load_profile(root / "data")))
                self.assertFalse(hub.status()["sandbox"]["active"])

                # A new twin world + Apply commits profile, house and soul.
                self.assertTrue(hub._begin_twin_session())
                hub._update_settings({"user_personality": {
                    "style": "chaotic", "interest": "gaming", "banter": "laugh",
                    "note": "videojuegos y risas", "quiz_done": True,
                }})
                hub.house.add_self_idea("idea 1")
                hub.house.add_self_idea("idea 2")
                hub._save_settings(house=hub.house.to_dict())
                self.assertTrue(asyncio.run(hub._accept_twin_session()))
                self.assertTrue(canonical_profile.exists())
                self.assertEqual(up.load_profile(root / "data")["interest"], "gaming")
                self.assertFalse(twin_profile.exists())
                self.assertEqual(hub.house.order[:3], ["door", "cubes", "teen"])
                self.assertEqual(hub.house.public("es")["level"], 1)
                self.assertFalse(hub.status()["sandbox"]["active"])
                self.assertTrue(hub.status()["sandbox"]["accepted"])
                # Soul tier -> house tier (grows from rookie to sassy/rebel/legend).
                self.assertEqual(hub.house.public("es")["tier"], "rookie")
                hub.soul.add_xp(25, trait="builder")
                hub._save_soul()
                hub._sync_house_personality()
                self.assertEqual(hub.house.public("es")["tier"], "sassy")
                hub.soul.add_xp(70, trait="builder")
                hub._save_soul()
                hub._sync_house_personality()
                self.assertEqual(hub.house.public("es")["tier"], "legend")
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_profile_export_import_http_and_legacy_migration(self):
        from fastapi.testclient import TestClient

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy = up.apply_quiz(None, style="sarcastic", interest="gaming", banter="banter")
            (root / "data").mkdir(parents=True, exist_ok=True)
            (root / "data" / "settings.json").write_text(
                json.dumps({"user_personality": legacy}), encoding="utf-8",
            )
            app = create_app(make_config(root))
            hub = app.state.hub
            try:
                # Legacy settings copy migrates once to the canonical file.
                self.assertTrue(up.profile_path(root / "data").exists())
                self.assertEqual(up.load_profile(root / "data")["interest"], "gaming")
                self.assertIsNone(hub.settings.get("user_personality"))
                self.assertEqual(hub.house.order[:3], ["door", "cubes", "teen"])
                self.assertEqual(load_settings(root / "data")["user_personality"], None)

                client = TestClient(app)
                exported = client.get("/api/profile").json()
                self.assertEqual(exported["kind"], "user_personality")
                self.assertEqual(exported["profile"]["interest"], "gaming")
                self.assertEqual(exported["build_order"][:3], ["door", "cubes", "teen"])

                payload = {"profile": up.apply_quiz(
                    None, style="gentle", interest="sport", banter="care", quiz_done=True,
                )}
                res = client.post("/api/profile", json=payload)
                self.assertEqual(res.status_code, 200)
                body = res.json()
                self.assertTrue(body["ok"])
                self.assertEqual(body["build_order"][:2], ["door", "teen"])
                self.assertEqual(body["profile"]["interest_effective"], "sport")
                self.assertEqual(up.load_profile(root / "data")["interest"], "sport")
                self.assertEqual(hub.user_profile["style"], "gentle")
                self.assertEqual(hub.house.order[:2], ["door", "teen"])
                self.assertIsNone(hub.settings.get("user_personality"))
                # Bare profile payloads are accepted; invalid ones are rejected.
                bare = client.post("/api/profile", json=up.merge_text(None, "me gustan los videojuegos", "es"))
                self.assertEqual(bare.status_code, 200)
                self.assertEqual(up.load_profile(root / "data")["interest"], "gaming")
                bad = client.post(
                    "/api/profile", content="not json",
                    headers={"Content-Type": "application/json"},
                )
                self.assertEqual(bad.status_code, 400)
                self.assertEqual(client.post("/api/profile", json=["x"]).status_code, 400)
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
                self.assertIn('id="house-plan"', html)
                self.assertIn('id="btn-profile-export"', html)
                self.assertIn('id="btn-profile-import"', html)
                js = client.get("/static/app.js").text
                self.assertIn("Cozmo quiere conocerte", js)
                for needle in ("wz-style", "wz-interest", "wz-banter", "wz-user-note",
                               "quizPreview", "const WZ_SETUP_STEPS = 9;",
                               "renderProfileLine", "house_forge_line", "user_personality",
                               "renderHousePlan", "house_plan_order", "house_tier_",
                               "applyHousePersonality", "/api/profile"):
                    self.assertIn(needle, js)
                js3d = client.get("/static/twin3d.js").text
                # Square-ish head visor/face + empty level 0 (plaque only appears with the door).
                self.assertIn("PlaneGeometry(0.80, 0.20)", js3d)
                self.assertIn("gDoor.add(plaqueBoard);", js3d)
                # Personality-driven build order + soul tier decorations + accent signs.
                for needle in ("setSoulTier", "isMinLevelBuilt", "builtStages",
                               "COZMO'S GARAGE", "RIOT", "LEGEND", "tierGroups",
                               "setPersonality", "accentSigns", "ACCENT_SIGNS",
                               "PLAY", "NO PAIN", "HA HA", "ROCK", "BUILD IT"):
                    self.assertIn(needle, js3d)
                self.assertIn("applySoulTier", js)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()


if __name__ == "__main__":
    unittest.main()
