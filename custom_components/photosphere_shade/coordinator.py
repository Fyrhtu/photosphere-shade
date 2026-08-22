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
    CONF_COVER,
    DEFAULT_OPTIONS,
    DOMAIN,
    MODE_AUTO,
    MODES,
    NAME,
    UPDATE_INTERVAL,
)
from .planner import VenetianPlan, plan_venetian, settings_from_mapping, should_command_tilt
from .solar import SolarPosition, solar_position
from .viewpoint import ViewpointAssessment, ViewpointConfig, assess_viewpoint, viewpoint_from_mapping

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ShadeSnapshot:
    """Latest solar + viewpoint calculation for the HA home location."""

    solar: SolarPosition
    viewpoint: ViewpointAssessment
    viewpoint_config: ViewpointConfig
    plan: VenetianPlan
    mode: str
    cover_entity_id: str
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
        self.mode = MODE_AUTO
        self._last_ha_tilt: float | None = None
        self._last_write: datetime | None = None
        self._force_write = False

    def merged_options(self) -> dict:
        return {**DEFAULT_OPTIONS, **dict(self.entry.data), **dict(self.entry.options)}

    async def async_set_mode(self, mode: str) -> None:
        """Persist mode in memory and re-plan immediately (bypasses dwell)."""
        if mode not in MODES:
            return
        self.mode = mode
        self._force_write = True
        await self.async_request_refresh()

    async def _apply_plan(
        self,
        plan: VenetianPlan,
        cover_id: str,
        settings,
        when: datetime,
    ) -> None:
        cover = (cover_id or "").strip()
        if not cover or not plan.writes:
            self._force_write = False
            return
        force = self._force_write
        self._force_write = False
        if not should_command_tilt(
            plan.ha_tilt,
            self._last_ha_tilt,
            self._last_write,
            when,
            settings,
            force=force,
        ):
            return
        try:
            await self.hass.services.async_call(
                "cover",
                "set_cover_tilt_position",
                {
                    "entity_id": cover,
                    "tilt_position": int(round(plan.ha_tilt)),
                },
                blocking=False,
            )
            if plan.recommended_position is not None:
                await self.hass.services.async_call(
                    "cover",
                    "set_cover_position",
                    {
                        "entity_id": cover,
                        "position": int(round(plan.recommended_position)),
                    },
                    blocking=False,
                )
        except Exception:  # noqa: BLE001 — cover integrations vary
            _LOGGER.exception("Failed to command cover %s", cover)
            return
        self._last_ha_tilt = plan.ha_tilt
        self._last_write = when
        _LOGGER.debug(
            "Commanded %s tilt=%s pos=%s reason=%s",
            cover,
            plan.ha_tilt,
            plan.recommended_position,
            plan.reason,
        )

    async def _async_update_data(self) -> ShadeSnapshot:
        lat = self.hass.config.latitude
        lon = self.hass.config.longitude
        elevation_m = float(self.hass.config.elevation or 0)
        when = dt_util.utcnow()
        try:
            solar = solar_position(lat, lon, when, elevation_m)
            merged = self.merged_options()
            vcfg = viewpoint_from_mapping(merged)
            view = assess_viewpoint(solar.azimuth, solar.elevation, vcfg)
            settings = settings_from_mapping(merged)
            plan = plan_venetian(
                self.mode, view.glare_risk, solar.elevation, settings
            )
        except ValueError as err:
            raise UpdateFailed(f"Solar/viewpoint calculation failed: {err}") from err
        cover_id = str(merged.get(CONF_COVER) or "")
        await self._apply_plan(plan, cover_id, settings, when)
        _LOGGER.debug(
            "%s az=%.2f el=%.2f inc=%.1f glare=%s mode=%s tilt=%s reason=%s",
            DOMAIN,
            solar.azimuth,
            solar.elevation,
            view.incidence,
            view.glare_risk,
            self.mode,
            plan.recommended_tilt,
            plan.reason,
        )
        return ShadeSnapshot(
            solar=solar,
            viewpoint=view,
            viewpoint_config=vcfg,
            plan=plan,
            mode=self.mode,
            cover_entity_id=cover_id,
            latitude=lat,
            longitude=lon,
            elevation_m=elevation_m,
            calculated_at=when,
        )
