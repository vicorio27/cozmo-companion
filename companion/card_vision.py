"""Read real playing cards from Cozmo's camera for the Blackjack table.

Pipeline (no extra dependencies):
1. OpenCV finds bright playing-card-shaped rectangles in the camera frame.
2. Each card crop is sent to a local Ollama vision model (qwen3.5 has vision)
   asking for just the rank (and suit if it is sure). Ranks are all Blackjack
   needs, and single-card crops are much more reliable than whole-table reads.
3. Falls back to a whole-frame vision read only when no card-shaped rectangle
   is found. The UI always lets the user correct the ranks before playing.
"""
from __future__ import annotations

import base64
import json
import logging
import re
import time
import urllib.request
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from .blackjack import SUITS, normalize_rank

log = logging.getLogger("companion.card_vision")

_VISION_SYSTEM = (
    "You read playing cards. Reply ONLY with compact JSON like "
    '{"rank":"A","suit":"S"} where rank is one of A,2,3,4,5,6,7,8,9,10,J,Q,K '
    "and suit is one of S,H,D,C (or empty if unsure). No prose, no markdown."
)
_FULL_SYSTEM = (
    "You read playing cards left to right from a photo. Reply ONLY with a "
    'JSON array like [{"rank":"A","suit":"S"},{"rank":"7","suit":"H"}]. '
    "Valid ranks: A,2,3,4,5,6,7,8,9,10,J,Q,K; suits: S,H,D,C. No prose."
)


def _decode(jpeg_bytes: bytes, flags: int = cv2.IMREAD_COLOR):
    if not jpeg_bytes:
        return None
    arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
    return cv2.imdecode(arr, flags)


def _iou(a, b) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x1, y1 = max(ax, bx), max(ay, by)
    x2, y2 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    if inter <= 0:
        return 0.0
    return inter / float(aw * ah + bw * bh - inter)


def _box_from_contour(cnt, frame_w: int, frame_h: int) -> Optional[Tuple[int, int, int, int]]:
    area = cv2.contourArea(cnt)
    frame_area = float(frame_w * frame_h)
    if area < max(650.0, frame_area * 0.008) or area > frame_area * 0.55:
        return None
    rect = cv2.minAreaRect(cnt)
    (cx, cy), (rw, rh), _ = rect
    if rw <= 0 or rh <= 0:
        return None
    long_side, short_side = max(rw, rh), min(rw, rh)
    ratio = long_side / max(1.0, short_side)
    # Playing cards are roughly 1.35-1.65 : 1; allow perspective/tilt slack.
    if not (1.05 <= ratio <= 2.35):
        return None
    # Reject thin diagonal lines / weird shapes via fill ratio.
    if area / max(1.0, rw * rh) < 0.62:
        return None
    x, y, w, h = cv2.boundingRect(cv2.boxPoints(rect).astype(np.int32))
    x = max(0, x)
    y = max(0, y)
    w = min(frame_w - x, w)
    h = min(frame_h - y, h)
    if w < 16 or h < 22:
        return None
    return int(x), int(y), int(w), int(h)


def detect_card_boxes(jpeg_bytes: bytes) -> Tuple[List[Tuple[int, int, int, int]], Optional[np.ndarray]]:
    """Find card-like rectangles in a JPEG frame (left-to-right)."""
    img = _decode(jpeg_bytes)
    if img is None:
        return [], None
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    candidates: List[Tuple[int, int, int, int]] = []

    masks = []
    edges = cv2.Canny(blur, 35, 110)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    masks.append(cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2))
    # Pale card faces: low-ish saturation and bright.
    white = cv2.inRange(hsv, (0, 0, 145), (180, 105, 255))
    white = cv2.morphologyEx(white, cv2.MORPH_CLOSE, kernel, iterations=2)
    masks.append(white)
    adaptive = cv2.adaptiveThreshold(
        blur, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 31, 8
    )
    masks.append(cv2.morphologyEx(adaptive, cv2.MORPH_CLOSE, kernel, iterations=1))

    for mask in masks:
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in sorted(contours, key=cv2.contourArea, reverse=True)[:30]:
            box = _box_from_contour(cnt, w, h)
            if not box:
                continue
            x, y, bw, bh = box
            # Also accept 4-point polygon approximated cards when minAreaRect
            # was rejected by rotation (keeps it simple and robust).
            if any(_iou(box, prev) > 0.35 for prev in candidates):
                continue
            candidates.append(box)

    candidates.sort(key=lambda b: (b[0], b[1]))
    # Drop contained/overlapping leftovers after sorting.
    final: List[Tuple[int, int, int, int]] = []
    for box in candidates:
        if any(_iou(box, prev) > 0.35 for prev in final):
            continue
        final.append(box)
    return final[:8], img


def _vision_chat(
    ollama_url: str,
    model: str,
    system: str,
    user_text: str,
    image_bytes: bytes,
    timeout: float = 45.0,
    max_tokens: int = 80,
) -> str:
    b64 = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_text, "images": [b64]},
        ],
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": 0, "num_predict": max_tokens},
    }
    if "qwen" in model.lower():
        payload["think"] = False
    req = urllib.request.Request(
        ollama_url.rstrip("/") + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return ((data.get("message") or {}).get("content") or "").strip()


def _parse_card_json(text: str) -> Optional[dict]:
    raw = (text or "").strip()
    if not raw:
        return None
    # Strip code fences if the model adds them.
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE).strip()
    candidates = []
    try:
        candidates.append(json.loads(raw))
    except Exception:
        pass
    for match in re.finditer(r"\{[^{}]*\}", raw):
        try:
            candidates.append(json.loads(match.group(0)))
        except Exception:
            continue
    for obj in candidates:
        if isinstance(obj, list) and obj:
            obj = obj[0]
        if not isinstance(obj, dict):
            continue
        rank = normalize_rank(obj.get("rank"))
        if not rank:
            continue
        suit = str(obj.get("suit") or "").strip().upper()[:1]
        if suit not in SUITS:
            suit = ""
        return {"rank": rank, "suit": suit}
    # Last-resort: find a rank token in free text.
    m = re.search(r"\b(10|[2-9AJQK])\b", raw.upper())
    if m:
        rank = normalize_rank(m.group(1))
        if rank:
            return {"rank": rank, "suit": ""}
    return None


def _parse_card_list(text: str) -> List[dict]:
    raw = (text or "").strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE).strip()
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            data = [data]
        if isinstance(data, list):
            out = []
            for item in data:
                if isinstance(item, dict):
                    rank = normalize_rank(item.get("rank"))
                    if rank:
                        suit = str(item.get("suit") or "").strip().upper()[:1]
                        out.append({"rank": rank, "suit": suit if suit in SUITS else ""})
            if out:
                return out
    except Exception:
        pass
    # Try picking JSON object chunks.
    out = []
    for match in re.finditer(r"\{[^{}]*\}", raw):
        try:
            obj = json.loads(match.group(0))
        except Exception:
            continue
        if isinstance(obj, dict):
            rank = normalize_rank(obj.get("rank"))
            if rank:
                suit = str(obj.get("suit") or "").strip().upper()[:1]
                out.append({"rank": rank, "suit": suit if suit in SUITS else ""})
    return out


def read_card_rank_from_crop(
    crop_bgr: np.ndarray,
    ollama_url: str = "http://localhost:11434",
    model: str = "qwen3.5:0.8B",
    timeout: float = 40.0,
) -> Optional[dict]:
    """Ask the local vision model for the rank/suit of a single card crop."""
    if crop_bgr is None or crop_bgr.size == 0:
        return None
    # Upscale small QVGA crops a bit so the corner index is easy to read.
    ch, cw = crop_bgr.shape[:2]
    if max(ch, cw) < 240:
        scale = min(2.6, 240.0 / max(1, max(ch, cw)))
        crop_bgr = cv2.resize(
            crop_bgr, (max(1, int(cw * scale)), max(1, int(ch * scale))),
            interpolation=cv2.INTER_CUBIC,
        )
    ok, buf = cv2.imencode(".jpg", crop_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    if not ok:
        return None
    try:
        content = _vision_chat(
            ollama_url, model, _VISION_SYSTEM,
            "Read this playing card.", buf.tobytes(),
            timeout=timeout, max_tokens=40,
        )
    except Exception as e:  # noqa: BLE001
        log.warning("Card vision failed (%s): %s", model, e)
        return None
    return _parse_card_json(content)


def read_cards_from_jpeg(
    jpeg_bytes: bytes,
    ollama_url: str = "http://localhost:11434",
    model: str = "qwen3.5:0.8B",
    timeout: float = 40.0,
    max_cards: int = 6,
) -> dict:
    """Detect cards in a Cozmo camera frame and read their ranks.

    Returns dict with keys: cards (list of {rank, suit, box, ok}), frame_size,
    annotated_jpeg (bytes) and error (str|None).
    """
    boxes, img = detect_card_boxes(jpeg_bytes)
    if img is None:
        return {"cards": [], "frame_size": [0, 0], "annotated_jpeg": b"", "error": "no_frame"}
    h, w = img.shape[:2]
    annotated = img.copy()
    cards: List[dict] = []
    if boxes:
        for idx, (x, y, bw, bh) in enumerate(boxes[:max_cards]):
            pad_x = max(2, int(bw * 0.04))
            pad_y = max(2, int(bh * 0.04))
            x1 = max(0, x - pad_x)
            y1 = max(0, y - pad_y)
            x2 = min(w, x + bw + pad_x)
            y2 = min(h, y + bh + pad_y)
            crop = img[y1:y2, x1:x2]
            parsed = read_card_rank_from_crop(
                crop, ollama_url=ollama_url, model=model, timeout=timeout
            )
            rank = parsed.get("rank") if parsed else None
            suit = parsed.get("suit", "") if parsed else ""
            cards.append({
                "rank": rank,
                "suit": suit,
                "box": [int(x), int(y), int(bw), int(bh)],
                "ok": bool(rank),
            })
            color = (40, 220, 40) if rank else (0, 140, 255)
            cv2.rectangle(annotated, (x, y), (x + bw, y + bh), color, 2)
            label = rank or "?"
            cv2.putText(
                annotated, label, (x + 4, max(18, y - 5)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2, cv2.LINE_AA,
            )
    else:
        # No card-shaped rectangle: try the whole frame once.
        try:
            content = _vision_chat(
                ollama_url, model, _FULL_SYSTEM,
                "List the playing cards visible in this image left to right.",
                jpeg_bytes, timeout=min(timeout, 30.0), max_tokens=120,
            )
            for item in _parse_card_list(content)[:max_cards]:
                cards.append({
                    "rank": item.get("rank"), "suit": item.get("suit", ""),
                    "box": None, "ok": bool(item.get("rank")),
                })
        except Exception as e:  # noqa: BLE001
            log.warning("Full-frame card vision failed: %s", e)
    ok, out_buf = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    return {
        "cards": cards,
        "frame_size": [int(w), int(h)],
        "annotated_jpeg": out_buf.tobytes() if ok else b"",
        "error": None if cards else "no_cards",
    }
