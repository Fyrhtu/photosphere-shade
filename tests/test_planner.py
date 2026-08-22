"""Unit tests for the venetian planner."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType


def _load() -> ModuleType:
    path = (
        Path(__file__).resolve().parents[1]
        / "custom_components"
        / "photosphere_shade"
        / "planner.py"
    )
    spec = importlib.util.spec_from_file_location("photosphere_shade_planner", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_pl = _load()
_S = _pl.VenetianSettings()
UTC = timezone.utc


class SemanticMapTests(unittest.TestCase):
    def test_no_invert(self) -> None:
        self.assertEqual(_pl.semantic_to_ha(0, False), 0)
        self.assertEqual(_pl.semantic_to_ha(100, False), 100)

    def test_invert(self) -> None:
        self.assertEqual(_pl.semantic_to_ha(0, True), 100)
        self.assertEqual(_pl.semantic_to_ha(100, True), 0)
        self.assertEqual(_pl.semantic_to_ha(25, True), 75)


class AutoCutTests(unittest.TestCase):
    def test_horizon_punch_closes(self) -> None:
        self.assertAlmostEqual(_pl.auto_cut_tilt(0.0, _S), 0.0)

    def test_high_sun_opens(self) -> None:
        self.assertAlmostEqual(_pl.auto_cut_tilt(90.0, _S), 100.0)

    def test_mid(self) -> None:
        self.assertAlmostEqual(_pl.auto_cut_tilt(45.0, _S), 50.0)


class PlanTests(unittest.TestCase):
    def test_closed_mode(self) -> None:
        p = _pl.plan_venetian("closed", True, 30.0, _S)
        self.assertEqual(p.recommended_tilt, 0)
        self.assertEqual(p.recommended_position, 0)
        self.assertTrue(p.writes)
        self.assertEqual(p.reason, "mode_closed")

    def test_open_mode_tilt_only(self) -> None:
        p = _pl.plan_venetian("open", True, 30.0, _S)
        self.assertEqual(p.recommended_tilt, 100)
        self.assertIsNone(p.recommended_position)
        self.assertTrue(p.writes)

    def test_manual_does_not_write_but_still_recommends(self) -> None:
        p = _pl.plan_venetian("manual", True, 45.0, _S)
        self.assertFalse(p.writes)
        self.assertAlmostEqual(p.recommended_tilt, 50.0)
        self.assertEqual(p.reason, "manual_would_cut")

    def test_auto_no_glare_opens(self) -> None:
        p = _pl.plan_venetian("auto", False, 30.0, _S)
        self.assertEqual(p.recommended_tilt, 100)
        self.assertEqual(p.reason, "auto_open_view")
        self.assertTrue(p.writes)

    def test_auto_glare_cuts(self) -> None:
        p = _pl.plan_venetian("auto", True, 30.0, _S)
        self.assertAlmostEqual(p.recommended_tilt, 100 * (30 / 90))
        self.assertEqual(p.reason, "auto_cut_beam")

    def test_invert_ha_tilt(self) -> None:
        s = _pl.VenetianSettings(tilt_invert=True)
        p = _pl.plan_venetian("closed", False, 0.0, s)
        self.assertEqual(p.recommended_tilt, 0)
        self.assertEqual(p.ha_tilt, 100)

    def test_auto_position(self) -> None:
        s = _pl.VenetianSettings(auto_position=15)
        p = _pl.plan_venetian("auto", False, 10.0, s)
        self.assertEqual(p.recommended_position, 15)


class HysteresisTests(unittest.TestCase):
    def test_first_write(self) -> None:
        now = datetime(2026, 6, 21, 12, tzinfo=UTC)
        self.assertTrue(
            _pl.should_command_tilt(50, None, None, now, _S)
        )

    def test_small_delta_skipped(self) -> None:
        now = datetime(2026, 6, 21, 12, tzinfo=UTC)
        self.assertFalse(
            _pl.should_command_tilt(52, 50, now - timedelta(minutes=10), now, _S)
        )

    def test_large_delta_after_dwell(self) -> None:
        now = datetime(2026, 6, 21, 12, tzinfo=UTC)
        self.assertTrue(
            _pl.should_command_tilt(
                70, 50, now - timedelta(minutes=10), now, _S
            )
        )

    def test_dwell_blocks(self) -> None:
        now = datetime(2026, 6, 21, 12, tzinfo=UTC)
        self.assertFalse(
            _pl.should_command_tilt(
                70, 50, now - timedelta(seconds=30), now, _S
            )
        )

    def test_force_bypasses(self) -> None:
        now = datetime(2026, 6, 21, 12, tzinfo=UTC)
        self.assertTrue(
            _pl.should_command_tilt(
                51, 50, now - timedelta(seconds=1), now, _S, force=True
            )
        )


if __name__ == "__main__":
    unittest.main()
