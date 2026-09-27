"""Photosphere Shade — glare-aware venetian blind control from photospheres + solar geometry."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import (
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_TIMEZONE,
    DEFAULT_OPTIONS,
    DOMAIN,
)
from .coordinator import PhotosphereShadeCoordinator
from .frontend import async_setup_frontend
from .services import async_setup_services
from . import binary_sensor, image, select, sensor, switch  # noqa: F401 — import off the event loop

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.SELECT,
    Platform.IMAGE,
    Platform.SWITCH,
]


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate older config entries forward."""
    if entry.version < 4:
        hass.config_entries.async_update_entry(
            entry,
            version=4,
            options={**DEFAULT_OPTIONS, **dict(entry.options)},
        )
        _LOGGER.info("Migrated %s to config version 4", entry.title)
    if entry.version < 5:
        # Add location keys from HA defaults if not present
        new_data = {**dict(entry.data)}
        new_data.setdefault(CONF_LATITUDE, hass.config.latitude or 0.0)
        new_data.setdefault(CONF_LONGITUDE, hass.config.longitude or 0.0)
        new_data.setdefault(CONF_TIMEZONE, str(hass.config.time_zone or ""))
        hass.config_entries.async_update_entry(
            entry,
            version=5,
            data=new_data,
        )
        _LOGGER.info("Migrated %s to config version 5 (location)", entry.title)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Photosphere Shade from a config entry."""
    await hass.async_add_executor_job(
        lambda: Path(hass.config.path(DOMAIN)).mkdir(parents=True, exist_ok=True)
    )
    await async_setup_frontend(hass)
    await async_setup_services(hass)

    coordinator = PhotosphereShadeCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "name": entry.data.get("name", entry.title),
        "coordinator": coordinator,
    }
    _LOGGER.debug("Set up entry %s (%s)", entry.entry_id, entry.title)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Options changed — refresh the planner; do not tear the entry down."""
    stored = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    coordinator = stored.get("coordinator")
    if coordinator is not None:
        await coordinator.async_request_refresh()
    else:
        await hass.config_entries.async_reload(entry.entry_id)
