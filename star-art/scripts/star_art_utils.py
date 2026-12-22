import csv
from datetime import datetime, timedelta
from datetime import time as dtime
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pytz
from astral import Observer
from astral.sun import sun
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle
from matplotlib.transforms import Bbox
from numpy.typing import NDArray
from skyfield.api import Star, load
from skyfield.data import hipparcos
from timezonefinder import TimezoneFinder


class StarArtUtils:
    _TF = TimezoneFinder()
    _HIPPARCOS_CACHE: dict[tuple[str, str | None], Any] = {}

    @staticmethod
    def _get_luminance(color: str) -> float:
        if color.startswith("#"):
            hex_color = color.lstrip("#")
            if len(hex_color) == 6:
                r, g, b = (
                    int(hex_color[0:2], 16),
                    int(hex_color[2:4], 16),
                    int(hex_color[4:6], 16),
                )
            elif len(hex_color) == 3:
                r, g, b = (
                    int(hex_color[0] * 2, 16),
                    int(hex_color[1] * 2, 16),
                    int(hex_color[2] * 2, 16),
                )
            else:
                return 255
        elif color.lower() == "white":
            r, g, b = 255, 255, 255
        elif color.lower() == "black":
            r, g, b = 0, 0, 0
        else:
            return 200
        return 0.299 * r + 0.587 * g + 0.114 * b

    @classmethod
    def add_info_text(
        cls,
        fig: Figure,
        location: dict[str, Any] | str,
        obs_time: datetime,
        details: str,
        bg_color: str,
    ) -> None:
        luminance = cls._get_luminance(bg_color)
        text_color = "black" if luminance > 128 else "white"

        if isinstance(location, dict):
            name = location.get("name", "Unknown")
            lat = location.get("lat", 0.0)
            lon = location.get("lon", 0.0)
        else:
            name = str(location)
            lat = 0.0
            lon = 0.0

        tz_name = cls._TF.timezone_at(lat=lat, lng=lon)
        if tz_name:
            try:
                tz = pytz.timezone(tz_name)
                local_time = obs_time.astimezone(tz)
                time_str = local_time.strftime("%Y-%m-%d %H:%M %Z")
            except Exception:
                time_str = obs_time.strftime("%Y-%m-%d %H:%M UTC")
        else:
            time_str = obs_time.strftime("%Y-%m-%d %H:%M UTC")

        info_text = f"{name}  |  {lat:.2f}°, {lon:.2f}°  |  {time_str}  |  {details}"

        fig.text(
            0.5,
            -0.02,
            info_text,
            ha="center",
            fontsize=9,
            family="monospace",
            weight="normal",
            color=text_color,
        )

    @classmethod
    def get_timezone(cls, lat: float, lon: float) -> Any:
        tz_name = cls._TF.timezone_at(lat=lat, lng=lon)
        if tz_name:
            try:
                return pytz.timezone(tz_name)
            except Exception:
                return None
        return None

    @staticmethod
    def stereographic_project(
        alt: Any, az: Any, center_alt: float, center_az: float, fov: float
    ) -> tuple[NDArray[np.float64] | None, NDArray[np.float64] | None, NDArray[np.bool_]]:
        alt = np.asarray(alt, dtype=float)
        az = np.asarray(az, dtype=float)

        alt_rad = np.radians(alt)
        az_rad = np.radians(az)
        center_alt_rad = np.radians(float(center_alt))
        center_az_rad = np.radians(float(center_az))

        x1 = np.cos(alt_rad) * np.sin(az_rad)
        y1 = np.cos(alt_rad) * np.cos(az_rad)
        z1 = np.sin(alt_rad)

        x_c = np.cos(center_alt_rad) * np.sin(center_az_rad)
        y_c = np.cos(center_alt_rad) * np.cos(center_az_rad)
        z_c = np.sin(center_alt_rad)

        cos_dist = x1 * x_c + y1 * y_c + z1 * z_c
        cos_dist = np.clip(cos_dist, -1.0, 1.0)
        angular_dist = np.degrees(np.arccos(cos_dist))

        mask = angular_dist <= (float(fov) / 2.0)

        if not np.any(mask):
            return None, None, mask

        denom = 1.0 + cos_dist
        denom[denom == 0] = 1e-12
        k = 2.0 / denom

        dx = x1 - x_c
        dy = y1 - y_c

        x = k * dx
        y = k * dy

        return x, y, mask

    @staticmethod
    def get_astronomical_dusk(
        lat: float, lon: float, date: Any, tzinfo: Any = pytz.UTC
    ) -> datetime:
        try:
            observer = Observer(latitude=float(lat), longitude=float(lon), elevation=0)
            s = sun(observer, date=date, tzinfo=tzinfo)
            if "dusk" in s and s["dusk"] is not None:
                return s["dusk"]
            if "sunset" in s and s["sunset"] is not None:
                return s["sunset"] + timedelta(hours=2)
        except Exception as e:
            print(f"Could not calculate dusk using astral: {e}")

        tz_fallback = tzinfo or pytz.UTC
        try:
            return datetime.combine(date, dtime(hour=20, minute=0), tzinfo=tz_fallback)
        except Exception:
            return datetime.now(tz_fallback)

    @staticmethod
    def get_sunrise(lat: float, lon: float, date: Any, tzinfo: Any = pytz.UTC) -> datetime:
        try:
            observer = Observer(latitude=float(lat), longitude=float(lon), elevation=0)
            s = sun(observer, date=date, tzinfo=tzinfo)
            if "sunrise" in s and s["sunrise"] is not None:
                return s["sunrise"]
        except Exception as e:
            print(f"Could not calculate sunrise using astral: {e}")

        tz_fallback = tzinfo or pytz.UTC
        try:
            return datetime.combine(date, dtime(hour=6, minute=0), tzinfo=tz_fallback)
        except Exception:
            return datetime.now(tz_fallback)

    @classmethod
    def get_night_window(cls, lat: float, lon: float) -> tuple[datetime, datetime]:
        """Tonight's astronomical dusk and the following sunrise, using the location's local date."""
        tz = cls.get_timezone(lat, lon) or pytz.UTC
        local_date = datetime.now(pytz.UTC).astimezone(tz).date()

        dusk = cls.get_astronomical_dusk(lat, lon, local_date, tzinfo=tz)
        sunrise = cls.get_sunrise(lat, lon, local_date, tzinfo=tz)
        if sunrise <= dusk:
            sunrise = cls.get_sunrise(lat, lon, local_date + timedelta(days=1), tzinfo=tz)
        return dusk, sunrise

    @staticmethod
    def place_labels(ax: Axes, objects: dict[str, Any], color: str = "#1a1a1a") -> None:
        fig = ax.figure
        fig.canvas.draw()
        # get_renderer() is backend-specific and not declared on the abstract FigureCanvasBase stub.
        renderer = fig.canvas.get_renderer()  # type: ignore[attr-defined]
        inv = ax.transData.inverted()

        obj_xy = np.column_stack([objects["x"], objects["y"]])
        obj_disp = ax.transData.transform(obj_xy)
        max_obj_x = np.max(obj_disp[:, 0])
        max_obj_y = np.max(obj_disp[:, 1])

        order = np.argsort(objects["mag"])
        placed_bboxes: list[Bbox] = []

        font: dict[str, Any] = {
            "fontsize": 7,
            "family": "monospace",
            "color": color,
            "ha": "left",
            "va": "bottom",
            "clip_on": False,
        }

        max_label_width = 0.0
        for idx in order:
            temp = ax.text(0, 0, objects["name"][idx], alpha=0, **font)
            bbox = temp.get_window_extent(renderer)
            temp.remove()
            max_label_width = max(max_label_width, bbox.width)

        fallback_x = max_obj_x + max_label_width * 3 + 20
        fallback_y = max_obj_y + 20
        fallback_gap = 6

        for idx in order:
            name = objects["name"][idx]
            temp = ax.text(0, 0, name, alpha=0, **font)
            bbox = temp.get_window_extent(renderer)
            temp.remove()
            w, h = bbox.width, bbox.height

            sx, sy = obj_disp[idx]
            min_offset = max(10, 0.6 * max(w, h))
            step = 6
            found = False

            for ring in range(80):
                r = min_offset + ring * step
                points = 12 + ring // 3
                for k in range(points):
                    angle = 2 * np.pi * k / points
                    cx = sx + np.cos(angle) * r
                    cy = sy + np.sin(angle) * r
                    cand = Bbox.from_bounds(cx, cy, w, h)

                    if any(cand.overlaps(b) for b in placed_bboxes):
                        continue
                    pad = 2.0
                    if np.any(
                        (obj_disp[:, 0] >= cand.x0 - pad)
                        & (obj_disp[:, 0] <= cand.x1 + pad)
                        & (obj_disp[:, 1] >= cand.y0 - pad)
                        & (obj_disp[:, 1] <= cand.y1 + pad)
                    ):
                        continue

                    data_x, data_y = inv.transform((cx, cy))
                    ax.text(data_x, data_y, name, **font)
                    placed_bboxes.append(cand)
                    found = True
                    break
                if found:
                    break

            if not found:
                while True:
                    cx = fallback_x
                    cy = fallback_y
                    cand = Bbox.from_bounds(cx, cy, w, h)
                    if not any(cand.overlaps(b) for b in placed_bboxes):
                        data_x, data_y = inv.transform((cx, cy))
                        ax.text(data_x, data_y, name, **font)
                        placed_bboxes.append(cand)
                        fallback_y -= h + fallback_gap
                        break
                    fallback_y -= h + fallback_gap

    @staticmethod
    def load_named_stars(csv_path: str) -> list[dict[str, Any]]:
        stars: list[dict[str, Any]] = []
        with open(csv_path, newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                stars.append({"name": row["name"].strip(), "hip_id": int(row["hip_id"])})
        return stars

    @classmethod
    def _load_hipparcos(cls, source: str = "remote", hipparcos_file: str | None = None) -> Any:
        cache_key = (source, hipparcos_file)
        if cache_key in cls._HIPPARCOS_CACHE:
            return cls._HIPPARCOS_CACHE[cache_key]

        try:
            if source == "remote":
                with load.open(hipparcos.URL) as f:
                    df = hipparcos.load_dataframe(f)
            elif hipparcos_file is None:
                raise ValueError("hipparcos_file is required when source is not 'remote'")
            else:
                with open(hipparcos_file, "rb") as f:
                    df = hipparcos.load_dataframe(f)
        except Exception as e:
            if source == "remote":
                print(f"Failed to load Hipparcos catalog: {e}")
            else:
                print(f"Failed to load Hipparcos catalog from '{hipparcos_file}': {e}")
            df = None

        cls._HIPPARCOS_CACHE[cache_key] = df
        return df

    @classmethod
    def get_visible_stars(
        cls,
        observer: Any,
        obs_time: datetime,
        magnitude_limit: float,
        center_alt: float,
        center_az: float,
        fov: float,
    ) -> dict[str, Any] | None:
        df = cls._load_hipparcos(source="remote")
        if df is None or len(df) == 0:
            print("Hipparcos catalog not available.")
            return None

        visible_df = df[df["magnitude"] <= float(magnitude_limit)].copy()
        if len(visible_df) == 0:
            return None

        try:
            stars = Star.from_dataframe(visible_df)
        except Exception as e:
            print(f"Error creating Star objects: {e}")
            return None

        ts = load.timescale()
        try:
            t = ts.from_datetime(obs_time)
        except Exception:
            if obs_time.tzinfo is None:
                obs_time = obs_time.replace(tzinfo=pytz.UTC)
            t = ts.from_datetime(obs_time)

        astrometric = observer.at(t).observe(stars)
        app = astrometric.apparent()
        alt, az, _ = app.altaz()

        alt_deg = np.asarray(alt.degrees)
        az_deg = np.asarray(az.degrees)

        x, y, mask = cls.stereographic_project(alt_deg, az_deg, center_alt, center_az, fov)

        if x is None or y is None:
            return None

        mags = np.asarray(visible_df["magnitude"].values)

        if mask.shape[0] != mags.shape[0]:
            minlen = min(mask.shape[0], mags.shape[0])
            mask = mask[:minlen]
            mags = mags[:minlen]
            x = x[:minlen]
            y = y[:minlen]

        return {"x": x[mask], "y": y[mask], "mag": mags[mask], "count": int(np.sum(mask))}

    @classmethod
    def get_horizon_band_stars(
        cls,
        observer: Any,
        obs_time: datetime,
        magnitude_limit: float,
        alt_min: float,
        alt_max: float,
        center_az: float,
        fov: float,
    ) -> dict[str, Any] | None:
        """Stars within a horizontal altitude band, in azimuth/altitude (panoramic) coordinates."""
        df = cls._load_hipparcos(source="remote")
        if df is None or len(df) == 0:
            print("Hipparcos catalog not available.")
            return None

        visible_df = df[df["magnitude"] <= float(magnitude_limit)].copy()
        if len(visible_df) == 0:
            return None

        try:
            stars = Star.from_dataframe(visible_df)
        except Exception as e:
            print(f"Error creating Star objects: {e}")
            return None

        ts = load.timescale()
        try:
            t = ts.from_datetime(obs_time)
        except Exception:
            if obs_time.tzinfo is None:
                obs_time = obs_time.replace(tzinfo=pytz.UTC)
            t = ts.from_datetime(obs_time)

        astrometric = observer.at(t).observe(stars)
        app = astrometric.apparent()
        alt, az, _ = app.altaz()

        alt_deg = np.asarray(alt.degrees)
        az_deg = np.asarray(az.degrees)
        mags = np.asarray(visible_df["magnitude"].values)

        az_offset = ((az_deg - float(center_az) + 180.0) % 360.0) - 180.0

        mask = (
            (alt_deg >= float(alt_min))
            & (alt_deg <= float(alt_max))
            & (np.abs(az_offset) <= float(fov) / 2.0)
        )

        return {
            "x": az_offset[mask],
            "y": alt_deg[mask],
            "mag": mags[mask],
            "count": int(np.sum(mask)),
        }

    @classmethod
    def get_named_stars(
        cls,
        observer: Any,
        obs_time: datetime,
        named_stars: list[dict[str, Any]],
        center_alt: float,
        center_az: float,
        fov: float,
        hipparcos_file: str,
    ) -> dict[str, Any] | None:
        df = cls._load_hipparcos(source="local", hipparcos_file=hipparcos_file)
        if df is None or len(df) == 0:
            print("Hipparcos catalog not available.")
            return None

        hip_ids = [row["hip_id"] for row in named_stars]
        available = df.loc[df.index.intersection(hip_ids)]
        if len(available) == 0:
            return None

        ordered = [row for row in named_stars if row["hip_id"] in available.index]
        df_ordered = available.loc[[row["hip_id"] for row in ordered]]

        stars = Star.from_dataframe(df_ordered)
        ts = load.timescale(builtin=True)
        if obs_time.tzinfo is None:
            obs_time = obs_time.replace(tzinfo=pytz.UTC)
        t = ts.from_datetime(obs_time)

        alt, az, _ = observer.at(t).observe(stars).apparent().altaz()
        x, y, mask = cls.stereographic_project(alt.degrees, az.degrees, center_alt, center_az, fov)
        if x is None or y is None:
            return None

        mags = np.asarray(df_ordered["magnitude"].values)
        names = np.asarray([row["name"] for row in ordered])

        return {
            "x": x[mask],
            "y": y[mask],
            "mag": mags[mask],
            "name": names[mask],
            "count": int(np.sum(mask)),
        }

    @staticmethod
    def get_objects_by_ra_dec(
        observer: Any,
        obs_time: datetime,
        objects: list[dict[str, Any]],
        center_alt: float,
        center_az: float,
        fov: float,
    ) -> dict[str, Any] | None:
        alt_list = []
        az_list = []
        mags = []
        names = []

        ts = load.timescale(builtin=True)
        if obs_time.tzinfo is None:
            obs_time = obs_time.replace(tzinfo=pytz.UTC)
        t = ts.from_datetime(obs_time)

        for obj in objects:
            star = Star(ra_hours=obj["ra"], dec_degrees=obj["dec"])
            alt, az, _ = observer.at(t).observe(star).apparent().altaz()
            alt_list.append(alt.degrees)
            az_list.append(az.degrees)
            mags.append(obj["mag"])
            names.append(obj["name"])

        x, y, mask = StarArtUtils.stereographic_project(
            alt_list, az_list, center_alt, center_az, fov
        )
        if x is None or y is None:
            return None

        mags_arr = np.asarray(mags)
        names_arr = np.asarray(names)

        return {
            "x": x[mask],
            "y": y[mask],
            "mag": mags_arr[mask],
            "name": names_arr[mask],
            "count": int(np.sum(mask)),
        }

    @staticmethod
    def frame_radius(center_alt: float, center_az: float, fov: float) -> float:
        """Projected radius of the field edge, so a sequence can keep one circle."""
        alt_r = np.radians(float(center_alt))
        az_r = np.radians(float(center_az))
        center = np.array(
            [
                np.cos(alt_r) * np.sin(az_r),
                np.cos(alt_r) * np.cos(az_r),
                np.sin(alt_r),
            ],
            dtype=float,
        )
        helper = np.array([1.0, 0.0, 0.0] if abs(float(center[2])) > 0.9 else [0.0, 0.0, 1.0])
        u = np.cross(center, helper)
        u = u / np.linalg.norm(u)
        v = np.cross(center, u)
        theta = np.radians(float(fov) / 2.0)
        radii: list[float] = []
        for bearing in np.linspace(0.0, 2.0 * np.pi, 64, endpoint=False):
            direction = np.cos(theta) * center + np.sin(theta) * (
                np.cos(bearing) * u + np.sin(bearing) * v
            )
            alt = float(np.degrees(np.arcsin(np.clip(direction[2], -1.0, 1.0))))
            az = float(np.degrees(np.arctan2(direction[0], direction[1])))
            x, y, mask = StarArtUtils.stereographic_project(
                [alt], [az], center_alt, center_az, float(fov) + 1.0
            )
            if x is None or y is None or not bool(mask[0]):
                continue
            radii.append(float(np.hypot(x[0], y[0])))
        if not radii:
            return 1.0
        return max(radii)

    @staticmethod
    def sumi_star_style(
        stars: dict[str, Any] | None,
        fov: float,
        ghost: dict[str, Any] | None = None,
        fixed_frame: bool = False,
        center_alt: float = 90.0,
        center_az: float = 0.0,
        paper: str = "#fdfdf9",
        ink: str = "#1a1a1a",
        accent: str | None = None,
    ) -> tuple[Figure | None, str]:
        has_stars = stars is not None and int(stars.get("count", 0)) > 0
        has_ghost = ghost is not None and int(ghost.get("count", 0)) > 0
        if not has_stars and not has_ghost and not fixed_frame:
            return None, "white"

        fig, ax = plt.subplots(figsize=(12, 12), facecolor=paper, dpi=300)
        ax.set_facecolor(paper)
        ax.set_aspect("equal")

        if has_ghost and ghost is not None:
            ghost_sizes = 18 * np.exp(-ghost["mag"] / 2.2)
            ax.scatter(
                ghost["x"],
                ghost["y"],
                s=ghost_sizes,
                c=ink,
                alpha=0.16,
                linewidths=0,
                zorder=1,
            )

        chunks: list[NDArray[np.float64]] = []
        if has_stars and stars is not None:
            mags = np.asarray(stars["mag"], dtype=float)
            sizes = 40 * np.exp(-mags / 2.2)
            alphas = np.clip(0.9 - (mags - np.min(mags)) / 12, 0.3, 0.9)
            # Accent is the brightest slice, the same cut as the palette sheets.
            if accent:
                count = min(len(mags), max(5, int(round(len(mags) * 0.12))))
                bright = np.zeros(len(mags), dtype=bool)
                bright[np.argsort(mags)[:count]] = True
                if np.any(~bright):
                    ax.scatter(
                        stars["x"][~bright],
                        stars["y"][~bright],
                        s=sizes[~bright],
                        c=ink,
                        alpha=alphas[~bright],
                        linewidths=0,
                        zorder=2,
                    )
                ax.scatter(
                    stars["x"][bright],
                    stars["y"][bright],
                    s=sizes[bright],
                    c=accent,
                    alpha=alphas[bright],
                    linewidths=0,
                    zorder=3,
                )
            else:
                ax.scatter(
                    stars["x"], stars["y"], s=sizes, c=ink, alpha=alphas, linewidths=0, zorder=2
                )
            chunks.append(np.hypot(stars["x"], stars["y"]))
        if has_ghost and ghost is not None:
            chunks.append(np.hypot(ghost["x"], ghost["y"]))

        if fixed_frame:
            r_max = StarArtUtils.frame_radius(center_alt, center_az, fov) * 1.02
        elif chunks:
            r_max = float(np.max(np.concatenate(chunks)))
        else:
            r_max = 1.0

        ax.set_xlim(-r_max, r_max)
        ax.set_ylim(-r_max, r_max)
        ax.axis("off")

        circle = Circle((0, 0), r_max, color=ink, fill=False, linewidth=0.25)
        ax.add_patch(circle)

        return fig, paper

    @staticmethod
    def horizon_slice_style(
        stars: dict[str, Any] | None, alt_min: float, alt_max: float, fov: float
    ) -> tuple[Figure, str]:
        """Renders an empty band (horizon line only) when no stars are given, so timelapse frames stay contiguous."""
        fig, ax = plt.subplots(figsize=(18, 6), facecolor="#fdfdf9", dpi=300)
        ax.set_facecolor("#fdfdf9")

        if stars is not None and stars.get("count", 0) > 0:
            sizes = 40 * np.exp(-stars["mag"] / 2.2)
            alphas = np.clip(0.9 - stars["mag"] / 12, 0.3, 0.9)
            ax.scatter(stars["x"], stars["y"], s=sizes, c="#1a1a1a", alpha=alphas, linewidths=0)

        ax.set_xlim(-fov / 2.0, fov / 2.0)
        ax.set_ylim(alt_min, alt_max)
        ax.axis("off")

        ax.axhline(alt_min, color="#1a1a1a", linewidth=0.25)

        return fig, "#fdfdf9"

    @staticmethod
    def sumi_object_style(objects: dict[str, Any] | None) -> tuple[Figure | None, str]:
        if objects is None or objects.get("count", 0) == 0:
            return None, "white"

        fig, ax = plt.subplots(figsize=(12, 12), facecolor="#fdfdf9", dpi=300)
        ax.set_facecolor("#fdfdf9")
        ax.set_aspect("equal")

        radii = np.sqrt(objects["x"] ** 2 + objects["y"] ** 2)
        r_max = np.max(radii) * 1.0

        sizes = 40 * np.exp(-objects["mag"] / 2.2)
        sizes = np.maximum(sizes, 6.0)
        alphas = np.clip(0.9 - (objects["mag"] - np.min(objects["mag"])) / 12, 0.3, 0.9)
        alphas = np.maximum(alphas, 0.55)

        ax.scatter(objects["x"], objects["y"], s=sizes, c="#1a1a1a", alpha=alphas, linewidths=0)

        StarArtUtils.place_labels(ax, objects)

        ax.set_xlim(-r_max, r_max)
        ax.set_ylim(-r_max, r_max)
        ax.axis("off")

        circle = Circle((0, 0), r_max, color="#1a1a1a", fill=False, linewidth=0.25)
        ax.add_patch(circle)

        return fig, "#fdfdf9"
