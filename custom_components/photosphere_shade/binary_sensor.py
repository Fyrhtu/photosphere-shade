"""Sun / glare binary sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import ATTR_CALCULATED_AT, DOMAIN
from .coordinator import PhotosphereShadeCoordinator, ShadeSnapshot
from .entity import PhotosphereShadeEntity
from .viewpoint import format_horizon_curve

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class PhotosphereShadeBinarySensorDescription(BinarySensorEntityDescription):
    value_fn: Callable[[ShadeSnapshot], bool]
    extra_fn: Callable[[ShadeSnapshot], dict[str, float | str | bool]]


def _horizon_extra(snap: ShadeSnapshot) -> dict[str, float | str | bool]:
    return {
        "elevation": round(snap.solar.elevation, 2),
        ATTR_CALCULATED_AT: snap.calculated_at.isoformat(),
    }


def _sky_extra(snap: ShadeSnapshot) -> dict[str, float | str | bool]:
    return {
        "elevation": round(snap.solar.elevation, 2),
        "site_azimuth": round(snap.viewpoint.site_azimuth, 2),
        "occluded": snap.viewpoint.occluded,
        "local_horizon": round(snap.viewpoint.local_horizon, 2),
        "above_local_horizon": snap.viewpoint.above_local_horizon,
        "horizon_curve": format_horizon_curve(snap.viewpoint_config.horizon_curve),
        ATTR_CALCULATED_AT: snap.calculated_at.isoformat(),
    }


def _glare_extra(snap: ShadeSnapshot) -> dict[str, float | str | bool]:
    return {
        "incidence": round(snap.viewpoint.incidence, 2),
        "in_front": snap.viewpoint.in_front,
        "sun_in_open_sky": snap.viewpoint.sun_in_open_sky,
        ATTR_CALCULATED_AT: snap.calculated_at.isoformat(),
    }


def _sun_blocked_extra(snap: ShadeSnapshot) -> dict[str, float | str | bool]:
    return {
        "incidence": round(snap.viewpoint.incidence, 2),
        "in_front": snap.viewpoint.in_front,
        "elevation": round(snap.solar.elevation, 2),
        "sun_blocked_elevation": snap.viewpoint_config.sun_blocked_elevation,
        ATTR_CALCULATED_AT: snap.calculated_at.isoformat(),
    }


BINARIES: tuple[PhotosphereShadeBinarySensorDescription, ...] = (
    PhotosphereShadeBinarySensorDescription(
        key="sun_above_horizon",
        translation_key="sun_above_horizon",
        icon="mdi:weather-sunny",
        value_fn=lambda s: s.solar.elevation > 0.0,
        extra_fn=_horizon_extra,
    ),
    PhotosphereShadeBinarySensorDescription(
        key="sun_in_open_sky",
        translation_key="sun_in_open_sky",
        icon="mdi:weather-sunset-up",
        value_fn=lambda s: s.viewpoint.sun_in_open_sky,
        extra_fn=_sky_extra,
    ),
    PhotosphereShadeBinarySensorDescription(
        key="glare_risk",
        translation_key="glare_risk",
        icon="mdi:sunglasses",
        value_fn=lambda s: s.viewpoint.glare_risk,
        extra_fn=_glare_extra,
    ),
    PhotosphereShadeBinarySensorDescription(
        key="sun_blocked",
        translation_key="sun_blocked",
        icon="mdi:home-shield-outline",
        value_fn=lambda s: s.viewpoint.sun_blocked,
        extra_fn=_sun_blocked_extra,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up viewpoint binary sensors."""
    coordinator: PhotosphereShadeCoordinator = hass.data[DOMAIN][entry.entry_id][
        "coordinator"
    ]
    async_add_entities(
        PhotosphereShadeBinarySensor(coordinator, description) for description in BINARIES
    )


class PhotosphereShadeBinarySensor(PhotosphereShadeEntity, BinarySensorEntity):
    entity_description: PhotosphereShadeBinarySensorDescription

    def __init__(
        self,
        coordinator: PhotosphereShadeCoordinator,
        description: PhotosphereShadeBinarySensorDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, float | str | bool] | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        return self.entity_description.extra_fn(snap)
