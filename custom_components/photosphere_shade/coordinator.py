"""DataUpdateCoordinator for Photosphere Shade solar position."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN, NAME, UPDATE_INTERVAL
from .solar import SolarPosition, solar_position

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ShadeSnapshot:
    """Latest solar calculation for the HA home location."""

    solar: SolarPosition
    latitude: float
    longitude: float
    elevation_m: float
    calculated_at: datetime


class PhotosphereShadeCoordinator(DataUpdateCoordinator[ShadeSnapshot]):
    """Poll solar az/el from Home Assistant's configured lat/lon."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=NAME,
            update_interval=UPDATE_INTERVAL,
        )
        self.entry = entry

    async def _async_update_data(self) -> ShadeSnapshot:
        lat = self.hass.config.latitude
        lon = self.hass.config.longitude
        elevation_m = float(self.hass.config.elevation or 0)
        when = dt_util.utcnow()
        try:
            solar = solar_position(lat, lon, when, elevation_m)
        except ValueError as err:
            raise UpdateFailed(f"Solar calculation failed: {err}") from err
        _LOGGER.debug(
            "%s az=%.2f el=%.2f (lat=%.4f lon=%.4f)",
            DOMAIN,
            solar.azimuth,
            solar.elevation,
            lat,
            lon,
        )
        return ShadeSnapshot(
            solar=solar,
            latitude=lat,
            longitude=lon,
            elevation_m=elevation_m,
            calculated_at=when,
        )
