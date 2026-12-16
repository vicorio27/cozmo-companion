"""Eye expressions for Cozmo's OLED face.

Cozmo's panel is a 128x32 (interlaced from 128x64) monochrome OLED and the
protocol only carries 1 bit per pixel: software controls which pixels are on,
but the blue color itself is fixed by the hardware. These expressions change
the *shape* of the eyes, not their color.
"""
from __future__ import annotations

import io
from functools import lru_cache
from typing import Dict, Optional

from PIL import Image, ImageDraw, ImageFont

WIDTH = 128
HEIGHT = 32
# Cozmo's OLED is a fixed blue; these colors are only for UI previews.
OLED_ON_RGB = (63, 208, 255)
OLED_OFF_RGB = (3, 8, 14)

LEFT_EYE = (22, 5, 54, 27)
RIGHT_EYE = (74, 5, 106, 27)

EXPRESSIONS: Dict[str, dict] = {
    "auto": {"es": "Automática", "en": "Auto"},
    "neutral": {"es": "Normal", "en": "Neutral"},
    "happy": {"es": "Feliz", "en": "Happy"},
    "angry": {"es": "Enfadado", "en": "Angry"},
    "sad": {"es": "Triste", "en": "Sad"},
    "sleepy": {"es": "Sueño", "en": "Sleepy"},
    "love": {"es": "Corazón", "en": "Heart"},
    "wink": {"es": "Guiño", "en": "Wink"},
    "dizzy": {"es": "Mareado", "en": "Dizzy"},
    "surprised": {"es": "Sorprendido", "en": "Surprised"},
    "confused": {"es": "Confundido", "en": "Confused"},
    "smug": {"es": "Presumido", "en": "Smug"},
    "scared": {"es": "Asustado", "en": "Scared"},
    "focused": {"es": "Concentrado", "en": "Focused"},
    "excited": {"es": "Emocionado", "en": "Excited"},
}


def expression_list(lang: str = "es") -> Dict[str, str]:
    """Expression id -> localized label, for the UI."""
    return {key: item.get(lang, item["en"]) for key, item in EXPRESSIONS.items()}


def render_text(text: str) -> Optional[Image.Image]:
    """Render short text (e.g. a name) big and centered on the 128x32 OLED."""
    clean = "".join(ch for ch in (text or "").upper() if ch.isprintable()).strip()[:14]
    if not clean:
        return None
    big = Image.new("1", (256, 64), color=0)
    draw = ImageDraw.Draw(big)
    try:
        font = ImageFont.load_default(size=30)
    except TypeError:  # older Pillow without size arg
        font = ImageFont.load_default()
    try:
        bbox = draw.textbbox((0, 0), clean, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x, y = (256 - tw) // 2 - bbox[0], (64 - th) // 2 - bbox[1]
    except Exception:  # noqa: BLE001
        x, y = 16, 18
    draw.text((x, y), clean, font=font, fill=1)
    return big.resize((WIDTH, HEIGHT), Image.NEAREST)


def render(expression: str) -> Optional[Image.Image]:
    """Return a 128x32 binary image for the given expression, or None."""
    if expression not in EXPRESSIONS or expression == "auto":
        return None
    im = Image.new("1", (WIDTH, HEIGHT), color=0)
    draw = ImageDraw.Draw(im)
    boxes = (LEFT_EYE, RIGHT_EYE)

    if expression == "neutral":
        for box in boxes:
            draw.rounded_rectangle(box, radius=9, fill=1)
    elif expression == "happy":
        for box in boxes:
            draw.arc(box, start=180, end=360, fill=1, width=6)
    elif expression == "angry":
        left, right = boxes
        draw.polygon(
            [(left[0], 7), (left[2], 17), (left[2], 26), (left[0], 24)], fill=1
        )
        draw.polygon(
            [(right[0], 17), (right[2], 7), (right[2], 24), (right[0], 26)], fill=1
        )
        draw.line((left[0], 4, left[2] - 3, 14), fill=1, width=3)
        draw.line((right[2], 4, right[0] + 3, 14), fill=1, width=3)
    elif expression == "sleepy":
        for box in boxes:
            draw.rounded_rectangle(
                (box[0], box[3] - 9, box[2], box[3]), radius=4, fill=1
            )
    elif expression == "love":
        for box in boxes:
            cx = (box[0] + box[2]) // 2
            cy = (box[1] + box[3]) // 2
            draw.ellipse((cx - 12, cy - 8, cx - 2, cy + 2), fill=1)
            draw.ellipse((cx + 2, cy - 8, cx + 12, cy + 2), fill=1)
            draw.polygon([(cx - 13, cy - 1), (cx + 13, cy - 1), (cx, cy + 12)], fill=1)
    elif expression == "wink":
        left, right = boxes
        draw.rounded_rectangle(left, radius=9, fill=1)
        draw.rounded_rectangle(
            (right[0], right[1] + 11, right[2], right[1] + 15), radius=2, fill=1
        )
    elif expression == "dizzy":
        for box in boxes:
            draw.line((box[0] + 4, box[1] + 4, box[2] - 4, box[3] - 4), fill=1, width=4)
            draw.line((box[0] + 4, box[3] - 4, box[2] - 4, box[1] + 4), fill=1, width=4)
    elif expression == "surprised":
        for box in boxes:
            draw.ellipse((box[0] + 2, box[1], box[2] - 2, box[3]), fill=1)
    elif expression == "sad":
        left, right = boxes
        draw.polygon(
            [(left[0], 5), (left[2], 14), (left[2], 24), (left[0], 24)], fill=1
        )
        draw.polygon(
            [(right[0], 14), (right[2], 5), (right[2], 24), (right[0], 24)], fill=1
        )
    elif expression == "confused":
        left, right = boxes
        draw.rounded_rectangle(left, radius=9, fill=1)
        draw.ellipse((right[0] + 4, right[1] + 2, right[2] - 6, right[1] + 16), fill=1)
    elif expression == "smug":
        left, right = boxes
        draw.rounded_rectangle(left, radius=9, fill=1)
        draw.rounded_rectangle(
            (right[0], right[1] + 8, right[2], right[3] - 2), radius=4, fill=1
        )
    elif expression == "scared":
        for box in boxes:
            draw.ellipse(box, outline=1, width=3)
            cx = (box[0] + box[2]) // 2
            cy = (box[1] + box[3]) // 2
            draw.ellipse((cx - 4, cy - 5, cx + 4, cy + 5), fill=1)
    elif expression == "focused":
        for box in boxes:
            draw.rounded_rectangle(
                (box[0], box[1] + 7, box[2], box[3] - 7), radius=3, fill=1
            )
    elif expression == "excited":
        for box in boxes:
            cx = (box[0] + box[2]) // 2
            cy = (box[1] + box[3]) // 2
            r = 11
            draw.polygon(
                [
                    (cx, cy - r),
                    (cx + 3, cy - 3),
                    (cx + r, cy),
                    (cx + 3, cy + 3),
                    (cx, cy + r),
                    (cx - 3, cy + 3),
                    (cx - r, cy),
                    (cx - 3, cy - 3),
                ],
                fill=1,
            )
    else:
        return None
    return im


def colorize_oled(mono: Image.Image) -> Image.Image:
    """Turn a 1-bit face bitmap into a blue-on-black OLED preview."""
    rgb = Image.new("RGB", mono.size, OLED_OFF_RGB)
    src = mono.load()
    dst = rgb.load()
    w, h = mono.size
    for y in range(h):
        for x in range(w):
            if src[x, y]:
                dst[x, y] = OLED_ON_RGB
    return rgb


_colorize_oled = colorize_oled


@lru_cache(maxsize=32)
def render_png(expression: str) -> Optional[bytes]:
    """PNG bytes of a 128x32 blue OLED expression for the twin/preview UI."""
    image = render(expression)
    if image is None:
        return None
    buf = io.BytesIO()
    _colorize_oled(image).save(buf, format="PNG", optimize=True)
    return buf.getvalue()


@lru_cache(maxsize=32)
def render_text_png(text: str) -> Optional[bytes]:
    """PNG bytes of short OLED text (e.g. a learned face name)."""
    image = render_text(text)
    if image is None:
        return None
    buf = io.BytesIO()
    _colorize_oled(image).save(buf, format="PNG", optimize=True)
    return buf.getvalue()
