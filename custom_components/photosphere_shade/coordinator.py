"""DataUpdateCoordinator for Photosphere Shade solar position."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_FACADE_AZIMUTH,
    CONF_HORIZON_ELEVATION,
    CONF_NORTH_OFFSET,
    CONF_OCCLUSION_RANGES,
    DEFAULT_FACADE_AZIMUTH,
    DEFAULT_HORIZON_ELEVATION,
    DEFAULT_NORTH_OFFSET,
    DEFAULT_OCCLUSION_RANGES,
    DOMAIN,
    NAME,
    UPDATE_INTERVAL,
)
from .solar import SolarPosition, solar_position
from .viewpoint import ViewpointAssessment, ViewpointConfig, assess_viewpoint, viewpoint_from_mapping

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ShadeSnapshot:
    """Latest solar + viewpoint calculation for the HA home location."""

    solar: SolarPosition
    viewpoint: ViewpointAssessment
    viewpoint_config: ViewpointConfig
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
            merged = {
                CONF_FACADE_AZIMUTH: DEFAULT_FACADE_AZIMUTH,
                CONF_HORIZON_ELEVATION: DEFAULT_HORIZON_ELEVATION,
                CONF_NORTH_OFFSET: DEFAULT_NORTH_OFFSET,
                CONF_OCCLUSION_RANGES: DEFAULT_OCCLUSION_RANGES,
                **dict(self.entry.data),
                **dict(self.entry.options),
            }
            vcfg = viewpoint_from_mapping(merged)
            view = assess_viewpoint(solar.azimuth, solar.elevation, vcfg)
        except ValueError as err:
            raise UpdateFailed(f"Solar/viewpoint calculation failed: {err}") from err
        _LOGGER.debug(
            "%s az=%.2f el=%.2f inc=%.1f open=%s glare=%s",
            DOMAIN,
            solar.azimuth,
            solar.elevation,
            view.incidence,
            view.sun_in_open_sky,
            view.glare_risk,
        )
        return ShadeSnapshot(
            solar=solar,
            viewpoint=view,
            viewpoint_config=vcfg,
            latitude=lat,
            longitude=lon,
            elevation_m=elevation_m,
            calculated_at=when,
        )
