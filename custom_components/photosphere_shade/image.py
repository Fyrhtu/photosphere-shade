"""Debug photosphere image with a sun reticle."""

from __future__ import annotations

from homeassistant.components.image import ImageEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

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
    async_add_entities([PhotosphereDebugImage(coordinator)])


class PhotosphereDebugImage(PhotosphereShadeEntity, ImageEntity):
    """Equirectangular viewpoint with the current sun stamped on it."""

    _attr_translation_key = "photosphere"
    _attr_content_type = "image/jpeg"

    def __init__(self, coordinator: PhotosphereShadeCoordinator) -> None:
        ImageEntity.__init__(self, coordinator.hass)
        PhotosphereShadeEntity.__init__(self, coordinator, "photosphere")

    @property
    def available(self) -> bool:
        return (
            self.coordinator.last_update_success
            and self.coordinator.debug_jpeg is not None
        )

    def _handle_coordinator_update(self) -> None:
        snap = self.coordinator.data
        self._attr_image_last_updated = snap.calculated_at if snap else None
        super()._handle_coordinator_update()

    @property
    def extra_state_attributes(self) -> dict[str, float | int | str] | None:
        snap = self.coordinator.data
        if snap is None or snap.sphere.u is None:
            return None
        attrs: dict[str, float | int | str] = {
            "u": round(snap.sphere.u, 5),
            "v": round(snap.sphere.v or 0.0, 5),
        }
        if snap.sphere.pixel_x is not None:
            attrs["pixel_x"] = snap.sphere.pixel_x
            attrs["pixel_y"] = snap.sphere.pixel_y or 0
        if snap.sphere.path:
            attrs["path"] = snap.sphere.path
        if snap.sphere.error:
            attrs["error"] = snap.sphere.error
        return attrs

    async def async_image(self) -> bytes | None:
        return self.coordinator.debug_jpeg
