"""Equirectangular photosphere mapping (HA-free).

After ``north_offset`` (see viewpoint.py), **site azimuth 0° is column 0**
(left edge), increasing x is clockwise. Elevation +90° (zenith) is the top
row, −90° (nadir) the bottom, horizon at v = 0.5.

Standard geographic equirectangular: ``u = az/360``, ``v = (90 − el)/180``.

Directional metadata (D23): we deliberately do **not** auto-read XMP
``GPano/PoseHeadingDegrees`` or EXIF ``GPSImgDirection``. Real photosphere
annotations disagree about what the heading points at (camera forward vs.
left edge), and the integration is HA-deployable with no image-EXIF
dependency. The user supplies ``north_offset`` to bring the capture's north
to column 0; the calibration UI and the ``*_sun_blocked``/``sun_in_open_sky``
sensor attributes expose the effective values so a wrong frame is obvious.

DIY phone shots are treated as a pinhole/rectilinear frame: the click
offset from image center maps through the camera FOV onto site az/el.
"""

from __future__ import annotations

from math import atan, degrees, radians, tan

DEFAULT_PHOTO_H_FOV = 70.0
DEFAULT_PHOTO_V_FOV = 53.0
DEFAULT_PHOTO_PITCH = 0.0


def sun_to_uv(site_azimuth: float, elevation: float) -> tuple[float, float]:
    """Return normalized (u, v) in 0..1 on an equirectangular sphere."""
    u = (site_azimuth % 360.0) / 360.0
    v = (90.0 - elevation) / 180.0
    v = max(0.0, min(1.0, v))
    return u, v


def uv_to_az_el(u: float, v: float) -> tuple[float, float]:
    """Inverse of :func:`sun_to_uv` (equirectangular)."""
    u = max(0.0, min(1.0, u))
    v = max(0.0, min(1.0, v))
    az = (u * 360.0) % 360.0
    el = 90.0 - v * 180.0
    return az, max(-90.0, min(90.0, el))


def uv_to_pixel(u: float, v: float, width: int, height: int) -> tuple[int, int]:
    """Pixel indices for a ``width`` × ``height`` equirectangular image."""
    if width < 1 or height < 1:
        raise ValueError("image dimensions must be positive")
    x = int(round(u * (width - 1)))
    y = int(round(v * (height - 1)))
    x = max(0, min(width - 1, x))
    y = max(0, min(height - 1, y))
    return x, y


def photo_uv_to_az_el(
    u: float,
    v: float,
    heading: float,
    *,
    pitch: float = DEFAULT_PHOTO_PITCH,
    h_fov: float = DEFAULT_PHOTO_H_FOV,
    v_fov: float = DEFAULT_PHOTO_V_FOV,
) -> tuple[float, float]:
    """Map a click on a phone photo to site azimuth / elevation.

    ``heading`` is the compass direction of the *image center* (outward).
    ``pitch`` is the elevation of that center (0 = camera level).
    FOV values are full width/height in degrees. Pinhole (tan) mapping.
    """
    u = max(0.0, min(1.0, u))
    v = max(0.0, min(1.0, v))
    h_fov = max(1.0, min(170.0, h_fov))
    v_fov = max(1.0, min(170.0, v_fov))
    x = (u - 0.5) * 2.0
    y = (0.5 - v) * 2.0
    az = (heading + degrees(atan(x * tan(radians(h_fov / 2.0))))) % 360.0
    el = pitch + degrees(atan(y * tan(radians(v_fov / 2.0))))
    return az, max(-90.0, min(90.0, el))
