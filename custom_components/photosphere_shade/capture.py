"""Skyline capture sources: 360 photosphere + DIY cardinal photos."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .const import (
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
    DEFAULT_PHOTO_EAST_AZ,
    DEFAULT_PHOTO_H_FOV,
    DEFAULT_PHOTO_NORTH_AZ,
    DEFAULT_PHOTO_PITCH,
    DEFAULT_PHOTO_SOUTH_AZ,
    DEFAULT_PHOTO_V_FOV,
    DEFAULT_PHOTO_WEST_AZ,
    SOURCE_PHOTOSPHERE,
)
from .photosphere import resolve_under_roots
from .sphere import photo_uv_to_az_el, uv_to_az_el


@dataclass(frozen=True, slots=True)
class CaptureSource:
    source_id: str
    label: str
    kind: str  # equirect | photo
    path: str
    heading: float | None
    available: bool


def _path(data: dict, key: str) -> str:
    return str(data.get(key) or "").strip()


def _heading(data: dict, key: str, default: float) -> float:
    try:
        return float(data.get(key, default))
    except (TypeError, ValueError):
        return default


def photo_optics(data: dict) -> tuple[float, float, float]:
    h = float(data.get(CONF_PHOTO_H_FOV, DEFAULT_PHOTO_H_FOV) or DEFAULT_PHOTO_H_FOV)
    v = float(data.get(CONF_PHOTO_V_FOV, DEFAULT_PHOTO_V_FOV) or DEFAULT_PHOTO_V_FOV)
    p = float(data.get(CONF_PHOTO_PITCH, DEFAULT_PHOTO_PITCH) or DEFAULT_PHOTO_PITCH)
    return h, v, p


_SOURCE_PATH_KEYS = {
    SOURCE_PHOTOSPHERE: CONF_PHOTOSPHERE_PATH,
    "north": CONF_PHOTO_NORTH,
    "east": CONF_PHOTO_EAST,
    "south": CONF_PHOTO_SOUTH,
    "west": CONF_PHOTO_WEST,
}


def entry_slug(title: str) -> str:
    """Filesystem-safe short name for uploaded images."""
    raw = "".join(c.lower() if c.isalnum() else "_" for c in (title or ""))
    raw = "_".join(part for part in raw.split("_") if part)
    return raw[:40] or "viewpoint"


def source_option_key(source_id: str) -> str:
    key = _SOURCE_PATH_KEYS.get(source_id)
    if key is None:
        raise ValueError(f"unknown capture source {source_id}")
    return key


def list_sources(data: dict) -> list[CaptureSource]:
    specs: tuple[tuple[str, str, str, str | None, float | None], ...] = (
        (SOURCE_PHOTOSPHERE, "360 photosphere", "equirect", CONF_PHOTOSPHERE_PATH, None),
        ("north", "North photo", "photo", CONF_PHOTO_NORTH, DEFAULT_PHOTO_NORTH_AZ),
        ("east", "East photo", "photo", CONF_PHOTO_EAST, DEFAULT_PHOTO_EAST_AZ),
        ("south", "South photo", "photo", CONF_PHOTO_SOUTH, DEFAULT_PHOTO_SOUTH_AZ),
        ("west", "West photo", "photo", CONF_PHOTO_WEST, DEFAULT_PHOTO_WEST_AZ),
    )
    az_keys = {
        "north": CONF_PHOTO_NORTH_AZ,
        "east": CONF_PHOTO_EAST_AZ,
        "south": CONF_PHOTO_SOUTH_AZ,
        "west": CONF_PHOTO_WEST_AZ,
    }
    out: list[CaptureSource] = []
    for source_id, label, kind, path_key, default_az in specs:
        raw = _path(data, path_key)
        heading = None
        if kind == "photo" and default_az is not None:
            heading = _heading(data, az_keys[source_id], default_az)
        out.append(
            CaptureSource(
                source_id=source_id,
                label=label,
                kind=kind,
                path=raw,
                heading=heading,
                available=bool(raw),
            )
        )
    return out


def resolve_source_path(data: dict, source_id: str, roots: list[Path]) -> Path:
    for src in list_sources(data):
        if src.source_id == source_id:
            if not src.path:
                raise ValueError(f"no image configured for {source_id}")
            return resolve_under_roots(src.path, roots)
    raise ValueError(f"unknown capture source {source_id}")


def click_to_az_el(
    data: dict,
    source_id: str,
    u: float,
    v: float,
) -> tuple[float, float]:
    """Convert a normalized image click into site azimuth / elevation."""
    srcs = {s.source_id: s for s in list_sources(data)}
    src = srcs.get(source_id)
    if src is None:
        raise ValueError(f"unknown capture source {source_id}")
    if src.kind == "equirect":
        return uv_to_az_el(u, v)
    h_fov, v_fov, pitch = photo_optics(data)
    heading = src.heading if src.heading is not None else 0.0
    return photo_uv_to_az_el(
        u, v, heading, pitch=pitch, h_fov=h_fov, v_fov=v_fov
    )
