"""Shared entity helpers for Photosphere Shade."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME, VERSION
from .coordinator import PhotosphereShadeCoordinator


class PhotosphereShadeEntity(CoordinatorEntity[PhotosphereShadeCoordinator]):
    """Base entity tied to one config entry / calculated device."""

    _attr_has_entity_name = True
    _attr_attribution = "Calculated from the Home Assistant home location"

    def __init__(
        self,
        coordinator: PhotosphereShadeCoordinator,
        key: str,
    ) -> None:
        super().__init__(coordinator)
        entry = coordinator.entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=NAME,
            model="Viewpoint",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )
