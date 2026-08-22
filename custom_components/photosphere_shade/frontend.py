"""Serve the calibration panel JS and register the sidebar panel."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components.frontend import async_register_built_in_panel
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .http import CalibrationInfoView, CalibrationPhotoView

_LOGGER = logging.getLogger(__name__)

_WWW = Path(__file__).parent / "www"
_URL_PATH = "/photosphere_shade/static"


async def async_setup_frontend(hass: HomeAssistant) -> None:
    bucket = hass.data.setdefault(DOMAIN, {})
    if bucket.get("_frontend"):
        return

    await hass.http.async_register_static_paths(
        [StaticPathConfig(_URL_PATH, str(_WWW), False)]
    )
    hass.http.register_view(CalibrationInfoView)
    hass.http.register_view(CalibrationPhotoView)

    try:
        async_register_built_in_panel(
            hass,
            component_name="custom",
            sidebar_title="Photosphere Shade",
            sidebar_icon="mdi:panorama-sphere",
            frontend_url_path="photosphere_shade",
            require_admin=True,
            config={
                "_panel_custom": {
                    "name": "photosphere-shade-panel",
                    "js_url": f"{_URL_PATH}/panel.js",
                    "embed_iframe": False,
                    "trust_external": False,
                }
            },
        )
    except ValueError:
        _LOGGER.debug("Photosphere Shade panel already registered")

    bucket["_frontend"] = True
