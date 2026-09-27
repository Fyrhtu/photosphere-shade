"""Solar azimuth and elevation sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import DEGREE, PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ATTR_CALCULATED_AT,
    ATTR_DECLINATION,
    ATTR_ELEVATION_TRUE,
    ATTR_EQUATION_OF_TIME,
    ATTR_HOUR_ANGLE,
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    CONF_TIMEZONE,
    DOMAIN,
)
from .coordinator import PhotosphereShadeCoordinator, ShadeSnapshot
from .entity import PhotosphereShadeEntity
from .viewpoint import format_horizon_curve, format_occlusion_ranges

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class PhotosphereShadeSensorEntityDescription(SensorEntityDescription):
    """Sensor with a snapshot → value extractor."""

    value_fn: Callable[[ShadeSnapshot], float | None]


SENSORS: tuple[PhotosphereShadeSensorEntityDescription, ...] = (
    PhotosphereShadeSensorEntityDescription(
        key="solar_azimuth",
        translation_key="solar_azimuth",
        icon="mdi:sun-compass",
        native_unit_of_measurement=DEGREE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda snap: round(snap.solar.azimuth, 2),
    ),
    PhotosphereShadeSensorEntityDescription(
        key="solar_elevation",
        translation_key="solar_elevation",
        icon="mdi:sun-angle",
        native_unit_of_measurement=DEGREE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda snap: round(snap.solar.elevation, 2),
    ),
    PhotosphereShadeSensorEntityDescription(
        key="incidence_angle",
        translation_key="incidence_angle",
        icon="mdi:angle-acute",
        native_unit_of_measurement=DEGREE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda snap: round(snap.viewpoint.incidence, 2),
    ),
    PhotosphereShadeSensorEntityDescription(
        key="recommended_tilt",
        translation_key="recommended_tilt",
        icon="mdi:blinds-horizontal",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda snap: round(snap.plan.recommended_tilt, 1),
    ),
    PhotosphereShadeSensorEntityDescription(
        key="recommended_position",
        translation_key="recommended_position",
        icon="mdi:window-shutter",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda snap: (
            None
            if snap.plan.recommended_position is None
            else round(snap.plan.recommended_position, 1)
        ),
    ),
    PhotosphereShadeSensorEntityDescription(
        key="sun_sphere_u",
        translation_key="sun_sphere_u",
        icon="mdi:panorama-sphere",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=4,
        value_fn=lambda snap: (
            None if snap.sphere.u is None else round(snap.sphere.u, 5)
        ),
    ),
    PhotosphereShadeSensorEntityDescription(
        key="sun_sphere_v",
        translation_key="sun_sphere_v",
        icon="mdi:panorama-sphere-outline",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=4,
        value_fn=lambda snap: (
            None if snap.sphere.v is None else round(snap.sphere.v, 5)
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up solar sensors for a config entry."""
    coordinator: PhotosphereShadeCoordinator = hass.data[DOMAIN][entry.entry_id][
        "coordinator"
    ]
    async_add_entities(
        PhotosphereShadeSensor(coordinator, description) for description in SENSORS
    )


class PhotosphereShadeSensor(PhotosphereShadeEntity, SensorEntity):
    """One solar angle from the coordinator snapshot."""

    entity_description: PhotosphereShadeSensorEntityDescription

    def __init__(
        self,
        coordinator: PhotosphereShadeCoordinator,
        description: PhotosphereShadeSensorEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def extra_state_attributes(self) -> dict[str, float | str | bool] | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        attrs: dict[str, float | str | bool | int] = {
            ATTR_LATITUDE: snap.latitude,
            ATTR_LONGITUDE: snap.longitude,
            CONF_TIMEZONE: snap.timezone,
            ATTR_DECLINATION: round(snap.solar.declination, 3),
            ATTR_EQUATION_OF_TIME: round(snap.solar.equation_of_time, 3),
            ATTR_HOUR_ANGLE: round(snap.solar.hour_angle, 3),
            ATTR_ELEVATION_TRUE: round(snap.solar.elevation_true, 2),
            ATTR_CALCULATED_AT: snap.calculated_at.isoformat(),
            "site_azimuth": round(snap.viewpoint.site_azimuth, 2),
            "facade_azimuth": snap.viewpoint_config.facade_azimuth,
            "north_offset": snap.viewpoint_config.north_offset,
            "horizon_elevation": snap.viewpoint_config.horizon_elevation,
            "horizon_curve": format_horizon_curve(snap.viewpoint_config.horizon_curve),
            "occlusion_ranges": format_occlusion_ranges(
                snap.viewpoint_config.occlusion
            ),
            "sun_blocked_elevation": snap.viewpoint_config.sun_blocked_elevation,
            "sun_blocked": snap.viewpoint.sun_blocked,
            "in_front": snap.viewpoint.in_front,
            "local_horizon": round(snap.viewpoint.local_horizon, 2),
            "mode": snap.mode,
            "privacy": bool(self.coordinator.privacy),
            "theater": bool(self.coordinator.theater),
            "plan_reason": snap.plan.reason,
            "ha_tilt": round(snap.plan.ha_tilt, 1),
            "block_side": snap.plan.block_side,
            "writes": snap.plan.writes,
            "tilt_layout": snap.settings.tilt_layout,
            "tilt_invert": snap.settings.tilt_invert,
            "tilt_closed": snap.settings.tilt_closed,
            "tilt_open": snap.settings.tilt_open,
            "tilt_closed_up": snap.settings.tilt_closed_up,
        }
        if snap.cover_entity_id:
            attrs["cover_entity_id"] = snap.cover_entity_id
        if snap.sphere.path:
            attrs["photosphere_path"] = snap.sphere.path
        if snap.sphere.pixel_x is not None:
            attrs["pixel_x"] = snap.sphere.pixel_x
            attrs["pixel_y"] = snap.sphere.pixel_y
        if snap.sphere.width:
            attrs["image_width"] = snap.sphere.width
            attrs["image_height"] = snap.sphere.height
        if snap.sphere.error:
            attrs["photosphere_error"] = snap.sphere.error
        return attrs

    @property
    def native_value(self) -> float | None:
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
