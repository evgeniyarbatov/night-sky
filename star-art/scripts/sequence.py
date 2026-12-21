"""Step one sky parameter across frames and optionally stitch a silent loop."""

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from numpy.typing import NDArray  # noqa: E402

AXES = (
    "magnitude",
    "date",
    "minutes_after_dusk",
    "azimuth",
    "path_fraction",
    "annotation_alpha",
)

RenderFn = Callable[[int, dict[str, Any], Path, Path, str], Path]

PRESETS: dict[str, dict[str, Any]] = {
    "ladder": {
        "axis": "magnitude",
        "sky_date": "2026-12-21",
        "values": [2.0, 3.5, 5.0, 6.5, 9.0, 12.0],
        "hold": 2.5,
        "params": {
            "style": "sumi",
            "fov": 180,
            "azimuth": 0,
            "altitude": 90,
            "fixed_frame": True,
            "allow_empty": True,
            "tight": False,
            "footer": False,
        },
    },
    "drift": {
        "axis": "date",
        "sky_date": "2026-03-20",
        "dates": ["2026-03-20", "2026-06-21", "2026-09-23", "2026-12-21"],
        "hold": 3.0,
        "params": {
            "style": "sumi",
            "magnitude": 6,
            "fov": 180,
            "azimuth": 0,
            "altitude": 90,
            "fixed_frame": True,
            "allow_empty": True,
            "tight": False,
            "footer": False,
        },
    },
    "horizon": {
        "axis": "azimuth",
        "sky_date": "2026-12-21",
        "values": [float(i * 30) for i in range(12)],
        "hold": 1.25,
        "params": {
            "style": "horizon-slice",
            "magnitude": 5,
            "minutes_after_dusk": 60,
            "fov": 180,
            "allow_empty": True,
            "tight": False,
            "footer": False,
        },
    },
    "breath": {
        "axis": "minutes_after_dusk",
        "sky_date": "2026-12-21",
        "values": [float(i * 30) for i in range(9)],
        "hold": 1.8,
        "trails": 0.78,
        "params": {
            "style": "sumi",
            "magnitude": 6,
            "fov": 180,
            "azimuth": 0,
            "altitude": 90,
            "fixed_frame": True,
            "allow_empty": True,
            "tight": False,
            "footer": False,
        },
    },
    "path": {
        "axis": "path_fraction",
        "sky_date": "2026-12-21",
        "values": [0.0, 0.25, 0.5, 0.75, 1.0],
        "hold": 3.0,
        "params": {
            "style": "wabi-sabi-stars",
            "magnitude": 3.5,
            "minutes_after_dusk": 120,
            "fov": 180,
            "azimuth": 0,
            "altitude": 90,
            "ghost_magnitude": 12,
            "fixed_frame": True,
            "allow_empty": True,
            "tight": False,
            "footer": False,
        },
    },
    "portrait": {
        "axis": "magnitude",
        "sky_date": "2026-12-21",
        "values": [2.0, 3.0, 4.0, 5.0, 6.5, 9.0],
        "hold": 2.5,
        "annotation_follows_sweep": True,
        "params": {
            "style": "sumi",
            "focus": "Andromeda Galaxy",
            "annotation": "2.5 million light-years",
            "fov": 60,
            "fixed_frame": True,
            "allow_empty": True,
            "tight": False,
            "footer": False,
        },
    },
}


def require_axis(axis: str) -> str:
    if axis not in AXES:
        raise ValueError(f"unknown axis {axis!r}")
    return axis


def linspace(start: float, end: float, steps: int) -> list[float]:
    if steps < 1:
        raise ValueError("steps must be >= 1")
    if steps == 1:
        return [start]
    return [start + (end - start) * i / (steps - 1) for i in range(steps)]


def date_linspace(start: str, end: str, steps: int) -> list[str]:
    if steps < 1:
        raise ValueError("steps must be >= 1")
    first = date.fromisoformat(start)
    last = date.fromisoformat(end)
    if steps == 1:
        return [first.isoformat()]
    span = (last - first).days
    return [
        (first + timedelta(days=round(span * i / (steps - 1)))).isoformat() for i in range(steps)
    ]


def parse_values(axis: str, raw: str) -> list[float] | list[str]:
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if not parts:
        raise ValueError("values must list at least one step")
    if axis == "date":
        for part in parts:
            date.fromisoformat(part)
        return parts
    return [float(part) for part in parts]


def apply_axis(
    params: dict[str, Any],
    axis: str,
    value: float | str,
    index: int,
    count: int,
    annotation_follows: bool,
) -> dict[str, Any]:
    frame = dict(params)
    if axis == "date":
        frame["date"] = str(value)
    else:
        frame[axis] = value
    if annotation_follows:
        frame["annotation_alpha"] = 1.0 if count <= 1 else index / (count - 1)
    return frame


def load_place(when: str) -> dict[str, Any]:
    candidates = (
        Path("stargazing-locations.json"),
        Path(__file__).resolve().parent.parent / "stargazing-locations.json",
    )
    for path in candidates:
        if path.exists():
            place = json.loads(path.read_text())[0]
            return {
                "name": place["name"],
                "lat": float(place["lat"]),
                "lon": float(place["lon"]),
                "date": when,
            }
    raise FileNotFoundError("stargazing-locations.json not found")


def _load_render() -> RenderFn:
    path = Path(__file__).resolve().parent / "render.py"
    spec = importlib.util.spec_from_file_location("star_art_render_cli", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.render  # type: ignore[no-any-return]


def render_sequence(
    sky: dict[str, Any],
    params: dict[str, Any],
    axis: str,
    values: Sequence[float | str],
    out_dir: Path,
    seed: int,
    size: str,
    annotation_follows: bool,
    render_fn: RenderFn | None = None,
) -> list[Path]:
    require_axis(axis)
    out_dir.mkdir(parents=True, exist_ok=True)
    sky_path = (out_dir / "sky.json").resolve()
    sky_path.write_text(json.dumps(sky, indent=2) + "\n")
    (out_dir / "params.json").write_text(json.dumps(params, indent=2) + "\n")
    (out_dir / "sweep.json").write_text(
        json.dumps({"axis": axis, "values": values}, indent=2) + "\n"
    )
    draw = render_fn or _load_render()
    frames: list[Path] = []
    count = len(values)
    for index, value in enumerate(values):
        frame_params = apply_axis(params, axis, value, index, count, annotation_follows)
        try:
            produced = draw(seed, frame_params, sky_path, out_dir, size)
        except LookupError as exc:
            print(exc, file=sys.stderr)
            raise SystemExit(3) from exc
        dest = out_dir / f"frame_{index + 1:04d}.png"
        produced.replace(dest)
        frames.append(dest)
        print(f"frame {index + 1}/{count} {axis}={value} -> {dest}")
    return frames


def composite_trails(frames: list[Path], dest: Path, hold: float) -> list[Path]:
    """Keep the darker ink of this frame and the previous one faded toward paper."""
    if not 0 < hold <= 1:
        raise ValueError("trails hold must be in (0, 1]")
    if not frames:
        raise ValueError("no frames to composite")
    dest.mkdir(parents=True, exist_ok=True)
    acc: NDArray[np.float64] | None = None
    out_paths: list[Path] = []
    for index, frame in enumerate(frames):
        image = np.asarray(plt.imread(frame), dtype=np.float64)
        rgb = np.repeat(image[..., None], 3, axis=2) if image.ndim == 2 else image[..., :3]
        if float(rgb.max()) > 1:
            rgb = rgb / 255.0
        if acc is None:
            acc = rgb
        else:
            if acc.shape != rgb.shape:
                raise ValueError(f"{frame.name} is {rgb.shape}, expected {acc.shape}")
            faded = acc * hold + (1.0 - hold)
            acc = np.minimum(rgb, faded)
        out = dest / f"frame_{index + 1:04d}.png"
        plt.imsave(out, np.clip(acc, 0.0, 1.0))
        out_paths.append(out)
    return out_paths


def video_cmd(ffmpeg: str, frame_dir: Path, out: Path, hold: float) -> list[str]:
    if hold <= 0:
        raise ValueError("hold must be positive")
    return [
        ffmpeg,
        "-y",
        "-start_number",
        "1",
        "-framerate",
        f"{1.0 / hold:.6f}",
        "-i",
        str(frame_dir / "frame_%04d.png"),
        "-vf",
        "scale=trunc(iw/2)*2:trunc(ih/2)*2",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(out),
    ]


def encode_video(frame_dir: Path, hold: float) -> Path | None:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        print("ffmpeg not found; left the PNG sequence in place")
        return None
    out = frame_dir / "loop.mp4"
    # ffmpeg is the binary on PATH; every other argument is a frame path this process just wrote.
    result = subprocess.run(  # noqa: S603
        video_cmd(ffmpeg, frame_dir, out, hold),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stderr)
        raise SystemExit(result.returncode)
    return out


def frame_paths(directory: Path) -> list[Path]:
    frames = sorted(path for path in directory.glob("frame_*.png") if path.is_file())
    if not frames:
        raise ValueError(f"no frame_*.png files in {directory}")
    return frames


def _preset_values(preset: dict[str, Any]) -> Sequence[float | str]:
    if "dates" in preset:
        return list(preset["dates"])
    return list(preset["values"])


def main() -> None:
    parser = argparse.ArgumentParser(prog="sequence")
    parser.add_argument("--preset", choices=sorted(PRESETS))
    parser.add_argument("--sky", type=Path)
    parser.add_argument("--params", type=Path)
    parser.add_argument("--axis")
    parser.add_argument("--from", dest="start")
    parser.add_argument("--to", dest="end")
    parser.add_argument("--steps", type=int, default=8)
    parser.add_argument("--values")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--size", choices=["preview", "full"], default="preview")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--hold", type=float)
    parser.add_argument("--trails", type=float)
    parser.add_argument("--frames", type=Path)
    parser.add_argument("--no-video", action="store_true")
    args = parser.parse_args()

    images_root = Path(os.environ.get("STAR_ART_IMAGES_DIR", "images"))
    hold = 2.0 if args.hold is None else args.hold
    trails = args.trails

    if args.frames is not None:
        if args.preset or args.axis:
            parser.error(
                "--frames composites an existing directory; do not combine it with a sweep"
            )
        source = frame_paths(args.frames)
        video_dir = (args.out or args.frames / "trails").resolve()
        composite_trails(source, video_dir, 0.8 if trails is None else trails)
    else:
        if args.preset is not None:
            if args.axis or args.sky or args.params or args.values:
                parser.error("use either --preset or --sky/--params/--axis")
            preset = PRESETS[args.preset]
            sky = load_place(str(preset["sky_date"]))
            params = dict(preset["params"])
            axis = require_axis(str(preset["axis"]))
            values: Sequence[float | str] = _preset_values(preset)
            if args.hold is None:
                hold = float(preset["hold"])
            if trails is None and "trails" in preset:
                trails = float(preset["trails"])
            out_dir = (args.out or images_root / "sequences" / args.preset).resolve()
            follows = bool(preset.get("annotation_follows_sweep", False))
        else:
            if args.sky is None or args.params is None or args.axis is None:
                parser.error("pass --preset, or --frames, or --sky --params --axis")
            axis = require_axis(args.axis)
            if args.values:
                values = parse_values(axis, args.values)
            elif args.start is None or args.end is None:
                parser.error("pass --values or both --from and --to")
            elif axis == "date":
                values = date_linspace(args.start, args.end, args.steps)
            else:
                values = linspace(float(args.start), float(args.end), args.steps)
            sky = json.loads(args.sky.read_text())
            params = json.loads(args.params.read_text())
            out_dir = (args.out or images_root / "sequences" / axis).resolve()
            follows = False
        frames = render_sequence(sky, params, axis, values, out_dir, args.seed, args.size, follows)
        video_dir = out_dir
        if trails is not None:
            video_dir = out_dir / "trails"
            composite_trails(frames, video_dir, trails)

    print(f"frames: {video_dir}")
    if not args.no_video:
        video = encode_video(video_dir, hold)
        if video is not None:
            print(f"video: {video}")


if __name__ == "__main__":
    main()
