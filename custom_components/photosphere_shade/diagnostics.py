"""Diagnostics for Photosphere Shade (download from HA UI)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, UPDATE_INTERVAL, VERSION
from .coordinator import PhotosphereShadeCoordinator
from .viewpoint import format_horizon_curve, format_occlusion_ranges


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    stored = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    coordinator: PhotosphereShadeCoordinator | None = stored.get("coordinator")
    snap = coordinator.data if coordinator else None
    overrides = (
        {"privacy": bool(coordinator.privacy), "theater": bool(coordinator.theater)}
        if coordinator
        else {}
    )
    return {
        "version": VERSION,
        "entry": {
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "home": {
            "latitude": hass.config.latitude,
            "longitude": hass.config.longitude,
            "elevation": hass.config.elevation,
            "time_zone": hass.config.time_zone,
        },
        "update_interval_s": UPDATE_INTERVAL.total_seconds(),
        "last_update_success": (
            coordinator.last_update_success if coordinator else None
        ),
        "snapshot": (
            {
                "latitude": snap.latitude,
                "longitude": snap.longitude,
                "elevation_m": snap.elevation_m,
                "timezone": snap.timezone,
                **overrides,
                "calculated_at": snap.calculated_at.isoformat(),
                "solar": asdict(snap.solar),
                "viewpoint": asdict(snap.viewpoint),
                "plan": asdict(snap.plan),
                "mode": snap.mode,
                "cover_entity_id": snap.cover_entity_id,
                "sphere": asdict(snap.sphere),
                "calibration": {
                    "facade_azimuth": snap.viewpoint_config.facade_azimuth,
                    "horizon_elevation": snap.viewpoint_config.horizon_elevation,
                    "north_offset": snap.viewpoint_config.north_offset,
                    "occlusion_ranges": format_occlusion_ranges(
                        snap.viewpoint_config.occlusion
                    ),
                    "horizon_curve": format_horizon_curve(
                        snap.viewpoint_config.horizon_curve
                    ),
                    "sun_blocked_elevation": snap.viewpoint_config.sun_blocked_elevation,
                },
                "cover_mapping": {
                    "tilt_layout": snap.settings.tilt_layout,
                    "tilt_invert": snap.settings.tilt_invert,
                    "tilt_closed": snap.settings.tilt_closed,
                    "tilt_open": snap.settings.tilt_open,
                    "tilt_closed_up": snap.settings.tilt_closed_up,
                    "block_side": snap.settings.block_side,
                    "hysteresis": snap.settings.hysteresis,
                    "min_dwell_s": snap.settings.min_dwell_s,
                },
            }
            if snap
            else None
        ),
    }
