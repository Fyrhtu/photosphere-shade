"""Authenticated views for the calibration panel."""

from __future__ import annotations

from pathlib import Path

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .capture import entry_slug, resolve_source_path, source_option_key
from .const import DEFAULT_OPTIONS, DOMAIN
from .photosphere import MAX_UPLOAD_BYTES, sniff_image_suffix, write_upload
from .services import async_patch_options, calibration_payload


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

    async def post(
        self, request: web.Request, entry_id: str, source: str
    ) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        entry, merged = _merged(hass, entry_id)
        if entry is None or merged is None:
            raise web.HTTPNotFound(text="Unknown viewpoint")
        try:
            option_key = source_option_key(source)
        except ValueError as err:
            raise web.HTTPBadRequest(text=str(err)) from err

        try:
            reader = await request.multipart()
        except Exception as err:  # noqa: BLE001
            raise web.HTTPBadRequest(text="Expected multipart file upload") from err

        field = await reader.next()
        while field is not None and field.name not in {"file", "image", "photo"}:
            field = await reader.next()
        if field is None:
            raise web.HTTPBadRequest(text="Missing file field")

        data = await field.read(decode=False)
        if not data:
            raise web.HTTPBadRequest(text="Empty upload")
        if len(data) > MAX_UPLOAD_BYTES:
            raise web.HTTPRequestEntityTooLarge(
                text=f"Image is too large (max {MAX_UPLOAD_BYTES // (1024 * 1024)} MB)"
            )
        try:
            suffix = sniff_image_suffix(data)
        except ValueError as err:
            raise web.HTTPBadRequest(text=str(err)) from err

        filename = f"{entry_slug(entry.title)}_{source}{suffix}"
        dest = Path(hass.config.path(DOMAIN)) / filename
        rel = f"{DOMAIN}/{filename}"
        try:
            await hass.async_add_executor_job(write_upload, dest, data)
        except Exception as err:  # noqa: BLE001 — PIL / disk
            raise web.HTTPBadRequest(text=f"Could not store image: {err}") from err

        await async_patch_options(hass, entry.entry_id, {option_key: rel})
        entry, merged = _merged(hass, entry_id)
        assert entry is not None and merged is not None
        payload = calibration_payload(entry.entry_id, entry.title, merged)
        payload["path"] = rel
        payload["source"] = source
        return self.json(payload)
