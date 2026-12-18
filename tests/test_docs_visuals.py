"""Documentation guardrail: every feature in the READMEs is followed by a visual."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
IMAGE_RE = re.compile(r"^\s*!\[[^\]]*\]\(([^)]+)\)\s*$")


def _features_section(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next(
        i for i, line in enumerate(lines)
        if line.startswith("## ")
        and ("Características" in line or line.strip() == "## ✨ Features")
    )
    end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("## "))
    return lines[start + 1:end]


class TestReadmeFeatureVisuals(unittest.TestCase):
    def _assert_features_have_visuals(self, rel: str):
        lines = _features_section(REPO / rel)
        bullets = 0
        missing = []
        for i, line in enumerate(lines):
            if not line.startswith("- **"):
                continue
            bullets += 1
            j = i + 1
            while j < len(lines) and lines[j].strip() == "":
                j += 1
            if j >= len(lines) or not IMAGE_RE.match(lines[j]):
                missing.append(line[:70])
        self.assertGreaterEqual(bullets, 30, f"{rel}: expected the full features list")
        self.assertFalse(missing, f"{rel}: features without a following visual: {missing}")

    def test_spanish_readme_features_have_visuals(self):
        self._assert_features_have_visuals("README.es.md")

    def test_english_readme_features_have_visuals(self):
        self._assert_features_have_visuals("README.md")

    def test_readme_image_links_exist(self):
        for rel in ("README.es.md", "README.md"):
            text = (REPO / rel).read_text(encoding="utf-8")
            for target in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text):
                if target.startswith(("http://", "https://")):
                    continue
                with self.subTest(readme=rel, target=target):
                    self.assertTrue((REPO / target).is_file(), f"missing image {target} in {rel}")


if __name__ == "__main__":
    unittest.main()
