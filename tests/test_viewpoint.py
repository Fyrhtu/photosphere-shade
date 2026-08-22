"""Unit tests for numeric viewpoint geometry."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType


def _load() -> ModuleType:
    path = (
        Path(__file__).resolve().parents[1]
        / "custom_components"
        / "photosphere_shade"
        / "viewpoint.py"
    )
    spec = importlib.util.spec_from_file_location("photosphere_shade_viewpoint", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_vp = _load()


def _cfg(**kwargs):
    return _vp.ViewpointConfig(
        facade_azimuth=kwargs.get("facade", 180.0),
        horizon_elevation=kwargs.get("horizon", 0.0),
        north_offset=kwargs.get("offset", 0.0),
        occlusion=kwargs.get("occlusion", ()),
        horizon_curve=kwargs.get("curve", ()),
    )


class OcclusionParseTests(unittest.TestCase):
    def test_empty(self) -> None:
        self.assertEqual(_vp.parse_occlusion_ranges(""), ())
        self.assertEqual(_vp.parse_occlusion_ranges("  "), ())

    def test_list(self) -> None:
        ranges = _vp.parse_occlusion_ranges("120-160, 200-220")
        self.assertEqual(len(ranges), 2)
        self.assertTrue(ranges[0].contains(140))
        self.assertFalse(ranges[0].contains(100))
        self.assertTrue(ranges[1].contains(200))
        self.assertTrue(ranges[1].contains(220))
        self.assertFalse(ranges[1].contains(221))

    def test_wrap(self) -> None:
        span = _vp.parse_occlusion_ranges("350-20")[0]
        self.assertTrue(span.contains(350))
        self.assertTrue(span.contains(0))
        self.assertTrue(span.contains(20))
        self.assertFalse(span.contains(21))
        self.assertFalse(span.contains(180))

    def test_bad(self) -> None:
        with self.assertRaises(ValueError):
            _vp.parse_occlusion_ranges("south")
        with self.assertRaises(ValueError):
            _vp.parse_occlusion_ranges("400-10")


class IncidenceTests(unittest.TestCase):
    def test_dead_on_horizon(self) -> None:
        # South-facing wall, sun due south on the horizon.
        i = _vp.incidence_angle_deg(180.0, 0.0, 180.0)
        self.assertAlmostEqual(i, 0.0, places=6)

    def test_dead_on_elevated(self) -> None:
        i = _vp.incidence_angle_deg(180.0, 45.0, 180.0)
        self.assertAlmostEqual(i, 45.0, places=6)

    def test_behind(self) -> None:
        i = _vp.incidence_angle_deg(0.0, 0.0, 180.0)
        self.assertAlmostEqual(i, 180.0, places=6)

    def test_in_plane(self) -> None:
        i = _vp.incidence_angle_deg(90.0, 0.0, 180.0)
        self.assertAlmostEqual(i, 90.0, places=6)

    def test_overhead(self) -> None:
        i = _vp.incidence_angle_deg(180.0, 90.0, 180.0)
        self.assertAlmostEqual(i, 90.0, places=5)


class AssessTests(unittest.TestCase):
    def test_open_sky_glare_south_window(self) -> None:
        a = _vp.assess_viewpoint(180.0, 30.0, _cfg(facade=180.0))
        self.assertTrue(a.in_front)
        self.assertTrue(a.sun_in_open_sky)
        self.assertTrue(a.glare_risk)
        self.assertAlmostEqual(a.incidence, 30.0, places=5)

    def test_behind_house_is_open_sky_not_glare(self) -> None:
        a = _vp.assess_viewpoint(0.0, 30.0, _cfg(facade=180.0))
        self.assertTrue(a.sun_in_open_sky)
        self.assertFalse(a.in_front)
        self.assertFalse(a.glare_risk)

    def test_mountain_horizon(self) -> None:
        a = _vp.assess_viewpoint(180.0, 8.0, _cfg(horizon=15.0))
        self.assertFalse(a.above_local_horizon)
        self.assertFalse(a.sun_in_open_sky)
        self.assertFalse(a.glare_risk)

    def test_occlusion_blocks_sky(self) -> None:
        occ = _vp.parse_occlusion_ranges("150-210")
        a = _vp.assess_viewpoint(180.0, 30.0, _cfg(occlusion=occ))
        self.assertTrue(a.occluded)
        self.assertFalse(a.sun_in_open_sky)
        self.assertFalse(a.glare_risk)

    def test_north_offset_rotates_site_frame(self) -> None:
        # True sun south; site frame rotated +30 → site az 210.
        a = _vp.assess_viewpoint(180.0, 10.0, _cfg(offset=30.0, facade=210.0))
        self.assertAlmostEqual(a.site_azimuth, 210.0, places=6)
        self.assertAlmostEqual(a.incidence, 10.0, places=5)
        self.assertTrue(a.glare_risk)

    def test_night(self) -> None:
        a = _vp.assess_viewpoint(180.0, -5.0, _cfg())
        self.assertFalse(a.sun_in_open_sky)
        self.assertFalse(a.glare_risk)

    def test_mapping_defaults(self) -> None:
        cfg = _vp.viewpoint_from_mapping({})
        self.assertEqual(cfg.facade_azimuth, 180.0)
        self.assertEqual(cfg.occlusion, ())
        self.assertEqual(cfg.horizon_curve, ())

    def test_wasatch_ridge_blocks_low_morning_sun(self) -> None:
        curve = _vp.parse_horizon_curve("80:18, 90:28, 110:22, 130:8")
        # Sun due east (90) at 10° — still behind the 28° ridge.
        a = _vp.assess_viewpoint(90.0, 10.0, _cfg(facade=90.0, curve=curve))
        self.assertGreater(a.local_horizon, 20.0)
        self.assertFalse(a.sun_in_open_sky)
        # Same azimuth, 35° elevation — over the ridge.
        b = _vp.assess_viewpoint(90.0, 35.0, _cfg(facade=90.0, curve=curve))
        self.assertTrue(b.sun_in_open_sky)


class HorizonCurveTests(unittest.TestCase):
    def test_empty_uses_default(self) -> None:
        self.assertEqual(_vp.horizon_at(90.0, (), 5.0), 5.0)

    def test_lerp(self) -> None:
        samples = _vp.parse_horizon_curve("90:10, 110:20")
        self.assertAlmostEqual(_vp.horizon_at(100.0, samples, 0.0), 15.0)

    def test_wrap(self) -> None:
        samples = _vp.parse_horizon_curve("350:10, 10:30")
        # 0° is halfway on the 20° wrap from 350→10.
        self.assertAlmostEqual(_vp.horizon_at(0.0, samples, 0.0), 20.0)

    def test_bad(self) -> None:
        with self.assertRaises(ValueError):
            _vp.parse_horizon_curve("east-high")

    def test_upsert_inserts_and_sorts(self) -> None:
        s = _vp.upsert_horizon_sample((), 90.0, 28.0)
        s = _vp.upsert_horizon_sample(s, 80.0, 18.0)
        self.assertEqual(s, ((80.0, 18.0), (90.0, 28.0)))

    def test_upsert_replaces_nearby(self) -> None:
        s = _vp.parse_horizon_curve("90:20")
        s = _vp.upsert_horizon_sample(s, 91.5, 25.0)
        self.assertEqual(len(s), 1)
        self.assertAlmostEqual(s[0][0], 91.5)
        self.assertAlmostEqual(s[0][1], 25.0)

    def test_remove_nearest(self) -> None:
        s = _vp.parse_horizon_curve("80:18, 90:28, 120:12")
        s = _vp.remove_horizon_sample(s, 91.0)
        self.assertEqual(len(s), 2)
        self.assertEqual(s[0][0], 80.0)
        self.assertEqual(s[1][0], 120.0)


if __name__ == "__main__":
    unittest.main()
