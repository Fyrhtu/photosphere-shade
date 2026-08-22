"""Config and options flow for Photosphere Shade."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_FACADE_AZIMUTH,
    CONF_HORIZON_ELEVATION,
    CONF_NAME,
    CONF_NORTH_OFFSET,
    CONF_OCCLUSION_RANGES,
    DEFAULT_FACADE_AZIMUTH,
    DEFAULT_HORIZON_ELEVATION,
    DEFAULT_NORTH_OFFSET,
    DEFAULT_OCCLUSION_RANGES,
    DOMAIN,
    NAME,
)
from .viewpoint import parse_occlusion_ranges

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME, default=NAME): str,
    }
)


def _viewpoint_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    d = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_FACADE_AZIMUTH,
                default=d.get(CONF_FACADE_AZIMUTH, DEFAULT_FACADE_AZIMUTH),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=360)),
            vol.Required(
                CONF_HORIZON_ELEVATION,
                default=d.get(CONF_HORIZON_ELEVATION, DEFAULT_HORIZON_ELEVATION),
            ): vol.All(vol.Coerce(float), vol.Range(min=-10, max=90)),
            vol.Required(
                CONF_NORTH_OFFSET,
                default=d.get(CONF_NORTH_OFFSET, DEFAULT_NORTH_OFFSET),
            ): vol.All(vol.Coerce(float), vol.Range(min=-180, max=180)),
            vol.Optional(
                CONF_OCCLUSION_RANGES,
                default=d.get(CONF_OCCLUSION_RANGES, DEFAULT_OCCLUSION_RANGES),
            ): str,
        }
    )


def _validate_name(user_input: dict[str, Any]) -> dict[str, str]:
    name = (user_input.get(CONF_NAME) or "").strip()
    if not name:
        return {CONF_NAME: "invalid_name"}
    return {}


def _validate_viewpoint(user_input: dict[str, Any]) -> dict[str, str]:
    try:
        parse_occlusion_ranges(user_input.get(CONF_OCCLUSION_RANGES) or "")
    except ValueError:
        return {CONF_OCCLUSION_RANGES: "invalid_occlusion"}
    return {}


class PhotosphereShadeConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Photosphere Shade."""

    VERSION = 2

    def __init__(self) -> None:
        self._name: str = NAME

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Name the viewpoint / site."""
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = _validate_name(user_input)
            if not errors:
                self._name = user_input[CONF_NAME].strip()
                await self.async_set_unique_id(
                    f"{DOMAIN}_{self._name.lower().replace(' ', '_')}"
                )
                self._abort_if_unique_id_configured()
                return await self.async_step_viewpoint()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_viewpoint(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Numeric calibration: facade, horizon, north offset, occlusion."""
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = _validate_viewpoint(user_input)
            if not errors:
                occ = (user_input.get(CONF_OCCLUSION_RANGES) or "").strip()
                return self.async_create_entry(
                    title=self._name,
                    data={CONF_NAME: self._name},
                    options={
                        CONF_FACADE_AZIMUTH: float(user_input[CONF_FACADE_AZIMUTH]),
                        CONF_HORIZON_ELEVATION: float(
                            user_input[CONF_HORIZON_ELEVATION]
                        ),
                        CONF_NORTH_OFFSET: float(user_input[CONF_NORTH_OFFSET]),
                        CONF_OCCLUSION_RANGES: occ,
                    },
                )

        return self.async_show_form(
            step_id="viewpoint",
            data_schema=_viewpoint_schema(),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> PhotosphereShadeOptionsFlow:
        return PhotosphereShadeOptionsFlow(config_entry)


class PhotosphereShadeOptionsFlow(config_entries.OptionsFlow):
    """Edit numeric calibration without recreating the entry."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        merged = {**self._entry.data, **self._entry.options}

        if user_input is not None:
            errors = _validate_viewpoint(user_input)
            if not errors:
                occ = (user_input.get(CONF_OCCLUSION_RANGES) or "").strip()
                return self.async_create_entry(
                    title="",
                    data={
                        CONF_FACADE_AZIMUTH: float(user_input[CONF_FACADE_AZIMUTH]),
                        CONF_HORIZON_ELEVATION: float(
                            user_input[CONF_HORIZON_ELEVATION]
                        ),
                        CONF_NORTH_OFFSET: float(user_input[CONF_NORTH_OFFSET]),
                        CONF_OCCLUSION_RANGES: occ,
                    },
                )

        return self.async_show_form(
            step_id="init",
            data_schema=_viewpoint_schema(merged),
            errors=errors,
        )
