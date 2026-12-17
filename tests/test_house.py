"""Cozmo's virtual house: state machine, conversation, WS API, twin sessions."""
import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("COZMO_SIM_AUDIO", "0")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion import settings as settings_mod  # noqa: E402
from companion.config import Config  # noqa: E402
from companion.house import (  # noqa: E402
    MAX_LEVEL,
    House,
    is_topic,
    looks_like_advice,
    sanitize_state,
)
from companion.server import create_app  # noqa: E402


class TestHouseUnit(unittest.TestCase):
    def test_stages_build_with_advice_and_duplicates(self):
        h = House(None)
        pub = h.public("es")
        self.assertEqual(pub["level"], 0)
        self.assertEqual(pub["next"]["id"], "door")
        self.assertEqual(len(pub["stages"]), MAX_LEVEL)
        self.assertEqual([s["id"] for s in pub["stages"]],
                         ["door", "window", "lamp", "reading", "plant", "garden", "cubes", "teen"])
        self.assertEqual(pub["current"]["id"], "lot")
        self.assertIn("vac\u00eda", pub["current"]["desc"].lower())
        self.assertIn("enorme", pub["current"]["desc"].lower())
        cubes_stage = next(st for st in pub["stages"] if st["id"] == "cubes")
        self.assertIn("Power Cubes", cubes_stage["name"])
        self.assertIn("esquinas negras", cubes_stage["desc"].lower())
        cubes_en = next(st for st in h.public("en")["stages"] if st["id"] == "cubes")
        self.assertIn("fiducial", cubes_en["desc"].lower())
        # Tough ("rudo") makeover: steel door, workshop lamp, armoured cactus, red neon + skull poster.
        stages_es = {st["id"]: st for st in pub["stages"]}
        self.assertEqual(stages_es["door"]["name"], "Puerta blindada")
        self.assertIn("acero", stages_es["door"]["desc"].lower())
        self.assertIn("tormenta", stages_es["window"]["desc"].lower())
        self.assertEqual(stages_es["lamp"]["name"], "Lámpara de taller")
        self.assertIn("cuero", stages_es["reading"]["desc"].lower())
        self.assertEqual(stages_es["plant"]["name"], "Cactus blindado")
        self.assertIn("neón", stages_es["garden"]["name"].lower())
        self.assertIn("calavera", stages_es["garden"]["desc"].lower())
        self.assertIn("negra", stages_es["teen"]["desc"].lower())
        self.assertIn("pesas", stages_es["teen"]["desc"].lower())

        r1 = h.add_advice("Pon una puerta de madera con felpudo")
        self.assertTrue(r1["counted"])
        self.assertIsNone(r1["built"])
        self.assertIn("1/2", h.advice_reply(r1, "es"))
        self.assertIn("Pon una puerta", h.advice_reply(r1, "es"))

        dup = h.add_advice("pon una puerta de madera con felpudo!!")
        self.assertTrue(dup["duplicate"])
        self.assertFalse(dup["counted"])
        self.assertIn("ya la ten\u00eda", h.advice_reply(dup, "es"))
        self.assertEqual(h.state["progress"], 1)

        r2 = h.add_advice("Un felpudo rojo en la entrada")
        self.assertEqual(r2["built"]["id"], "door")
        self.assertEqual(h.state["level"], 1)
        self.assertIn("Puerta instalada", h.advice_reply(r2, "es"))

        ideas = [
            "Una ventana con cortinas", "Pintura color crema",
            "Una l\u00e1mpara c\u00e1lida", "Una l\u00e1mpara junto al coj\u00f3n",
            "Una alfombra con estanter\u00eda y libros", "Un coj\u00edn mullido",
            "Una planta verde en su maceta", "Una regadera peque\u00f1a",
            "Luces de hadas que titilen", "Un cuadro con nosotros dos",
            "Sus tres cubos de colores", "Una alfombra de juegos para los cubos",
            "Consola con tele y p\u00f3sters", "Monopat\u00edn, sudadera y latas",
        ]
        built_ids = []
        for idea in ideas:
            r = h.add_advice(idea)
            if r["built"]:
                built_ids.append(r["built"]["id"])
        self.assertEqual(built_ids, ["window", "lamp", "reading", "plant", "garden", "cubes", "teen"])
        self.assertEqual(h.state["level"], MAX_LEVEL)
        pub_en = h.public("en")
        self.assertTrue(pub_en["complete"])
        self.assertIsNone(pub_en["next"])
        self.assertTrue(all(s["built"] for s in pub_en["stages"]))
        # More ideas at max level are still recorded (redecorating) and answered.
        r_extra = h.add_advice("Un cuadro bonito")
        self.assertTrue(r_extra["counted"])
        self.assertIsNone(r_extra["built"])
        self.assertIn("mi casa ya est\u00e1 completa", h.advice_reply(r_extra, "es").lower())
        self.assertIn("redecorar", h.advice_reply(r_extra, "es"))

    def test_interact_requires_unlock_and_toggles(self):
        locked_house = House({"level": 0})
        r = locked_house.interact("door")
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], "locked")
        self.assertIn("Puerta blindada", locked_house.interact_reply(r, "es"))
        self.assertIn("don't have a door", locked_house.interact_reply(r, "en"))
        one = House({"level": 1})
        r = one.interact("window")
        self.assertEqual(r["reason"], "locked")
        self.assertIn("Ventana con vistas", one.interact_reply(r, "es"))
        r = one.interact("gamer")
        self.assertEqual(r["reason"], "locked")
        self.assertIn("Cuarto adolescente", one.interact_reply(r, "es"))
        self.assertTrue(one.interact("door")["ok"])

        h = House({"level": MAX_LEVEL})
        r = h.interact("door")
        self.assertTrue(r["ok"])
        self.assertTrue(r["flags"]["door"])
        self.assertIn("Puerta abierta", h.interact_reply(r, "es"))
        r = h.interact("door")
        self.assertFalse(r["flags"]["door"])
        self.assertIn("Cierro", h.interact_reply(r, "es"))

        r = h.interact("lamp")
        self.assertTrue(r["flags"]["lamp"])
        self.assertIn("Luz cálida encendida", h.interact_reply(r, "es"))
        self.assertIn("Warm light on", h.interact_reply(r, "en"))
        r = h.interact("lamp")
        self.assertFalse(r["flags"]["lamp"])
        self.assertIn("Foco apagado", h.interact_reply(r, "es"))
        self.assertIn("Work lamp off", h.interact_reply(r, "en"))
        r = h.interact("window")
        self.assertTrue(r["flags"]["window"])
        self.assertIn("cortinas", h.interact_reply(r, "es").lower())
        r = h.interact("fairy")
        self.assertTrue(r["flags"]["fairy"])
        self.assertIn("neón", h.interact_reply(r, "es").lower())

        r = h.interact("books")
        self.assertEqual(r["counters"]["books"], 1)
        self.assertIn("Saco", h.interact_reply(r, "es"))
        r = h.interact("books")
        self.assertEqual(r["counters"]["books"], 2)
        r = h.interact("cushion")
        self.assertEqual(r["counters"]["cushion"], 1)
        self.assertIn("Boing", h.interact_reply(r, "es"))
        r = h.interact("plant")
        self.assertEqual(r["counters"]["water"], 1)
        self.assertIn("Regando", h.interact_reply(r, "es"))
        self.assertIn("Watering", h.interact_reply(h.interact("plant"), "en"))
        r = h.interact("cubes")
        self.assertEqual(r["counters"]["cubes"], 1)
        self.assertIn("cubos", h.interact_reply(r, "es").lower())
        self.assertIn("cubes", h.interact_reply(r, "en").lower())
        r = h.interact("gamer")
        self.assertTrue(r["flags"]["gamer"])
        self.assertIn("Modo gamer ON", h.interact_reply(r, "es"))
        self.assertIn("Gamer mode ON", h.interact_reply(r, "en"))
        r = h.interact("gamer")
        self.assertFalse(r["flags"]["gamer"])
        self.assertIn("Consola en pausa", h.interact_reply(r, "es"))
        bad = h.interact("nope")
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["reason"], "unknown")

    def test_topic_and_advice_detection_es_en(self):
        self.assertTrue(is_topic("¿Cómo va tu casa, Cozmo?"))
        self.assertTrue(is_topic("How is your home?"))
        self.assertFalse(is_topic("hola cozmo"))
        self.assertFalse(is_topic(""))
        self.assertTrue(looks_like_advice("Pon una ventana en tu casa"))
        self.assertTrue(looks_like_advice("Podrías añadir una planta al jardín"))
        self.assertTrue(looks_like_advice("You should add a lamp to your house"))
        self.assertTrue(looks_like_advice("How about a bookshelf in your room?"))
        self.assertFalse(looks_like_advice("Dame una idea para tu casa"))
        self.assertFalse(looks_like_advice("Give me an idea for your house"))
        self.assertFalse(looks_like_advice("Your house is cute"))
        self.assertFalse(looks_like_advice("Pon música"))

    def test_public_view_and_prompt_context(self):
        h = House({
            "level": 3, "progress": 1,
            "ideas": [{"text": "Una ventana con cortinas", "ts": 1.0, "stage": "window"}],
            "flags": {"lamp": True},
            "counters": {"water": 2, "books": 1, "cushion": 0},
        })
        es = h.public("es")
        en = h.public("en")
        self.assertEqual(es["level"], 3)
        self.assertEqual(en["next"]["id"], "reading")
        self.assertEqual(es["next"]["progress"], 1)
        self.assertEqual(es["next"]["needed"], 1)
        self.assertEqual(es["requirements"]["door"], 1)
        self.assertEqual(es["requirements"]["lamp"], 3)
        self.assertEqual(es["requirements"]["plant"], 5)
        self.assertEqual(es["requirements"]["fairy"], 6)
        self.assertEqual(es["requirements"]["cubes"], 7)
        self.assertEqual(es["requirements"]["gamer"], 8)
        self.assertIn("L\u00e1mpara", es["current"]["name"])
        self.assertIn("Workshop lamp", en["current"]["name"])
        self.assertTrue(es["flags"]["lamp"])
        self.assertEqual(es["counters"]["water"], 2)
        self.assertEqual(es["ideas_count"], 1)
        ctx = h.prompt_context("es")
        self.assertIn("TU CASA VIRTUAL", ctx)
        self.assertIn("Rincón de lectura", ctx)
        self.assertIn("Una ventana con cortinas", ctx)
        ctx_en = h.prompt_context("en")
        self.assertIn("YOUR VIRTUAL HOME", ctx_en)
        self.assertIn("Reading nook", ctx_en)
        self.assertIn("level", h.topic_reply("en").lower())

    def test_sanitize_and_settings_keep_house(self):
        s = sanitize_state({
            "level": 99, "progress": 9,
            "ideas": ["x" * 300, {"text": " idea ", "ts": "bad"}],
            "flags": {"lamp": 1, "gamer": 1},
            "counters": {"water": -3, "books": "2", "cubes": 4},
        })
        self.assertEqual(s["level"], MAX_LEVEL)
        self.assertEqual(s["progress"], 0)
        self.assertEqual(len(s["ideas"]), 2)
        self.assertEqual(len(s["ideas"][0]["text"]), 140)
        self.assertEqual(s["ideas"][1]["text"], "idea")
        self.assertTrue(s["flags"]["lamp"])
        self.assertTrue(s["flags"]["gamer"])
        self.assertFalse(s["flags"]["door"])
        self.assertEqual(s["counters"]["water"], 0)
        self.assertEqual(s["counters"]["books"], 2)
        self.assertEqual(s["counters"]["cubes"], 4)
        cleaned = settings_mod.sanitize({"house": {"level": 2, "ideas": []}})
        self.assertEqual(cleaned["house"]["level"], 2)
        self.assertIsNone(settings_mod.sanitize({"house": "bad"})["house"])


class TestHouseServer(unittest.TestCase):
    def _config(self, tmp: Path) -> Config:
        (tmp / "photos").mkdir(exist_ok=True)
        (tmp / "recordings").mkdir(exist_ok=True)
        config = Config()
        config.photos_dir = tmp / "photos"
        config.recordings_dir = tmp / "recordings"
        config.data_dir = tmp / "data"
        config.language = config.lang = "es"
        config.vosk_model = None
        config.ollama_url = "http://127.0.0.1:9"
        config.sim_mode = True
        return config

    @staticmethod
    def _recv_until(ws, typ, pred=None, limit=80):
        for _ in range(limit):
            msg = ws.receive_json()
            if msg.get("type") != typ:
                continue
            if pred is None or pred(msg):
                return msg
        raise AssertionError(f"no message of type {typ!r} received")

    def test_ws_house_advice_build_interact_chat_and_persist(self):
        from fastapi.testclient import TestClient

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = create_app(self._config(root))
            hub = app.state.hub
            try:
                client = TestClient(app)
                with client.websocket_connect("/ws") as ws:
                    first = ws.receive_json()
                    self.assertEqual(first.get("type"), "status")
                    self.assertIn("house", first)
                    self.assertEqual(first["house"]["level"], 0)
                    self.assertEqual(first["house"]["max_level"], 8)

                    ws.send_json({"action": "house", "cmd": "state"})
                    state_msg = self._recv_until(ws, "house")
                    self.assertEqual(state_msg["house"]["level"], 0)
                    self.assertEqual(state_msg["house"]["stages"][0]["id"], "door")
                    self.assertEqual(len(state_msg["house"]["stages"]), 8)

                    # Advice #1 via card/WS: progress, user bubble + Cozmo line.
                    ws.send_json({"action": "house", "cmd": "advice",
                                  "text": "Pon una puerta de madera con felpudo"})
                    user_msg = self._recv_until(ws, "chat", lambda m: m.get("role") == "user")
                    self.assertIn("puerta", user_msg["text"])
                    house_msg = self._recv_until(ws, "house")
                    self.assertEqual(house_msg["house"]["next"]["progress"], 1)
                    reply = self._recv_until(ws, "chat", lambda m: m.get("role") == "cozmo")
                    self.assertIn("Buena idea", reply["text"])

                    # Advice #2 builds the door (level 1).
                    ws.send_json({"action": "house", "cmd": "advice",
                                  "text": "Un felpudo rojo en la entrada"})
                    house_msg = self._recv_until(ws, "house", lambda m: m["house"]["level"] == 1)
                    self.assertEqual(house_msg["house"]["current"]["id"], "door")
                    self.assertEqual(house_msg["house"]["next"]["id"], "window")
                    reply = self._recv_until(ws, "chat", lambda m: m.get("role") == "cozmo")
                    self.assertIn("Puerta", reply["text"])

                    # Locked interaction (window needs level 2): no house change, hint line.
                    ws.send_json({"action": "house", "cmd": "interact", "target": "window"})
                    locked_reply = self._recv_until(ws, "chat", lambda m: m.get("role") == "cozmo")
                    self.assertIn("A\u00fan no tengo una ventana", locked_reply["text"])
                    self.assertIn("Ventana con vistas", locked_reply["text"])

                    # Two more ideas build the window (level 2).
                    ws.send_json({"action": "house", "cmd": "advice", "text": "Una ventana con cortinas"})
                    self._recv_until(ws, "house")
                    self._recv_until(ws, "chat", lambda m: m.get("role") == "cozmo")
                    ws.send_json({"action": "house", "cmd": "advice", "text": "Una ventana con vistas al cielo"})
                    house_msg = self._recv_until(ws, "house", lambda m: m["house"]["level"] == 2)
                    self.assertEqual(house_msg["house"]["current"]["id"], "window")
                    reply = self._recv_until(ws, "chat", lambda m: m.get("role") == "cozmo")
                    self.assertIn("Ventana", reply["text"])

                    # Interact with the built door: open, then close.
                    ws.send_json({"action": "house", "cmd": "interact", "target": "door"})
                    house_msg = self._recv_until(ws, "house", lambda m: m["house"]["flags"]["door"] is True)
                    self.assertTrue(house_msg["house"]["flags"]["door"])
                    open_reply = self._recv_until(ws, "chat", lambda m: m.get("role") == "cozmo")
                    self.assertIn("Puerta abierta", open_reply["text"])
                    ws.send_json({"action": "house", "cmd": "interact", "target": "door"})
                    house_msg = self._recv_until(ws, "house", lambda m: m["house"]["flags"]["door"] is False)
                    self.assertFalse(house_msg["house"]["flags"]["door"])
                    self._recv_until(ws, "chat", lambda m: m.get("role") == "cozmo")

                    # Talking about the house in chat (offline LLM) answers with status.
                    ws.send_json({"action": "chat", "text": "\u00bfC\u00f3mo va tu casa, Cozmo?"})
                    self._recv_until(ws, "chat", lambda m: m.get("role") == "user")
                    topic_reply = self._recv_until(ws, "chat", lambda m: m.get("role") == "cozmo")
                    self.assertIn("casa", topic_reply["text"].lower())
                    self.assertIn("nivel 2/8", topic_reply["text"])

                    # Advice typed in normal chat also counts as an idea.
                    ws.send_json({"action": "chat", "text": "Pon una l\u00e1mpara de luz c\u00e1lida en tu casa"})
                    self._recv_until(ws, "chat", lambda m: m.get("role") == "user")
                    house_msg = self._recv_until(ws, "house")
                    self.assertEqual(house_msg["house"]["next"]["progress"], 1)
                    reply = self._recv_until(ws, "chat", lambda m: m.get("role") == "cozmo")
                    self.assertIn("Buena idea", reply["text"])

                    # Status carries the house; persisted to settings.json.
                    ws.send_json({"action": "get_status"})
                    status = self._recv_until(ws, "status", lambda m: m.get("house", {}).get("level") == 2)
                    self.assertEqual(status["house"]["next"]["progress"], 1)
                    stored = settings_mod.load_settings(root / "data")
                    self.assertEqual(stored["house"]["level"], 2)

                    # Call him home: pose resets to the charger corner.
                    hub.robot.sim_command({"cmd": "pose", "x": 220.0, "y": 0.0, "angle_deg": 0.0})
                    hub.robot.sim_command({"cmd": "take_off_charger"})
                    ws.send_json({"action": "house", "cmd": "go_home"})
                    home_reply = self._recv_until(ws, "chat", lambda m: m.get("role") == "cozmo" and "casa" in m.get("text", "").lower())
                    self.assertIn("Vuelvo a casa", home_reply["text"])
                    self.assertTrue(hub.robot.telemetry()["on_charger"])
                    self.assertAlmostEqual(hub.robot.telemetry()["pose"]["x"], 0.0, places=1)

                    # Reset clears the house.
                    ws.send_json({"action": "house", "cmd": "reset"})
                    reset_msg = self._recv_until(ws, "house", lambda m: m["house"]["level"] == 0)
                    self.assertEqual(reset_msg["house"]["level"], 0)
            finally:
                hub.memory.close()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_ui_assets_include_house_card_and_3d_house(self):
        from fastapi.testclient import TestClient

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(self._config(Path(tmp)))
            hub = app.state.hub
            try:
                client = TestClient(app)
                html = client.get("/").text
                self.assertIn('id="card-house"', html)
                self.assertIn('id="house-advice-input"', html)
                self.assertIn('id="btn-house-advice"', html)
                self.assertIn('data-house-target="door"', html)
                self.assertIn('data-house-target="fairy"', html)
                self.assertIn('id="house-parts"', html)
                self.assertIn('id="house-progressbar"', html)
                # Embedded 3D preview inside the house section + fullscreen/reset controls + gallery count.
                self.assertIn('id="house-preview"', html)
                self.assertIn('id="house-preview-3d"', html)
                self.assertIn('id="btn-house-3d-expand"', html)
                self.assertIn('id="btn-house-3d-reset"', html)
                self.assertIn('id="house-parts-count"', html)
                self.assertIn('id="house-soul"', html)
                self.assertNotIn('data-help="house_door"', html)
                self.assertNotIn('data-help="house_advice"', html)
                appjs = client.get("/static/app.js").text
                self.assertIn("function renderHouse", appjs)
                self.assertIn("function initHouse", appjs)
                self.assertIn('action: "house"', appjs)
                self.assertIn("__cozmoHouseInteract", appjs)
                self.assertIn("house_title", appjs)
                js3d = client.get("/static/twin3d.js").text
                self.assertIn("createCozmoHouse", js3d)
                self.assertIn("setHouse", js3d)
                self.assertIn("houseAction", js3d)
                self.assertIn("Casa de Cozmo", js3d)
                # Really big empty house shell + real Anki Power Cubes (fiducials/light strips/bumpers).
                self.assertIn("const FLOOR_W = 10.8;", js3d)
                self.assertIn("const FLOOR_D = 7.6;", js3d)
                self.assertIn("const WALL_W = 10.4;", js3d)
                self.assertIn("const WALL_H = 3.70;", js3d)
                self.assertIn("POWER_CUBE_GLYPHS", js3d)
                self.assertIn("buildPowerCube", js3d)
                self.assertIn("paperclip", js3d)
                self.assertIn("anglepoise-lamp", js3d)
                self.assertIn("deli-slicer", js3d)
                self.assertIn("matBumper", js3d)
                self.assertIn("lightMat", js3d)
                # Tough house makeover in the 3D diorama.
                self.assertIn("KEEP OUT", js3d)
                self.assertIn("NO FEAR", js3d)
                self.assertIn("CapsuleGeometry", js3d)
                self.assertIn("matSteel", js3d)
                self.assertIn("matLeather", js3d)
                self.assertIn("dumbbell", js3d)
                self.assertIn("helmet", js3d)
                self.assertIn("No se pudo cargar la vista 3D", html)
                # Only the house grows (x1.16 relative to Cozmo); Cozmo keeps his own size.
                self.assertIn("const HOUSE_SCALE = 1.16;", js3d)
                self.assertIn("root.scale.setScalar(HOUSE_SCALE);", js3d)
                self.assertNotIn("COZMO_SCALE", js3d)
                self.assertNotIn("FOLLOW_ZOOM", js3d)
                self.assertIn("driveLean", js3d)
                # Reusable house-only 3D preview for the house section.
                self.assertIn("initHousePreview3D", js3d)
                self.assertIn("CozmoHouse3D", js3d)
                self.assertIn("__cozmoHousePreviewInfo", js3d)
                self.assertIn("toggleExpand", js3d)
                self.assertIn("house-preview", js3d)
                css = client.get("/static/style.css").text
                self.assertIn(".house-card", css)
                self.assertIn(".house-progress-fill", css)
                # Larger 3D twin viewer so Cozmo's movement reads clearly.
                self.assertIn("flex: 1 1 300px", css)
                self.assertIn("max-width: 560px", css)
                self.assertIn(".house-preview-stage", css)
                self.assertIn(".house-preview.expanded", css)
                self.assertIn(".house-main", css)
                self.assertIn("aspect-ratio: 6 / 5", css)
            finally:
                hub.memory.close()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_twin_session_discard_and_accept_house(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                self.assertTrue(hub._begin_twin_session())
                hub.house.add_advice("Pon una ventana")
                hub.house.add_advice("Añade una puerta")
                hub._save_settings(house=hub.house.to_dict())
                self.assertEqual(hub.house.state["level"], 1)
                self.assertIsNone(settings_mod.load_settings(root / "data").get("house"))
                self.assertTrue(hub._discard_twin_session_sync())
                self.assertEqual(hub.house.state["level"], 0)
                self.assertIsNone(settings_mod.load_settings(root / "data").get("house"))

                self.assertTrue(hub._begin_twin_session())
                hub.house.add_advice("Pon una ventana")
                hub.house.add_advice("Añade una puerta")
                hub._save_settings(house=hub.house.to_dict())
                self.assertTrue(asyncio.run(hub._accept_twin_session()))
                self.assertEqual(hub.house.state["level"], 1)
                saved = settings_mod.load_settings(root / "data")
                self.assertEqual(saved["house"]["level"], 1)
            finally:
                hub.memory.close()
                hub.pet.stop()
                hub.robot.shutdown()


if __name__ == "__main__":
    unittest.main()
