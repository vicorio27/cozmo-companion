"""Accessibility regression tests: WCAG contrast, labels, targets, audit tool."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CSS = (REPO / "companion" / "static" / "style.css").read_text(encoding="utf-8")
HTML = (REPO / "companion" / "static" / "index.html").read_text(encoding="utf-8")
APP_JS = (REPO / "companion" / "static" / "app.js").read_text(encoding="utf-8")


def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]

    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2])


def contrast(a: str, b: str) -> float:
    la, lb = sorted([_lum(a), _lum(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


def css_vars() -> dict:
    block = CSS.split(":root", 1)[1].split("}", 1)[0]
    return dict(re.findall(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})", block))


class TestContrastAA(unittest.TestCase):
    def test_palette_contrast(self):
        v = css_vars()
        pairs = [
            ("--text", "--bg-card", 4.5),
            ("--text-dim", "--bg-card", 4.5),
            ("--text-dim", "--bg-input", 4.5),
            ("--accent", "--bg-card", 4.5),
            ("--accent2", "--bg-card", 4.5),
            ("--ok", "--bg-card", 4.5),
            ("--warn", "--bg-card", 4.5),
            ("--err", "--bg-card", 4.5),
            ("--err", "--bg-input", 4.5),
        ]
        for fg, bg, need in pairs:
            with self.subTest(fg=fg, bg=bg):
                ratio = contrast(v[fg], v[bg])
                self.assertGreaterEqual(round(ratio, 2), need, f"{fg} on {bg}: {ratio:.2f}:1")

    def test_no_opacity_on_small_dim_text_containers(self):
        self.assertNotIn(".mode-chip.off { opacity: 0", CSS)
        self.assertNotIn(".log-time { opacity: 0.5", CSS)
        self.assertNotIn(".cam-placeholder { font-size: 3rem; opacity: 0.55", CSS)


class TestA11yMarkupAndTargets(unittest.TestCase):
    def test_skip_link_landmarks_and_labels(self):
        self.assertIn('class="skip-link"', HTML)
        self.assertIn('id="main-content"', HTML)
        self.assertIn('aria-modal="true"', HTML)
        for marker in ('id="chat-input"', 'id="cmd-input"', 'id="rag-search"', 'id="anim-select"'):
            snippet = HTML.split(marker, 1)[1].split(">", 1)[0]
            self.assertIn('aria-label=', snippet, f"{marker} lacks aria-label")
            self.assertIn('data-i18n-aria=', snippet, f"{marker} lacks localized aria-label")
        self.assertIn("data-i18n-aria", APP_JS)

    def test_touch_target_css_minimums(self):
        self.assertIn('.sim-check input[type="checkbox"] { width: 24px; height: 24px;', CSS)
        self.assertIn('input[type="range"] { min-height: 24px; }', CSS)
        self.assertIn("min-width: 24px; min-height: 24px;", CSS)

    def test_reduced_motion_and_focus_visible(self):
        self.assertIn("prefers-reduced-motion: reduce", CSS)
        self.assertIn(":focus-visible", CSS)
        self.assertIn("prefers-reduced-motion", APP_JS)
        self.assertIn("function trapModalFocus", APP_JS)


class TestAuditTool(unittest.TestCase):
    def test_audit_script_present_and_valid_python(self):
        script = REPO / "tools" / "a11y_audit.py"
        self.assertTrue(script.is_file())
        source = script.read_text(encoding="utf-8")
        compile(source, str(script), "exec")
        self.assertIn("Accessibility.getFullAXTree", source)
        self.assertIn("CONTRAST_JS", source)
        self.assertIn("prefers-reduced-motion", source)


if __name__ == "__main__":
    unittest.main()
