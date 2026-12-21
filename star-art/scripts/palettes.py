"""Redraw the recorded palette studies for one night sky."""

from __future__ import annotations

import argparse
import json
import math
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Any, NamedTuple

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle  # noqa: E402
from numpy.typing import NDArray  # noqa: E402
from star_art_utils import StarArtUtils  # noqa: E402

# The sheets record this night. The date stays put when the script is run later.
STUDY_DATE = date(2026, 12, 21)
MINUTES_AFTER_DUSK = 120
MAGNITUDE = 4.5
FOV = 180.0


class Pair(NamedTuple):
    slug: str
    title: str
    paper: str
    ink: str
    accent: str | None = None


KEEPERS: tuple[Pair, ...] = (
    Pair("current", "current star-art", "#fdfdf9", "#1a1a1a"),
    Pair("sumi-wash", "working default", "#f7f4ee", "#1a1a1a"),
    Pair("cinnabar-soot", "cinnabar soot", "#f2ebe3", "#1e1c1a"),
    Pair("cinnabar-soot", "cinnabar soot", "#efe8df", "#a83228"),
    Pair("cinnabar-soot", "cinnabar soot", "#f6f0e8", "#2a2420"),
    Pair("cinnabar-soot", "cinnabar soot", "#f4eee5", "#c23a1e"),
    Pair("cinnabar-soot", "cinnabar soot", "#efe7dc", "#151311"),
    Pair("monochrome-invert", "monochrome invert", "#1c1c1c", "#e8e6e2"),
    Pair("monochrome-invert", "monochrome invert", "#141414", "#f0eeea"),
    Pair("monochrome-invert", "monochrome invert", "#222222", "#d8d6d2"),
    Pair("riso-overprint", "riso overprint", "#f4efe4", "#2743c9", "#ff5a8a"),
    Pair("riso-overprint", "riso overprint", "#f1ebdd", "#ff5a8a", "#2743c9"),
    Pair("teal-rust", "teal rust", "#ebe4d8", "#1f5c5c"),
    Pair("teal-rust", "teal rust", "#e8dfd2", "#a84828"),
    Pair("teal-rust", "teal rust", "#f0e9de", "#2a6a62"),
    Pair("vermillion-seal", "vermillion seal", "#f3ebe0", "#b53a2a"),
    Pair("vermillion-seal", "vermillion seal", "#efe6d6", "#9c2f22"),
    Pair("vermillion-seal", "vermillion seal", "#f7f0e6", "#c44536"),
    Pair("sumi-classic", "sumi classic", "#eef0ef", "#262b2a"),
    Pair("sumi-classic", "sumi classic", "#f2f1ee", "#302f2c"),
    Pair("sumi-classic", "sumi classic", "#eceeec", "#212423"),
    Pair("indigo-night", "indigo night", "#e8e6e1", "#1a2744"),
    Pair("indigo-night", "indigo night", "#dfe3ea", "#243056"),
    Pair("indigo-night", "indigo night", "#0c1220", "#c5cddc"),
)

# Frozen spread of painting and print colors. Picking from the extracts again would change the sheet.
JAPANESE: tuple[Pair, ...] = (
    Pair("painting", "painting Maruyama Ōshin", "#A48F77", "#6C2C0F"),
    Pair("painting", "painting Ōtagaki Rengetsu", "#E2DEE1", "#0A0C18"),
    Pair("print", "print Utagawa Yoshitora", "#FDEAC9", "#9B7C54"),
    Pair("painting", "painting unknown", "#9A7C52", "#1B1715"),
    Pair("painting", "painting Unidentified", "#F8E49B", "#626D81"),
    Pair("painting", "painting Sekishō Shōan", "#C19E68", "#3F2C18"),
    Pair("painting", "painting unknown", "#D9CEB9", "#2B442D"),
    Pair("print", "print Hasegawa Sadanobu", "#A8AE9F", "#26465F"),
    Pair("painting", "painting Unkoku Tōgan", "#797260", "#231E20"),
    Pair("painting", "painting unknown", "#C1B39A", "#635A4E"),
    Pair("painting", "painting Chōbunsai Eishi", "#DFCBA9", "#73675D"),
    Pair("print", "print Hasegawa Sadanobu", "#F9F8F4", "#5E6E6A"),
)


def sheet_name(group: str, index: int, pair: Pair) -> str:
    mark = pair.ink.lstrip("#")
    if pair.accent:
        mark = f"{mark}+{pair.accent.lstrip('#')}"
    return f"{group}-{index:02d}-{pair.slug}__{pair.paper.lstrip('#')}__{mark}.png"


def caption(pair: Pair) -> str:
    lines = [pair.title, f"{pair.paper}  {pair.ink}"]
    if pair.accent:
        lines.append(f"brightest {pair.accent}")
    return "\n".join(lines)


def bright_mask(mags: NDArray[np.float64]) -> NDArray[np.bool_]:
    count = max(5, int(round(len(mags) * 0.12)))
    count = min(count, len(mags))
    mask = np.zeros(len(mags), dtype=bool)
    if count:
        mask[np.argsort(mags)[:count]] = True
    return mask


def draw(stars: dict[str, Any], pair: Pair, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 8), facecolor=pair.paper, dpi=110)
    ax.set_facecolor(pair.paper)
    ax.set_aspect("equal")
    mags = np.asarray(stars["mag"], dtype=float)
    sizes = 40 * np.exp(-mags / 2.2)
    alphas = np.clip(0.9 - (mags - mags.min()) / 12, 0.3, 0.9)
    x = np.asarray(stars["x"])
    y = np.asarray(stars["y"])
    if pair.accent is None:
        ax.scatter(x, y, s=sizes, c=pair.ink, alpha=alphas, linewidths=0, zorder=2)
    else:
        bright = bright_mask(mags)
        ax.scatter(
            x[~bright],
            y[~bright],
            s=sizes[~bright],
            c=pair.ink,
            alpha=alphas[~bright],
            linewidths=0,
            zorder=2,
        )
        ax.scatter(
            x[bright],
            y[bright],
            s=sizes[bright],
            c=pair.accent,
            alpha=alphas[bright],
            linewidths=0,
            zorder=3,
        )
    radius = StarArtUtils.frame_radius(90.0, 0.0, FOV) * 1.02
    ax.set_xlim(-radius, radius)
    ax.set_ylim(-radius, radius)
    ax.axis("off")
    ax.add_patch(Circle((0, 0), radius, color=pair.ink, fill=False, linewidth=0.6))
    fig.savefig(path, facecolor=pair.paper)
    plt.close(fig)


def write_contact(items: list[tuple[Path, str]], dest: Path, columns: int = 6) -> None:
    rows = max(1, math.ceil(len(items) / columns))
    fig = plt.figure(
        figsize=(columns * 2.7, rows * 3.15),
        dpi=120,
        facecolor="#f7f4ee",
        layout="constrained",
    )
    for i, (path, text) in enumerate(items):
        ax = fig.add_subplot(rows, columns, i + 1)
        ax.imshow(plt.imread(path))
        ax.axis("off")
        ax.set_title(text, fontsize=7, color="#1a1a1a", loc="left", pad=3)
    fig.savefig(dest, facecolor="#f7f4ee")
    plt.close(fig)


def first_place() -> tuple[float, float]:
    candidates = (
        Path("stargazing-locations.json"),
        Path(__file__).resolve().parent.parent / "stargazing-locations.json",
    )
    for path in candidates:
        if path.exists():
            place = json.loads(path.read_text())[0]
            return float(place["lat"]), float(place["lon"])
    raise FileNotFoundError("stargazing-locations.json not found")


def load_stars() -> dict[str, Any]:
    cache = Path(os.environ.get("STAR_ART_CACHE", Path.home() / ".cache" / "star-art"))
    cache.mkdir(parents=True, exist_ok=True)
    os.chdir(cache)
    from skyfield.api import load, wgs84

    lat, lon = first_place()
    when = StarArtUtils.get_astronomical_dusk(lat, lon, STUDY_DATE) + timedelta(
        minutes=MINUTES_AFTER_DUSK
    )
    observer = load("de421.bsp")["earth"] + wgs84.latlon(lat, lon)
    stars = StarArtUtils.get_visible_stars(observer, when, MAGNITUDE, 90.0, 0.0, FOV)
    if stars is None or int(stars["count"]) == 0:
        raise SystemExit("no stars")
    print(f"stars {stars['count']} at {when.isoformat()}")
    return stars


def output_dir(arg: str | None) -> Path:
    if arg:
        return Path(arg).resolve()
    root = Path(os.environ.get("STAR_ART_IMAGES_DIR", "images"))
    return (root / "studies" / "palettes").resolve()


def render_group(
    group: str, pairs: tuple[Pair, ...], stars: dict[str, Any], out: Path
) -> list[tuple[Path, str]]:
    items: list[tuple[Path, str]] = []
    for index, pair in enumerate(pairs, start=1):
        path = out / sheet_name(group, index, pair)
        draw(stars, pair, path)
        items.append((path, caption(pair)))
        print(path.name)
    return items


def main() -> None:
    parser = argparse.ArgumentParser(description="Redraw the recorded palette studies")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    out = output_dir(str(args.out) if args.out else None)
    out.mkdir(parents=True, exist_ok=True)
    stars = load_stars()
    keepers = render_group("keeper", KEEPERS, stars, out)
    japanese = render_group("jp", JAPANESE, stars, out)
    write_contact(keepers, out / "contact-keepers.png")
    write_contact(japanese, out / "contact-japanese.png")
    print(out / "contact-keepers.png")
    print(out / "contact-japanese.png")


if __name__ == "__main__":
    main()
