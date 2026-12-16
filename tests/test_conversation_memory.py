"""Conversation memory tests: facts, 'what do you know about me', LLM context."""
import asyncio
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion.commands import Command, parse  # noqa: E402
from companion.config import Config  # noqa: E402
from companion.llm import OllamaClient  # noqa: E402
from companion.memory import Memory  # noqa: E402
from companion.server import create_app  # noqa: E402


class TestMemoryIntents(unittest.TestCase):
    def test_parse_know_me_and_remember_fact(self):
        self.assertEqual(parse("¿qué sabes de mí?").action, "know_me")
        self.assertEqual(parse("que sabes de mi").action, "know_me")
        self.assertEqual(parse("what do you know about me?").action, "know_me")
        self.assertEqual(parse("¿cómo me llamo?").action, "know_me")
        fact = parse("recuerda que me gusta el café")
        self.assertEqual(fact.action, "remember_fact")
        self.assertEqual(fact.text, "me gusta el café")
        fact_en = parse("remember that I have a dog")
        self.assertEqual(fact_en.action, "remember_fact")
        self.assertEqual(fact_en.text.lower(), "i have a dog")
        # Learn-face phrasing is not hijacked by remember facts.
        self.assertEqual(parse("remember my face as Alejo").action, "learn_face")

    def test_llm_system_prompt_includes_knowledge(self):
        client = OllamaClient("http://localhost:11434", "test-model", "default")
        prompt = client.build_system_prompt(
            "Be nice", None, "Name: Alejo; Facts: likes coffee"
        )
        self.assertIn("YOUR MEMORY", prompt)
        self.assertIn("Name: Alejo", prompt)
        self.assertIn("likes coffee", prompt)


class TestConversationMemoryHub(unittest.TestCase):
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

    def test_facts_roundtrip_and_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            mem = Memory(Path(tmp) / "m.db")
            try:
                mem.add_fact("me gusta el café", lang="es")
                mem.add_fact("tengo un perro", lang="es")
                facts = mem.facts()
                self.assertEqual(len(facts), 2)
                self.assertEqual(facts[0]["text"], "tengo un perro")
                mem.clear()
                self.assertEqual(mem.facts(), [])
            finally:
                mem.close()

    def test_memory_answer_lists_profile_facts_places(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub.memory.upsert_person("f1", "Alejo")
                hub.memory.record_meeting("f1", "programación")
                hub.memory.record_meeting("f1")
                hub.memory.set_person_tone("f1", "amigo", topic="programación")
                hub.memory.add_fact("me gusta el café")
                hub.memory.remember_place("object", "cup", direction="left")
                hub.memory.add("user", "hoy hace frío", person_id="f1")
                hub._current_person_id = "f1"
                answer = hub._memory_answer()
                self.assertIn("Alejo", answer)
                self.assertIn("2 veces", answer)
                self.assertIn("programación", answer)
                self.assertIn("me gusta el café", answer)
                self.assertIn("una taza", answer)
                self.assertIn("hoy hace frío", answer)
                # Without a recognized person: honest fallback.
                hub._current_person_id = None
                fallback = hub._memory_answer()
                self.assertIn("no tengo tu cara", fallback)
                self.assertIn("Alejo", fallback)
            finally:
                hub.memory.close()
                hub.pet.stop()

    def test_lexical_memory_search_and_rag_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub.memory.add("user", "Mi perro se llama Toby y le encanta el parque", person_id="f1")
                hub.memory.add("user", "Hoy he comido pasta", person_id="f1")
                hub.memory.add("cozmo", "Qué buen perro, Toby", person_id="f1")
                hits = hub.memory.search("¿te acuerdas de mi perro?", person_id="f1")
                self.assertTrue(hits)
                self.assertTrue(any("Toby" in h["text"] for h in hits))
                self.assertFalse(any("pasta" in h["text"] for h in hits))
                # Unknown words return nothing gracefully.
                self.assertEqual(hub.memory.search("xyzzy"), [])
                hub.memory.remember_place("person", "Alejo", direction="left")
                ctx = hub._memory_knowledge_context("f1", query="¿te acuerdas de mi perro?")
                self.assertIn("Relevant past memories retrieved", ctx)
                self.assertIn("Toby", ctx)
            finally:
                hub.memory.close()
                hub.pet.stop()

    def test_knowledge_context_and_chat_passes_it_to_llm(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub.memory.upsert_person("f1", "Alejo")
                hub.memory.record_meeting("f1", "café")
                hub.memory.add_fact("trabaja de noche")
                hub.memory.remember_place("object", "laptop", direction="right")
                hub.memory.add_activity("narra lo que ve: «Veo un portátil»")
                hub.memory.add("user", "me gusta el cine", person_id="f1")
                hub._current_person_id = "f1"
                ctx = hub._memory_knowledge_context("f1")
                self.assertIn("Name: Alejo", ctx)
                self.assertIn("trabaja de noche", ctx)
                self.assertIn("laptop on the right", ctx)
                self.assertIn("Recent things the user said", ctx)

                hub._llm_ok = True
                hub._llm_checked = time.time()
                hub.llm.chat = mock.MagicMock(return_value=(None, "Hola, Alejo"))
                asyncio.run(hub.handle_chat("¿te acuerdas de mí?"))
                kwargs = hub.llm.chat.call_args.kwargs
                self.assertIn("knowledge", kwargs)
                self.assertIn("Name: Alejo", kwargs["knowledge"])
                self.assertIn("trabaja de noche", kwargs["knowledge"])
            finally:
                hub.memory.close()
                hub.pet.stop()

    def test_remember_fact_command_persists_and_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hub = create_app(self._config(root)).state.hub
            try:
                hub._speak_async = lambda *a, **kw: None
                asyncio.run(hub.execute_command(
                    Command("remember_fact", text="me llamo Alejo", raw="recuerda que me llamo Alejo")
                ))
                self.assertEqual(hub.memory.facts()[0]["text"], "me llamo Alejo")
                # handle_chat routes the memory question without the LLM.
                hub.llm.chat = mock.MagicMock(side_effect=AssertionError("LLM should not be called"))
                asyncio.run(hub.handle_chat("¿qué sabes de mí?"))
                hub.llm.chat.assert_not_called()
                # The factual answer was stored as Cozmo's reply.
                cozmo_msgs = hub.memory.recent(limit=20, kinds=("cozmo",))
                self.assertTrue(any("me llamo Alejo" in m["text"] for m in cozmo_msgs))
            finally:
                hub.memory.close()
                hub.pet.stop()


if __name__ == "__main__":
    unittest.main()
