"""Sun-above-horizon binary sensor."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import ATTR_CALCULATED_AT, DOMAIN
from .coordinator import PhotosphereShadeCoordinator
from .entity import PhotosphereShadeEntity
from .solar import sun_above_horizon

PARALLEL_UPDATES = 0

_KEY = "sun_above_horizon"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sun-above-horizon binary sensor."""
    coordinator: PhotosphereShadeCoordinator = hass.data[DOMAIN][entry.entry_id][
        "coordinator"
    ]
    async_add_entities([PhotosphereShadeSunAboveHorizon(coordinator)])


class PhotosphereShadeSunAboveHorizon(PhotosphereShadeEntity, BinarySensorEntity):
    """On when apparent solar elevation is greater than 0°."""

    _attr_translation_key = _KEY
    _attr_icon = "mdi:weather-sunny"

    def __init__(self, coordinator: PhotosphereShadeCoordinator) -> None:
        super().__init__(coordinator, _KEY)

    @property
    def is_on(self) -> bool | None:
        if self.coordinator.data is None:
            return None
        return sun_above_horizon(self.coordinator.data.solar)

    @property
    def extra_state_attributes(self) -> dict[str, float | str] | None:
        snap = self.coordinator.data
        if snap is None:
            return None
        return {
            "elevation": round(snap.solar.elevation, 2),
            ATTR_CALCULATED_AT: snap.calculated_at.isoformat(),
        }
