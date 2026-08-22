"""Mode select: closed / open / auto / manual."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN, MODES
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
    async_add_entities([PhotosphereShadeModeSelect(coordinator)])


class PhotosphereShadeModeSelect(
    PhotosphereShadeEntity, RestoreEntity, SelectEntity
):
    """User override for whether the integration writes the cover."""

    _attr_translation_key = "mode"
    _attr_icon = "mdi:theme-light-dark"
    _attr_options = list(MODES)

    def __init__(self, coordinator: PhotosphereShadeCoordinator) -> None:
        super().__init__(coordinator, "mode")
        self._attr_current_option = coordinator.mode

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last and last.state in MODES:
            await self.coordinator.async_set_mode(last.state)
            self._attr_current_option = last.state

    @property
    def current_option(self) -> str | None:
        return self.coordinator.mode

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set_mode(option)
        self._attr_current_option = option
        self.async_write_ha_state()
