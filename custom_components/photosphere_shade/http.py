"""Authenticated views for the calibration panel."""

from __future__ import annotations

from pathlib import Path

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .capture import resolve_source_path
from .const import DEFAULT_OPTIONS, DOMAIN
from .services import calibration_payload


def _roots(hass: HomeAssistant) -> list[Path]:
    roots = [Path(hass.config.config_dir)]
    media = getattr(hass.config, "media_dirs", None) or {}
    if isinstance(media, dict):
        roots.extend(Path(p) for p in media.values())
    return roots


def _merged(hass: HomeAssistant, entry_id: str):
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        return None, None
    return entry, {**DEFAULT_OPTIONS, **dict(entry.options)}


class CalibrationInfoView(HomeAssistantView):
    url = "/api/photosphere_shade/{entry_id}/calibration"
    name = "api:photosphere_shade:calibration"
    requires_auth = True

    async def get(self, request: web.Request, entry_id: str) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        entry, merged = _merged(hass, entry_id)
        if entry is None or merged is None:
            raise web.HTTPNotFound(text="Unknown viewpoint")
        return self.json(calibration_payload(entry.entry_id, entry.title, merged))


class CalibrationPhotoView(HomeAssistantView):
    url = "/api/photosphere_shade/{entry_id}/photo/{source}"
    name = "api:photosphere_shade:photo"
    requires_auth = True

    async def get(
        self, request: web.Request, entry_id: str, source: str
    ) -> web.StreamResponse:
        hass: HomeAssistant = request.app["hass"]
        entry, merged = _merged(hass, entry_id)
        if entry is None or merged is None:
            raise web.HTTPNotFound(text="Unknown viewpoint")
        try:
            path = resolve_source_path(merged, source, _roots(hass))
        except ValueError as err:
            raise web.HTTPNotFound(text=str(err)) from err
        if not path.is_file():
            raise web.HTTPNotFound(text="Image missing")
        return web.FileResponse(path)
