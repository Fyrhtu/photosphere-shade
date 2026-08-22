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
from homeassistant.const import UnitOfAngle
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
    DOMAIN,
)
from .coordinator import PhotosphereShadeCoordinator, ShadeSnapshot
from .entity import PhotosphereShadeEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class PhotosphereShadeSensorEntityDescription(SensorEntityDescription):
    """Sensor with a snapshot → value extractor."""

    value_fn: Callable[[ShadeSnapshot], float]


SENSORS: tuple[PhotosphereShadeSensorEntityDescription, ...] = (
    PhotosphereShadeSensorEntityDescription(
        key="solar_azimuth",
        translation_key="solar_azimuth",
        icon="mdi:sun-compass",
        native_unit_of_measurement=UnitOfAngle.DEGREES,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda snap: round(snap.solar.azimuth, 2),
    ),
    PhotosphereShadeSensorEntityDescription(
        key="solar_elevation",
        translation_key="solar_elevation",
        icon="mdi:sun-angle",
        native_unit_of_measurement=UnitOfAngle.DEGREES,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda snap: round(snap.solar.elevation, 2),
    ),
    PhotosphereShadeSensorEntityDescription(
        key="incidence_angle",
        translation_key="incidence_angle",
        icon="mdi:angle-acute",
        native_unit_of_measurement=UnitOfAngle.DEGREES,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda snap: round(snap.viewpoint.incidence, 2),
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
    def native_value(self) -> float | None:
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, float | str] | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        return {
            ATTR_LATITUDE: snap.latitude,
            ATTR_LONGITUDE: snap.longitude,
            ATTR_DECLINATION: round(snap.solar.declination, 3),
            ATTR_EQUATION_OF_TIME: round(snap.solar.equation_of_time, 3),
            ATTR_HOUR_ANGLE: round(snap.solar.hour_angle, 3),
            ATTR_ELEVATION_TRUE: round(snap.solar.elevation_true, 2),
            ATTR_CALCULATED_AT: snap.calculated_at.isoformat(),
            "site_azimuth": round(snap.viewpoint.site_azimuth, 2),
            "facade_azimuth": snap.viewpoint_config.facade_azimuth,
            "in_front": snap.viewpoint.in_front,
        }
