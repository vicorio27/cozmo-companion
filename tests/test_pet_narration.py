"""Pet-mode scene narration tests (no robot/Ollama/camera needed)."""
import random
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion.pet_mode import PetMode, _join_items  # noqa: E402


class FakeRobot:
    connected = True
    camera_enabled = True

    def __init__(self):
        self.said = []
        self.turns = []
        self.drives = []
        self.camera_calls = []

    def say(self, text):
        self.said.append(text)
        return True

    def telemetry(self):
        return {"orientation": "ON_THREADS", "on_charger": False}

    def cube_fresh(self):
        return False

    def submit(self, fn, *args, **kwargs):
        fn(*args, **kwargs)

    def set_camera(self, enabled):
        self.camera_calls.append(enabled)

    def move_head(self, pos):
        pass

    def turn(self, degrees):
        self.turns.append(degrees)

    def drive(self, l, r, duration):
        self.drives.append((l, r, duration))

    def look_around(self):
        pass


class FakeEmotions:
    def __init__(self, emotion="happy"):
        self.emotion = emotion
        self.last_interaction = time.time() - 999.0

    def get(self):
        return self.emotion


def make_pet(robot, emotions, scene_hook, lang="es", savage=False, owner_info=None):
    return PetMode(
        robot,
        emotions,
        lang=lang,
        savage=savage,
        owner_info=owner_info or (lambda: {"faces": 0, "ts": 0.0}),
        scene_hook=scene_hook,
        routines=False,
    )


def scene(objects, **extra):
    data = {"objects": objects, "faces": 0, "ts": time.time(), "camera": True}
    data.update(extra)
    return data


class TestSceneLine(unittest.TestCase):
    def test_single_object_with_direction_es(self):
        robot = FakeRobot()
        pet = make_pet(robot, FakeEmotions(), lambda: None, lang="es")
        line = pet._scene_line(
            scene([{"name": "chair", "direction": "left"}]),
            rng=random.Random(1),
        )
        self.assertIsNotNone(line)
        self.assertIn("una silla", line)
        self.assertIn("a la izquierda", line)

    def test_single_object_en(self):
        robot = FakeRobot()
        pet = make_pet(robot, FakeEmotions(), lambda: None, lang="en")
        line = pet._scene_line(
            scene([{"name": "laptop", "direction": "right"}]),
            rng=random.Random(1),
        )
        self.assertIsNotNone(line)
        self.assertIn("a laptop", line)
        self.assertIn("on the right", line)

    def test_multiple_objects_are_listed_without_duplicates(self):
        robot = FakeRobot()
        pet = make_pet(robot, FakeEmotions(), lambda: None, lang="es")
        line = pet._scene_line(
            scene([
                {"name": "chair", "direction": "left"},
                {"name": "chair", "direction": "right"},
                {"name": "cup", "direction": "center"},
            ]),
            rng=random.Random(3),
        )
        self.assertIsNotNone(line)
        self.assertIn("una silla", line)
        self.assertIn("una taza", line)
        self.assertEqual(line.count("silla"), 1)

    def test_join_items(self):
        self.assertEqual(_join_items(["a", "b"], "es"), "a y b")
        self.assertEqual(_join_items(["a", "b", "c"], "es"), "a, b y c")
        self.assertEqual(_join_items(["a", "b", "c"], "en"), "a, b and c")

    def test_known_person_is_left_to_tracking(self):
        robot = FakeRobot()
        pet = make_pet(robot, FakeEmotions(), lambda: None, lang="es")
        self.assertIsNone(
            pet._scene_line(scene([{"name": "person"}], faces=1, name="Alejo"))
        )

    def test_not_human_correction_filters_person(self):
        robot = FakeRobot()
        pet = make_pet(robot, FakeEmotions(), lambda: None, lang="es")
        self.assertIsNone(
            pet._scene_line(scene([{"name": "person"}], not_human=True))
        )

    def test_empty_scene_only_when_allowed(self):
        robot = FakeRobot()
        pet = make_pet(robot, FakeEmotions(), lambda: None, lang="es")
        self.assertIsNone(pet._scene_line(scene([])))
        self.assertIsNotNone(
            pet._scene_line(scene([]), allow_empty=True, rng=random.Random(1))
        )

    def test_savage_comment_is_used(self):
        robot = FakeRobot()
        pet = make_pet(robot, FakeEmotions(), lambda: None, lang="es", savage=True)
        # Force the comment branch via a deterministic RNG.
        class FixedRng:
            def choice(self, seq):
                return seq[0]

            def random(self):
                return 0.0

        line = pet._scene_line(scene([{"name": "chair"}]), rng=FixedRng())
        self.assertIsNotNone(line)
        self.assertGreater(len(line.split(". ")), 1)


class TestPetNarrationFlow(unittest.TestCase):
    def test_choose_and_run_narrates_seen_objects(self):
        robot = FakeRobot()
        pet = make_pet(
            robot,
            FakeEmotions(),
            lambda: scene([{"name": "chair", "direction": "left"}]),
            lang="es",
        )
        desc = pet._choose_and_run()
        self.assertIsNotNone(desc)
        self.assertIn("narra lo que ve", desc)
        self.assertEqual(len(robot.said), 1)
        self.assertIn("silla", robot.said[0])
        self.assertEqual(pet._last_scene_sig, ("chair",))

    def test_narrate_scene_skips_repeat_until_scene_changes(self):
        robot = FakeRobot()
        current = scene([{"name": "cup"}])
        pet = make_pet(robot, FakeEmotions(), lambda: current, lang="es")
        first = pet._narrate_scene(only_new=True)
        self.assertIsNotNone(first)
        self.assertEqual(len(robot.said), 1)
        # Same objects right away: no repeat.
        self.assertIsNone(pet._narrate_scene(only_new=True))
        self.assertEqual(len(robot.said), 1)
        # New object appears: narrated again.
        current = scene([{"name": "cup"}, {"name": "laptop"}])
        second = pet._narrate_scene(only_new=True)
        self.assertIsNotNone(second)
        self.assertEqual(len(robot.said), 2)
        self.assertIn("portátil", robot.said[1])

    def test_choose_and_run_narrates_changed_scene(self):
        robot = FakeRobot()
        current = scene([{"name": "cup"}])
        pet = make_pet(robot, FakeEmotions(), lambda: current, lang="es")
        pet._last_scene_sig = ("chair",)
        pet._last_narrate_ts = time.time() - 10.0
        desc = pet._choose_and_run()
        self.assertIsNotNone(desc)
        self.assertIn("narra lo que ve", desc)
        self.assertIn("taza", robot.said[0])

    def test_stale_scene_is_ignored(self):
        robot = FakeRobot()
        pet = make_pet(robot, FakeEmotions(), lambda: scene([{"name": "cup"}], ts=time.time() - 600))
        self.assertIsNone(pet._get_scene())

    def test_narrate_updates_timestamps_and_language(self):
        robot = FakeRobot()
        pet = make_pet(
            robot, FakeEmotions(), lambda: scene([{"name": "dog"}]), lang="en"
        )
        line = pet._narrate_scene(only_new=True)
        self.assertIsNotNone(line)
        self.assertIn("a dog", robot.said[0])
        self.assertGreater(pet._last_narrate_ts, 0.0)


class FakeServerRobot:
    connected = True
    camera_enabled = True

    def __init__(self):
        self.camera_calls = []

    def submit(self, fn, *args, **kwargs):
        fn(*args, **kwargs)

    def set_camera(self, enabled):
        self.camera_calls.append(enabled)

    def latest_jpeg(self, quality=60):
        return b"fake-jpeg"

    def latest_jpeg_since(self, since_ts, timeout=3.0, quality=70):
        return b"fake-jpeg"

    def latest_frame_ts(self):
        return time.time()

    def cube_fresh(self):
        return False


class FakeDetector:
    def __init__(self, detections):
        self.detections = detections
        self.calls = 0

    def detect_jpeg(self, jpeg, conf_threshold=0.25):
        self.calls += 1
        return self.detections, (320, 240)


class TestServerSceneInfo(unittest.TestCase):
    def _hub(self):
        import tempfile
        from companion.config import Config
        from companion.server import create_app

        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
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
        hub.robot = FakeServerRobot()
        hub._objects_available = True
        hub._yolo_model_path = Path("models/yolov8n.onnx")
        hub._object_detector = FakeDetector([
            {"name": "cup", "confidence": 0.9, "box": [0, 0, 40, 40]},
            {"name": "cup", "confidence": 0.8, "box": [250, 0, 40, 40]},
            {"name": "laptop", "confidence": 0.7, "box": [260, 100, 50, 40]},
        ])
        return tmp, hub

    def test_scene_info_directions_dedupe_and_cache(self):
        tmp, hub = self._hub()
        try:
            snap = hub._pet_scene_info()
            self.assertTrue(snap["camera"])
            self.assertEqual([o["name"] for o in snap["objects"]], ["cup", "laptop"])
            self.assertEqual(snap["objects"][0]["direction"], "left")
            self.assertEqual(snap["objects"][1]["direction"], "right")
            self.assertTrue(snap["yolo"])
            # Second call inside the cache window must not re-run detection.
            calls = hub._object_detector.calls
            hub._pet_scene_info()
            self.assertEqual(hub._object_detector.calls, calls)
        finally:
            hub.memory.close()
            hub.pet.stop()
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
