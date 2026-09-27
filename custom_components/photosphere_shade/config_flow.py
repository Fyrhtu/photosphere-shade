"""Config and options flow for Photosphere Shade."""

from __future__ import annotations

from io import BytesIO
import logging
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    BLOCK_SIDES,
    CONF_AUTO_POSITION,
    CONF_BLOCK_SIDE,
    CONF_COVER,
    CONF_DROP_WHEN_CLOSED,
    CONF_FACADE_AZIMUTH,
    CONF_HORIZON_CURVE,
    CONF_HORIZON_ELEVATION,
    CONF_HYSTERESIS,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_MIN_DWELL_S,
    CONF_NAME,
    CONF_NORTH_OFFSET,
    CONF_OCCLUSION_RANGES,
    CONF_RAISE_WHEN_OPEN,
    CONF_SUN_BLOCKED_ELEVATION,
    CONF_TILT_CLOSED,
    CONF_TILT_CLOSED_UP,
    CONF_TILT_INVERT,
    CONF_TILT_LAYOUT,
    CONF_TILT_OPEN,
    CONF_TIMEZONE,
    DEFAULT_AUTO_POSITION,
    DEFAULT_BLOCK_SIDE,
    DEFAULT_DROP_WHEN_CLOSED,
    DEFAULT_FACADE_AZIMUTH,
    DEFAULT_HORIZON_ELEVATION,
    DEFAULT_HYSTERESIS,
    DEFAULT_LATITUDE,
    DEFAULT_LONGITUDE,
    DEFAULT_MIN_DWELL_S,
    DEFAULT_NORTH_OFFSET,
    DEFAULT_OCCLUSION_RANGES,
    DEFAULT_HORIZON_CURVE,
    DEFAULT_OPTIONS,
    DEFAULT_RAISE_WHEN_OPEN,
    DEFAULT_SUN_BLOCKED_ELEVATION,
    DEFAULT_TILT_CLOSED,
    DEFAULT_TILT_CLOSED_UP,
    DEFAULT_TILT_INVERT,
    DEFAULT_TILT_LAYOUT,
    DEFAULT_TILT_OPEN,
    DEFAULT_TIMEZONE,
    CONF_PHOTO_EAST,
    CONF_PHOTO_EAST_AZ,
    CONF_PHOTO_H_FOV,
    CONF_PHOTO_NORTH,
    CONF_PHOTO_NORTH_AZ,
    CONF_PHOTO_PITCH,
    CONF_PHOTO_SOUTH,
    CONF_PHOTO_SOUTH_AZ,
    CONF_PHOTO_V_FOV,
    CONF_PHOTO_WEST,
    CONF_PHOTO_WEST_AZ,
    CONF_PHOTOSPHERE_PATH,
    DEFAULT_PHOTO_EAST,
    DEFAULT_PHOTO_EAST_AZ,
    DEFAULT_PHOTO_H_FOV,
    DEFAULT_PHOTO_NORTH,
    DEFAULT_PHOTO_NORTH_AZ,
    DEFAULT_PHOTO_PITCH,
    DEFAULT_PHOTO_SOUTH,
    DEFAULT_PHOTO_SOUTH_AZ,
    DEFAULT_PHOTO_V_FOV,
    DEFAULT_PHOTO_WEST,
    DEFAULT_PHOTO_WEST_AZ,
    DEFAULT_PHOTOSPHERE_PATH,
    DOMAIN,
    NAME,
    TILT_LAYOUTS,
)
from .photosphere import MAX_UPLOAD_BYTES, sniff_image_suffix, write_upload
from .viewpoint import parse_horizon_curve, parse_occlusion_ranges

_LOGGER = logging.getLogger(__name__)

# ── PIL import guard ──────────────────────────────────────────────
try:
    from PIL import Image

    HAS_PIL = True
except ImportError:
    HAS_PIL = False
    _LOGGER.warning(
        "Pillow not available — equirectangular validation skipped on upload"
    )

# ── Validation helpers ────────────────────────────────────────────


def _validate_equirectangular(image_bytes: bytes) -> tuple[bool, str]:
    """Check that the uploaded image is equirectangular (≈2:1 aspect ratio).

    Returns (ok, error_message).
    """
    if not HAS_PIL:
        return True, ""
    try:
        img = Image.open(BytesIO(image_bytes))
        w, h = img.size
        if h < 1:
            return False, "Image has no height."
        ratio = w / h
        if 1.9 <= ratio <= 2.1:
            _LOGGER.debug("Equirectangular check passed: %d×%d (ratio %.2f)", w, h, ratio)
            return True, ""
        return False, (
            f"Image is not equirectangular: {w}×{h} (ratio {ratio:.2f}). "
            f"Equirectangular panoramas require a 2:1 aspect ratio (width = 2× height)."
        )
    except Exception as err:
        return False, f"Could not read image: {err}"


# ── Schemas ──────────────────────────────────────────────────────

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME, default=NAME): str,
    }
)


def _location_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    d = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_LATITUDE, default=d.get(CONF_LATITUDE, DEFAULT_LATITUDE)
            ): vol.All(vol.Coerce(float), vol.Range(min=-90, max=90)),
            vol.Required(
                CONF_LONGITUDE, default=d.get(CONF_LONGITUDE, DEFAULT_LONGITUDE)
            ): vol.All(vol.Coerce(float), vol.Range(min=-180, max=180)),
            vol.Optional(
                CONF_TIMEZONE, default=d.get(CONF_TIMEZONE, DEFAULT_TIMEZONE)
            ): str,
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
            vol.Required(
                CONF_SUN_BLOCKED_ELEVATION,
                default=d.get(
                    CONF_SUN_BLOCKED_ELEVATION, DEFAULT_SUN_BLOCKED_ELEVATION
                ),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=90)),
            vol.Optional(
                CONF_OCCLUSION_RANGES,
                default=d.get(CONF_OCCLUSION_RANGES, DEFAULT_OCCLUSION_RANGES),
            ): str,
            vol.Optional(
                CONF_HORIZON_CURVE,
                default=d.get(CONF_HORIZON_CURVE, DEFAULT_HORIZON_CURVE),
            ): str,
        }
    )


def _cover_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    d = defaults or {}
    cover = d.get(CONF_COVER) or None
    cover_key: Any
    if cover:
        cover_key = vol.Optional(CONF_COVER, default=cover)
    else:
        cover_key = vol.Optional(CONF_COVER)
    return vol.Schema(
        {
            cover_key: selector.EntitySelector(
                selector.EntitySelectorConfig(domain="cover")
            ),
            vol.Required(
                CONF_TILT_LAYOUT,
                default=d.get(CONF_TILT_LAYOUT, DEFAULT_TILT_LAYOUT),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(TILT_LAYOUTS),
                    mode=selector.SelectSelectorMode.DROPDOWN,
                    translation_key="tilt_layout",
                )
            ),
            vol.Required(
                CONF_TILT_INVERT,
                default=bool(d.get(CONF_TILT_INVERT, DEFAULT_TILT_INVERT)),
            ): bool,
            vol.Required(
                CONF_TILT_CLOSED,
                default=d.get(CONF_TILT_CLOSED, DEFAULT_TILT_CLOSED),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=100)),
            vol.Required(
                CONF_TILT_OPEN,
                default=d.get(CONF_TILT_OPEN, DEFAULT_TILT_OPEN),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=100)),
            vol.Required(
                CONF_TILT_CLOSED_UP,
                default=d.get(CONF_TILT_CLOSED_UP, DEFAULT_TILT_CLOSED_UP),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=100)),
            vol.Required(
                CONF_BLOCK_SIDE,
                default=d.get(CONF_BLOCK_SIDE, DEFAULT_BLOCK_SIDE),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(BLOCK_SIDES),
                    mode=selector.SelectSelectorMode.DROPDOWN,
                    translation_key="block_side",
                )
            ),
            vol.Optional(
                CONF_AUTO_POSITION,
                default=d.get(CONF_AUTO_POSITION, DEFAULT_AUTO_POSITION),
            ): str,
            vol.Required(
                CONF_DROP_WHEN_CLOSED,
                default=bool(d.get(CONF_DROP_WHEN_CLOSED, DEFAULT_DROP_WHEN_CLOSED)),
            ): bool,
            vol.Required(
                CONF_RAISE_WHEN_OPEN,
                default=bool(d.get(CONF_RAISE_WHEN_OPEN, DEFAULT_RAISE_WHEN_OPEN)),
            ): bool,
            vol.Required(
                CONF_HYSTERESIS,
                default=d.get(CONF_HYSTERESIS, DEFAULT_HYSTERESIS),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=50)),
            vol.Required(
                CONF_MIN_DWELL_S,
                default=d.get(CONF_MIN_DWELL_S, DEFAULT_MIN_DWELL_S),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=3600)),
        }
    )


def _photos_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    d = defaults or {}

    def _str(key: str, default: str) -> str:
        return str(d.get(key, default) or "")

    def _num(key: str, default: float) -> float:
        try:
            return float(d.get(key, default))
        except (TypeError, ValueError):
            return default

    return vol.Schema(
        {
            vol.Optional(
                CONF_PHOTOSPHERE_PATH,
                default=_str(CONF_PHOTOSPHERE_PATH, DEFAULT_PHOTOSPHERE_PATH),
            ): str,
            vol.Optional(
                CONF_PHOTO_NORTH, default=_str(CONF_PHOTO_NORTH, DEFAULT_PHOTO_NORTH)
            ): str,
            vol.Optional(
                CONF_PHOTO_NORTH_AZ,
                default=_num(CONF_PHOTO_NORTH_AZ, DEFAULT_PHOTO_NORTH_AZ),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=360)),
            vol.Optional(
                CONF_PHOTO_EAST, default=_str(CONF_PHOTO_EAST, DEFAULT_PHOTO_EAST)
            ): str,
            vol.Optional(
                CONF_PHOTO_EAST_AZ,
                default=_num(CONF_PHOTO_EAST_AZ, DEFAULT_PHOTO_EAST_AZ),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=360)),
            vol.Optional(
                CONF_PHOTO_SOUTH, default=_str(CONF_PHOTO_SOUTH, DEFAULT_PHOTO_SOUTH)
            ): str,
            vol.Optional(
                CONF_PHOTO_SOUTH_AZ,
                default=_num(CONF_PHOTO_SOUTH_AZ, DEFAULT_PHOTO_SOUTH_AZ),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=360)),
            vol.Optional(
                CONF_PHOTO_WEST, default=_str(CONF_PHOTO_WEST, DEFAULT_PHOTO_WEST)
            ): str,
            vol.Optional(
                CONF_PHOTO_WEST_AZ,
                default=_num(CONF_PHOTO_WEST_AZ, DEFAULT_PHOTO_WEST_AZ),
            ): vol.All(vol.Coerce(float), vol.Range(min=0, max=360)),
            vol.Required(
                CONF_PHOTO_H_FOV,
                default=_num(CONF_PHOTO_H_FOV, DEFAULT_PHOTO_H_FOV),
            ): vol.All(vol.Coerce(float), vol.Range(min=20, max=170)),
            vol.Required(
                CONF_PHOTO_V_FOV,
                default=_num(CONF_PHOTO_V_FOV, DEFAULT_PHOTO_V_FOV),
            ): vol.All(vol.Coerce(float), vol.Range(min=20, max=170)),
            vol.Required(
                CONF_PHOTO_PITCH,
                default=_num(CONF_PHOTO_PITCH, DEFAULT_PHOTO_PITCH),
            ): vol.All(vol.Coerce(float), vol.Range(min=-45, max=45)),
        }
    )


# ── Clean / validate helpers ─────────────────────────────────────


def _clean_photos(user_input: dict[str, Any]) -> dict[str, Any]:
    def _path(key: str) -> str:
        return str(user_input.get(key) or "").strip()

    def _num(key: str, default: float) -> float:
        raw = user_input.get(key, default)
        if raw is None or raw == "":
            return default
        return float(raw)

    return {
        CONF_PHOTOSPHERE_PATH: _path(CONF_PHOTOSPHERE_PATH),
        CONF_PHOTO_NORTH: _path(CONF_PHOTO_NORTH),
        CONF_PHOTO_EAST: _path(CONF_PHOTO_EAST),
        CONF_PHOTO_SOUTH: _path(CONF_PHOTO_SOUTH),
        CONF_PHOTO_WEST: _path(CONF_PHOTO_WEST),
        CONF_PHOTO_NORTH_AZ: _num(CONF_PHOTO_NORTH_AZ, DEFAULT_PHOTO_NORTH_AZ),
        CONF_PHOTO_EAST_AZ: _num(CONF_PHOTO_EAST_AZ, DEFAULT_PHOTO_EAST_AZ),
        CONF_PHOTO_SOUTH_AZ: _num(CONF_PHOTO_SOUTH_AZ, DEFAULT_PHOTO_SOUTH_AZ),
        CONF_PHOTO_WEST_AZ: _num(CONF_PHOTO_WEST_AZ, DEFAULT_PHOTO_WEST_AZ),
        CONF_PHOTO_H_FOV: _num(CONF_PHOTO_H_FOV, DEFAULT_PHOTO_H_FOV),
        CONF_PHOTO_V_FOV: _num(CONF_PHOTO_V_FOV, DEFAULT_PHOTO_V_FOV),
        CONF_PHOTO_PITCH: _num(CONF_PHOTO_PITCH, DEFAULT_PHOTO_PITCH),
    }


def _validate_name(user_input: dict[str, Any]) -> dict[str, str]:
    name = (user_input.get(CONF_NAME) or "").strip()
    if not name:
        return {CONF_NAME: "invalid_name"}
    return {}


def _clean_location(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_LATITUDE: float(user_input[CONF_LATITUDE]),
        CONF_LONGITUDE: float(user_input[CONF_LONGITUDE]),
        CONF_TIMEZONE: str(user_input.get(CONF_TIMEZONE) or DEFAULT_TIMEZONE).strip(),
    }


def _validate_viewpoint(user_input: dict[str, Any]) -> dict[str, str]:
    try:
        parse_occlusion_ranges(user_input.get(CONF_OCCLUSION_RANGES) or "")
    except ValueError:
        return {CONF_OCCLUSION_RANGES: "invalid_occlusion"}
    try:
        parse_horizon_curve(user_input.get(CONF_HORIZON_CURVE) or "")
    except ValueError:
        return {CONF_HORIZON_CURVE: "invalid_horizon_curve"}
    return {}


def _clean_viewpoint(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_FACADE_AZIMUTH: float(user_input[CONF_FACADE_AZIMUTH]),
        CONF_HORIZON_ELEVATION: float(user_input[CONF_HORIZON_ELEVATION]),
        CONF_NORTH_OFFSET: float(user_input[CONF_NORTH_OFFSET]),
        CONF_SUN_BLOCKED_ELEVATION: float(
            user_input.get(CONF_SUN_BLOCKED_ELEVATION, DEFAULT_SUN_BLOCKED_ELEVATION)
        ),
        CONF_OCCLUSION_RANGES: (user_input.get(CONF_OCCLUSION_RANGES) or "").strip(),
        CONF_HORIZON_CURVE: (user_input.get(CONF_HORIZON_CURVE) or "").strip(),
    }


def _clean_cover(user_input: dict[str, Any]) -> dict[str, Any]:
    cover = user_input.get(CONF_COVER) or ""
    if isinstance(cover, list):
        cover = cover[0] if cover else ""
    auto_pos = user_input.get(CONF_AUTO_POSITION)
    if auto_pos is None:
        auto_pos = ""
    auto_pos = str(auto_pos).strip()
    if auto_pos:
        try:
            float(auto_pos)
        except ValueError:
            auto_pos = ""
    layout = str(user_input.get(CONF_TILT_LAYOUT, DEFAULT_TILT_LAYOUT) or DEFAULT_TILT_LAYOUT)
    if layout not in TILT_LAYOUTS:
        layout = DEFAULT_TILT_LAYOUT
    block_side = str(user_input.get(CONF_BLOCK_SIDE, DEFAULT_BLOCK_SIDE) or DEFAULT_BLOCK_SIDE)
    if block_side not in BLOCK_SIDES:
        block_side = DEFAULT_BLOCK_SIDE
    return {
        CONF_COVER: cover,
        CONF_TILT_LAYOUT: layout,
        CONF_TILT_INVERT: bool(user_input[CONF_TILT_INVERT]),
        CONF_TILT_CLOSED: float(user_input[CONF_TILT_CLOSED]),
        CONF_TILT_OPEN: float(user_input[CONF_TILT_OPEN]),
        CONF_TILT_CLOSED_UP: float(user_input.get(CONF_TILT_CLOSED_UP, DEFAULT_TILT_CLOSED_UP)),
        CONF_BLOCK_SIDE: block_side,
        CONF_AUTO_POSITION: auto_pos,
        CONF_DROP_WHEN_CLOSED: bool(user_input[CONF_DROP_WHEN_CLOSED]),
        CONF_RAISE_WHEN_OPEN: bool(user_input[CONF_RAISE_WHEN_OPEN]),
        CONF_HYSTERESIS: float(user_input[CONF_HYSTERESIS]),
        CONF_MIN_DWELL_S: float(user_input[CONF_MIN_DWELL_S]),
    }


# ── Config flow ──────────────────────────────────────────────────


class PhotosphereShadeConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Photosphere Shade."""

    VERSION = 5

    def __init__(self) -> None:
        self._name: str = NAME
        self._location: dict[str, Any] = {}
        self._viewpoint: dict[str, Any] = {}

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
                return await self.async_step_location()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_location(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Configure geographic location for solar calculations."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._location = _clean_location(user_input)
            return await self.async_step_viewpoint()

        defaults = {
            CONF_LATITUDE: self.hass.config.latitude or DEFAULT_LATITUDE,
            CONF_LONGITUDE: self.hass.config.longitude or DEFAULT_LONGITUDE,
            CONF_TIMEZONE: str(self.hass.config.time_zone or DEFAULT_TIMEZONE),
        }
        return self.async_show_form(
            step_id="location",
            data_schema=_location_schema(defaults),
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
                self._viewpoint = _clean_viewpoint(user_input)
                return await self.async_step_cover()

        return self.async_show_form(
            step_id="viewpoint",
            data_schema=_viewpoint_schema(),
            errors=errors,
        )

    async def async_step_cover(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Optional venetian cover + tilt mapping."""
        if user_input is not None:
            cover = _clean_cover(user_input)
            return self.async_create_entry(
                title=self._name,
                data={
                    CONF_NAME: self._name,
                    **self._location,
                },
                options={**DEFAULT_OPTIONS, **self._viewpoint, **cover},
            )

        return self.async_show_form(
            step_id="cover",
            data_schema=_cover_schema(),
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> PhotosphereShadeOptionsFlow:
        return PhotosphereShadeOptionsFlow()


# ── Options flow ─────────────────────────────────────────────────


class PhotosphereShadeOptionsFlow(config_entries.OptionsFlow):
    """Edit calibration or cover without recreating the entry."""

    def _merged(self) -> dict[str, Any]:
        return {**DEFAULT_OPTIONS, **dict(self.config_entry.options)}

    def _merged_full(self) -> dict[str, Any]:
        """Data + options merged (location lives in config_entry.data)."""
        return {
            **DEFAULT_OPTIONS,
            **dict(self.config_entry.data),
            **dict(self.config_entry.options),
        }

    def _save(self, patch: dict[str, Any]) -> FlowResult:
        return self.async_create_entry(
            title="",
            data={**self._merged(), **patch},
        )

    async def _save_location(self, patch: dict[str, Any]) -> FlowResult:
        """Patch location into config_entry.data (where it lives)."""
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            data={**dict(self.config_entry.data), **patch},
        )
        return self.async_create_entry(title="", data={})

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "location",
                "viewpoint",
                "cover",
                "photosphere",
                "upload_photosphere",
            ],
        )

    async def async_step_location(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Edit geographic coordinates and timezone."""
        errors: dict[str, str] = {}
        if user_input is not None:
            return await self._save_location(_clean_location(user_input))

        defaults = {
            CONF_LATITUDE: self.config_entry.data.get(
                CONF_LATITUDE, self.hass.config.latitude or DEFAULT_LATITUDE
            ),
            CONF_LONGITUDE: self.config_entry.data.get(
                CONF_LONGITUDE, self.hass.config.longitude or DEFAULT_LONGITUDE
            ),
            CONF_TIMEZONE: self.config_entry.data.get(
                CONF_TIMEZONE,
                str(self.hass.config.time_zone or DEFAULT_TIMEZONE),
            ),
        }
        return self.async_show_form(
            step_id="location",
            data_schema=_location_schema(defaults),
            errors=errors,
        )

    async def async_step_upload_photosphere(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Upload an equirectangular photosphere JPEG or PNG.

        Validates 2:1 aspect ratio and file format before saving.
        """
        errors: dict[str, str] = {}

        if user_input is not None:
            upload = user_input.get("upload")

            if upload is None:
                errors["upload"] = "no_file"
            else:
                # HA FileSelector returns the file as a dict with 'bytes'
                # (older HA) or raw bytes (newer HA). Handle both shapes.
                if isinstance(upload, dict):
                    file_bytes = upload.get("bytes") or upload.get("content")
                    filename = upload.get("name") or upload.get("filename", "upload.jpg")
                elif isinstance(upload, bytes):
                    file_bytes = upload
                    filename = "upload.jpg"
                else:
                    file_bytes = None
                    filename = "upload.jpg"

                if file_bytes is None:
                    errors["upload"] = "no_file"
                elif len(file_bytes) > MAX_UPLOAD_BYTES:
                    errors["upload"] = f"file_too_large_{MAX_UPLOAD_BYTES // (1024*1024)}mb"
                else:
                    # Validate image format via magic bytes
                    try:
                        suffix = sniff_image_suffix(file_bytes)
                    except ValueError as err:
                        errors["upload"] = str(err)

                    if not errors:
                        # Validate equirectangular dimensions
                        valid, msg = _validate_equirectangular(file_bytes)
                        if not valid:
                            errors["upload"] = msg

                    if not errors:
                        # Save to <config>/photosphere_shade/
                        upload_dir = Path(
                            self.hass.config.path(DOMAIN)
                        )
                        dest = upload_dir / f"upload_{DOMAIN}{suffix}"
                        await self.hass.async_add_executor_job(
                            write_upload, dest, file_bytes
                        )
                        _LOGGER.info("Saved uploaded photosphere to %s", dest)

                        # Update the photosphere path in options
                        merged = self._merged()
                        merged[CONF_PHOTOSPHERE_PATH] = str(dest.relative_to(
                            Path(self.hass.config.config_dir)
                        ))
                        return self._save(merged)

            return self.async_show_form(
                step_id="upload_photosphere",
                data_schema=vol.Schema(
                    {
                        vol.Required("upload"): selector.FileSelector(
                            selector.FileSelectorConfig(
                                accept="image/jpeg,image/png"
                            )
                        )
                    }
                ),
                errors=errors,
                description_placeholders={"max_mb": str(MAX_UPLOAD_BYTES // (1024 * 1024))},
            )

        return self.async_show_form(
            step_id="upload_photosphere",
            data_schema=vol.Schema(
                {
                    vol.Required("upload"): selector.FileSelector(
                        selector.FileSelectorConfig(
                            accept="image/jpeg,image/png"
                        )
                    )
                }
            ),
            errors=errors,
            description_placeholders={"max_mb": str(MAX_UPLOAD_BYTES // (1024 * 1024))},
        )

    async def async_step_photosphere(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            return self._save(_clean_photos(user_input))
        return self.async_show_form(
            step_id="photosphere",
            data_schema=_photos_schema(self._merged()),
            errors=errors,
        )

    async def async_step_viewpoint(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_viewpoint(user_input)
            if not errors:
                return self._save(_clean_viewpoint(user_input))
        return self.async_show_form(
            step_id="viewpoint",
            data_schema=_viewpoint_schema(self._merged()),
            errors=errors,
        )

    async def async_step_cover(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            return self._save(_clean_cover(user_input))
        return self.async_show_form(
            step_id="cover",
            data_schema=_cover_schema(self._merged()),
        )