"""Photosphere Shade — glare-aware venetian blind control from photospheres + solar geometry."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import DEFAULT_OPTIONS, DOMAIN
from .coordinator import PhotosphereShadeCoordinator
from . import binary_sensor, image, select, sensor  # noqa: F401 — import off the event loop

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.SELECT,
    Platform.IMAGE,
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
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Photosphere Shade from a config entry."""
    await hass.async_add_executor_job(
        lambda: Path(hass.config.path(DOMAIN)).mkdir(parents=True, exist_ok=True)
    )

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
    """Reload when options or entry data change."""
    await hass.config_entries.async_reload(entry.entry_id)
