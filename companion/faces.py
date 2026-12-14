"""Local face recognition (per-person memory) with OpenCV LBPH.

Explicit enrollment only: the user presses "learn my face", several frames are
captured and stored under ``data/faces/<person>/``. Recognition is 100% local;
nothing leaves the PC. If OpenCV's ``face`` module is missing, the registry
reports itself unavailable and the app keeps working without it.
"""
from __future__ import annotations

import json
import logging
import re
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .perception import FaceDetector, cv2, faces_available, np

log = logging.getLogger("companion.faces")

RECOGNIZE_THRESHOLD = 160.0  # LBPH distance: lower = more similar. Live-tuned:
# correct guesses at arm's length / off-angle measure 120-155, so 85 rejected
# the enrolled owner in pet-mode bursts. Single-person registry trade-off.
FACE_SIZE = (120, 120)


def slugify_face_id(name: str) -> str:
    """Turn a display name into a safe folder/DB id (ascii, lowercase)."""
    clean = unicodedata.normalize("NFKD", (name or "").strip())
    clean = clean.encode("ascii", "ignore").decode("ascii").lower()
    clean = re.sub(r"[^a-z0-9]+", "-", clean).strip("-")
    return clean or "persona"


def recognition_available() -> bool:
    return bool(faces_available() and cv2 is not None and hasattr(cv2, "face"))


class FaceRegistry:
    """LBPH recognizer + on-disk sample store."""

    def __init__(self, base_dir, detector: Optional[FaceDetector] = None) -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.available = recognition_available()
        self._detector = detector
        self._model = None
        self._labels: Dict[int, str] = {}  # label int -> face_id
        self._threshold = RECOGNIZE_THRESHOLD
        if self.available:
            if self._detector is None:
                try:
                    self._detector = FaceDetector(
                        scale_factor=1.1, min_neighbors=3, min_size=(20, 20)
                    )
                except RuntimeError:
                    self.available = False
            self._retrain()

    # -- storage helpers --

    @property
    def _registry_path(self) -> Path:
        return self.base_dir / "registry.json"

    @property
    def _model_path(self) -> Path:
        return self.base_dir / "model.yml"

    def _load_registry(self) -> dict:
        try:
            data = json.loads(self._registry_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save_registry(self, data: dict) -> None:
        try:
            self._registry_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError as e:
            log.warning("Could not save face registry: %s", e)

    def people(self) -> List[dict]:
        """Known faces as stored on disk (face_id, name, samples, label)."""
        raw = self._load_registry().get("people", [])
        out = []
        for entry in raw:
            face_id = entry.get("face_id")
            if not face_id:
                continue
            samples = len(list((self.base_dir / face_id).glob("*.jpg")))
            out.append(
                {
                    "face_id": face_id,
                    "name": entry.get("name", face_id),
                    "samples": samples,
                    "label": entry.get("label"),
                }
            )
        return out

    def _retrain(self) -> bool:
        if not self.available:
            return False
        people = [p for p in self.people() if p["samples"] > 0]
        if not people:
            self._model = None
            self._labels = {}
            return False
        faces, labels = [], []
        for label, person in enumerate(people):
            for sample in sorted((self.base_dir / person["face_id"]).glob("*.jpg")):
                img = cv2.imread(str(sample), cv2.IMREAD_GRAYSCALE)
                if img is None:
                    continue
                faces.append(cv2.resize(img, FACE_SIZE))
                labels.append(label)
            person["label"] = label
        if not faces:
            self._model = None
            self._labels = {}
            return False
        model = cv2.face.LBPHFaceRecognizer_create()
        model.train(faces, np.array(labels))
        try:
            model.save(str(self._model_path))
        except cv2.error as e:
            log.warning("Could not save face model: %s", e)
        self._model = model
        self._labels = {p["label"]: p["face_id"] for p in people}
        data = self._load_registry()
        data["people"] = people
        self._save_registry(data)
        log.info("Face model retrained: %d people, %d samples", len(people), len(faces))
        return True

    # -- face extraction --

    def extract_face(self, jpeg_bytes: bytes):
        """Return (gray_crop_120, box) for the largest face, or (None, None)."""
        if not self.available or self._detector is None or not jpeg_bytes:
            return None, None
        frame = cv2.imdecode(np.frombuffer(jpeg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            return None, None
        gray = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
        try:
            # Thorough multi-variant detection: enrollment/recognition must
            # find faces in the same dim/backlit frames the scan sees.
            boxes, _smiles, _size = self._detector.detect_jpeg_with_smiles(jpeg_bytes)
            if not boxes:
                boxes, _size = self._detector.detect_jpeg(jpeg_bytes)
        except Exception:  # noqa: BLE001
            return None, None
        if not boxes:
            return None, None
        x, y, w, h = boxes[0]  # largest first
        roi = gray[y:y + h, x:x + w]
        if roi.size == 0:
            return None, None
        return cv2.resize(roi, FACE_SIZE), boxes[0]

    # -- enroll / forget --

    def enroll(self, face_id: str, name: str, jpegs: List[bytes]) -> int:
        """Store every frame that contains a face. Returns samples added."""
        if not self.available:
            return 0
        person_dir = self.base_dir / face_id
        person_dir.mkdir(parents=True, exist_ok=True)
        existing = sorted(person_dir.glob("*.jpg"))
        start = len(existing)
        added = 0
        for jpeg in jpegs:
            crop, _box = self.extract_face(jpeg)
            if crop is None:
                continue
            path = person_dir / f"sample_{start + added:03d}.jpg"
            if cv2.imwrite(str(path), crop):
                added += 1
        if not added:
            return 0
        data = self._load_registry()
        people = [p for p in data.get("people", []) if p.get("face_id") != face_id]
        people.append({"face_id": face_id, "name": name})
        data["people"] = people
        self._save_registry(data)
        self._retrain()
        return added

    def forget(self, face_id: str) -> bool:
        """Delete one person's samples and retrain."""
        person_dir = self.base_dir / face_id
        existed = person_dir.exists()
        if existed:
            for sample in person_dir.glob("*"):
                try:
                    sample.unlink()
                except OSError:
                    pass
            try:
                person_dir.rmdir()
            except OSError:
                pass
        data = self._load_registry()
        data["people"] = [
            p for p in data.get("people", []) if p.get("face_id") != face_id
        ]
        self._save_registry(data)
        self._retrain()
        return existed

    def forget_all(self) -> None:
        data = self._load_registry()
        for person in data.get("people", []):
            face_id = person.get("face_id")
            if not face_id:
                continue
            for sample in (self.base_dir / face_id).glob("*"):
                try:
                    sample.unlink()
                except OSError:
                    pass
            try:
                (self.base_dir / face_id).rmdir()
            except OSError:
                pass
        self._save_registry({"people": []})
        self._model = None
        self._labels = {}
        try:
            self._model_path.unlink()
        except OSError:
            pass

    # -- recognize --

    def recognize_detail(self, jpeg_bytes: bytes) -> Tuple[Optional[dict], Optional[str], Optional[float], Optional[tuple]]:
        """Return (match|None, best_guess_name|None, distance|None, box|None)."""
        if not self.available or self._model is None:
            return None, None, None, None
        crop, box = self.extract_face(jpeg_bytes)
        if crop is None:
            return None, None, None, None
        label, distance = self._model.predict(crop)
        face_id = self._labels.get(int(label))
        guess_name = None
        if face_id:
            for person in self.people():
                if person["face_id"] == face_id:
                    guess_name = person["name"]
                    break
        match = None
        if face_id and float(distance) <= self._threshold:
            match = {"face_id": face_id, "name": guess_name or face_id}
        return match, guess_name, float(distance), box

    def recognize(self, jpeg_bytes: bytes) -> Optional[dict]:
        match, _guess, _dist, _box = self.recognize_detail(jpeg_bytes)
        return match
