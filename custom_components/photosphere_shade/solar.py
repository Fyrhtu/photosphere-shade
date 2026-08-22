"""Solar azimuth and elevation (NOAA solar calculator).

Azimuth is degrees clockwise from true north (0=N, 90=E, 180=S, 270=W).
Elevation is apparent (refraction-corrected) degrees above the horizon.

Algorithm: NOAA Global Monitoring Laboratory solar calculator
(https://gml.noaa.gov/grad/solcalc/), accurate to a few arcminutes —
enough for glare / blind control. Site elevation is recorded but not
applied (parallax is negligible at this precision).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from math import acos, asin, atan2, cos, degrees, radians, sin, tan

# NOAA / Meeus epoch
_J2000 = 2451545.0


@dataclass(frozen=True, slots=True)
class SolarPosition:
    """Sun position at a single instant."""

    azimuth: float
    elevation: float
    elevation_true: float
    zenith: float
    declination: float
    equation_of_time: float
    hour_angle: float


def solar_position(
    latitude: float,
    longitude: float,
    when: datetime,
    elevation_m: float = 0.0,  # noqa: ARG001 — reserved for later
) -> SolarPosition:
    """Return sun az/el at ``when`` for a WGS-84 lat/lon.

    ``when`` is interpreted as UTC if naive. ``latitude`` is +N, ``longitude`` is +E.
    """
    if not -90.0 <= latitude <= 90.0:
        raise ValueError(f"latitude out of range: {latitude}")
    if not -180.0 <= longitude <= 180.0:
        raise ValueError(f"longitude out of range: {longitude}")

    utc = _as_utc(when)
    jd = _julian_day(utc)
    t = (jd - _J2000) / 36525.0

    decl = _sun_declination(t)
    eq_time = _equation_of_time(t)
    utc_minutes = (
        utc.hour * 60.0
        + utc.minute
        + utc.second / 60.0
        + utc.microsecond / 6.0e7
    )
    # True solar time in minutes; 4 min per degree of longitude, UTC offset = 0.
    true_solar = utc_minutes + eq_time + 4.0 * longitude
    true_solar = true_solar % 1440.0
    hour_angle = true_solar / 4.0 - 180.0
    if hour_angle < -180.0:
        hour_angle += 360.0

    lat_r = radians(latitude)
    dec_r = radians(decl)
    ha_r = radians(hour_angle)
    cos_zenith = sin(lat_r) * sin(dec_r) + cos(lat_r) * cos(dec_r) * cos(ha_r)
    cos_zenith = max(-1.0, min(1.0, cos_zenith))
    zenith_true = degrees(acos(cos_zenith))
    elevation_true = 90.0 - zenith_true

    azimuth = _azimuth(latitude, decl, zenith_true, hour_angle)
    refraction = _refraction_deg(elevation_true)
    zenith = zenith_true - refraction
    elevation = 90.0 - zenith

    return SolarPosition(
        azimuth=_wrap_360(azimuth),
        elevation=elevation,
        elevation_true=elevation_true,
        zenith=zenith,
        declination=decl,
        equation_of_time=eq_time,
        hour_angle=hour_angle,
    )


def sun_above_horizon(position: SolarPosition) -> bool:
    """True when the apparent solar disk is above the geometric horizon."""
    return position.elevation > 0.0


def _as_utc(when: datetime) -> datetime:
    if when.tzinfo is None:
        return when.replace(tzinfo=timezone.utc)
    return when.astimezone(timezone.utc)


def _julian_day(utc: datetime) -> float:
    year, month, day = utc.year, utc.month, utc.day
    hour = (
        utc.hour
        + utc.minute / 60.0
        + utc.second / 3600.0
        + utc.microsecond / 3.6e9
    )
    if month <= 2:
        year -= 1
        month += 12
    a = year // 100
    b = 2 - a + a // 4
    return (
        int(365.25 * (year + 4716))
        + int(30.6001 * (month + 1))
        + day
        + b
        - 1524.5
        + hour / 24.0
    )


def _geom_mean_long_sun(t: float) -> float:
    return _wrap_360(280.46646 + t * (36000.76983 + 0.0003032 * t))


def _geom_mean_anomaly_sun(t: float) -> float:
    return 357.52911 + t * (35999.05029 - 0.0001537 * t)


def _eccentricity_earth_orbit(t: float) -> float:
    return 0.016708634 - t * (0.000042037 + 0.0000001267 * t)


def _sun_eq_of_center(t: float) -> float:
    m = radians(_geom_mean_anomaly_sun(t))
    return (
        sin(m) * (1.914602 - t * (0.004817 + 0.000014 * t))
        + sin(2.0 * m) * (0.019993 - 0.000101 * t)
        + sin(3.0 * m) * 0.000289
    )


def _sun_apparent_long(t: float) -> float:
    true_long = _geom_mean_long_sun(t) + _sun_eq_of_center(t)
    omega = 125.04 - 1934.136 * t
    return true_long - 0.00569 - 0.00478 * sin(radians(omega))


def _obliquity_correction(t: float) -> float:
    seconds = 21.448 - t * (46.8150 + t * (0.00059 - t * 0.001813))
    e0 = 23.0 + (26.0 + (seconds / 60.0)) / 60.0
    omega = 125.04 - 1934.136 * t
    return e0 + 0.00256 * cos(radians(omega))


def _sun_declination(t: float) -> float:
    e = radians(_obliquity_correction(t))
    lam = radians(_sun_apparent_long(t))
    return degrees(asin(sin(e) * sin(lam)))


def _equation_of_time(t: float) -> float:
    """Equation of time in minutes."""
    epsilon = radians(_obliquity_correction(t))
    l0 = radians(_geom_mean_long_sun(t))
    e = _eccentricity_earth_orbit(t)
    m = radians(_geom_mean_anomaly_sun(t))
    y = tan(epsilon / 2.0) ** 2
    et = (
        y * sin(2.0 * l0)
        - 2.0 * e * sin(m)
        + 4.0 * e * y * sin(m) * cos(2.0 * l0)
        - 0.5 * y * y * sin(4.0 * l0)
        - 1.25 * e * e * sin(2.0 * m)
    )
    return degrees(et) * 4.0


def _azimuth(
    latitude: float,
    declination: float,
    zenith_true: float,
    hour_angle: float,
) -> float:
    az_denom = cos(radians(latitude)) * sin(radians(zenith_true))
    if abs(az_denom) > 0.001:
        az_cos = (
            (sin(radians(latitude)) * cos(radians(zenith_true)))
            - sin(radians(declination))
        ) / az_denom
        az_cos = max(-1.0, min(1.0, az_cos))
        azimuth = 180.0 - degrees(acos(az_cos))
        if hour_angle > 0.0:
            azimuth = -azimuth
    else:
        azimuth = 180.0 if latitude > 0.0 else 0.0
    return azimuth


def _refraction_deg(elevation_true: float) -> float:
    """Approximate atmospheric refraction in degrees (NOAA, formula in arcseconds)."""
    if elevation_true > 85.0:
        return 0.0
    te = tan(radians(elevation_true))
    if elevation_true > 5.0:
        seconds = 58.1 / te - 0.07 / (te**3) + 0.000086 / (te**5)
    elif elevation_true > -0.575:
        seconds = 1735.0 + elevation_true * (
            -518.2
            + elevation_true
            * (103.4 + elevation_true * (-12.79 + elevation_true * 0.711))
        )
    else:
        seconds = -20.774 / te
    return seconds / 3600.0


def _wrap_360(deg: float) -> float:
    return deg % 360.0
