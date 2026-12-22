# Star Art

This project generates minimalist star-field artworks from real star positions.

## How a picture is made

Each picture is one place, one moment, and one catalog, drawn as a flat field.

- The place is an entry in `stargazing-locations.json`.
- The moment is astronomical dusk on the current UTC date. A sequence can shift it by date or by minutes after dusk.
- Skyfield, with the DE421 ephemeris, puts the observer at that place and turns catalog positions into altitude and azimuth.
- Stars come from the Hipparcos catalog, kept when they are brighter than the magnitude limit and inside the field of view. Named stars, galaxies, planets, nebulae, clusters, and exotic objects each bring their own catalog and follow the same path.
- The default view looks straight up. A stereographic projection centered at azimuth 0 degrees and altitude 90 degrees, with a 180 degree field of view, lays that dome into a circle. The horizon style draws a narrow altitude band across azimuth instead.
- Brighter stars are larger and more opaque. The ink is near-black on a near-white ground, with a thin circle around the field. `paper` and `ink` recolor the ground and the marks. `accent` colors the brightest stars.
- Batch targets stamp the magnitude, field of view, and time on the sheet. A single render or a sequence leaves that stamp off unless `footer` is set.

`make art` draws the overhead field twice: once with a bright magnitude limit, once with a deep one. Images land in `<images dir>/<style>/`.

## How to run

```
make setup      # sync dependencies with uv
make            # or `make all` — generates every style below
```

Individual styles:

```
make art        # generates the base star art
make stars      # generates named star renders
make galaxies   # generates galaxy renders
make planets    # generates planet renders
make nebulae    # generates nebula renders
make clusters   # generates star cluster renders
make exotic     # generates exotic object renders
make path       # generates the path renders
make timelapse  # generates timelapse frames for a single location
make horizon    # generates dusk-to-sunrise frames of a low-altitude band (12-20 deg), one sequence per magnitude limit
```

Other targets:

```
make test       # runs the unittest suite
make help       # lists all targets
```

Generated images are written outside the repo, to `$HOME/Documents/data/star-art/images` by
default. Override the location with `make <target> DATA_ROOT=/path` (changes
the root under which every repo's data lives) or `make <target> DATA_DIR=/path`
(changes this repo's data dir directly).

## Single render

`scripts/render.py` renders one style for one place and date, so pipelines can drive star-art reproducibly:

```
uv run python scripts/render.py --seed 1 --params params.json --out out/ --inputs sky.json [--size preview|full]
uv run python scripts/render.py --list-styles
```

- `sky.json`: `{"name", "lat", "lon", "date": "YYYY-MM-DD"}`.
- `params.json`: `{"style", "magnitude", "fov", "azimuth", "altitude", "minutes_after_dusk", "footer"}`; all but `style` optional. A sequence can also set `date`, `path_fraction`, `ghost_magnitude`, `focus`, `annotation`, `annotation_alpha`, `fixed_frame`, `allow_empty`, `tight`, `paper`, `ink`, and `accent`. `paper` and `ink` recolor the sumi star field. `accent` colors the brightest stars.
- Writes `<out>/render.png` (`preview` ≈1024 px, `full` 300 dpi). Exit code 3 means nothing was visible.
- Skyfield files are cached in `STAR_ART_CACHE` (default `$HOME/.cache/star-art`).
- Installed as a package, the same CLI is `star-art-render` or `python -m star_art.render`.

## Sequences

`scripts/sequence.py` steps one setting and writes `frame_0001.png` onward. When FFmpeg is on the path it also writes `loop.mp4`. Output goes to `sequences/<name>/` under the images directory. `preview` is the default size.

```
make sequence PRESET=ladder
make sequence PRESET=drift SIZE=full
```

Presets use the first place in `stargazing-locations.json`.

- `ladder` — magnitude 2 through 12 on 2026-12-21, the city field filling in.
- `drift` — the same sky on the four season dates of 2026.
- `horizon` — the low-altitude band panned in azimuth. `make horizon` writes the dusk-to-sunrise stills of that band.
- `breath` — four hours after dusk, previous ink held as a trail. `sequence.py --frames <dir> --trails 0.8` trails any existing `frame_*.png` directory, including one from `make timelapse`.
- `path` — a line drawn through named stars at magnitude 3.5; the last frame ghosts the fainter field.
- `portrait` — Andromeda centered, with surrounding stars and a distance note fading in.

Custom sweeps use one axis: `magnitude`, `date`, `minutes_after_dusk`, `azimuth`, `path_fraction`, `annotation_alpha`.

```
uv run python scripts/sequence.py --sky sky.json --params params.json --axis magnitude --from 2 --to 12 --steps 6 --out out/
uv run python scripts/sequence.py --frames frames/ --trails 0.8
```

`fixed_frame` keeps the circle still while the field fills in. `tight: false` keeps every frame the same pixel size. The installed CLI is `star-art-sequence`.

## Palette studies

`scripts/palettes.py` redraws one star field for each recorded paper and ink, then writes two contact sheets. The night is fixed: the first place in `stargazing-locations.json`, 2026-12-21, two hours after dusk, magnitude 4.5.

```
make palettes
```

Output is `studies/palettes/` under the images directory: `contact-keepers.png`, `contact-japanese.png`, and one PNG per pair. A two-ink pair puts the second color on the brightest stars.
