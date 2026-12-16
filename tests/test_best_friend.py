"""Best-friend features: friendship stats, empathy support, reminders."""
import asyncio
import tempfile
import time
import unittest
from pathlib import Path

from companion.commands import Command, parse
from companion.config import Config
from companion.llm import OllamaClient
from companion.memory import Memory
from companion.server import create_app
from companion.social import (
    CHECKIN_LINES,
    FRIEND_SUPPORT_LINES,
    is_user_down,
    pick_checkin_line,
    pick_friend_support,
)


class TestReminderParsing(unittest.TestCase):
    def test_remind_me_spanish_minutes(self):
        now = time.time()
        cmd = parse("cozmo recuérdame llamar a mamá en 10 minutos")
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.action, "remind_me")
        self.assertEqual(cmd.text, "llamar a mamá")
        self.assertIsNotNone(cmd.due_ts)
        self.assertAlmostEqual(cmd.due_ts, now + 600, delta=10)

    def test_remind_me_tomorrow_and_english(self):
        now = time.time()
        cmd = parse("recuérdame que beba agua mañana")
        self.assertEqual(cmd.action, "remind_me")
        self.assertEqual(cmd.text, "beba agua")
        self.assertGreater(cmd.due_ts, now + 3600)
        cmd_en = parse("remind me to call mom in 2 hours")
        self.assertEqual(cmd_en.action, "remind_me")
        self.assertEqual(cmd_en.text, "call mom")
        self.assertAlmostEqual(cmd_en.due_ts, now + 7200, delta=15)
        cmd_default = parse("remind me to take out the trash")
        self.assertEqual(cmd_default.action, "remind_me")
        self.assertEqual(cmd_default.text, "take out the trash")
        self.assertAlmostEqual(cmd_default.due_ts, now + 3600, delta=15)

    def test_list_reminders_and_fact_anchor(self):
        self.assertEqual(parse("¿qué recordatorios tengo?").action, "list_reminders")
        self.assertEqual(parse("what reminders do i have").action, "list_reminders")
        # Old memory trigger must still work.
        self.assertEqual(parse("recuerda que me gusta el café").action, "remember_fact")
        self.assertEqual(parse("olvida que me gusta el café").action, "forget_fact")
        self.assertEqual(parse("forget that I like coffee").action, "forget_fact")


class TestFriendSupportDetection(unittest.TestCase):
    def test_down_detection(self):
        for text in (
            "estoy triste", "me siento solo", "tuve un mal día",
            "estoy agobiado con el trabajo", "I'm sad", "I feel lonely",
            "I had a rough day", "necesito un abrazo",
        ):
            with self.subTest(text=text):
                self.assertTrue(is_user_down(text))
        for text in (
            "estoy bien", "no estoy triste", "hola amigo", "I'm fine",
            "not sad", "me gusta el café", "¿qué sabes de mí?",
        ):
            with self.subTest(text=text):
                self.assertFalse(is_user_down(text))
        for lang in ("es", "en"):
            self.assertIn(pick_friend_support(lang), FRIEND_SUPPORT_LINES[lang])
            self.assertTrue(pick_checkin_line(lang))
        line = pick_checkin_line("es", name="Alejo", topic="el examen", hours=5)
        self.assertIn("Alejo", line)
        self.assertIn("examen", line)
        for tmpl in CHECKIN_LINES["es"]:
            self.assertNotIn("{", tmpl.format(name="X", hours="5 horas"))
        self.assertEqual(len(CHECKIN_LINES["es"]), len(CHECKIN_LINES["en"]))

    def test_llm_prompt_has_friend_rules(self):
        for personality in ("unleashed", "default"):
            client = OllamaClient("http://localhost:11434", "test-model", personality)
            base = client.build_system_prompt()
            self.assertIn("BEST FRIEND RULE", base)
            self.assertNotIn("FRIEND SUPPORT MODE", base)
            helped = client.build_system_prompt(friend_mode=True)
            self.assertIn("FRIEND SUPPORT MODE", helped)


class TestFriendshipMemory(unittest.TestCase):
    def test_relationship_stats_and_reminders(self):
        with tempfile.TemporaryDirectory() as tmp:
            mem = Memory(Path(tmp) / "m.db")
            try:
                mem.add("user", "hola")
                mem.add("cozmo", "hola humano")
                mem.add_fact("me gusta el café")
                # Duplicate fact (case/accent/punctuation-insensitive) is not stored twice.
                mem.add_fact("Me gusta el cafe.")
                self.assertEqual(len(mem.facts()), 1)
                mem.add_fact("mi color favorito es azul")
                mem.remember_place("object", "cup", direction="left")
                stats = mem.relationship_stats()
                self.assertEqual(stats["days_together"], 1)
                self.assertEqual(stats["user_messages"], 1)
                self.assertEqual(stats["cozmo_messages"], 1)
                self.assertEqual(stats["facts"], 2)
                self.assertEqual(stats["places"], 1)
                self.assertEqual(stats["pending_reminders"], 0)
                self.assertIsNotNone(stats["hours_since_last"])

                # Forget a fact by exact text or substring; RAG entry removed too.
                self.assertEqual(mem.forget_fact("me gusta el cafe"), "me gusta el café")
                self.assertEqual(mem.forget_fact("color favorito"), "mi color favorito es azul")
                self.assertEqual(mem.facts(), [])
                self.assertEqual(mem.rag_counts()["fact"], 0)
                self.assertIsNone(mem.forget_fact("no existe"))

                due = time.time() - 5
                rem = mem.add_reminder("llamar a mamá", due, lang="es")
                self.assertIsNotNone(rem)
                self.assertEqual(len(mem.pending_reminders()), 1)
                self.assertEqual(stats["pending_reminders"], 0)
                due_list = mem.due_reminders()
                self.assertEqual(len(due_list), 1)
                mem.mark_reminder_fired(due_list[0]["id"])
                self.assertEqual(mem.pending_reminders(), [])
                self.assertEqual(mem.due_reminders(), [])
                self.assertEqual(mem.relationship_stats()["pending_reminders"], 0)
            finally:
                mem.close()


class TestBestFriendServer(unittest.TestCase):
    def _config(self, tmp: Path) -> Config:
        (tmp / "photos").mkdir(exist_ok=True)
        (tmp / "recordings").mkdir(exist_ok=True)
        config = Config()
        config.photos_dir = tmp / "photos"
        config.recordings_dir = tmp / "recordings"
        config.data_dir = tmp / "data"
        config.vosk_model = None
        config.ollama_url = ""
        config.lang = "es"
        return config

    def test_friend_support_drops_grudge_and_uses_friend_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = create_app(self._config(Path(tmp))).state.hub
            try:
                hub.llm.set_personality("unleashed")
                asyncio.run(hub.handle_chat("eres un idiota", speak=False))
                self.assertTrue(hub.status()["grudge_active"])

                called = {}

                def fake_chat(text, **kwargs):
                    called["text"] = text
                    called["friend_mode"] = kwargs.get("friend_mode")
                    return ("sad", "Estoy contigo, cuéntame qué te pasa.")

                hub.llm.chat = fake_chat
                hub._llm_ok = True
                hub._llm_checked = time.time()
                asyncio.run(hub.handle_chat("me siento fatal hoy", speak=False))
                self.assertTrue(called.get("friend_mode"))
                self.assertFalse(hub.status()["grudge_active"])
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertIn("cuéntame", last["text"])
                self.assertEqual(last["emotion"], "sad")
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_friend_support_works_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = create_app(self._config(Path(tmp))).state.hub
            try:
                hub._llm_ok = False
                hub._llm_checked = time.time()
                asyncio.run(hub.handle_chat("estoy muy triste hoy", speak=False))
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertIn(last["text"], FRIEND_SUPPORT_LINES["es"])
                self.assertEqual(last["emotion"], "sad")
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_reminders_created_listed_and_fired(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = create_app(self._config(Path(tmp))).state.hub
            try:
                # Typed chat route ("recuérdame ...").
                asyncio.run(hub.handle_chat(
                    "recuérdame llamar a mamá en 10 minutos", speak=False
                ))
                pending = hub.memory.pending_reminders()
                self.assertEqual(len(pending), 1)
                self.assertEqual(pending[0]["text"], "llamar a mamá")
                self.assertEqual(hub.status()["friendship"]["pending_reminders"], 1)

                # Listing command.
                asyncio.run(hub.execute_command(Command("list_reminders", raw="mis recordatorios")))
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertIn("llamar a mamá", last["text"])

                # Force it due and fire via the background check.
                hub.memory._conn.execute("UPDATE reminders SET due_ts = ?", (time.time() - 1,))
                hub.memory._conn.commit()
                asyncio.run(hub._check_due_reminders())
                self.assertEqual(hub.memory.pending_reminders(), [])
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertIn("⏰", last["text"])
                self.assertIn("llamar a mamá", last["text"])

                # "¿Qué sabes de mí?" includes friendship time line.
                answer = hub._memory_answer()
                self.assertIn("Llevamos 1 día", answer)
                self.assertIn("hemos hablado", answer)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_forget_fact_and_friend_checkin_and_stop_speaking(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = create_app(self._config(Path(tmp))).state.hub
            try:
                # Forget a fact via typed chat.
                hub.memory.add_fact("me gusta el café")
                asyncio.run(hub.handle_chat("olvida que me gusta el café", speak=False))
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertIn("olvidado", last["text"])
                self.assertEqual(hub.memory.facts(), [])

                # Proactive check-in when the panel opens after >4 h.
                hub.memory.add("user", "hola")
                hub.memory.add("cozmo", "hola humano")
                with hub.memory._lock:
                    hub.memory._conn.execute(
                        "UPDATE interactions SET ts = ts - ?", (5 * 3600,)
                    )
                    hub.memory._conn.commit()
                before = len(hub.memory.recent(20, kinds=("cozmo",)))
                asyncio.run(hub._maybe_friend_checkin())
                self.assertEqual(hub.emotions.get(), "happy")
                after = hub.memory.recent(20, kinds=("cozmo",))
                self.assertEqual(len(after), before + 1)
                self.assertTrue(any(
                    any(ln.format(name="campeón", hours="") and ln.split("{")[0] in e["text"]
                        for ln in CHECKIN_LINES["es"]) or "¿Cómo" in e["text"]
                    for e in after[-2:]
                ))
                # Immediate second call is throttled by the cooldown/last ts.
                count_now = len(hub.memory.recent(20, kinds=("cozmo",)))
                asyncio.run(hub._maybe_friend_checkin())
                self.assertEqual(len(hub.memory.recent(20, kinds=("cozmo",))), count_now)

                # stop_speaking action: increments epoch, resets pending speech.
                hub._pending_speech = 3
                asyncio.run(hub.dispatch({"action": "stop_speaking"}, None))
                self.assertEqual(hub._pending_speech, 0)
                self.assertGreaterEqual(hub._speech_epoch, 1)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_simple_mode_and_stop_speaking_ui_present(self):
        from fastapi.testclient import TestClient
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "photos").mkdir()
            (root / "recordings").mkdir()
            app = create_app(self._config(root))
            hub = app.state.hub
            try:
                client = TestClient(app)
                html = client.get("/").text
                self.assertIn('id="btn-simple-mode"', html)
                self.assertIn('id="btn-stop-speaking"', html)
                self.assertIn('id="voice-overlay"', html)
                self.assertIn('id="voice-wave"', html)
                self.assertIn('id="voice-mic"', html)
                self.assertIn('id="btn-voice-mode"', html)
                js = client.get("/static/app.js").text
                self.assertIn("simple-mode", js)
                self.assertIn('action: "friend_checkin"', js)
                self.assertIn('action: "stop_speaking"', js)
                self.assertIn("function enterVoiceOverlay", js)
                self.assertIn("function drawVoiceWave", js)
                self.assertIn('$("btn-voice-mode").addEventListener("click", enterVoiceOverlay)', js)
                self.assertIn("enterVoiceOverlay();\n    playTalkChime();", js)
                css = client.get("/static/style.css").text
                self.assertIn("body.simple-mode", css)
                self.assertIn(".voice-overlay", css)
                self.assertIn("@keyframes voiceOrbSpeak", css)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()


if __name__ == "__main__":
    unittest.main()
