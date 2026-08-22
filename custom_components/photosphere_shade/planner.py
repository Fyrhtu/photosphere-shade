"""Venetian tilt planner (HA-free).

Semantic tilt is 0 = fully closed (max block), 100 = fully open (slats
horizontal / max view). ``tilt_invert`` maps that onto whatever the cover
entity thinks 0/100 means.

Auto + glare: slat dip from horizontal tracks solar elevation so the beam
is cut while the sky stays visible. Horizon punch (el ≈ 0) → closed;
high sun → more open.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

# Keep in sync with const.MODES (planner must stay importable without HA).
MODE_CLOSED = "closed"
MODE_OPEN = "open"
MODE_AUTO = "auto"
MODE_MANUAL = "manual"

DEFAULT_TILT_CLOSED = 0.0
DEFAULT_TILT_OPEN = 100.0
DEFAULT_HYSTERESIS = 8.0
DEFAULT_MIN_DWELL_S = 300.0
DEFAULT_DROP_WHEN_CLOSED = True
DEFAULT_RAISE_WHEN_OPEN = False
DEFAULT_TILT_INVERT = False


@dataclass(frozen=True, slots=True)
class VenetianSettings:
    tilt_closed: float = DEFAULT_TILT_CLOSED
    tilt_open: float = DEFAULT_TILT_OPEN
    tilt_invert: bool = False
    auto_position: float | None = None
    drop_when_closed: bool = True
    raise_when_open: bool = False
    hysteresis: float = DEFAULT_HYSTERESIS
    min_dwell_s: float = DEFAULT_MIN_DWELL_S


@dataclass(frozen=True, slots=True)
class VenetianPlan:
    """Recommended targets. ``ha_tilt`` is what to send to the cover."""

    recommended_tilt: float
    recommended_position: float | None
    ha_tilt: float
    writes: bool
    reason: str


def _optional_percent(value: object) -> float | None:
    if value is None or value == "":
        return None
    return clamp_percent(float(value))


def settings_from_mapping(data: dict) -> VenetianSettings:
    """Build settings from HA entry data/options."""
    return VenetianSettings(
        tilt_closed=float(data.get("tilt_closed", DEFAULT_TILT_CLOSED)),
        tilt_open=float(data.get("tilt_open", DEFAULT_TILT_OPEN)),
        tilt_invert=bool(data.get("tilt_invert", DEFAULT_TILT_INVERT)),
        auto_position=_optional_percent(data.get("auto_position")),
        drop_when_closed=bool(data.get("drop_when_closed", DEFAULT_DROP_WHEN_CLOSED)),
        raise_when_open=bool(data.get("raise_when_open", DEFAULT_RAISE_WHEN_OPEN)),
        hysteresis=float(data.get("hysteresis", DEFAULT_HYSTERESIS)),
        min_dwell_s=float(data.get("min_dwell_s", DEFAULT_MIN_DWELL_S)),
    )


def clamp_percent(value: float) -> float:
    return max(0.0, min(100.0, value))


def semantic_to_ha(semantic: float, invert: bool) -> float:
    semantic = clamp_percent(semantic)
    return clamp_percent(100.0 - semantic if invert else semantic)


def auto_cut_tilt(elevation: float, settings: VenetianSettings) -> float:
    """Map sun elevation to semantic tilt while blocking the beam.

    elevation 0° → tilt_closed; elevation 90° → tilt_open.
    """
    el = max(0.0, min(90.0, elevation))
    frac = 1.0 - (el / 90.0)
    return clamp_percent(
        settings.tilt_open + (settings.tilt_closed - settings.tilt_open) * frac
    )


def plan_venetian(
    mode: str,
    glare_risk: bool,
    elevation: float,
    settings: VenetianSettings,
) -> VenetianPlan:
    writes = mode != MODE_MANUAL
    position: float | None = None

    if mode == MODE_CLOSED:
        tilt = settings.tilt_closed
        position = 0.0 if settings.drop_when_closed else None
        reason = "mode_closed"
    elif mode == MODE_OPEN:
        tilt = settings.tilt_open
        position = 100.0 if settings.raise_when_open else None
        reason = "mode_open"
    elif mode == MODE_MANUAL:
        if glare_risk:
            tilt = auto_cut_tilt(elevation, settings)
            reason = "manual_would_cut"
        else:
            tilt = settings.tilt_open
            reason = "manual_would_open"
        position = settings.auto_position
    else:
        # auto (unknown mode treated as auto)
        if glare_risk:
            tilt = auto_cut_tilt(elevation, settings)
            reason = "auto_cut_beam"
        else:
            tilt = settings.tilt_open
            reason = "auto_open_view"
        position = settings.auto_position
        if mode != MODE_AUTO:
            reason = f"auto_fallback_{mode}"

    tilt = clamp_percent(tilt)
    return VenetianPlan(
        recommended_tilt=tilt,
        recommended_position=position,
        ha_tilt=semantic_to_ha(tilt, settings.tilt_invert),
        writes=writes,
        reason=reason,
    )


def should_command_tilt(
    new_ha_tilt: float,
    last_ha_tilt: float | None,
    last_write: datetime | None,
    now: datetime,
    settings: VenetianSettings,
    *,
    force: bool = False,
) -> bool:
    """Hysteresis + dwell so the motor is not tickled every minute."""
    if force or last_ha_tilt is None:
        return True
    if abs(new_ha_tilt - last_ha_tilt) < settings.hysteresis:
        return False
    if last_write is not None:
        dwell = timedelta(seconds=settings.min_dwell_s)
        if now - last_write < dwell:
            return False
    return True
