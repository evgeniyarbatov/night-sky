# AGENTS.md

Each top-level folder is an independent project. Work inside one folder; `cd <folder> && make help` lists its targets. Each folder has its own `AGENTS.md`; read it first.

## Hub setup

- Python folders share one uv workspace: `uv sync --all-packages` at the root (or `make setup` in the folder).
- Observer location is set per folder in `config.json`.
- Generated images and data go outside the repo by default (`DATA_DIR` / `*_DIR` env vars, usually under `~/Documents/data`).

## Needs

| Tag | Meaning |
|---|---|
| `stellarium` | Stellarium rendered headlessly in Docker (`make stellarium-image` builds it) |
| `nasa` | `NASA_API_KEY` in the environment (falls back to the rate-limited demo key) |
| `gpx` | A run GPX; a committed sample is used when none is given |

## Folders

| Folder | What it does | Run | Needs |
|---|---|---|---|
| `stargazing-on-the-run` | Sky log and Stellarium renders of what I faced on night runs | `make gpx SRC=<file.gpx> sky-log`; `make run` for the full pipeline | `gpx`; render targets need `stellarium` |
| `constellations` | Nightly plots of the IAU constellations visible from one location | `make run` | network (IAU pages) |
| `sun-year` | Year-round solar charts: rise/set azimuth and times, day length, golden hour | `make run`, or `make plot` | — |
| `star-art` | Generative artworks of stars, galaxies, planets, nebulae and clusters | `make art`, or `make run` | — |
| `space-images` | Downloads NASA imagery with captions and credit | `make nasa planets` | `nasa` |
| `living-room-solar-system` | Where the planets are, projected onto the living-room walls | `make run` | — |

## Cautions

- `constellations`: `make plot` clears `$(DATA_DIR)/plots/` first.
- `sun-year` is the solar-geometry source other hubs copy (route-lab, ultra-prep, vietnam-city-lab, edge-llm); changing its maths changes their expected numbers.

## Design principles

- **Observer + time → sky.** Every folder starts from a place and a moment.
- **Folders stand alone** and share only the uv workspace.
- **Real data first:** catalogues, ephemerides and NASA imagery, with credit kept beside the image.

## Before you finish a change

- Search for functions, files, settings and dependencies the change left unused, and delete them. Don't comment code out.
- In the same commit, correct whatever the change made wrong in `README.md`, `docs/` and this file. Fix stale lines you come across.
- Docs live next to the project, in `<folder>/docs/`. If the folder you change has a pipeline of several connected steps and nothing explains it, write `<folder>/docs/architecture.md` for a person who hasn't read the code: a diagram, the steps in order, where results are kept. Don't document one-off scripts.
- If the project's purpose or audience changed, rewrite the opening of `README.md` and this file, and propose a new GitHub description.
- Run the tests. The `upkeep` workflow also fails on broken doc links, documented `make` targets that don't exist, and unused Python code.
