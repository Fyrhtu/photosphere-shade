"""Config flow for Photosphere Shade (minimal skeleton)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult

from .const import CONF_NAME, DOMAIN, NAME

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME, default=NAME): str,
    }
)


async def _async_validate(hass: HomeAssistant, user_input: dict[str, Any]) -> dict[str, str]:
    """Validate user input. Returns error dict (empty if ok)."""
    # Later: lat/lon, covers, calibration. Skeleton accepts a display name only.
    name = (user_input.get(CONF_NAME) or "").strip()
    if not name:
        return {CONF_NAME: "invalid_name"}
    return {}


class PhotosphereShadeConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Photosphere Shade."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = await _async_validate(self.hass, user_input)
            if not errors:
                name = user_input[CONF_NAME].strip()
                await self.async_set_unique_id(f"{DOMAIN}_{name.lower().replace(' ', '_')}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=name,
                    data={CONF_NAME: name},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )
