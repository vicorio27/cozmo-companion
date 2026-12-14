"""Camera-based perception: face detection with OpenCV Haar cascades.

OpenCV is imported lazily — the app runs normally without it, just with the
face-detection toggle hidden. The cascade ships inside the opencv package,
so no model download is required.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional, Tuple

log = logging.getLogger("companion.perception")

try:
    import cv2
    import numpy as np

    HAS_CV2 = True
except ImportError:
    cv2 = None  # type: ignore
    np = None  # type: ignore
    HAS_CV2 = False

# (x, y, w, h) in pixels of the analyzed frame.
FaceBox = Tuple[int, int, int, int]


def faces_available() -> bool:
    """True if OpenCV and a Haar cascade are usable."""
    if not HAS_CV2 or not hasattr(cv2, "CascadeClassifier"):
        # OpenCV 5.x dropped CascadeClassifier; requirements pins contrib 4.x.
        return False
    try:
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        cascade = cv2.CascadeClassifier(cascade_path)
        return not cascade.empty()
    except Exception:  # noqa: BLE001
        return False


class FaceDetector:
    """Detects faces in JPEG frames from Cozmo's camera."""

    def __init__(
        self,
        scale_factor: float = 1.2,
        min_neighbors: int = 5,
        min_size: Tuple[int, int] = (30, 30),
    ) -> None:
        if not HAS_CV2 or not hasattr(cv2, "CascadeClassifier"):
            raise RuntimeError(
                "opencv 4.x contrib no disponible (CascadeClassifier ausente; "
                "pip install -r requirements.txt — no opencv-python 5.x)"
            )
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self._cascade = cv2.CascadeClassifier(cascade_path)
        if self._cascade.empty():
            raise RuntimeError("No se pudo cargar el clasificador Haar")
        alt_path = cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml"
        self._cascade_alt = cv2.CascadeClassifier(alt_path)
        if self._cascade_alt.empty():
            self._cascade_alt = None
        smile_path = cv2.data.haarcascades + "haarcascade_smile.xml"
        self._smile = cv2.CascadeClassifier(smile_path)
        if self._smile.empty():
            self._smile = None
        self._scale = scale_factor
        self._neighbors = min_neighbors
        self._min_size = min_size

    def _decode(self, jpeg_bytes: bytes):
        frame = cv2.imdecode(np.frombuffer(jpeg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            return None, (0, 0)
        height, width = frame.shape[:2]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return gray, (width, height)

    @staticmethod
    def _variants(gray):
        """Image variants that make faces detectable in dim/uneven light."""
        eq = cv2.equalizeHist(gray)
        variants = [eq]
        try:
            variants.append(cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(gray))
        except cv2.error:
            pass
        # Brighten gamma then equalize: rescues faces in dark rooms.
        lut = np.array(
            [((i / 255.0) ** 0.45) * 255 for i in range(256)], dtype=np.uint8
        )
        variants.append(cv2.equalizeHist(cv2.LUT(gray, lut)))
        return variants

    @staticmethod
    def _merge_boxes(boxes: List[FaceBox]) -> List[FaceBox]:
        """Deduplicate overlapping detections, keeping the largest first."""
        kept: List[FaceBox] = []
        for box in sorted(boxes, key=lambda b: b[2] * b[3], reverse=True):
            x, y, w, h = box
            cx, cy = x + w / 2, y + h / 2
            duplicate = False
            for kx, ky, kw, kh in kept:
                kcx, kcy = kx + kw / 2, ky + kh / 2
                overlap_x = max(0, min(x + w, kx + kw) - max(x, kx))
                overlap_y = max(0, min(y + h, ky + kh) - max(y, ky))
                iou = (overlap_x * overlap_y) / max(
                    1, w * h + kw * kh - overlap_x * overlap_y
                )
                if iou > 0.4 or (
                    abs(cx - kcx) < min(w, kw) * 0.5
                    and abs(cy - kcy) < min(h, kh) * 0.5
                ):
                    duplicate = True
                    break
            if not duplicate:
                kept.append(box)
        return sorted(kept, key=lambda b: b[2] * b[3], reverse=True)

    def _detect_faces(self, gray, thorough: bool = False) -> List[FaceBox]:
        if not thorough:
            faces = self._cascade.detectMultiScale(
                cv2.equalizeHist(gray),
                scaleFactor=self._scale,
                minNeighbors=self._neighbors,
                minSize=self._min_size,
            )
            return sorted(
                ((int(x), int(y), int(w), int(h)) for x, y, w, h in faces),
                key=lambda b: b[2] * b[3],
                reverse=True,
            )
        # Thorough mode (social scan): several contrast variants and both
        # cascades, merged. Slower but finds faces in dark/uneven frames.
        found: List[FaceBox] = []
        cascades = [self._cascade] + (
            [self._cascade_alt] if self._cascade_alt is not None else []
        )
        for variant in self._variants(gray):
            for cascade in cascades:
                faces = cascade.detectMultiScale(
                    variant,
                    scaleFactor=self._scale,
                    minNeighbors=self._neighbors,
                    minSize=self._min_size,
                )
                found.extend(
                    (int(x), int(y), int(w), int(h)) for x, y, w, h in faces
                )
        return self._merge_boxes(found)

    def detect_jpeg(self, jpeg_bytes: bytes) -> Tuple[List[FaceBox], Tuple[int, int]]:
        """Detect faces in a JPEG image.

        Returns (faces, (frame_width, frame_height)). Faces are sorted by
        area, largest first. Coordinates refer to the decoded frame.
        """
        gray, size = self._decode(jpeg_bytes)
        if gray is None:
            return [], (0, 0)
        return self._detect_faces(gray), size

    def detect_jpeg_with_smiles(
        self, jpeg_bytes: bytes
    ) -> Tuple[List[FaceBox], int, Tuple[int, int]]:
        """Detect faces and how many of them appear to be smiling.

        Returns (faces, smiling_faces, (width, height)).
        """
        gray, size = self._decode(jpeg_bytes)
        if gray is None:
            return [], 0, (0, 0)
        boxes = self._detect_faces(gray, thorough=True)
        boxes = [b for b in boxes if b[3] > 0 and 0.6 <= b[2] / b[3] <= 1.5]
        smiles = 0
        if self._smile is not None:
            eq = cv2.equalizeHist(gray)
            for x, y, w, h in boxes:
                roi = eq[y:y + h, x:x + w]
                if roi.size == 0:
                    continue
                found = self._smile.detectMultiScale(
                    roi, scaleFactor=1.7, minNeighbors=20, minSize=(15, 15)
                )
                if len(found):
                    smiles += 1
        return boxes, smiles, size


# ---------------------------------------------------------------------------
# Generic object detection: YOLOv8 ONNX through OpenCV DNN (no torch needed)
# ---------------------------------------------------------------------------

COCO_NAMES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train",
    "truck", "boat", "traffic light", "fire hydrant", "stop sign",
    "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow",
    "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella", "handbag",
    "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball", "kite",
    "baseball bat", "baseball glove", "skateboard", "surfboard",
    "tennis racket", "bottle", "wine glass", "cup", "fork", "knife", "spoon",
    "bowl", "banana", "apple", "sandwich", "orange", "broccoli", "carrot",
    "hot dog", "pizza", "donut", "cake", "chair", "couch", "potted plant",
    "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote",
    "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear",
    "hair drier", "toothbrush",
]

YOLO_INPUT_SIZE = 640


def objects_available(model_path=None) -> bool:
    """True if OpenCV DNN is present and a YOLO model file exists."""
    if not HAS_CV2 or not hasattr(cv2, "dnn") or model_path is None:
        return False
    try:
        return Path(model_path).is_file()
    except (TypeError, ValueError):
        return False


def letterbox(image, size: int = YOLO_INPUT_SIZE, pad_value: int = 114):
    """Resize ``image`` into a centered ``size``x``size`` canvas (YOLO style).

    Returns (canvas, scale, pad_x, pad_y) where scale/pads map model-input
    coordinates back to the original frame: orig = (input - pad) / scale.
    """
    height, width = image.shape[:2]
    scale = min(size / width, size / height)
    new_w, new_h = int(round(width * scale)), int(round(height * scale))
    resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    pad_x, pad_y = (size - new_w) // 2, (size - new_h) // 2
    if image.ndim == 3:
        canvas = np.full((size, size, image.shape[2]), pad_value, dtype=np.uint8)
    else:
        canvas = np.full((size, size), pad_value, dtype=np.uint8)
    canvas[pad_y:pad_y + new_h, pad_x:pad_x + new_w] = resized
    return canvas, scale, pad_x, pad_y


def decode_predictions(output, frame_size, scale, pad_x, pad_y,
                       conf_threshold: float = 0.25, nms_threshold: float = 0.45):
    """Decode raw Ultralytics YOLOv8 ONNX output into detections.

    Accepts channels-first ``(84, N)`` or rows-first ``(N, 84)`` arrays
    (with or without a leading batch dim). Each row is
    ``[cx, cy, w, h, score_class0 ... score_class79]`` in letterboxed input
    pixels. Exports that carry a separate objectness column (85 wide) are
    tolerated: objectness multiplies the class scores.

    Returns dicts ``{name, class_id, confidence, box: [x, y, w, h]}`` in
    original frame coordinates, sorted by confidence descending.
    """
    if np is None:
        return []
    arr = np.asarray(output, dtype=np.float32)
    if arr.ndim == 3:
        arr = arr[0]
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    if arr.ndim != 2 or arr.size == 0:
        return []
    if arr.shape[0] in (84, 85) and arr.shape[1] not in (84, 85):
        arr = arr.T
    width, height = frame_size
    boxes, class_ids, confidences = [], [], []
    for row in arr:
        if row.shape[0] >= 85:
            objectness = float(row[4])
            scores = row[5:85] * objectness
        elif row.shape[0] >= 84:
            scores = row[4:84]
        else:
            continue
        class_id = int(np.argmax(scores))
        confidence = float(scores[class_id])
        if confidence < conf_threshold:
            continue
        cx, cy, w, h = (float(v) for v in row[:4])
        x0 = (cx - w / 2 - pad_x) / scale
        y0 = (cy - h / 2 - pad_y) / scale
        x1 = (cx + w / 2 - pad_x) / scale
        y1 = (cy + h / 2 - pad_y) / scale
        x0, y0 = max(0.0, x0), max(0.0, y0)
        x1, y1 = min(float(width), x1), min(float(height), y1)
        if x1 <= x0 or y1 <= y0:
            continue
        boxes.append([x0, y0, x1 - x0, y1 - y0])
        class_ids.append(class_id)
        confidences.append(confidence)
    if not boxes or not hasattr(cv2, "dnn"):
        return []
    indices = cv2.dnn.NMSBoxes(boxes, confidences, conf_threshold, nms_threshold)
    if indices is None or len(indices) == 0:
        return []
    detections = []
    for idx in np.asarray(indices).flatten():
        i = int(idx)
        x, y, w, h = boxes[i]
        detections.append({
            "name": COCO_NAMES[class_ids[i]],
            "class_id": class_ids[i],
            "confidence": round(confidences[i], 4),
            "box": [int(round(x)), int(round(y)), int(round(w)), int(round(h))],
        })
    return sorted(detections, key=lambda d: d["confidence"], reverse=True)


class ObjectDetector:
    """On-demand generic object detection on a Cozmo camera frame (YOLOv8)."""

    def __init__(self, model_path, input_size: int = YOLO_INPUT_SIZE) -> None:
        if not HAS_CV2 or not hasattr(cv2, "dnn"):
            raise RuntimeError(
                "opencv dnn no disponible (instala opencv-contrib-python-headless<5)"
            )
        path = Path(model_path) if model_path else None
        if path is None or not path.is_file():
            raise RuntimeError(f"Modelo YOLO no encontrado: {model_path}")
        self.model_path = path
        self.input_size = int(input_size)
        self._net = cv2.dnn.readNetFromONNX(str(path))
        self._net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        self._net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)

    def detect_jpeg(self, jpeg_bytes: bytes, conf_threshold: float = 0.25,
                    nms_threshold: float = 0.45):
        """Detect known objects in a JPEG frame.

        Returns (detections, (frame_width, frame_height)); detections are
        ``{name, class_id, confidence, box: [x, y, w, h]}`` sorted by
        confidence, boxes in original frame pixels.
        """
        if not jpeg_bytes:
            return [], (0, 0)
        frame = cv2.imdecode(np.frombuffer(jpeg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            return [], (0, 0)
        height, width = frame.shape[:2]
        letterboxed, scale, pad_x, pad_y = letterbox(frame, self.input_size)
        blob = cv2.dnn.blobFromImage(
            letterboxed, 1.0 / 255.0, (self.input_size, self.input_size),
            swapRB=True, crop=False,
        )
        self._net.setInput(blob)
        output = self._net.forward()
        detections = decode_predictions(
            output, (width, height), scale, pad_x, pad_y,
            conf_threshold=conf_threshold, nms_threshold=nms_threshold,
        )
        return detections, (width, height)


def _best_cube_quad(mask, width: int, height: int, lit: bool) -> Optional[dict]:
    frame_area = float(width * height)
    blurred = cv2.GaussianBlur(mask, (5, 5), 0)
    contours, _hier = cv2.findContours(blurred, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best = None
    for cnt in contours:
        area = cv2.contourArea(cnt)
        ratio = area / frame_area
        if not (0.006 <= ratio <= 0.30):
            continue
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
        hull_area = cv2.contourArea(cv2.convexHull(cnt))
        solidity = area / hull_area if hull_area > 0 else 0.0
        if len(approx) != 4 and solidity < 0.75:
            continue
        x, y, w, h = cv2.boundingRect(cnt)
        if h == 0 or not (0.5 <= w / h <= 2.0):
            continue
        cand = {
            "cx": (x + w / 2) / width,
            "cy": (y + h / 2) / height,
            "area_ratio": ratio,
            "box": (int(x), int(y), int(w), int(h)),
            "lit": lit,
        }
        if best is None or ratio > best["area_ratio"]:
            best = cand
    return best


def detect_cube_jpeg(jpeg_bytes: bytes) -> Optional[dict]:
    """Best-effort cube detector for Cozmo's cube-play modes.

    Pass 1 (lit): bright glowing face patches (grayscale > 185).
    Pass 2 (unlit): the cube's pale faces / saturated pip colors in room
    light — a switched-off cube must still be findable by gaze. Returns
    {cx, cy (0..1), area_ratio, box, lit} for the largest candidate, or
    None. Callers verify on a second frame.
    """
    if not HAS_CV2 or not jpeg_bytes:
        return None
    frame = cv2.imdecode(np.frombuffer(jpeg_bytes, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if frame is None:
        return None
    height, width = frame.shape[:2]
    _ret, bright = cv2.threshold(frame, 185, 255, cv2.THRESH_BINARY)
    best = _best_cube_quad(bright, width, height, lit=True)
    if best is not None:
        return best
    color = cv2.imdecode(np.frombuffer(jpeg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if color is None:
        return None
    hsv = cv2.cvtColor(color, cv2.COLOR_BGR2HSV)
    sat, val = hsv[:, :, 1], hsv[:, :, 2]
    # Pale unlit faces (gray > 140) or the saturated pip colors on them.
    mask = np.where(((sat > 70) & (val > 60)) | (frame > 140), 255, 0).astype(np.uint8)
    return _best_cube_quad(mask, width, height, lit=False)


def turn_angle_for_face(face: FaceBox, frame_width: int, max_angle: float = 35.0) -> Optional[float]:
    """Compute a small turn to center the largest face.

    Positive = turn left (face is left of center), negative = right.
    Returns None when the face is already roughly centered.
    """
    if frame_width <= 0:
        return None
    x, _, w, _ = face
    offset = (x + w / 2 - frame_width / 2) / (frame_width / 2)  # -1..1
    if abs(offset) < 0.25:
        return None
    # Robot turns left with positive angles; a face on the left (offset<0)
    # needs a positive (left) turn.
    return max(-max_angle, min(max_angle, -offset * max_angle))
