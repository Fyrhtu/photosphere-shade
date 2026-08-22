"""Unit tests for DIY / 360 click → az/el mapping."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType


def _load(name: str, filename: str) -> ModuleType:
    path = (
        Path(__file__).resolve().parents[1]
        / "custom_components"
        / "photosphere_shade"
        / filename
    )
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# capture.py imports sibling modules by package-relative name, so load as a package.
_PKG = "photosphere_shade_pkg"
_pkg_path = Path(__file__).resolve().parents[1] / "custom_components" / "photosphere_shade"
if _PKG not in sys.modules:
    pkg = ModuleType(_PKG)
    pkg.__path__ = [str(_pkg_path)]
    sys.modules[_PKG] = pkg

for _mod in ("const", "sphere", "photosphere", "capture"):
    _load(f"{_PKG}.{_mod}", f"{_mod}.py")

_cap = sys.modules[f"{_PKG}.capture"]
_ph = sys.modules[f"{_PKG}.photosphere"]


class ClickToAzElTests(unittest.TestCase):
    def test_equirect_south_horizon(self) -> None:
        data = {"photosphere_path": "x.jpg"}
        az, el = _cap.click_to_az_el(data, "photosphere", 0.5, 0.5)
        self.assertAlmostEqual(az, 180.0)
        self.assertAlmostEqual(el, 0.0)

    def test_east_photo_center(self) -> None:
        data = {"photo_east": "east.jpg", "photo_east_az": 90.0}
        az, el = _cap.click_to_az_el(data, "east", 0.5, 0.5)
        self.assertAlmostEqual(az, 90.0)
        self.assertAlmostEqual(el, 0.0)

    def test_list_sources_flags_available(self) -> None:
        srcs = {s.source_id: s for s in _cap.list_sources({"photo_east": "east.jpg"})}
        self.assertTrue(srcs["east"].available)
        self.assertFalse(srcs["north"].available)
        self.assertFalse(srcs["photosphere"].available)

    def test_source_option_key(self) -> None:
        self.assertEqual(_cap.source_option_key("east"), "photo_east")
        self.assertEqual(_cap.source_option_key("photosphere"), "photosphere_path")
        with self.assertRaises(ValueError):
            _cap.source_option_key("up")

    def test_entry_slug(self) -> None:
        self.assertEqual(_cap.entry_slug("Kitchen south"), "kitchen_south")
        self.assertEqual(_cap.entry_slug(""), "viewpoint")


class ImageSniffTests(unittest.TestCase):
    def test_jpeg(self) -> None:
        self.assertEqual(_ph.sniff_image_suffix(b"\xff\xd8\xff\xe0rest"), ".jpg")

    def test_png(self) -> None:
        self.assertEqual(
            _ph.sniff_image_suffix(b"\x89PNG\r\n\x1a\nrest"), ".png"
        )

    def test_webp(self) -> None:
        self.assertEqual(_ph.sniff_image_suffix(b"RIFF....WEBP...."), ".webp")

    def test_reject(self) -> None:
        with self.assertRaises(ValueError):
            _ph.sniff_image_suffix(b"not-an-image")


if __name__ == "__main__":
    unittest.main()
