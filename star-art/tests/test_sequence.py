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


sequence = _load("sequence.py", "sequence_script")
path_mod = _load("star-art-path.py", "star_art_path_script")


class TestSequence(unittest.TestCase):
    def test_linspace_includes_both_ends(self) -> None:
        self.assertEqual(sequence.linspace(2, 12, 6), [2, 4, 6, 8, 10, 12])

    def test_date_linspace_hits_the_last_day(self) -> None:
        self.assertEqual(
            sequence.date_linspace("2026-03-20", "2026-12-21", 4),
            ["2026-03-20", "2026-06-20", "2026-09-20", "2026-12-21"],
        )

    def test_unknown_axis_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            sequence.require_axis("twinkle")

    def test_apply_axis_sets_the_swept_value_and_fades_the_note(self) -> None:
        params = {"style": "sumi", "magnitude": 4}
        first = sequence.apply_axis(params, "magnitude", 2, 0, 3, True)
        last = sequence.apply_axis(params, "date", "2026-12-21", 2, 3, True)
        self.assertEqual(first["magnitude"], 2)
        self.assertEqual(first["annotation_alpha"], 0)
        self.assertEqual(last["date"], "2026-12-21")
        self.assertEqual(last["annotation_alpha"], 1)
        self.assertEqual(params["magnitude"], 4)

    def test_ladder_preset_is_the_magnitude_sweep(self) -> None:
        preset = sequence.PRESETS["ladder"]
        self.assertEqual(preset["axis"], "magnitude")
        self.assertEqual(preset["values"][0], 2.0)
        self.assertEqual(preset["values"][-1], 12.0)
        self.assertEqual(sequence.PRESETS["breath"]["axis"], "minutes_after_dusk")
        self.assertIn("trails", sequence.PRESETS["breath"])
        self.assertEqual(sequence.PRESETS["path"]["axis"], "path_fraction")
        self.assertEqual(sequence.PRESETS["portrait"]["params"]["focus"], "Andromeda Galaxy")

    def test_render_sequence_names_frames_in_order(self) -> None:
        seen: list[float] = []

        def fake(seed: int, params: dict, sky: Path, out: Path, size: str) -> Path:
            seen.append(float(params["magnitude"]))
            produced = out / "render.png"
            produced.write_bytes(b"png")
            return produced

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            frames = sequence.render_sequence(
                {"name": "x", "lat": 0, "lon": 0, "date": "2026-12-21"},
                {"style": "sumi"},
                "magnitude",
                [2.0, 5.0],
                out,
                1,
                "preview",
                False,
                render_fn=fake,
            )
            self.assertEqual(seen, [2.0, 5.0])
            self.assertEqual(
                [frame.name for frame in frames], ["frame_0001.png", "frame_0002.png"]
            )
            self.assertFalse((out / "render.png").exists())

    def test_trails_keep_earlier_ink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper = np.ones((8, 8, 3))
            first = paper.copy()
            first[1, 1] = 0.1
            second = paper.copy()
            second[2, 2] = 0.1
            plt.imsave(root / "frame_0001.png", first)
            plt.imsave(root / "frame_0002.png", second)
            frames = sequence.composite_trails(
                [root / "frame_0001.png", root / "frame_0002.png"], root / "trails", 0.5
            )
            trailed = np.asarray(plt.imread(frames[1]), dtype=float)[..., :3]
            self.assertLess(float(trailed[1, 1].max()), 0.8)
            self.assertLess(float(trailed[2, 2].max()), 0.3)
            self.assertGreater(float(trailed[0, 0].min()), 0.95)

    def test_video_command_starts_at_frame_one(self) -> None:
        cmd = sequence.video_cmd("ffmpeg", Path("frames"), Path("frames/loop.mp4"), 2.5)
        self.assertEqual(cmd[cmd.index("-start_number") + 1], "1")
        self.assertIn("frame_%04d.png", cmd[cmd.index("-i") + 1])

    def test_clip_polyline_stops_halfway_along_equal_segments(self) -> None:
        points = np.array([[0.0, 0.0], [2.0, 0.0], [2.0, 2.0]])
        empty = path_mod.clip_polyline(points, 0)
        half = path_mod.clip_polyline(points, 0.5)
        full = path_mod.clip_polyline(points, 1)
        self.assertEqual(len(empty), 0)
        np.testing.assert_allclose(half[-1], [2.0, 0.0])
        self.assertEqual(len(full), 3)

    def test_path_fraction_draws_no_line_until_the_stroke_starts(self) -> None:
        stars = {
            "x": np.array([0.0, 1.0, 1.0]),
            "y": np.array([0.0, 0.0, 1.0]),
            "mag": np.array([1.0, 1.0, 1.0]),
            "name": np.array(["A", "B", "C"]),
            "count": 3,
        }
        blank, _ = path_mod.wabi_sabi_minimal_style(stars, path_fraction=0)
        drawn, _ = path_mod.wabi_sabi_minimal_style(stars, path_fraction=1)
        self.assertEqual(len(blank.axes[0].lines), 0)
        self.assertEqual(len(drawn.axes[0].lines), 1)
        plt.close(blank)
        plt.close(drawn)


if __name__ == "__main__":
    unittest.main()
