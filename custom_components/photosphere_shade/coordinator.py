"""DataUpdateCoordinator for Photosphere Shade solar position."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging
from pathlib import Path

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_COVER,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_PHOTOSPHERE_PATH,
    CONF_TIMEZONE,
    DEFAULT_OPTIONS,
    DOMAIN,
    MODE_AUTO,
    MODES,
    NAME,
    UPDATE_INTERVAL,
)
from .photosphere import image_size, render_debug_jpeg, resolve_under_roots
from .planner import (
    OVERRIDE_PRIVACY,
    OVERRIDE_THEATER,
    VenetianPlan,
    VenetianSettings,
    next_override_state,
    plan_venetian,
    settings_from_mapping,
    should_command_tilt,
)
from .solar import SolarPosition, solar_position
from .sphere import sun_to_uv, uv_to_pixel
from .viewpoint import ViewpointAssessment, ViewpointConfig, assess_viewpoint, viewpoint_from_mapping

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ShadeSnapshot:
    """Latest solar + viewpoint calculation for the HA home location."""

    solar: SolarPosition
    viewpoint: ViewpointAssessment
    viewpoint_config: ViewpointConfig
    plan: VenetianPlan
    settings: VenetianSettings
    mode: str
    cover_entity_id: str
    latitude: float
    longitude: float
    timezone: str
    sphere: SphereProjection
    elevation_m: float
    calculated_at: datetime


@dataclass(frozen=True, slots=True)
class SphereProjection:
    """Sun location on the stored equirectangular image, if any."""

    u: float | None
    v: float | None
    pixel_x: int | None
    pixel_y: int | None
    width: int | None
    height: int | None
    path: str | None
    error: str | None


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
        # Item 3 — per-entry override pair (mutually exclusive). Restored across
        # restarts by the switch entities via RestoreEntity → async_set_override.
        self.privacy = False
        self.theater = False
        self._last_ha_tilt: float | None = None
        self._last_write: datetime | None = None
        self._force_write = False
        self.debug_jpeg: bytes | None = None
        self._debug_key: tuple | None = None

    def merged_options(self) -> dict:
        return {**DEFAULT_OPTIONS, **dict(self.entry.data), **dict(self.entry.options)}

    async def async_set_mode(self, mode: str) -> None:
        """Persist mode in memory and re-plan immediately (bypasses dwell)."""
        if mode not in MODES:
            return
        self.mode = mode
        self._force_write = True
        await self.async_request_refresh()

    async def async_set_override(self, name: str, value: bool) -> None:
        """Toggle the privacy/theater pair, enforcing mutual exclusion."""
        if name not in (OVERRIDE_PRIVACY, OVERRIDE_THEATER):
            return
        nxt = next_override_state(
            {OVERRIDE_PRIVACY: self.privacy, OVERRIDE_THEATER: self.theater},
            name,
            value,
        )
        self.privacy = nxt[OVERRIDE_PRIVACY]
        self.theater = nxt[OVERRIDE_THEATER]
        # An explicit user action must take effect now, bypassing min-dwell once.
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
        state = self.hass.states.get(cover)
        features = 0
        if state is not None:
            try:
                features = int(state.attributes.get("supported_features") or 0)
            except (TypeError, ValueError):
                features = 0
        # CoverEntityFeature.SET_POSITION = 4, SET_TILT_POSITION = 128
        can_tilt = bool(features & 128)
        can_pos = bool(features & 4)
        # Matter Blind Tilt (features 15): slat is position; tilt calls no-op.
        position = plan.recommended_position
        if position is None and can_pos and not can_tilt:
            position = plan.ha_tilt
        try:
            if can_tilt or not can_pos:
                await self.hass.services.async_call(
                    "cover",
                    "set_cover_tilt_position",
                    {
                        "entity_id": cover,
                        "tilt_position": int(round(plan.ha_tilt)),
                    },
                    blocking=False,
                )
            if position is not None and can_pos:
                await self.hass.services.async_call(
                    "cover",
                    "set_cover_position",
                    {
                        "entity_id": cover,
                        "position": int(round(position)),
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
        merged = self.merged_options()
        lat = merged.get(CONF_LATITUDE) or self.hass.config.latitude
        lon = merged.get(CONF_LONGITUDE) or self.hass.config.longitude
        elevation_m = float(self.hass.config.elevation or 0)
        when = dt_util.utcnow()
        # Effective timezone (for display / local-time sanity; NOAA math is UTC).
        # Per-entry timezone (conf v5) wins over the HA-global zone; an invalid
        # IANA name falls back to the HA zone with a warning so a typo is visible.
        tz_name = str(merged.get(CONF_TIMEZONE) or "").strip()
        if not tz_name:
            tz_name = str(self.hass.config.time_zone or "UTC")
        if dt_util.get_time_zone(tz_name) is None:
            _LOGGER.warning(
                "Invalid timezone %r for %s — falling back to %r",
                tz_name,
                self.entry.title,
                self.hass.config.time_zone,
            )
            tz_name = str(self.hass.config.time_zone or "UTC")
        try:
            solar = solar_position(lat, lon, when, elevation_m)
            merged = self.merged_options()
            vcfg = viewpoint_from_mapping(merged)
            view = assess_viewpoint(solar.azimuth, solar.elevation, vcfg)
            settings = settings_from_mapping(merged)
            plan = plan_venetian(
                self.mode,
                view.glare_risk,
                solar.elevation,
                settings,
                sun_blocked=view.sun_blocked,
                privacy=self.privacy,
                theater=self.theater,
            )
        except ValueError as err:
            raise UpdateFailed(f"Solar/viewpoint calculation failed: {err}") from err
        cover_id = str(merged.get(CONF_COVER) or "")
        await self._apply_plan(plan, cover_id, settings, when)
        sphere = await self._project_sphere(merged, view.site_azimuth, solar.elevation)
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
            settings=settings,
            mode=self.mode,
            cover_entity_id=cover_id,
            latitude=lat,
            longitude=lon,
            timezone=tz_name,
            sphere=sphere,
            elevation_m=elevation_m,
            calculated_at=when,
        )

    def _allowed_roots(self) -> list[Path]:
        roots = [Path(self.hass.config.config_dir)]
        media = getattr(self.hass.config, "media_dirs", None) or {}
        if isinstance(media, dict):
            roots.extend(Path(p) for p in media.values())
        return roots

    async def _project_sphere(
        self, merged: dict, site_azimuth: float, elevation: float
    ) -> SphereProjection:
        raw = str(merged.get(CONF_PHOTOSPHERE_PATH) or "").strip()
        empty = SphereProjection(None, None, None, None, None, None, None, None)
        if not raw:
            self.debug_jpeg = None
            self._debug_key = None
            return empty
        u, v = sun_to_uv(site_azimuth, elevation)
        try:
            path = resolve_under_roots(raw, self._allowed_roots())
            width, height = await self.hass.async_add_executor_job(image_size, path)
            px, py = uv_to_pixel(u, v, width, height)
            key = (str(path), path.stat().st_mtime_ns, px, py)
            if key != self._debug_key:
                jpeg = await self.hass.async_add_executor_job(
                    render_debug_jpeg, path, u, v
                )
                self.debug_jpeg = jpeg
                self._debug_key = key
            return SphereProjection(
                u=u,
                v=v,
                pixel_x=px,
                pixel_y=py,
                width=width,
                height=height,
                path=str(path),
                error=None,
            )
        except Exception as err:  # noqa: BLE001 — file/PIL/path errors
            _LOGGER.warning("Photosphere projection failed: %s", err)
            self.debug_jpeg = None
            self._debug_key = None
            return SphereProjection(u, v, None, None, None, None, raw, str(err))
