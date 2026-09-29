"""Venetian tilt planner (HA-free).

Semantic tilt is always 0 = fully closed (max block), 100 = fully open
(slats horizontal / max view). Mapping onto the cover's ``tilt_position``:

* **endpoints** — closed at one end of 0–100, open at the other. ``tilt_invert``
  flips the result (motors that treat HA 0 as open).
* **center_open** — open is in the *middle* (typical HA 50 = flat). Both ends
  are closed: ``tilt_closed`` = closed-down, ``tilt_closed_up`` = closed-up.
  Invert is ignored; the two closed values already name both directions.

Auto + glare: slat dip from horizontal tracks solar elevation so the beam
is cut while the sky stays visible. Horizon punch (el ≈ 0) → closed;
high sun → more open. Center-open + ``block_side=sun`` closes *up* for low
sun and *down* for high sun.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

# Keep in sync with const.MODES (planner must stay importable without HA).
MODE_CLOSED = "closed"
MODE_OPEN = "open"
MODE_AUTO = "auto"
MODE_MANUAL = "manual"

LAYOUT_ENDPOINTS = "endpoints"
LAYOUT_CENTER_OPEN = "center_open"

BLOCK_DOWN = "down"
BLOCK_UP = "up"
BLOCK_SUN = "sun"
# Elevation below this (degrees) closes toward up when block_side is sun.
BLOCK_SUN_ELEVATION = 45.0

DEFAULT_TILT_CLOSED = 0.0
DEFAULT_TILT_OPEN = 100.0
DEFAULT_TILT_CLOSED_UP = 100.0
DEFAULT_TILT_LAYOUT = LAYOUT_ENDPOINTS
DEFAULT_BLOCK_SIDE = BLOCK_DOWN
DEFAULT_HYSTERESIS = 8.0
DEFAULT_MIN_DWELL_S = 300.0
DEFAULT_DROP_WHEN_CLOSED = True
DEFAULT_RAISE_WHEN_OPEN = False
DEFAULT_TILT_INVERT = False

# Item 3 — privacy override upper bound on semantic open (0 closed / 100 open).
# Privacy "closes to at most ~20% open" no matter where the sun would put it.
PRIVACY_MAX_OPEN = 20.0

# Keys for the per-entry override pair (kept pure so it is unit-testable).
OVERRIDE_PRIVACY = "privacy"
OVERRIDE_THEATER = "theater"


@dataclass(frozen=True, slots=True)
class VenetianSettings:
    tilt_closed: float = DEFAULT_TILT_CLOSED
    tilt_open: float = DEFAULT_TILT_OPEN
    tilt_closed_up: float = DEFAULT_TILT_CLOSED_UP
    tilt_invert: bool = False
    tilt_layout: str = DEFAULT_TILT_LAYOUT
    block_side: str = DEFAULT_BLOCK_SIDE
    auto_position: float | None = None
    drop_when_closed: bool = True
    raise_when_open: bool = False
    hysteresis: float = DEFAULT_HYSTERESIS
    min_dwell_s: float = DEFAULT_MIN_DWELL_S

    @property
    def center_open(self) -> bool:
        return self.tilt_layout == LAYOUT_CENTER_OPEN


@dataclass(frozen=True, slots=True)
class VenetianPlan:
    """Recommended targets. ``ha_tilt`` is what to send to the cover."""

    recommended_tilt: float
    recommended_position: float | None
    ha_tilt: float
    writes: bool
    reason: str
    block_side: str = BLOCK_DOWN


def _optional_percent(value: object) -> float | None:
    if value is None or value == "":
        return None
    return clamp_percent(float(value))


def _normalize_layout(value: object) -> str:
    raw = str(value or DEFAULT_TILT_LAYOUT).strip().lower().replace("-", "_")
    if raw in ("center_open", "centeropen", "three_stop", "threestop"):
        return LAYOUT_CENTER_OPEN
    return LAYOUT_ENDPOINTS


def _normalize_block_side(value: object) -> str:
    raw = str(value or DEFAULT_BLOCK_SIDE).strip().lower()
    if raw in (BLOCK_UP, "closed_up", "closed-up"):
        return BLOCK_UP
    if raw in (BLOCK_SUN, "auto", "elevation"):
        return BLOCK_SUN
    return BLOCK_DOWN


def settings_from_mapping(data: dict) -> VenetianSettings:
    """Build settings from HA entry data/options."""
    return VenetianSettings(
        tilt_closed=float(data.get("tilt_closed", DEFAULT_TILT_CLOSED)),
        tilt_open=float(data.get("tilt_open", DEFAULT_TILT_OPEN)),
        tilt_closed_up=float(data.get("tilt_closed_up", DEFAULT_TILT_CLOSED_UP)),
        tilt_invert=bool(data.get("tilt_invert", DEFAULT_TILT_INVERT)),
        tilt_layout=_normalize_layout(data.get("tilt_layout", DEFAULT_TILT_LAYOUT)),
        block_side=_normalize_block_side(data.get("block_side", DEFAULT_BLOCK_SIDE)),
        auto_position=_optional_percent(data.get("auto_position")),
        drop_when_closed=bool(data.get("drop_when_closed", DEFAULT_DROP_WHEN_CLOSED)),
        raise_when_open=bool(data.get("raise_when_open", DEFAULT_RAISE_WHEN_OPEN)),
        hysteresis=float(data.get("hysteresis", DEFAULT_HYSTERESIS)),
        min_dwell_s=float(data.get("min_dwell_s", DEFAULT_MIN_DWELL_S)),
    )


def clamp_percent(value: float) -> float:
    return max(0.0, min(100.0, value))


def resolve_block_side(settings: VenetianSettings, elevation: float) -> str:
    """Which closed end to use for this sun elevation."""
    if not settings.center_open:
        return BLOCK_DOWN
    if settings.block_side == BLOCK_UP:
        return BLOCK_UP
    if settings.block_side == BLOCK_SUN:
        return BLOCK_UP if elevation < BLOCK_SUN_ELEVATION else BLOCK_DOWN
    return BLOCK_DOWN


def _closed_ha(settings: VenetianSettings, elevation: float) -> float:
    if settings.center_open and resolve_block_side(settings, elevation) == BLOCK_UP:
        return clamp_percent(settings.tilt_closed_up)
    return clamp_percent(settings.tilt_closed)


def semantic_to_ha(
    semantic: float,
    settings: VenetianSettings | bool,
    elevation: float = 0.0,
) -> float:
    """Map semantic 0–100 onto the cover's tilt_position.

    A bare ``bool`` is treated as ``tilt_invert`` on an endpoints layout so
    older call sites keep working.
    """
    semantic = clamp_percent(semantic)
    if isinstance(settings, bool):
        settings = VenetianSettings(tilt_invert=settings)
    closed = _closed_ha(settings, elevation)
    opened = clamp_percent(settings.tilt_open)
    ha = closed + (opened - closed) * (semantic / 100.0)
    if settings.tilt_invert and not settings.center_open:
        ha = 100.0 - ha
    return clamp_percent(ha)


def auto_cut_tilt(elevation: float, settings: VenetianSettings | None = None) -> float:
    """Map sun elevation to semantic tilt while blocking the beam.

    elevation 0° → 0 (closed); elevation 90° → 100 (open).
    ``settings`` is accepted for call-site compatibility and ignored.
    """
    del settings
    el = max(0.0, min(90.0, elevation))
    return clamp_percent(100.0 * (el / 90.0))


def next_override_state(
    current: dict[str, bool] | None,
    name: str,
    turn_on: bool,
) -> dict[str, bool]:
    """Return the override pair after toggling ``name``, enforcing mutual exclusion.

    Turning one on always clears the other, so ``privacy`` and ``theater`` can
    never both be on. This is the pure heart of the switch handlers.
    """
    nxt = {
        OVERRIDE_PRIVACY: bool((current or {}).get(OVERRIDE_PRIVACY, False)),
        OVERRIDE_THEATER: bool((current or {}).get(OVERRIDE_THEATER, False)),
    }
    if name not in nxt:
        return nxt
    nxt[name] = bool(turn_on)
    if turn_on:
        other = OVERRIDE_THEATER if name == OVERRIDE_PRIVACY else OVERRIDE_PRIVACY
        nxt[other] = False
    return nxt


def plan_venetian(
    mode: str,
    glare_risk: bool,
    elevation: float,
    settings: VenetianSettings,
    *,
    sun_blocked: bool = False,
    privacy: bool = False,
    theater: bool = False,
) -> VenetianPlan:
    """Plan the semantic 0–100 tilt for a mode.

    Overall precedence (highest wins) — see docs/DECISIONS.md D22:

    1. ``theater``  — full close (semantic 0), reason ``override_theater``.
    2. ``privacy``  — clamp semantic open to at most ``PRIVACY_MAX_OPEN`` (%),
       reason ``override_privacy``.
    3. night (sun elevation < 0) — full close, reason ``auto_night_close``.
       Beats ``sun_blocked`` so after-sunset "behind the house" does not
       force the slats open.
    4. ``sun_blocked`` — the direct beam cannot reach the glass (roofline cut or
       sun behind the house *while the sun is up*): force wide open,
       reason ``sun_blocked_open``.
    5. normal mode logic (closed / open / auto glare-cut).
    """
    writes = mode != MODE_MANUAL
    position: float | None = None
    side = resolve_block_side(settings, elevation)
    night = elevation < 0.0

    if mode == MODE_CLOSED:
        tilt = 0.0
        position = 0.0 if settings.drop_when_closed else None
        reason = "mode_closed"
    elif mode == MODE_OPEN:
        tilt = 100.0
        position = 100.0 if settings.raise_when_open else None
        reason = "mode_open"
    elif mode == MODE_MANUAL:
        if night:
            tilt = 0.0
            reason = "manual_would_night_close"
        elif sun_blocked:
            tilt = 100.0
            reason = "manual_would_open"
        elif glare_risk:
            tilt = auto_cut_tilt(elevation, settings)
            reason = "manual_would_cut"
        else:
            tilt = 100.0
            reason = "manual_would_open"
        position = settings.auto_position
    else:
        # auto (unknown mode treated as auto)
        if night:
            tilt = 0.0
            position = 0.0 if settings.drop_when_closed else None
            reason = "auto_night_close"
        elif sun_blocked:
            tilt = 100.0
            reason = "sun_blocked_open"
            position = settings.auto_position
        elif glare_risk:
            tilt = auto_cut_tilt(elevation, settings)
            reason = "auto_cut_beam"
            position = settings.auto_position
        else:
            tilt = 100.0
            reason = "auto_open_view"
            position = settings.auto_position
        if mode != MODE_AUTO:
            reason = f"auto_fallback_{mode}"

    # Item 3 — explicit user overrides win over every auto signal (incl. blocked→open).
    if theater:
        tilt = 0.0
        position = 0.0 if settings.drop_when_closed else position
        reason = "override_theater"
    elif privacy:
        tilt = clamp_percent(min(tilt, PRIVACY_MAX_OPEN))
        reason = "override_privacy"

    if settings.center_open and (reason in {"auto_cut_beam", "manual_would_cut", "mode_closed"}):
        reason = f"{reason}_{side}"

    tilt = clamp_percent(tilt)
    return VenetianPlan(
        recommended_tilt=tilt,
        recommended_position=position,
        ha_tilt=semantic_to_ha(tilt, settings, elevation),
        writes=writes,
        reason=reason,
        block_side=side,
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
