"""Server smoke tests: panel + health endpoints, no robot/Ollama needed.

The app is built with temp dirs and no Vosk model, and the TestClient is
used WITHOUT its context manager so FastAPI startup never runs (no Ollama
probe, no background camera/status loops, no threads touching hardware).
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from companion.config import Config  # noqa: E402
from companion.server import create_app  # noqa: E402


class TestServerSmoke(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        (root / "photos").mkdir()
        (root / "recordings").mkdir()
        config = Config()
        config.photos_dir = root / "photos"
        config.recordings_dir = root / "recordings"
        config.data_dir = root / "data"
        config.vosk_model = None  # no microphone/STT in tests
        config.ollama_url = ""  # offline embeddings (no Ollama dependency)
        self.app = create_app(config)
        self.hub = self.app.state.hub
        self.client = TestClient(self.app)

    def tearDown(self):
        try:
            self.hub.memory.close()
        except Exception:  # noqa: BLE001 - cleanup best effort
            pass
        try:
            self.hub.pet.stop()
        except Exception:  # noqa: BLE001 - cleanup best effort
            pass
        self._tmp.cleanup()

    def test_health(self):
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body.get("app"), "cozmo-companion")
        self.assertIn("version", body)

    def test_panel_index(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Cozmo Companion", resp.text)

    def test_photos_empty(self):
        resp = self.client.get("/api/photos")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"photos": []})

    def test_lifespan_startup_shutdown(self):
        # Entering the context runs lifespan startup (LLM probe + background
        # loops, no robot needed); exiting runs the shutdown path.
        with TestClient(self.app) as client:
            resp = client.get("/api/health")
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json()["status"], "ok")
        self.assertTrue(self.hub._tasks)  # startup created the background loops

    def test_ws_initial_status_has_objects_fields(self):
        with self.client.websocket_connect("/ws") as ws:
            msg = ws.receive_json()
        self.assertIn("objects_available", msg)
        self.assertIn("yolo_model", msg)
        self.assertIsInstance(msg["objects_available"], bool)

    def test_diary_empty(self):
        resp = self.client.get("/api/diary")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["entries"], [])
        self.assertEqual(body["people"], [])


if __name__ == "__main__":
    unittest.main()
