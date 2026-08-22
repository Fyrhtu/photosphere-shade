"""Equirectangular photosphere mapping (HA-free).

After ``north_offset`` (see viewpoint.py), **site azimuth 0° is column 0**
(left edge), increasing x is clockwise. Elevation +90° (zenith) is the top
row, −90° (nadir) the bottom, horizon at v = 0.5.

Standard geographic equirectangular: ``u = az/360``, ``v = (90 − el)/180``.
"""

from __future__ import annotations


def sun_to_uv(site_azimuth: float, elevation: float) -> tuple[float, float]:
    """Return normalized (u, v) in 0..1 on an equirectangular sphere."""
    u = (site_azimuth % 360.0) / 360.0
    v = (90.0 - elevation) / 180.0
    v = max(0.0, min(1.0, v))
    return u, v


def uv_to_pixel(u: float, v: float, width: int, height: int) -> tuple[int, int]:
    """Pixel indices for a ``width`` × ``height`` equirectangular image."""
    if width < 1 or height < 1:
        raise ValueError("image dimensions must be positive")
    x = int(round(u * (width - 1)))
    y = int(round(v * (height - 1)))
    x = max(0, min(width - 1, x))
    y = max(0, min(height - 1, y))
    return x, y
