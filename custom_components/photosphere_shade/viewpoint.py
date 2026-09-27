"""Numeric viewpoint geometry: facade incidence, occlusion, glare.

No images. Sun azimuth/elevation are true-north NOAA values from solar.py.

Convention
----------
- Compass degrees, clockwise from north: 0=N, 90=E, 180=S, 270=W.
- ``facade_azimuth`` is the direction the *window faces* (outward normal).
  A south-facing window is 180.
- ``north_offset`` is added to true solar azimuth to get the site frame
  (photosphere / sloppy compass). 0 if the facade was measured on true north.
- Incidence is the angle between the sun vector and that outward normal on a
  *vertical* wall. **0° = sun on the horizon, dead-on to the glass.**
  90° = sun in the plane of the wall. >90° = sun behind the house.

Local horizon:
  ``horizon_elevation`` is the fallback (flat). ``horizon_curve`` is
  ``az:el`` samples (e.g. ``80:18, 90:28, 120:12``) interpolated around
  the compass — the Wasatch-bench case: sunrise delayed until the sun
  clears the ridgeline, not astronomical 0°.

Glare (Phase 3, numeric):
  open sky (above geometric + local horizon/curve, not in an occlusion range)
  AND sun in front of the facade (incidence < 90°)
  AND elevation in a direct-beam band
  AND incidence not too grazing.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import acos, cos, degrees, radians

# Direct sun through a vertical window is usefully "glary" in this band.
GLARE_MIN_ELEVATION = 2.0
GLARE_MAX_ELEVATION = 75.0
GLARE_MAX_INCIDENCE = 70.0

DEFAULT_FACADE_AZIMUTH = 180.0
DEFAULT_HORIZON_ELEVATION = 0.0
DEFAULT_NORTH_OFFSET = 0.0
# Roofline / overhang cutoff: above this elevation the sun can shoot over the
# window header; at/below it the eave puts the glass fully in shadow. 0 = off.
DEFAULT_SUN_BLOCKED_ELEVATION = 0.0


@dataclass(frozen=True, slots=True)
class AzimuthRange:
    """Inclusive compass span. Wraps if start > end (e.g. 350–20)."""

    start: float
    end: float

    def contains(self, azimuth: float) -> bool:
        az = azimuth % 360.0
        start = self.start % 360.0
        end = self.end % 360.0
        if start <= end:
            return start <= az <= end
        return az >= start or az <= end


@dataclass(frozen=True, slots=True)
class ViewpointConfig:
    facade_azimuth: float
    horizon_elevation: float
    north_offset: float
    occlusion: tuple[AzimuthRange, ...]
    horizon_curve: tuple[tuple[float, float], ...]
    sun_blocked_elevation: float = DEFAULT_SUN_BLOCKED_ELEVATION


@dataclass(frozen=True, slots=True)
class ViewpointAssessment:
    site_azimuth: float
    incidence: float
    in_front: bool
    occluded: bool
    local_horizon: float
    above_local_horizon: bool
    sun_in_open_sky: bool
    glare_risk: bool
    sun_blocked: bool


def parse_horizon_curve(text: str) -> tuple[tuple[float, float], ...]:
    """Parse ``'80:18, 90:28, 120:12'`` → (azimuth, elevation) samples."""
    raw = (text or "").strip()
    if not raw:
        return ()
    out: list[tuple[float, float]] = []
    for part in raw.split(","):
        chunk = part.strip()
        if not chunk:
            continue
        if ":" not in chunk:
            raise ValueError(f"horizon sample must look like 90:25, got {chunk!r}")
        a, e = chunk.split(":", 1)
        try:
            az = float(a.strip())
            el = float(e.strip())
        except ValueError as err:
            raise ValueError(f"horizon sample must be numbers, got {chunk!r}") from err
        if not 0.0 <= az <= 360.0:
            raise ValueError(f"horizon azimuth must be 0–360, got {chunk!r}")
        if not -10.0 <= el <= 90.0:
            raise ValueError(f"horizon elevation must be -10–90, got {chunk!r}")
        out.append((az % 360.0, el))
    return tuple(out)


def format_horizon_curve(samples: tuple[tuple[float, float], ...]) -> str:
    return ", ".join(f"{a:g}:{e:g}" for a, e in samples)


def _az_delta(a: float, b: float) -> float:
    return min((a - b) % 360.0, (b - a) % 360.0)


def upsert_horizon_sample(
    samples: tuple[tuple[float, float], ...],
    azimuth: float,
    elevation: float,
    *,
    replace_within: float = 4.0,
) -> tuple[tuple[float, float], ...]:
    """Insert or replace a ridgeline sample. Sorts by azimuth."""
    az = azimuth % 360.0
    el = max(-10.0, min(90.0, elevation))
    out: list[tuple[float, float]] = []
    replaced = False
    for a, e in samples:
        if _az_delta(a, az) <= replace_within:
            if not replaced:
                out.append((az, el))
                replaced = True
            continue
        out.append((a, e))
    if not replaced:
        out.append((az, el))
    out.sort(key=lambda p: p[0])
    return tuple(out)


def remove_horizon_sample(
    samples: tuple[tuple[float, float], ...],
    azimuth: float,
    *,
    within: float = 6.0,
) -> tuple[tuple[float, float], ...]:
    """Drop the sample nearest ``azimuth`` if it is within ``within`` degrees."""
    if not samples:
        return ()
    az = azimuth % 360.0
    best_i = min(range(len(samples)), key=lambda i: _az_delta(samples[i][0], az))
    if _az_delta(samples[best_i][0], az) > within:
        return samples
    return tuple(p for i, p in enumerate(samples) if i != best_i)


def horizon_at(
    azimuth: float,
    samples: tuple[tuple[float, float], ...],
    default: float,
) -> float:
    """Interpolate ridgeline elevation at ``azimuth``. Empty curve → ``default``."""
    if not samples:
        return default
    if len(samples) == 1:
        return samples[0][1]
    pts = sorted((a % 360.0, e) for a, e in samples)
    az = azimuth % 360.0
    n = len(pts)
    for i, (a1, e1) in enumerate(pts):
        a2, e2 = pts[(i + 1) % n]
        if _on_arc(az, a1, a2):
            return _lerp_circular(az, a1, e1, a2, e2)
    return default


def _on_arc(az: float, start: float, end: float) -> bool:
    if start <= end:
        return start <= az <= end
    return az >= start or az <= end


def _lerp_circular(
    az: float, a1: float, e1: float, a2: float, e2: float
) -> float:
    span = (a2 - a1) % 360.0
    if span == 0.0:
        return e1
    t = ((az - a1) % 360.0) / span
    return e1 + t * (e2 - e1)


def parse_occlusion_ranges(text: str) -> tuple[AzimuthRange, ...]:
    """Parse ``'120-160, 350-20'`` into ranges. Empty string → no occlusion."""
    raw = (text or "").strip()
    if not raw:
        return ()
    out: list[AzimuthRange] = []
    for part in raw.split(","):
        chunk = part.strip()
        if not chunk:
            continue
        if chunk.count("-") != 1:
            raise ValueError(f"occlusion range must look like 120-160, got {chunk!r}")
        a, b = chunk.split("-")
        try:
            start = float(a.strip())
            end = float(b.strip())
        except ValueError as err:
            raise ValueError(f"occlusion range must be numbers, got {chunk!r}") from err
        if not 0.0 <= start <= 360.0 or not 0.0 <= end <= 360.0:
            raise ValueError(f"occlusion azimuths must be 0–360, got {chunk!r}")
        out.append(AzimuthRange(start=start, end=end))
    return tuple(out)


def format_occlusion_ranges(ranges: tuple[AzimuthRange, ...]) -> str:
    return ", ".join(f"{r.start:g}-{r.end:g}" for r in ranges)


def incidence_angle_deg(
    sun_azimuth: float,
    sun_elevation: float,
    facade_azimuth: float,
) -> float:
    """Angle between sun vector and outward normal of a vertical facade."""
    el = radians(sun_elevation)
    daz = radians(sun_azimuth - facade_azimuth)
    dot = cos(el) * cos(daz)
    dot = max(-1.0, min(1.0, dot))
    return degrees(acos(dot))


def assess_viewpoint(
    true_azimuth: float,
    elevation: float,
    config: ViewpointConfig,
) -> ViewpointAssessment:
    """Map true-north sun az/el onto one numeric viewpoint."""
    site_az = (true_azimuth + config.north_offset) % 360.0
    incidence = incidence_angle_deg(site_az, elevation, config.facade_azimuth)
    in_front = incidence < 90.0
    occluded = any(span.contains(site_az) for span in config.occlusion)
    local_horizon = horizon_at(
        site_az, config.horizon_curve, config.horizon_elevation
    )
    above_local = elevation > local_horizon
    above_horizon = elevation > 0.0
    open_sky = above_horizon and above_local and not occluded
    glare = (
        open_sky
        and in_front
        and GLARE_MIN_ELEVATION <= elevation <= GLARE_MAX_ELEVATION
        and incidence <= GLARE_MAX_INCIDENCE
    )
    # Item 1 — the direct beam cannot reach the glass when (a) the sun is
    # behind the house (incidence >= 90°) or (b) the roofline / eave cuts the
    # beam: sun in front but at/below the configured cutoff elevation.
    roofline_cuts = (
        config.sun_blocked_elevation > 0.0
        and in_front
        and elevation <= config.sun_blocked_elevation
    )
    sun_blocked = roofline_cuts or not in_front
    return ViewpointAssessment(
        site_azimuth=site_az,
        incidence=incidence,
        in_front=in_front,
        occluded=occluded,
        local_horizon=local_horizon,
        above_local_horizon=above_local,
        sun_in_open_sky=open_sky,
        glare_risk=glare,
        sun_blocked=sun_blocked,
    )


def viewpoint_from_mapping(data: dict) -> ViewpointConfig:
    """Build a config from HA entry data/options (missing keys → defaults)."""
    occ_raw = data.get("occlusion_ranges", "")
    if isinstance(occ_raw, (list, tuple)):
        occlusion = tuple(
            AzimuthRange(float(a), float(b)) for a, b in occ_raw  # type: ignore[misc]
        )
    else:
        occlusion = parse_occlusion_ranges(str(occ_raw or ""))
    return ViewpointConfig(
        facade_azimuth=float(data.get("facade_azimuth", DEFAULT_FACADE_AZIMUTH)),
        horizon_elevation=float(
            data.get("horizon_elevation", DEFAULT_HORIZON_ELEVATION)
        ),
        north_offset=float(data.get("north_offset", DEFAULT_NORTH_OFFSET)),
        occlusion=occlusion,
        horizon_curve=parse_horizon_curve(str(data.get("horizon_curve") or "")),
        sun_blocked_elevation=float(
            data.get("sun_blocked_elevation", DEFAULT_SUN_BLOCKED_ELEVATION)
        ),
    )
