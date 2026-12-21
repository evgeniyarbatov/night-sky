import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))


def _load(filename: str, module_name: str) -> object:
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


palettes = _load("palettes.py", "palettes_script")


class TestPalettes(unittest.TestCase):
    def test_riso_sheet_keeps_its_name(self) -> None:
        pair = palettes.KEEPERS[10]
        self.assertEqual(pair.paper, "#f4efe4")
        self.assertEqual(pair.ink, "#2743c9")
        self.assertEqual(pair.accent, "#ff5a8a")
        self.assertEqual(
            palettes.sheet_name("keeper", 11, pair),
            "keeper-11-riso-overprint__f4efe4__2743c9+ff5a8a.png",
        )

    def test_monochrome_grounds(self) -> None:
        papers = [pair.paper for pair in palettes.KEEPERS if pair.slug == "monochrome-invert"]
        inks = [pair.ink for pair in palettes.KEEPERS if pair.slug == "monochrome-invert"]
        self.assertEqual(papers, ["#1c1c1c", "#141414", "#222222"])
        self.assertEqual(inks, ["#e8e6e2", "#f0eeea", "#d8d6d2"])

    def test_bright_mask_takes_the_brightest_eighth(self) -> None:
        mags = np.arange(100, dtype=float)
        mask = palettes.bright_mask(mags)
        self.assertEqual(int(mask.sum()), 12)
        self.assertTrue(bool(mask[:12].all()))
        self.assertFalse(bool(mask[12]))

    def test_draw_uses_the_paper_color(self) -> None:
        stars = {
            "x": np.array([0.1, -0.2]),
            "y": np.array([0.05, 0.2]),
            "mag": np.array([1.0, 4.0]),
            "count": 2,
        }
        pair = palettes.KEEPERS[0]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "one.png"
            palettes.draw(stars, pair, path)
            image = plt.imread(path)
            pixel = image[2, 2, :3]
            expected = np.array([0xFD, 0xFD, 0xF9]) / 255
            self.assertLess(float(np.max(np.abs(pixel - expected))), 0.03)
