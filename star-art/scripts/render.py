"""Render one sky in one style for a given place and date, reproducibly.

render --seed INT --params PARAMS.json --out DIR --inputs SKY.json [--size preview|full]
render --list-styles

SKY.json: {"name": str, "lat": float, "lon": float, "date": "YYYY-MM-DD"}
"""

import argparse
import importlib.util
import json
import os
import random
import sys
from datetime import UTC, date, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

SCRIPTS_DIR = Path(__file__).resolve().parent
PREVIEW_LONG_SIDE_PX = 1024
FULL_DPI = 300
CACHE_DIR = Path(os.environ.get("STAR_ART_CACHE", Path.home() / ".cache" / "star-art"))
HIPPARCOS_FILE = "hip_main.dat"

STYLES = {
    "sumi": "Every catalog star brighter than the magnitude limit, magnitude as size and ink",
    "sumi-stars": "Named bright stars with labels",
    "wabi-sabi-stars": "Named stars joined by one wandering shortest path",
    "sumi-planets": "Planets overhead with labels",
    "sumi-galaxies": "Galaxies overhead with labels",
    "sumi-nebulae": "Nebulae overhead with labels",
    "sumi-star-clusters": "Star clusters overhead with labels",
    "sumi-exotic-objects": "Black holes, pulsars and quasars overhead with labels",
    "horizon-slice": "Panoramic band of stars just above the horizon",
}


def _load(filename: str, module_name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _star_names_csv() -> Path:
    for candidate in (SCRIPTS_DIR / "data", SCRIPTS_DIR.parent / "data"):
        if (candidate / "star_names.csv").exists():
            return candidate / "star_names.csv"
    raise FileNotFoundError("data/star_names.csv not found")


def list_styles() -> list[dict[str, str]]:
    return [{"name": n, "input": "sky", "description": d} for n, d in STYLES.items()]


def _optional_float(params: dict[str, Any], key: str) -> float | None:
    if key not in params or params[key] is None:
        return None
    return float(params[key])


def _subset(objects: dict[str, Any], mask: Any) -> dict[str, Any]:
    kept = {k: v[mask] for k, v in objects.items() if k != "count"}
    kept["count"] = int(np.sum(mask))
    return kept


_FOCUS_RADEC: dict[str, tuple[float, float]] = {}


def _focus_ra_dec(name: str, names_csv: Path) -> tuple[float, float]:
    cached = _FOCUS_RADEC.get(name)
    if cached is not None:
        return cached
    from star_art_utils import StarArtUtils

    for filename, module_name, attr in (
        ("star-art-galaxies.py", "star_art_galaxies_focus", "GALAXIES"),
        ("star-art-exotic-objects.py", "star_art_exotic_focus", "EXOTIC_OBJECTS"),
    ):
        catalog = getattr(_load(filename, module_name), attr)
        for obj in catalog:
            if obj["name"] == name:
                found = (float(obj["ra"]), float(obj["dec"]))
                _FOCUS_RADEC[name] = found
                return found
    named = StarArtUtils.load_named_stars(str(names_csv))
    match = [row for row in named if row["name"] == name]
    if not match:
        raise ValueError(f"unknown focus {name!r}")
    df = StarArtUtils._load_hipparcos(source="remote")
    if df is None:
        raise LookupError("Hipparcos catalog not available")
    row = df.loc[match[0]["hip_id"]]
    found = (float(row["ra_hours"]), float(row["dec_degrees"]))
    _FOCUS_RADEC[name] = found
    return found


def _focus_altaz(name: str, observer: Any, obs_time: Any, names_csv: Path) -> tuple[float, float]:
    from skyfield.api import Star, load

    ra, dec = _focus_ra_dec(name, names_csv)
    when = obs_time
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    alt, az, _ = (
        observer.at(load.timescale().from_datetime(when))
        .observe(Star(ra_hours=ra, dec_degrees=dec))
        .apparent()
        .altaz()
    )
    return float(alt.degrees), float(az.degrees)


def render(seed: int, params: dict[str, Any], sky_file: Path, out_dir: Path, size: str) -> Path:
    style = params["style"]
    if style not in STYLES:
        raise ValueError(f"unknown style {style!r}")
    sky = json.loads(sky_file.read_text())
    random.seed(seed)
    np.random.seed(seed)

    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    names_csv = _star_names_csv()
    # The scripts create IMAGES_DIR on import and resolve skyfield files against the cwd.
    os.environ["STAR_ART_IMAGES_DIR"] = str(out_dir)
    os.chdir(CACHE_DIR)
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))

    from skyfield.api import load, wgs84
    from star_art_utils import StarArtUtils

    magnitude = float(params.get("magnitude", 12.4))
    fov = float(params.get("fov", 180))
    azimuth = float(params.get("azimuth", 0))
    altitude = float(params.get("altitude", 90))
    fixed_frame = bool(params.get("fixed_frame", False))
    allow_empty = bool(params.get("allow_empty", False))
    paper = str(params.get("paper", "#fdfdf9"))
    ink = str(params.get("ink", "#1a1a1a"))
    accent_raw = params.get("accent")
    accent = accent_raw if isinstance(accent_raw, str) and accent_raw else None

    planets = load("de421.bsp")
    lat, lon = float(sky["lat"]), float(sky["lon"])
    observer = planets["earth"] + wgs84.latlon(lat, lon)
    when = str(params.get("date", sky["date"]))
    obs_time = StarArtUtils.get_astronomical_dusk(lat, lon, date.fromisoformat(when))
    obs_time += timedelta(minutes=float(params.get("minutes_after_dusk", 0)))

    focus = params.get("focus")
    focus_name = focus if isinstance(focus, str) and focus else None
    if focus_name is not None:
        altitude, azimuth = _focus_altaz(focus_name, observer, obs_time, names_csv)

    if style == "sumi":
        ghost_limit = _optional_float(params, "ghost_magnitude")
        limit = ghost_limit if ghost_limit is not None else magnitude
        objects = StarArtUtils.get_visible_stars(observer, obs_time, limit, altitude, azimuth, fov)
        ghost = None
        if objects is not None and ghost_limit is not None:
            bright_mask = objects["mag"] <= magnitude
            ghost_mask = objects["mag"] > magnitude
            ghost = _subset(objects, ghost_mask)
            objects = _subset(objects, bright_mask)
        fig, bg = StarArtUtils.sumi_star_style(
            objects,
            fov,
            ghost=ghost,
            fixed_frame=fixed_frame,
            center_alt=altitude,
            center_az=azimuth,
            paper=paper,
            ink=ink,
            accent=accent,
        )
    elif style in ("sumi-stars", "wabi-sabi-stars"):
        StarArtUtils._load_hipparcos(source="remote")
        named = StarArtUtils.load_named_stars(str(names_csv))
        objects = StarArtUtils.get_named_stars(
            observer, obs_time, named, altitude, azimuth, fov, HIPPARCOS_FILE
        )
        if style == "sumi-stars":
            fig, bg = StarArtUtils.sumi_object_style(objects)
        else:
            if objects is not None:
                keep = objects["mag"] <= magnitude
                objects = {k: v[keep] for k, v in objects.items() if k != "count"}
                objects["count"] = int(np.sum(keep))
            path_mod = _load("star-art-path.py", "star_art_path")
            fraction = float(params.get("path_fraction", 1))
            ghost = None
            ghost_limit = _optional_float(params, "ghost_magnitude")
            # The faint field is withheld until the line has finished.
            if ghost_limit is not None and fraction >= 1:
                ghost_objects = StarArtUtils.get_visible_stars(
                    observer, obs_time, ghost_limit, altitude, azimuth, fov
                )
                if ghost_objects is not None:
                    ghost = _subset(ghost_objects, ghost_objects["mag"] > magnitude)
            if objects is None or objects.get("count", 0) == 0:
                fig, bg = (None, "white")
            else:
                fig, bg = path_mod.wabi_sabi_minimal_style(
                    objects,
                    path_fraction=fraction,
                    ghost=ghost,
                    fixed_frame=fixed_frame,
                    fov=fov,
                    center_alt=altitude,
                    center_az=azimuth,
                )
    elif style == "horizon-slice":
        horizon_mod = _load("star-art-horizon-slice.py", "star_art_horizon_slice")
        alt_min, alt_max = horizon_mod.ALT_MIN, horizon_mod.ALT_MAX
        objects = StarArtUtils.get_horizon_band_stars(
            observer, obs_time, magnitude, alt_min, alt_max, azimuth, fov
        )
        if (objects is None or objects["count"] == 0) and not allow_empty:
            raise LookupError(f"no stars in the {alt_min}-{alt_max} deg band")
        if objects is not None and objects["count"] == 0:
            objects = None
        fig, bg = StarArtUtils.horizon_slice_style(objects, alt_min, alt_max, fov)
    elif style == "sumi-planets":
        planets_mod = _load("star-art-planets.py", "star_art_planets")
        objects = planets_mod.get_bodies(observer, planets, obs_time, altitude, azimuth, fov)
        fig, bg = StarArtUtils.sumi_object_style(objects)
    else:
        kind = style.removeprefix("sumi-")
        catalog_mod = _load(f"star-art-{kind}.py", f"star_art_{kind.replace('-', '_')}")
        catalog = getattr(catalog_mod, kind.replace("-", "_").upper())
        objects = StarArtUtils.get_objects_by_ra_dec(
            observer, obs_time, catalog, altitude, azimuth, fov
        )
        fig, bg = StarArtUtils.sumi_object_style(objects)

    if fig is None and allow_empty and style != "horizon-slice":
        fig, bg = StarArtUtils.sumi_star_style(
            None,
            fov,
            fixed_frame=True,
            center_alt=altitude,
            center_az=azimuth,
            paper=paper,
            ink=ink,
        )
    if fig is None:
        raise LookupError(f"nothing visible for {style} with these params")

    if focus_name is not None and style == "sumi" and fig.axes:
        fig.axes[0].scatter([0.0], [0.0], s=48, c=ink, linewidths=0, zorder=4)
        fig.axes[0].annotate(
            focus_name,
            (0.0, 0.0),
            textcoords="offset points",
            xytext=(8, 6),
            fontsize=8,
            family="monospace",
            color=ink,
        )

    note = params.get("annotation")
    note_alpha = float(params.get("annotation_alpha", 1))
    if isinstance(note, str) and note and note_alpha > 0:
        fig.text(
            0.5,
            0.02,
            note,
            ha="center",
            va="bottom",
            fontsize=9,
            family="monospace",
            color=ink,
            alpha=note_alpha,
        )

    if params.get("footer", False):
        details = f"Mag ≤{magnitude}  |  FOV {fov}°  |  Az {azimuth}°  Alt {altitude}°"
        StarArtUtils.add_info_text(fig, sky, obs_time, details, bg)

    dpi = FULL_DPI if size == "full" else PREVIEW_LONG_SIDE_PX / max(fig.get_size_inches())
    fig.tight_layout(pad=0.9 if isinstance(note, str) and note else 0.5)
    out = out_dir / "render.png"
    if bool(params.get("tight", True)):
        fig.savefig(
            out,
            dpi=dpi,
            facecolor=bg,
            edgecolor="none",
            bbox_inches="tight",
            metadata={"Software": None},
        )
    else:
        fig.savefig(
            out,
            dpi=dpi,
            facecolor=bg,
            edgecolor="none",
            metadata={"Software": None},
        )
    plt.close("all")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(prog="render")
    parser.add_argument("--list-styles", action="store_true")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--params", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--inputs", type=Path, nargs="+")
    parser.add_argument("--size", choices=["preview", "full"], default="preview")
    args = parser.parse_args()

    if args.list_styles:
        print(json.dumps(list_styles()))
        return
    if args.seed is None or args.params is None or args.out is None or not args.inputs:
        parser.error("--seed, --params, --out and --inputs are required")
    params = json.loads(args.params.read_text())
    try:
        out = render(args.seed, params, args.inputs[0].resolve(), args.out, args.size)
    except LookupError as e:
        print(e, file=sys.stderr)
        sys.exit(3)
    print(out)


if __name__ == "__main__":
    main()
