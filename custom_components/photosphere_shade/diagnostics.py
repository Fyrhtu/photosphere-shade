"""Diagnostics for Photosphere Shade (download from HA UI)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, UPDATE_INTERVAL, VERSION
from .coordinator import PhotosphereShadeCoordinator
from .viewpoint import format_occlusion_ranges


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    stored = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    coordinator: PhotosphereShadeCoordinator | None = stored.get("coordinator")
    snap = coordinator.data if coordinator else None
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
                },
            }
            if snap
            else None
        ),
    }
