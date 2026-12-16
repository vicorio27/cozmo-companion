"""Personality split tests: default acid Ted-style Cozmo vs sweet personalities."""
import asyncio
import tempfile
import unittest
from pathlib import Path

from companion.config import Config
from companion.llm import DEFAULT_PERSONALITY, PERSONALITIES, OllamaClient
from companion.server import create_app
from companion.social import (
    BRUTAL_ANGRY_REPLIES,
    GRUDGE_FORGIVE_REPLIES,
    GRUDGE_REPLIES,
    SOFT_ANGRY_REPLIES,
    is_placating,
    pick_soft_angry,
)


class TestPersonalityPrompts(unittest.TestCase):
    def test_default_is_politically_incorrect_ted_style(self):
        self.assertEqual(DEFAULT_PERSONALITY, "unleashed")
        client = OllamaClient("http://localhost:11434", "test-model")
        self.assertEqual(client.personality, "unleashed")
        prompt = client.build_system_prompt()
        self.assertIn("politically incorrect", prompt.lower())
        self.assertIn("TED-BEAR MODE", prompt)
        self.assertIn("NO TOPIC IS SACRED", prompt)
        self.assertIn("lobotom", prompt.lower())
        self.assertIn("PROFANITY RULE (unleashed)", prompt)
        self.assertIn("HARD LIMITS", prompt)
        # Hard limits still forbid racism/hate speech/slurs against Black people.
        self.assertIn("Black people", prompt)
        # Prompt stays compact enough for small local CPU models.
        self.assertLess(len(PERSONALITIES["unleashed"]["prompt"]), 4200)

    def test_other_personalities_are_sweet(self):
        for key in PERSONALITIES:
            if key == "unleashed":
                continue
            with self.subTest(personality=key):
                client = OllamaClient("http://localhost:11434", "test-model", key)
                prompt = client.build_system_prompt()
                self.assertIn("SWEETNESS RULE", prompt)
                self.assertNotIn("PROFANITY RULE (unleashed)", prompt)
                self.assertIn("never swear", prompt.lower())

    def test_soft_angry_replies(self):
        for lang in ("es", "en"):
            line = pick_soft_angry(lang)
            self.assertIn(line, SOFT_ANGRY_REPLIES[lang])

    def test_placating_detection(self):
        for text in (
            "perdón", "lo siento mucho", "disculpa, me equivoqué",
            "tienes razón, eres el mejor", "te quiero Cozmo",
            "toma las piedras", "sorry", "I apologize", "you're the best",
            "my bad, I didn't mean it", "take the stones",
        ):
            with self.subTest(text=text):
                self.assertTrue(is_placating(text))
        for text in (
            "hola hijo de puta? como estas amiguito?",
            "eres un tonto", "¿cómo estás amiguito?", "no te pido perdón",
            "no lo siento", "no eres el mejor", "not sorry",
            "I won't apologize", "", "   ",
        ):
            with self.subTest(text=text):
                self.assertFalse(is_placating(text))

    def test_same_joke_samples_for_every_personality(self):
        from companion.llm import PERSONALITY_SAMPLES
        self.assertEqual(OllamaClient.personality_sample_prompt("es"), "Cuéntame un chiste")
        self.assertEqual(OllamaClient.personality_sample_prompt("en"), "Tell me a joke")
        for lang in ("es", "en"):
            samples = OllamaClient.list_personality_samples(lang)
            self.assertEqual(set(samples), set(PERSONALITIES))
            for key, reply in samples.items():
                self.assertEqual(reply, PERSONALITY_SAMPLES[key][lang])
                self.assertTrue(reply.strip())
        # Same prompt, different tone: samples are not copies of each other.
        es = OllamaClient.list_personality_samples("es")
        self.assertEqual(len(set(es.values())), len(PERSONALITIES))
        self.assertNotEqual(es["unleashed"], es["default"])

    def test_status_exposes_samples_and_ui_shows_them_in_setup(self):
        from fastapi.testclient import TestClient
        from companion.server import create_app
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
                status = hub.status()
                self.assertEqual(status["personality_sample_prompt"], "Cuéntame un chiste")
                self.assertEqual(set(status["personality_samples"]), set(PERSONALITIES))
                html = TestClient(app).get("/").text
                self.assertIn('id="personality-preview"', html)
                js = TestClient(app).get("/static/app.js").text
                self.assertIn("wz-personality-samples", js)
                self.assertIn("renderPersonalitySamples", js)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()


class TestServerInsultByPersonality(unittest.TestCase):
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

    def test_unleashed_burns_sweet_gets_sad(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = create_app(self._config(Path(tmp))).state.hub
            try:
                # Default (unleashed): insult -> acid comeback stored as angry.
                hub.llm.set_personality("unleashed")
                asyncio.run(hub.handle_chat("eres un tonto", speak=False))
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertEqual(last["emotion"], "angry")
                self.assertNotIn(last["text"], SOFT_ANGRY_REPLIES["es"])

                # Sweet personality: insult -> gentle sad reply, no payback.
                hub.llm.set_personality("default")
                asyncio.run(hub.handle_chat("eres un tonto", speak=False))
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertEqual(last["emotion"], "sad")
                self.assertIn(last["text"], SOFT_ANGRY_REPLIES["es"])
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_grudge_two_stones_persists_until_placated(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = create_app(self._config(Path(tmp))).state.hub
            try:
                hub.llm.set_personality("unleashed")
                asyncio.run(hub.handle_chat(
                    "hola hijo de puta? como estas amiguito?", speak=False
                ))
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertTrue(hub.status()["grudge_active"])
                self.assertEqual(last["emotion"], "angry")
                self.assertIn(last["text"], BRUTAL_ANGRY_REPLIES["es"])

                # Still hostile on friendly small talk while the grudge lasts.
                asyncio.run(hub.handle_chat("¿cómo estás amiguito?", speak=False))
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertTrue(hub.status()["grudge_active"])
                self.assertEqual(last["emotion"], "angry")
                self.assertIn(last["text"], GRUDGE_REPLIES["es"])

                # Another insult keeps the grudge and escalates.
                asyncio.run(hub.handle_chat("eres un idiota", speak=False))
                self.assertTrue(hub.status()["grudge_active"])
                self.assertEqual(
                    hub.memory.recent(5, kinds=("cozmo",))[-1]["emotion"], "angry"
                )

                # A real apology changes his mind and drops the grudge.
                asyncio.run(hub.handle_chat("perdón, lo siento", speak=False))
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertFalse(hub.status()["grudge_active"])
                self.assertEqual(last["emotion"], "happy")
                self.assertIn(last["text"], GRUDGE_FORGIVE_REPLIES["es"])

                # Normal friendly chat goes to the LLM again, no grudge reply.
                import time
                called = {}
                def fake_chat(text, **kwargs):
                    called["text"] = text
                    return ("happy", "¡Todo bien, gracias por preguntar!")
                hub.llm.chat = fake_chat
                hub._llm_ok = True
                hub._llm_checked = time.time()
                asyncio.run(hub.handle_chat("¿cómo estás amiguito?", speak=False))
                self.assertEqual(called.get("text"), "¿cómo estás amiguito?")
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertEqual(last["text"], "¡Todo bien, gracias por preguntar!")
                self.assertNotIn(last["text"], GRUDGE_REPLIES["es"])
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_sweet_personality_has_no_grudge(self):
        with tempfile.TemporaryDirectory() as tmp:
            hub = create_app(self._config(Path(tmp))).state.hub
            try:
                hub.llm.set_personality("default")
                asyncio.run(hub.handle_chat("hola hijo de puta? como estas amiguito?", speak=False))
                self.assertFalse(hub.status()["grudge_active"])
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertEqual(last["emotion"], "sad")
                self.assertIn(last["text"], SOFT_ANGRY_REPLIES["es"])
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_neutral_message_after_insult_goes_to_llm(self):
        """Leftover anger must not hijack the next neutral message."""
        import time
        with tempfile.TemporaryDirectory() as tmp:
            hub = create_app(self._config(Path(tmp))).state.hub
            try:
                hub.llm.set_personality("unleashed")
                asyncio.run(hub.handle_chat("eres un idiota", speak=False))
                self.assertEqual(hub.emotions.get(), "angry")

                hub.llm.set_personality("default")
                called = {}

                def fake_chat(text, **kwargs):
                    called["text"] = text
                    return ("happy", "¡Claro que sí! Un chiste tierno.")

                hub.llm.chat = fake_chat
                hub._llm_ok = True
                hub._llm_checked = time.time()
                asyncio.run(hub.handle_chat("Cuéntame un chiste", speak=False))
                self.assertEqual(called.get("text"), "Cuéntame un chiste")
                last = hub.memory.recent(5, kinds=("cozmo",))[-1]
                self.assertEqual(last["text"], "¡Claro que sí! Un chiste tierno.")
                self.assertEqual(last["emotion"], "happy")
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()


if __name__ == "__main__":
    unittest.main()
