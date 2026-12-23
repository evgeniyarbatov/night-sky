# night-sky

The sky above my runs: which stars and constellations are up, where the sun rises and sets through the year, real NASA imagery, and art and room-scale models made from all of it. Every folder starts from the same thing, an observer at a place and time, sometimes taken point by point from a GPX run.

## How the pieces fit

```
observer location (config.json) or a GPX run
        │
        ├─► what's up ─────► stargazing-on-the-run (Stellarium), constellations, sun-year
        └─► what to make ──► star-art, space-images (NASA), living-room-solar-system
```

## Shared building blocks

- **Observer + time → sky**: each folder's `config.json` sets the location. stargazing-on-the-run turns every point of a GPX into an observer.
- **Stellarium** for rendered skies; ephemeris maths for the sun and planets.

## Projects

**What's in the sky**

| Folder | What it does | Run |
|---|---|---|
| [stargazing-on-the-run/](stargazing-on-the-run) | Renders the sky seen during night and early-morning runs with Stellarium, from a GPX | `make gpx sky-log stellarium-image` |
| [constellations/](constellations) | Nightly plots of the IAU constellations visible from one location, dusk to dawn | `make run` |
| [sun-year/](sun-year) | Year-round solar charts: rise/set azimuth and times, sun path, day length, golden hour | `make plot` |

**Making things from it**

| Folder | What it does | Run |
|---|---|---|
| [star-art/](star-art) | Generative artworks of stars, galaxies, planets, nebulae and clusters | `make art` |
| [space-images/](space-images) | Downloads real NASA imagery, with a roadmap from Earth to the stars | `make nasa planets` |
| [living-room-solar-system/](living-room-solar-system) | Where the planets are, projected onto the living-room walls | `make run` |

## Getting started

`sun-year` needs no keys or downloads ([uv](https://docs.astral.sh/uv/) only):

```bash
git clone https://github.com/evgeniyarbatov/night-sky.git
cd night-sky/sun-year
make plot
```

Per-folder run commands, dependencies and cautions for coding agents: [AGENTS.md](AGENTS.md).

Each folder is a standalone Python project with its own Makefile; Python folders share one uv workspace (`uv sync --all-packages` at the root); run targets from inside a folder or with `make -C <folder> <target>`. Observer location is set in each folder's `config.json`. `stargazing-on-the-run` also needs Stellarium.

Related live site: [solar-lunar-times](https://github.com/evgeniyarbatov/solar-lunar-times), sun and moon times for where you are now.

## License

[MIT](LICENSE.md)
