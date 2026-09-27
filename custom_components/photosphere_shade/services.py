"""Horizon-curve services (click-to-mark from the calibration panel)."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv

from .capture import click_to_az_el
from .const import (
    CONF_HORIZON_CURVE,
    DEFAULT_OPTIONS,
    DOMAIN,
    SERVICE_CLEAR_HORIZON,
    SERVICE_MARK_HORIZON,
    SERVICE_REDETECT_HORIZON,
    SERVICE_SET_HORIZON_CURVE,
)
from .viewpoint import (
    format_horizon_curve,
    parse_horizon_curve,
    remove_horizon_sample,
    upsert_horizon_sample,
)

_LOGGER = logging.getLogger(__name__)

ATTR_CONFIG_ENTRY_ID = "config_entry_id"
ATTR_HORIZON_CURVE = "horizon_curve"
ATTR_SOURCE = "source"
ATTR_U = "u"
ATTR_V = "v"
ATTR_AZIMUTH = "azimuth"

_SET_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_HORIZON_CURVE): cv.string,
    }
)
_MARK_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_SOURCE): cv.string,
        vol.Required(ATTR_U): vol.Coerce(float),
        vol.Required(ATTR_V): vol.Coerce(float),
    }
)
_CLEAR_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_AZIMUTH): vol.Coerce(float),
    }
)

_SIMPLE_ENTRY_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
    }
)


def _entry(hass: HomeAssistant, entry_id: str):
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        raise vol.Invalid(f"Unknown Photosphere Shade entry {entry_id}")
    return entry


async def async_patch_options(hass: HomeAssistant, entry_id: str, patch: dict) -> Any:
    """Merge options and refresh the coordinator without a full reload."""
    entry = _entry(hass, entry_id)
    hass.config_entries.async_update_entry(
        entry,
        options={**DEFAULT_OPTIONS, **dict(entry.options), **patch},
    )
    stored = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    coordinator = stored.get("coordinator")
    if coordinator is not None:
        await coordinator.async_request_refresh()
    return entry


async def _patch_horizon(hass: HomeAssistant, entry_id: str, curve: str) -> None:
    parse_horizon_curve(curve)
    entry = await async_patch_options(hass, entry_id, {CONF_HORIZON_CURVE: curve})
    _LOGGER.info("Updated horizon curve on %s", entry.title)


async def _handle_redetect(hass: HomeAssistant, call: ServiceCall) -> None:
    """Force-refresh the coordinator to re-project the photosphere."""
    entry_id = str(call.data[ATTR_CONFIG_ENTRY_ID])
    entry = _entry(hass, entry_id)
    stored = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    coordinator = stored.get("coordinator")
    if coordinator is not None:
        coordinator._debug_key = None  # invalidate cached debug image
        await coordinator.async_request_refresh()
        _LOGGER.info("Redetect horizon triggered for %s", entry.title)
    else:
        raise vol.Invalid(f"No coordinator found for entry {entry_id}")


async def async_setup_services(hass: HomeAssistant) -> None:
    if hass.data.get(DOMAIN, {}).get("_services"):
        return

    async def handle_set(call: ServiceCall) -> None:
        await _patch_horizon(
            hass, call.data[ATTR_CONFIG_ENTRY_ID], call.data[ATTR_HORIZON_CURVE].strip()
        )

    async def handle_mark(call: ServiceCall) -> None:
        entry = _entry(hass, call.data[ATTR_CONFIG_ENTRY_ID])
        merged = {**DEFAULT_OPTIONS, **dict(entry.options)}
        az, el = click_to_az_el(
            merged,
            str(call.data[ATTR_SOURCE]),
            float(call.data[ATTR_U]),
            float(call.data[ATTR_V]),
        )
        samples = upsert_horizon_sample(
            parse_horizon_curve(str(merged.get(CONF_HORIZON_CURVE) or "")),
            az,
            el,
        )
        await _patch_horizon(hass, entry.entry_id, format_horizon_curve(samples))

    async def handle_clear(call: ServiceCall) -> None:
        entry = _entry(hass, call.data[ATTR_CONFIG_ENTRY_ID])
        merged = {**DEFAULT_OPTIONS, **dict(entry.options)}
        if ATTR_AZIMUTH in call.data and call.data[ATTR_AZIMUTH] is not None:
            samples = remove_horizon_sample(
                parse_horizon_curve(str(merged.get(CONF_HORIZON_CURVE) or "")),
                float(call.data[ATTR_AZIMUTH]),
            )
            curve = format_horizon_curve(samples)
        else:
            curve = ""
        await _patch_horizon(hass, entry.entry_id, curve)

    hass.services.async_register(
        DOMAIN, SERVICE_SET_HORIZON_CURVE, handle_set, schema=_SET_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_MARK_HORIZON, handle_mark, schema=_MARK_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_CLEAR_HORIZON, handle_clear, schema=_CLEAR_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REDETECT_HORIZON,
        _handle_redetect,
        schema=_SIMPLE_ENTRY_SCHEMA,
    )
    hass.data.setdefault(DOMAIN, {})["_services"] = True


def calibration_payload(entry_id: str, title: str, merged: dict[str, Any]) -> dict:
    from .capture import list_sources, photo_optics
    from .viewpoint import parse_horizon_curve

    h_fov, v_fov, pitch = photo_optics(merged)
    samples = parse_horizon_curve(str(merged.get(CONF_HORIZON_CURVE) or ""))
    return {
        "config_entry_id": entry_id,
        "title": title,
        "horizon_curve": str(merged.get(CONF_HORIZON_CURVE) or ""),
        "samples": [{"azimuth": a, "elevation": e} for a, e in samples],
        "photo_h_fov": h_fov,
        "photo_v_fov": v_fov,
        "photo_pitch": pitch,
        "sources": [
            {
                "id": s.source_id,
                "label": s.label,
                "kind": s.kind,
                "heading": s.heading,
                "available": s.available,
            }
            for s in list_sources(merged)
        ],
    }
