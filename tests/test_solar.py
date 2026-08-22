"""Unit tests for NOAA solar azimuth / elevation.

Runnable with stdlib:  PYTHONPATH=. python3 -m unittest tests.test_solar
or, if installed:      pytest
"""

from __future__ import annotations

import importlib.util
import math
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType


def _load_solar() -> ModuleType:
    """Load solar.py without importing the HA package ``__init__``."""
    path = (
        Path(__file__).resolve().parents[1]
        / "custom_components"
        / "photosphere_shade"
        / "solar.py"
    )
    spec = importlib.util.spec_from_file_location("photosphere_shade_solar", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_solar = _load_solar()
SolarPosition = _solar.SolarPosition
solar_position = _solar.solar_position
sun_above_horizon = _solar.sun_above_horizon

UTC = timezone.utc


def _pos(lat: float, lon: float, iso: str) -> SolarPosition:
    return solar_position(lat, lon, datetime.fromisoformat(iso).replace(tzinfo=UTC))


class SolarPositionTests(unittest.TestCase):
    def test_rejects_bad_coordinates(self) -> None:
        when = datetime(2020, 6, 21, 12, tzinfo=UTC)
        with self.assertRaisesRegex(ValueError, "latitude"):
            solar_position(91.0, 0.0, when)
        with self.assertRaisesRegex(ValueError, "longitude"):
            solar_position(0.0, 181.0, when)

    def test_naive_datetime_treated_as_utc(self) -> None:
        naive = datetime(2020, 6, 21, 12, 0, 0)
        aware = datetime(2020, 6, 21, 12, 0, 0, tzinfo=UTC)
        a = solar_position(51.4769, 0.0, naive)
        b = solar_position(51.4769, 0.0, aware)
        self.assertAlmostEqual(a.azimuth, b.azimuth, places=9)
        self.assertAlmostEqual(a.elevation, b.elevation, places=9)

    def test_greenwich_summer_solstice_noon(self) -> None:
        """~solar noon at lon 0: south, elevation ≈ 90 − lat + ε."""
        pos = _pos(51.4769, 0.0, "2020-06-21T12:00:00")
        self.assertGreater(pos.azimuth, 175.0)
        self.assertLess(pos.azimuth, 185.0)
        self.assertGreater(pos.elevation, 60.0)
        self.assertLess(pos.elevation, 64.0)
        self.assertTrue(sun_above_horizon(pos))

    def test_greenwich_winter_solstice_noon(self) -> None:
        pos = _pos(51.4769, 0.0, "2020-12-21T12:00:00")
        self.assertGreater(pos.azimuth, 175.0)
        self.assertLess(pos.azimuth, 185.0)
        self.assertGreater(pos.elevation, 13.0)
        self.assertLess(pos.elevation, 17.0)
        self.assertTrue(sun_above_horizon(pos))

    def test_summer_higher_than_winter_at_same_clock(self) -> None:
        summer = _pos(51.4769, 0.0, "2020-06-21T12:00:00")
        winter = _pos(51.4769, 0.0, "2020-12-21T12:00:00")
        self.assertGreater(summer.elevation, winter.elevation + 40.0)

    def test_greenwich_midnight_june_is_night(self) -> None:
        pos = _pos(51.4769, 0.0, "2020-06-21T00:00:00")
        self.assertLess(pos.elevation, 0.0)
        self.assertFalse(sun_above_horizon(pos))

    def test_azimuth_morning_east_afternoon_west(self) -> None:
        morning = _pos(40.0, -105.0, "2020-06-21T15:00:00")  # 09:00 MDT
        afternoon = _pos(40.0, -105.0, "2020-06-21T21:00:00")  # 15:00 MDT
        self.assertGreater(morning.azimuth, 70.0)
        self.assertLess(morning.azimuth, 120.0)
        self.assertGreater(afternoon.azimuth, 240.0)
        self.assertLess(afternoon.azimuth, 290.0)

    def test_nrel_spa_reference_point(self) -> None:
        """NREL SPA example (Reda & Andreas): 2003-10-17 19:30:30 UTC.

        Full SPA (with pressure/temp) gives zenith 50.1116°, azimuth 194.3402°.
        NOAA simplified should land within a few tenths of a degree.
        """
        pos = solar_position(
            39.742476,
            -105.1786,
            datetime(2003, 10, 17, 19, 30, 30, tzinfo=UTC),
        )
        self.assertAlmostEqual(pos.azimuth, 194.34, delta=0.3)
        self.assertAlmostEqual(pos.elevation, 39.89, delta=0.3)
        self.assertGreaterEqual(pos.azimuth, 0.0)
        self.assertLess(pos.azimuth, 360.0)
        self.assertAlmostEqual(pos.zenith, 90.0 - pos.elevation, places=9)

    def test_azimuth_wrapped_0_360(self) -> None:
        pos = _pos(40.0, -105.0, "2020-06-21T13:00:00")
        self.assertGreaterEqual(pos.azimuth, 0.0)
        self.assertLess(pos.azimuth, 360.0)
        self.assertTrue(math.isfinite(pos.elevation))
        self.assertTrue(math.isfinite(pos.declination))


if __name__ == "__main__":
    unittest.main()
