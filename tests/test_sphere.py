"""Unit tests for equirectangular sun → UV mapping."""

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
        / "sphere.py"
    )
    spec = importlib.util.spec_from_file_location("photosphere_shade_sphere", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_sp = _load()


class SunToUvTests(unittest.TestCase):
    def test_north_horizon_left_edge(self) -> None:
        u, v = _sp.sun_to_uv(0.0, 0.0)
        self.assertAlmostEqual(u, 0.0)
        self.assertAlmostEqual(v, 0.5)

    def test_south_horizon_center(self) -> None:
        u, v = _sp.sun_to_uv(180.0, 0.0)
        self.assertAlmostEqual(u, 0.5)
        self.assertAlmostEqual(v, 0.5)

    def test_east_horizon(self) -> None:
        u, v = _sp.sun_to_uv(90.0, 0.0)
        self.assertAlmostEqual(u, 0.25)
        self.assertAlmostEqual(v, 0.5)

    def test_zenith_top(self) -> None:
        _, v = _sp.sun_to_uv(123.0, 90.0)
        self.assertAlmostEqual(v, 0.0)

    def test_nadir_bottom(self) -> None:
        _, v = _sp.sun_to_uv(10.0, -90.0)
        self.assertAlmostEqual(v, 1.0)

    def test_wrap_azimuth(self) -> None:
        u, _ = _sp.sun_to_uv(360.0, 0.0)
        self.assertAlmostEqual(u, 0.0)


class InverseUvTests(unittest.TestCase):
    def test_roundtrip_cardinals(self) -> None:
        for az, el in ((0.0, 0.0), (90.0, 0.0), (180.0, 30.0), (270.0, -10.0)):
            u, v = _sp.sun_to_uv(az, el)
            az2, el2 = _sp.uv_to_az_el(u, v)
            self.assertAlmostEqual(az2, az % 360.0, places=6)
            self.assertAlmostEqual(el2, el, places=6)

    def test_roundtrip_edge_cases(self) -> None:
        # 0°/360° wrap, zenith (v=0), nadir (v=1), horizon, near-wrap.
        for az, el in (
            (359.9, 45.0),
            (0.0, 90.0),
            (123.0, -90.0),
            (0.0, 0.0),
            (360.0, 0.0),
            (180.0, 89.999),
            (1.0, -89.999),
        ):
            u, v = _sp.sun_to_uv(az, el)
            az2, el2 = _sp.uv_to_az_el(u, v)
            self.assertAlmostEqual(az2, az % 360.0, places=5)
            self.assertAlmostEqual(el2, el, places=5)

    def test_known_vector_east_horizon(self) -> None:
        # Site azimuth 90°, elevation 0° → exactly u=0.25, v=0.5 on equirect.
        u, v = _sp.sun_to_uv(90.0, 0.0)
        self.assertAlmostEqual(u, 0.25, places=9)
        self.assertAlmostEqual(v, 0.5, places=9)

    def test_azimuth_preserved_at_zenith(self) -> None:
        # At zenith elevation is 90 (v=0) but the azimuth is still encoded in u.
        u, v = _sp.sun_to_uv(200.0, 90.0)
        self.assertAlmostEqual(v, 0.0)
        az, el = _sp.uv_to_az_el(u, v)
        self.assertAlmostEqual(az, 200.0, places=6)
        self.assertAlmostEqual(el, 90.0, places=6)

    def test_center_of_photo_is_heading(self) -> None:
        az, el = _sp.photo_uv_to_az_el(0.5, 0.5, 90.0, pitch=0.0)
        self.assertAlmostEqual(az, 90.0)
        self.assertAlmostEqual(el, 0.0)

    def test_right_edge_is_half_fov(self) -> None:
        az, el = _sp.photo_uv_to_az_el(1.0, 0.5, 90.0, h_fov=70.0, v_fov=50.0)
        self.assertAlmostEqual(az, 125.0, places=4)
        self.assertAlmostEqual(el, 0.0, places=4)

    def test_top_of_photo_is_positive_elevation(self) -> None:
        _, el = _sp.photo_uv_to_az_el(0.5, 0.0, 90.0, v_fov=50.0)
        self.assertAlmostEqual(el, 25.0, places=4)


class PixelTests(unittest.TestCase):
    def test_corners(self) -> None:
        self.assertEqual(_sp.uv_to_pixel(0.0, 0.0, 360, 180), (0, 0))
        self.assertEqual(_sp.uv_to_pixel(1.0, 1.0, 360, 180), (359, 179))

    def test_south_horizon_pixel(self) -> None:
        u, v = _sp.sun_to_uv(180.0, 0.0)
        x, y = _sp.uv_to_pixel(u, v, 360, 180)
        self.assertEqual(x, 180)
        self.assertEqual(y, 90)


if __name__ == "__main__":
    unittest.main()
