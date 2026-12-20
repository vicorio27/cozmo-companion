"""Semantic RAG tests: embeddings, vector memory, /api/rag inspector."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion.config import Config  # noqa: E402
from companion.embeddings import Embedder, cosine, hash_embed  # noqa: E402
from companion.memory import Memory, fuse_hybrid_hits  # noqa: E402
from companion.server import create_app  # noqa: E402


class TestEmbeddings(unittest.TestCase):
    def test_hash_embed_deterministic_and_normalized(self):
        a = hash_embed("mi perro Toby juega en el parque")
        b = hash_embed("mi perro Toby juega en el parque")
        self.assertEqual(len(a), 384)
        self.assertAlmostEqual(cosine(a, b), 1.0, places=5)
        c = hash_embed("receta de pasta con tomate")
        self.assertLess(cosine(a, c), 0.5)

    def test_hash_similarity_captures_morphology(self):
        base = hash_embed("mi perro se llama Toby")
        related = hash_embed("mi perrito Toby")
        unrelated = hash_embed("mañana va a llover mucho")
        self.assertGreater(cosine(base, related), cosine(base, unrelated))

    def test_offline_concepts_bridge_synonyms_and_languages(self):
        self.assertGreater(
            cosine(hash_embed("mi perro Toby"), hash_embed("my dog Toby")), 0.4
        )
        self.assertGreater(
            cosine(hash_embed("una taza de café"), hash_embed("a cup of coffee")), 0.35
        )
        self.assertLess(
            cosine(hash_embed("mi perro Toby"), hash_embed("receta de pasta")), 0.25
        )

    def test_embedder_offline_fallback_info(self):
        emb = Embedder(ollama_url="")
        vec = emb.embed("hola mundo")
        self.assertEqual(len(vec), 384)
        info = emb.info()
        self.assertEqual(info["backend"], "hash")
        self.assertIn("local-hash", info["model"])
        self.assertEqual(info["dim"], 384)


class TestSemanticMemory(unittest.TestCase):
    def test_conversation_fact_place_indexing_and_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            mem = Memory(Path(tmp) / "m.db", embedder=Embedder(ollama_url=""))
            try:
                mem.add("user", "Mi perro se llama Toby y le encanta el parque")
                mem.add("user", "Hoy he comido pasta con tomate")
                mem.add_fact("trabajo de noche")
                mem.remember_place("object", "cup", direction="left")
                counts = mem.rag_counts()
                self.assertEqual(counts["conversation"], 2)
                self.assertEqual(counts["fact"], 1)
                self.assertEqual(counts["place"], 1)
                self.assertEqual(counts["all"], 4)

                hits = mem.semantic_search("¿te acuerdas de mi perrito?", limit=3)
                self.assertTrue(hits)
                self.assertTrue(any("Toby" in h["text"] for h in hits))
                self.assertEqual(hits[0]["kind"], "conversation")

                fact_hits = mem.semantic_search("¿en qué trabajas?", limit=3)
                self.assertTrue(any(h["kind"] == "fact" for h in fact_hits))

                entries = mem.rag_entries(kind="fact")
                self.assertEqual(len(entries), 1)
                self.assertEqual(entries[0]["text"], "trabajo de noche")
                self.assertEqual(entries[0]["kind"], "fact")
                self.assertIn("time", entries[0])

                searched = mem.rag_entries(query="perro Toby")
                self.assertTrue(any("Toby" in e["text"] for e in searched))

                # Place upsert updates the existing RAG row instead of duplicating.
                mem.remember_place("object", "cup", direction="right")
                self.assertEqual(mem.rag_counts()["place"], 1)
                place_texts = [e["text"] for e in mem.rag_entries(kind="place")]
                self.assertIn("right", " ".join(place_texts))

                # clear() wipes RAG memories too.
                mem.clear()
                self.assertEqual(mem.rag_counts()["all"], 0)
            finally:
                mem.close()

    def test_hybrid_rrf_fusion_prefers_agreement_and_merges_duplicates(self):
        sem = [
            {"text": "A mi perro Toby le gusta el parque", "score": 0.91,
             "kind": "conversation", "id": 1},
            {"text": "Trabajo de noche en un hospital", "score": 0.80,
             "kind": "fact", "id": 2},
        ]
        lex = [
            {"text": "a mi perro toby le gusta el parque!", "score": 3.0, "kind": "user"},
            {"text": "Hoy he comido pasta con tomate", "score": 2.5, "kind": "user"},
        ]
        fused = fuse_hybrid_hits(sem, lex, limit=3)
        self.assertEqual(len(fused), 3)  # duplicate collapsed into one hit
        self.assertIn("Toby", fused[0]["text"])
        self.assertEqual(fused[0]["sources"], ["semantic", "lexical"])
        self.assertEqual(fused[0]["semantic_score"], 0.91)
        self.assertEqual(fused[0]["lexical_score"], 3.0)
        self.assertGreater(fused[0]["score"], fused[1]["score"])
        # Same rank on single channels: semantic weight outranks lexical.
        self.assertEqual(fused[1]["kind"], "fact")
        self.assertEqual(fused[1]["sources"], ["semantic"])
        self.assertEqual(fused[2]["sources"], ["lexical"])
        self.assertNotIn("_rrf", fused[0])

    def test_hybrid_search_fuses_rag_facts_and_chats(self):
        with tempfile.TemporaryDirectory() as tmp:
            mem = Memory(Path(tmp) / "m.db", embedder=Embedder(ollama_url=""))
            try:
                mem.add("user", "Mi perro se llama Toby y le encanta el parque")
                mem.add("user", "Hoy he comido pasta con tomate")
                mem.add_fact("trabajo de noche")
                mem.remember_place("object", "cup", direction="left")

                self.assertIn("trabajo de noche",
                              [h["text"] for h in mem.lexical_rag_search("trabajo noche")])
                hits = mem.hybrid_search("¿te acuerdas de mi perro Toby?", limit=3)
                self.assertTrue(hits)
                self.assertTrue(any("Toby" in h["text"] for h in hits))
                self.assertTrue(all("sources" in h and "score" in h for h in hits))
                self.assertTrue(all(0.0 < h["score"] <= 1.5 for h in hits))
                self.assertTrue(any("semantic" in h["sources"] for h in hits))
                self.assertTrue(any("lexical" in h["sources"] for h in hits))

                fact_hits = mem.hybrid_search("¿en qué trabajo por la noche?", limit=3)
                self.assertTrue(any(h.get("kind") == "fact" and "trabajo" in h["text"]
                                    for h in fact_hits))
                self.assertEqual(mem.hybrid_search("   "), [])
            finally:
                mem.close()

    def test_person_filter_in_semantic_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            mem = Memory(Path(tmp) / "m.db", embedder=Embedder(ollama_url=""))
            try:
                mem.add("user", "a mi me gusta el cine", person_id="p1")
                mem.add("user", "a mi me gusta el cine tambien", person_id="p2")
                hits = mem.semantic_search("me gusta el cine", person_id="p1", limit=5)
                self.assertTrue(hits)
                self.assertTrue(all(h["person_id"] in (None, "p1") for h in hits))
            finally:
                mem.close()


    def test_reindex_migrates_vectors_after_backend_change(self):
        class FakeEmbedder:
            def __init__(self):
                self.backend = "fake"
                self.model = "fake-8"
                self.dim = 8

            def info(self):
                return {"backend": self.backend, "model": self.model, "dim": self.dim}

            def probe(self):
                return False

            def embed(self, text):
                raw = hash_embed(text, 8)
                return [float(x) for x in raw]

            def embed_many(self, texts, batch_size=16):
                return [self.embed(t) for t in texts]

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.db"
            mem = Memory(path, embedder=Embedder(ollama_url=""))
            mem.add("user", "mi perro Toby")
            mem.add_fact("me gusta el cafe")
            mem.remember_place("object", "cup", direction="left")
            old_models = mem.rag_embedding_models()
            self.assertEqual(len(old_models), 1)
            self.assertIn("local-hash", old_models[0])
            mem.close()

            # Opening with a different embedding model triggers a backfill of
            # mismatched model/dim rows while preserving row count and content.
            migrated_mem = Memory(path, embedder=FakeEmbedder())
            try:
                migrated = migrated_mem.reindex_rag_if_needed()
                self.assertEqual(migrated, 3)
                self.assertEqual(migrated_mem.rag_embedding_models(), ["fake-8"])
                self.assertEqual(migrated_mem.rag_counts()["all"], 3)
                # Nothing left to migrate on the next call.
                self.assertEqual(migrated_mem.reindex_rag_if_needed(), 0)
                hits = migrated_mem.semantic_search("perro Toby")
                self.assertTrue(hits)
            finally:
                migrated_mem.close()

    def test_legacy_database_backfills_rag_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "m.db"
            mem = Memory(path, embedder=Embedder(ollama_url=""))
            mem.add("user", "hola me llamo Alejo")
            mem.add_fact("me gusta el cafe")
            mem.remember_place("object", "cup", direction="left")
            # Simulate a pre-RAG database: wipe the new table, reopen.
            with mem._lock:
                mem._conn.execute("DELETE FROM rag_memories")
                mem._conn.commit()
            mem.close()
            reopened = Memory(path, embedder=Embedder(ollama_url=""))
            try:
                counts = reopened.rag_counts()
                self.assertEqual(counts["conversation"], 1)
                self.assertEqual(counts["fact"], 1)
                self.assertEqual(counts["place"], 1)
                hits = reopened.semantic_search("Alejo")
                self.assertTrue(any("Alejo" in h["text"] for h in hits))
            finally:
                reopened.close()


class TestRagApi(unittest.TestCase):
    def test_rag_endpoint_and_knowledge_context(self):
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
                hub.memory.add("user", "mi gato se llama Misi", person_id="p1")
                hub.memory.add_fact("vivo cerca del parque")
                hub.memory.remember_place("object", "book", direction="center")
                client = TestClient(app)
                body = client.get("/api/rag").json()
                self.assertEqual(body["backend"], "hash")
                self.assertIn("embed_model", body)
                self.assertEqual(body["counts"]["all"], 3)
                self.assertEqual(len(body["entries"]), 3)
                # Filter + semantic query
                facts = client.get("/api/rag?kind=fact").json()
                self.assertEqual([e["text"] for e in facts["entries"]], ["vivo cerca del parque"])
                searched = client.get("/api/rag?q=gato").json()
                self.assertTrue(any("Misi" in e["text"] for e in searched["entries"]))
                self.assertTrue(all("score" in e for e in searched["entries"]))
                # Knowledge block includes hybrid retrieval section.
                ctx = hub._memory_knowledge_context("p1", query="¿cómo se llama mi gato?")
                self.assertIn("semantic + lexical", ctx)
                self.assertIn("RRF", ctx)
                self.assertIn("Misi", ctx)
            finally:
                hub.memory.close()
                hub.pet.stop()


if __name__ == "__main__":
    unittest.main()
