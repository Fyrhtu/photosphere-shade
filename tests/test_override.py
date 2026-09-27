"""Override pair (privacy/theater) + fixed-timestamp timing repro (Item 4).

All pure, HA-free: loads solar.py / viewpoint.py / planner.py the same way the
other test modules do (importlib, no HA fixtures).
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType

_PKG = Path(__file__).resolve().parents[1] / "custom_components" / "photosphere_shade"


def _load(name: str, filename: str, key: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(key, _PKG / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


_solar = _load("solar", "solar.py", "ps_solar")
_vp = _load("viewpoint", "viewpoint.py", "ps_viewpoint")
_pl = _load("planner", "planner.py", "ps_planner")

# House approximate site (report context): 41°N / 112°W, Mountain time (UTC-6).
LAT, LON = 41.0, -112.0
MDT = timezone(timedelta(hours=-6))
UTC = timezone.utc


def _plan_at(
    date: tuple[int, int, int],
    hour: int,
    facade: float,
    roofline: float,
    north_offset: float = 0.0,
):
    """Plan for a fixed NAIVE-local hour, converting to UTC for NOAA math."""
    local = datetime(date[0], date[1], date[2], hour, 0, 0, tzinfo=MDT)
    utc = local.astimezone(UTC)
    sp = _solar.solar_position(LAT, LON, utc, 1390)
    cfg = _vp.ViewpointConfig(
        facade_azimuth=facade,
        horizon_elevation=0.0,
        north_offset=north_offset,
        occlusion=(),
        horizon_curve=(),
        sun_blocked_elevation=roofline,
    )
    view = _vp.assess_viewpoint(sp.azimuth, sp.elevation, cfg)
    plan = _pl.plan_venetian(
        "auto",
        view.glare_risk,
        sp.elevation,
        _pl.VenetianSettings(),
        sun_blocked=view.sun_blocked,
    )
    return sp, view, plan


class MutualExclusionTests(unittest.TestCase):
    def test_turning_privacy_on_clears_theater(self) -> None:
        nxt = _pl.next_override_state({"privacy": False, "theater": True}, "privacy", True)
        self.assertTrue(nxt["privacy"])
        self.assertFalse(nxt["theater"])

    def test_turning_theater_on_clears_privacy(self) -> None:
        nxt = _pl.next_override_state({"privacy": True, "theater": False}, "theater", True)
        self.assertTrue(nxt["theater"])
        self.assertFalse(nxt["privacy"])

    def test_turning_off_keeps_other(self) -> None:
        nxt = _pl.next_override_state({"privacy": True, "theater": False}, "privacy", False)
        self.assertFalse(nxt["privacy"])
        self.assertFalse(nxt["theater"])

    def test_unknown_name_is_noop(self) -> None:
        nxt = _pl.next_override_state({"privacy": True, "theater": True}, "bogus", True)
        self.assertTrue(nxt["privacy"])
        self.assertTrue(nxt["theater"])

    def test_never_both_on(self) -> None:
        for initial in ({}, {"privacy": True}, {"theater": True}, {"privacy": True, "theater": True}):
            for name in ("privacy", "theater"):
                for value in (True, False):
                    nxt = _pl.next_override_state(initial, name, value)
                    self.assertFalse(nxt["privacy"] and nxt["theater"])


class SummerWestFacadeTimingReproTests(unittest.TestCase):
    """Item 4: 41°N west-facing config, 2026-06-21 (summer solstice), 09–20 local.

    Old (no roofline) behaviour kept the shade cut at a low tilt from ~15:00
    until well past sunset because glare_risk stayed on for the low, would-be
    blocked sun. With ``sun_blocked_elevation`` set, the late-afternoon low sun
    (roofline shadows the glass) forces wide open instead.
    """

    DAY = (2026, 6, 21)
    FACADE = 270.0
    ROOFLINE = 25.0  # eave cuts the beam once sun drops below ~25° elevation

    def _afternoon_would_be_sub_roofline(self) -> None:
        # Sanity: the late hours we rely on really are low sun.
        _, view, _ = _plan_at(self.DAY, 19, self.FACADE, self.ROOFLINE)
        self.assertAlmostEqual(view.incidence, 24.6, places=0)
        self.assertTrue(view.sun_blocked)

    def test_morning_is_wide_open_not_24(self) -> None:
        # Morning sun is behind the house: fully open (never a low stuck tilt).
        for hour in (9, 10, 12):
            _, _, plan = _plan_at(self.DAY, hour, self.FACADE, self.ROOFLINE)
            self.assertEqual(plan.recommended_tilt, 100.0, f"hour {hour}")

    def test_high_sun_still_cuts_on_the_glass(self) -> None:
        # Mid-afternoon the beam genuinely hits the west glass → glare-cut.
        _, view, plan = _plan_at(self.DAY, 15, self.FACADE, self.ROOFLINE)
        self.assertTrue(view.in_front)
        self.assertFalse(view.sun_blocked)
        self.assertTrue(view.glare_risk)
        self.assertLess(plan.recommended_tilt, 100.0)
        self.assertEqual(plan.reason, "auto_cut_beam")

    def test_sub_roofline_low_sun_opens(self) -> None:
        # 19:00 / 20:00 — el≈20°/10°, right in the reported ~24% band, but the
        # roofline shadows the glass → Item 1 forces wide open.
        for hour in (19, 20):
            _, view, plan = _plan_at(self.DAY, hour, self.FACADE, self.ROOFLINE)
            self.assertTrue(view.sun_blocked, f"hour {hour}")
            self.assertEqual(plan.recommended_tilt, 100.0, f"hour {hour}")
            self.assertEqual(plan.reason, "sun_blocked_open", f"hour {hour}")

    def test_without_roofline_it_stays_stuck_at_low_tilt(self) -> None:
        # Confirms the reported failure signature: without the knob the same
        # low sun keeps glare_risk on and commands a ~24% tilt at 19:00.
        _, view, plan = _plan_at(self.DAY, 19, self.FACADE, roofline=0.0)
        self.assertTrue(view.glare_risk)
        self.assertGreaterEqual(plan.recommended_tilt, 20.0)
        self.assertLess(plan.recommended_tilt, 30.0)
        self.assertEqual(plan.reason, "auto_cut_beam")

    def test_not_stuck_at_flat_tilt_all_day(self) -> None:
        # The correctly configured day must be a mix (open morning, cut high
        # sun, open low sun) — not a constant ~24% from 10 to 19.
        tilts = [
            _plan_at(self.DAY, h, self.FACADE, self.ROOFLINE)[2].recommended_tilt
            for h in range(9, 21)
        ]
        self.assertIn(100.0, tilts)
        self.assertLess(min(tilts), 90.0)  # some glare-cut happened
        self.assertGreater(max(tilts), 90.0)  # and some wide open
        self.assertGreater(len({round(t) for t in tilts}), 3)  # not flat

    def test_diagnostics_fields_are_present(self) -> None:
        # A wrong north_offset must be visible on the assessment for eyeballing:
        # site_azimuth = (true_az + offset) % 360 surfaces it immediately.
        sp, _, _ = _plan_at(self.DAY, 12, self.FACADE, self.ROOFLINE, north_offset=90.0)
        _, view, _ = _plan_at(self.DAY, 12, self.FACADE, self.ROOFLINE, north_offset=90.0)
        self.assertAlmostEqual(
            view.site_azimuth, (sp.azimuth + 90.0) % 360.0, places=5
        )
        # sun_blocked is a first-class field on the assessment.
        self.assertIsInstance(view.sun_blocked, bool)


if __name__ == "__main__":
    unittest.main()