"""YOLOv8/OpenCV-DNN object detection tests.

The pure-math parts (letterbox, prediction decoding + NMS) run anywhere
with numpy+cv2 and no model file. The real-model smoke test only runs when
models/yolov8n.onnx is present (the installer downloads it; it is git-ignored).
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion import perception  # noqa: E402
from companion.config import find_yolo_model  # noqa: E402

cv2 = perception.cv2
np = perception.np


@unittest.skipIf(perception.cv2 is None, "opencv not installed")
class TestLetterbox(unittest.TestCase):
    def test_letterbox_shape_pads_and_scale(self):
        image = np.full((240, 320, 3), 255, dtype=np.uint8)
        canvas, scale, pad_x, pad_y = perception.letterbox(image, 640)
        self.assertEqual(canvas.shape, (640, 640, 3))
        self.assertEqual(scale, 2.0)
        self.assertEqual((pad_x, pad_y), (0, 80))
        self.assertEqual(int(canvas[0, 0, 0]), 114)   # padding
        self.assertEqual(int(canvas[320, 320, 0]), 255)  # image content


def _synthetic_output():
    """(84, 4) channels-first YOLOv8-style output for a 320x240 frame.

    Letterbox mapping for that frame: scale=2.0, pad=(0, 80).
    A: person 0.9 at letterbox center (320,340) 200x200 -> orig [110,80,100,100]
    B: person 0.8 overlapping A -> suppressed by NMS
    C: chair  0.6 at letterbox center (100,140) 80x80   -> orig [30,10,40,40]
    D: bus   0.1 -> below the 0.25 confidence threshold
    """
    rows = np.zeros((84, 4), dtype=np.float32)
    rows[0:4, 0] = [320, 340, 200, 200]
    rows[4 + 0, 0] = 0.9
    rows[0:4, 1] = [330, 340, 200, 200]
    rows[4 + 0, 1] = 0.8
    rows[0:4, 2] = [100, 140, 80, 80]
    rows[4 + 56, 2] = 0.6
    rows[0:4, 3] = [320, 320, 100, 100]
    rows[4 + 5, 3] = 0.1
    return rows


@unittest.skipIf(perception.cv2 is None, "opencv not installed")
class TestDecodePredictions(unittest.TestCase):
    def test_coco_names(self):
        self.assertEqual(len(perception.COCO_NAMES), 80)
        self.assertEqual(perception.COCO_NAMES[0], "person")
        self.assertEqual(perception.COCO_NAMES[56], "chair")

    def test_decode_channels_first_with_nms(self):
        dets = perception.decode_predictions(
            _synthetic_output(), (320, 240), scale=2.0, pad_x=0, pad_y=80
        )
        self.assertEqual([d["name"] for d in dets], ["person", "chair"])
        self.assertEqual(dets[0]["box"], [110, 80, 100, 100])
        self.assertAlmostEqual(dets[0]["confidence"], 0.9, places=3)
        self.assertEqual(dets[1]["box"], [30, 10, 40, 40])

    def test_decode_rows_first_layout(self):
        rows_first = np.ascontiguousarray(_synthetic_output().T)
        dets = perception.decode_predictions(
            rows_first, (320, 240), scale=2.0, pad_x=0, pad_y=80
        )
        self.assertEqual(dets[0]["name"], "person")
        self.assertEqual(dets[0]["box"], [110, 80, 100, 100])

    def test_empty_output(self):
        self.assertEqual(
            perception.decode_predictions(
                np.zeros((84, 0), dtype=np.float32), (320, 240), 2.0, 0, 80
            ),
            [],
        )


class TestFindYoloModel(unittest.TestCase):
    def test_env_override_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "m.onnx"
            model.write_bytes(b"x")
            with mock.patch.dict(os.environ, {"COZMO_YOLO_MODEL": str(model)}):
                self.assertEqual(find_yolo_model(), model)

    def test_env_override_missing(self):
        with mock.patch.dict(os.environ, {"COZMO_YOLO_MODEL": "/nonexistent/y.onnx"}):
            self.assertIsNone(find_yolo_model())


@unittest.skipIf(perception.cv2 is None, "opencv not installed")
class TestObjectDetector(unittest.TestCase):
    def test_missing_model_raises_cleanly(self):
        with self.assertRaises(RuntimeError):
            perception.ObjectDetector("/nonexistent/yolov8n.onnx")

    def test_objects_available_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "yolov8n.onnx"
            self.assertFalse(perception.objects_available(model))
            model.write_bytes(b"x")
            self.assertTrue(perception.objects_available(model))

    @unittest.skipIf(find_yolo_model() is None, "yolov8n.onnx not downloaded")
    def test_real_model_blank_frame(self):
        detector = perception.ObjectDetector(find_yolo_model())
        ok, buf = cv2.imencode(".jpg", np.zeros((240, 320, 3), dtype=np.uint8))
        self.assertTrue(ok)
        dets, size = detector.detect_jpeg(buf.tobytes())
        self.assertEqual(size, (320, 240))
        self.assertEqual(dets, [])
        self.assertEqual(detector.detect_jpeg(b"not a jpeg"), ([], (0, 0)))


if __name__ == "__main__":
    unittest.main()
