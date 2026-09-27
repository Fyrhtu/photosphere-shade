"""Privacy + theater override switches (one pair per config entry).

Turning one on clears the other (mutually exclusive). When both are off the
planner falls back to the sun/time logic. States persist across restarts via
``RestoreEntity`` (mirrors the mode ``select``).
"""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .coordinator import PhotosphereShadeCoordinator
from .entity import PhotosphereShadeEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: PhotosphereShadeCoordinator = hass.data[DOMAIN][entry.entry_id][
        "coordinator"
    ]
    async_add_entities(
        [
            PhotosphereShadeOverrideSwitch(coordinator, "privacy"),
            PhotosphereShadeOverrideSwitch(coordinator, "theater"),
        ]
    )


class PhotosphereShadeOverrideSwitch(PhotosphereShadeEntity, RestoreEntity, SwitchEntity):
    """One of the mutually-exclusive privacy / theater override toggles."""

    _ICONS = {"privacy": "mdi:eye-off", "theater": "mdi:theater"}

    def __init__(self, coordinator: PhotosphereShadeCoordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._key = key
        self._attr_translation_key = key
        self._attr_icon = self._ICONS.get(key, "mdi:tune")

    @property
    def is_on(self) -> bool:
        return bool(getattr(self.coordinator, self._key))

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None:
            await self.coordinator.async_set_override(
                self._key, last.state == STATE_ON
            )

    async def async_turn_on(self, **_: object) -> None:
        await self.coordinator.async_set_override(self._key, True)
        self.async_write_ha_state()

    async def async_turn_off(self, **_: object) -> None:
        await self.coordinator.async_set_override(self._key, False)
        self.async_write_ha_state()