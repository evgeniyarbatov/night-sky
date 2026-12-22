import sys
import unittest
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytz

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from star_art_utils import StarArtUtils


class TestStarArtUtils(unittest.TestCase):
    def test_stereographic_project_returns_mask(self) -> None:
        alt = [0, 10]
        az = [0, 90]
        x, y, mask = StarArtUtils.stereographic_project(alt, az, 0, 0, 180)
        self.assertEqual(mask.shape[0], 2)
        self.assertTrue(mask.all())
        assert x is not None
        assert y is not None
        self.assertEqual(len(x), 2)
        self.assertEqual(len(y), 2)

    def test_add_info_text_adds_text(self) -> None:
        fig = plt.figure()
        before = len(fig.texts)
        StarArtUtils.add_info_text(
            fig,
            {"name": "Test", "lat": 0.0, "lon": 0.0},
            datetime(2020, 1, 1, tzinfo=pytz.UTC),
            "Details",
            "#ffffff",
        )
        after = len(fig.texts)
        plt.close(fig)
        self.assertEqual(after, before + 1)

    def test_get_astronomical_dusk_has_tzinfo(self) -> None:
        dusk = StarArtUtils.get_astronomical_dusk(0.0, 0.0, datetime(2020, 1, 1).date())
        self.assertIsNotNone(dusk.tzinfo)

    def test_frame_radius_contains_an_interior_point(self) -> None:
        radius = StarArtUtils.frame_radius(90, 0, 60)
        x, y, mask = StarArtUtils.stereographic_project([70], [0], 90, 0, 60)
        self.assertTrue(bool(mask[0]))
        assert x is not None and y is not None
        self.assertLessEqual(float(np.hypot(x[0], y[0])), radius * 1.001)

    def test_fixed_frame_draws_an_empty_circle(self) -> None:
        fig, bg = StarArtUtils.sumi_star_style(None, 180, fixed_frame=True)
        self.assertIsNotNone(fig)
        self.assertEqual(bg, "#fdfdf9")
        assert fig is not None
        self.assertEqual(len(fig.axes[0].patches), 1)
        plt.close(fig)

    def test_sumi_colors_follow_paper_and_ink(self) -> None:
        fig, bg = StarArtUtils.sumi_star_style(
            None, 180, fixed_frame=True, paper="#1c1c1c", ink="#e8e6e2"
        )
        assert fig is not None
        self.assertEqual(bg, "#1c1c1c")
        edge = fig.axes[0].patches[0].get_edgecolor()
        self.assertLess(float(np.max(np.abs(edge[:3] - np.array([0xE8, 0xE6, 0xE2]) / 255))), 0.02)
        plt.close(fig)


if __name__ == "__main__":
    unittest.main()
