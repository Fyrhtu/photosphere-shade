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

    def test_endpoints_custom_range(self) -> None:
        s = _pl.VenetianSettings(tilt_closed=10, tilt_open=90)
        self.assertAlmostEqual(_pl.semantic_to_ha(0, s), 10)
        self.assertAlmostEqual(_pl.semantic_to_ha(100, s), 90)
        self.assertAlmostEqual(_pl.semantic_to_ha(50, s), 50)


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


def _center(**kwargs: object) -> object:
    defaults = dict(
        tilt_layout=_pl.LAYOUT_CENTER_OPEN,
        tilt_closed=0.0,
        tilt_open=50.0,
        tilt_closed_up=100.0,
        block_side=_pl.BLOCK_DOWN,
    )
    defaults.update(kwargs)
    return _pl.VenetianSettings(**defaults)


class CenterOpenTests(unittest.TestCase):
    def test_open_is_flat(self) -> None:
        p = _pl.plan_venetian("open", True, 30.0, _center())
        self.assertEqual(p.recommended_tilt, 100)
        self.assertAlmostEqual(p.ha_tilt, 50.0)

    def test_closed_down(self) -> None:
        p = _pl.plan_venetian("closed", False, 10.0, _center())
        self.assertEqual(p.recommended_tilt, 0)
        self.assertAlmostEqual(p.ha_tilt, 0.0)
        self.assertEqual(p.block_side, _pl.BLOCK_DOWN)
        self.assertEqual(p.reason, "mode_closed_down")

    def test_closed_up(self) -> None:
        p = _pl.plan_venetian(
            "closed", False, 10.0, _center(block_side=_pl.BLOCK_UP)
        )
        self.assertEqual(p.recommended_tilt, 0)
        self.assertAlmostEqual(p.ha_tilt, 100.0)
        self.assertEqual(p.block_side, _pl.BLOCK_UP)
        self.assertEqual(p.reason, "mode_closed_up")

    def test_auto_no_glare_goes_flat(self) -> None:
        p = _pl.plan_venetian("auto", False, 30.0, _center())
        self.assertEqual(p.recommended_tilt, 100)
        self.assertAlmostEqual(p.ha_tilt, 50.0)
        self.assertEqual(p.reason, "auto_open_view")

    def test_glare_lerps_toward_closed_down(self) -> None:
        s = _center()
        # el=0 → semantic 0 → HA 0; el=90 → semantic 100 → HA 50; el=45 → 25
        p0 = _pl.plan_venetian("auto", True, 0.0, s)
        p45 = _pl.plan_venetian("auto", True, 45.0, s)
        p90 = _pl.plan_venetian("auto", True, 90.0, s)
        self.assertAlmostEqual(p0.ha_tilt, 0.0)
        self.assertAlmostEqual(p45.ha_tilt, 25.0)
        self.assertAlmostEqual(p90.ha_tilt, 50.0)
        self.assertEqual(p0.reason, "auto_cut_beam_down")

    def test_glare_lerps_toward_closed_up(self) -> None:
        s = _center(block_side=_pl.BLOCK_UP)
        p0 = _pl.plan_venetian("auto", True, 0.0, s)
        p45 = _pl.plan_venetian("auto", True, 45.0, s)
        p90 = _pl.plan_venetian("auto", True, 90.0, s)
        self.assertAlmostEqual(p0.ha_tilt, 100.0)
        self.assertAlmostEqual(p45.ha_tilt, 75.0)
        self.assertAlmostEqual(p90.ha_tilt, 50.0)
        self.assertEqual(p0.reason, "auto_cut_beam_up")

    def test_sun_picks_up_when_low(self) -> None:
        s = _center(block_side=_pl.BLOCK_SUN)
        p = _pl.plan_venetian("auto", True, 10.0, s)
        self.assertEqual(p.block_side, _pl.BLOCK_UP)
        self.assertGreater(p.ha_tilt, 50.0)
        self.assertEqual(p.reason, "auto_cut_beam_up")

    def test_sun_picks_down_when_high(self) -> None:
        s = _center(block_side=_pl.BLOCK_SUN)
        p = _pl.plan_venetian("auto", True, 80.0, s)
        self.assertEqual(p.block_side, _pl.BLOCK_DOWN)
        self.assertLess(p.ha_tilt, 50.0)
        self.assertEqual(p.reason, "auto_cut_beam_down")

    def test_invert_ignored(self) -> None:
        s = _center(tilt_invert=True)
        p = _pl.plan_venetian("open", False, 0.0, s)
        self.assertAlmostEqual(p.ha_tilt, 50.0)

    def test_settings_from_mapping(self) -> None:
        s = _pl.settings_from_mapping(
            {
                "tilt_layout": "center_open",
                "tilt_closed": 0,
                "tilt_open": 50,
                "tilt_closed_up": 100,
                "block_side": "sun",
            }
        )
        self.assertTrue(s.center_open)
        self.assertEqual(s.block_side, _pl.BLOCK_SUN)
        self.assertAlmostEqual(s.tilt_open, 50)


class NightClosePlanTests(unittest.TestCase):
    def test_auto_night_closes(self) -> None:
        p = _pl.plan_venetian("auto", False, -4.0, _S, sun_blocked=True)
        self.assertEqual(p.recommended_tilt, 0.0)
        self.assertEqual(p.recommended_position, 0.0)
        self.assertEqual(p.reason, "auto_night_close")
        self.assertTrue(p.writes)

    def test_night_beats_sun_blocked_open(self) -> None:
        p = _pl.plan_venetian("auto", True, -1.0, _S, sun_blocked=True)
        self.assertEqual(p.recommended_tilt, 0.0)
        self.assertEqual(p.reason, "auto_night_close")

    def test_daytime_blocked_still_opens(self) -> None:
        p = _pl.plan_venetian("auto", True, 10.0, _S, sun_blocked=True)
        self.assertEqual(p.recommended_tilt, 100.0)
        self.assertEqual(p.reason, "sun_blocked_open")

    def test_theater_still_wins_at_night(self) -> None:
        p = _pl.plan_venetian(
            "auto", False, -4.0, _S, sun_blocked=True, theater=True
        )
        self.assertEqual(p.recommended_tilt, 0.0)
        self.assertEqual(p.reason, "override_theater")

    def test_manual_night_recommends_close_no_write(self) -> None:
        p = _pl.plan_venetian("manual", False, -4.0, _S, sun_blocked=True)
        self.assertEqual(p.recommended_tilt, 0.0)
        self.assertFalse(p.writes)
        self.assertEqual(p.reason, "manual_would_night_close")


class SunBlockedPlanTests(unittest.TestCase):
    def test_blocked_overrides_glare_cut(self) -> None:
        # Sub-roofline sun in front still trips glare_risk, but the beam cannot
        # reach the glass → wide open instead of cut.
        p = _pl.plan_venetian("auto", True, 10.0, _S, sun_blocked=True)
        self.assertEqual(p.recommended_tilt, 100.0)
        self.assertEqual(p.reason, "sun_blocked_open")
        self.assertTrue(p.writes)

    def test_not_blocked_still_cuts(self) -> None:
        p = _pl.plan_venetian("auto", True, 10.0, _S, sun_blocked=False)
        self.assertAlmostEqual(p.recommended_tilt, 100 * (10 / 90))
        self.assertEqual(p.reason, "auto_cut_beam")

    def test_manual_blocked_recommends_open_no_write(self) -> None:
        p = _pl.plan_venetian("manual", True, 10.0, _S, sun_blocked=True)
        self.assertEqual(p.recommended_tilt, 100.0)
        self.assertFalse(p.writes)
        self.assertEqual(p.reason, "manual_would_open")

    def test_closed_mode_still_closes_when_blocked(self) -> None:
        p = _pl.plan_venetian("closed", True, 10.0, _S, sun_blocked=True)
        self.assertEqual(p.recommended_tilt, 0.0)
        self.assertEqual(p.reason, "mode_closed")
        self.assertTrue(p.writes)


class OverridePlanTests(unittest.TestCase):
    def test_theater_forces_closed(self) -> None:
        p = _pl.plan_venetian("auto", False, 60.0, _S, theater=True)
        self.assertEqual(p.recommended_tilt, 0.0)
        self.assertEqual(p.reason, "override_theater")
        self.assertTrue(p.writes)
        # Drops fully when drop_when_closed is set.
        self.assertEqual(p.recommended_position, 0.0)

    def test_theater_wins_over_blocked_open(self) -> None:
        p = _pl.plan_venetian("auto", True, 10.0, _S, sun_blocked=True, theater=True)
        self.assertEqual(p.recommended_tilt, 0.0)
        self.assertEqual(p.reason, "override_theater")

    def test_privacy_clamps_open_to_20(self) -> None:
        p = _pl.plan_venetian("auto", False, 60.0, _S, privacy=True)
        self.assertEqual(p.recommended_tilt, _pl.PRIVACY_MAX_OPEN)
        self.assertEqual(p.reason, "override_privacy")

    def test_privacy_clamps_glare_cut_too(self) -> None:
        # Sun would cut to 20 (el 18) but base open is 100 → clamp to 20.
        p = _pl.plan_venetian("auto", True, 30.0, _S, privacy=True)
        self.assertLessEqual(p.recommended_tilt, _pl.PRIVACY_MAX_OPEN)
        self.assertEqual(p.reason, "override_privacy")

    def test_privacy_wins_over_blocked_open(self) -> None:
        p = _pl.plan_venetian("auto", True, 10.0, _S, sun_blocked=True, privacy=True)
        self.assertLessEqual(p.recommended_tilt, _pl.PRIVACY_MAX_OPEN)
        self.assertEqual(p.reason, "override_privacy")

    def test_theater_beats_privacy(self) -> None:
        # Mutual exclusion guarantees they are never both on; if they were,
        # theater (full close) must win.
        p = _pl.plan_venetian("auto", False, 60.0, _S, privacy=True, theater=True)
        self.assertEqual(p.recommended_tilt, 0.0)
        self.assertEqual(p.reason, "override_theater")

    def test_both_off_restores_normal_plan(self) -> None:
        p = _pl.plan_venetian("auto", False, 60.0, _S)
        self.assertEqual(p.recommended_tilt, 100.0)
        self.assertEqual(p.reason, "auto_open_view")

    def test_manual_never_writes_overrides(self) -> None:
        p = _pl.plan_venetian("manual", False, 60.0, _S, theater=True)
        self.assertEqual(p.recommended_tilt, 0.0)
        self.assertFalse(p.writes)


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
