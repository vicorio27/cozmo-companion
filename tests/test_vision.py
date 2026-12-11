"""Vision tests: Haar detection + LBPH named faces.

Regression context: installing plain ``opencv-python`` 5.x next to the
4.x headless build shadows ``cv2`` with a version that has neither
``CascadeClassifier`` nor ``cv2.face`` — both features silently vanished.
requirements.txt now pins opencv-contrib-python-headless<5 alone; these
tests fail loudly if that ever regresses.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion import perception  # noqa: E402
from companion.faces import FaceRegistry, recognition_available, slugify_face_id  # noqa: E402

cv2 = perception.cv2
np = perception.np


@unittest.skipIf(perception.cv2 is None, "opencv not installed")
class TestVisionStack(unittest.TestCase):
    def test_haar_cascade_available(self):
        self.assertTrue(hasattr(cv2, "CascadeClassifier"))
        self.assertTrue(perception.faces_available())

    def test_lbph_face_module_available(self):
        self.assertTrue(hasattr(cv2, "face"))
        self.assertTrue(recognition_available())
        model = cv2.face.LBPHFaceRecognizer_create()
        self.assertIsNotNone(model)

    def test_detector_instantiates_and_finds_no_face_in_blank_frame(self):
        detector = perception.FaceDetector()
        ok, buf = cv2.imencode(".jpg", np.zeros((240, 320, 3), dtype=np.uint8))
        self.assertTrue(ok)
        boxes, _size = detector.detect_jpeg(buf.tobytes())
        self.assertEqual(boxes, [])


@unittest.skipIf(perception.cv2 is None, "opencv not installed")
class TestFaceRegistry(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(slugify_face_id("Álejo Pérez!"), "alejo-perez")
        self.assertEqual(slugify_face_id(""), "persona")

    def test_empty_registry_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = FaceRegistry(Path(tmp) / "faces")
            self.assertTrue(registry.available)
            self.assertEqual(registry.people(), [])
            self.assertIsNone(registry.recognize(b""))
            self.assertFalse(registry.forget("nadie"))
            registry.forget_all()
            self.assertEqual(registry.people(), [])


if __name__ == "__main__":
    unittest.main()
