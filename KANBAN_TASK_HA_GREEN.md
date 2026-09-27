# KANBAN TASK — HA-green photosphere_shade update (coder)

Work on the existing git worktree at `/workspaces/photosphere-shade`
(remote `origin` = `https://github.com/Fyrhtu/photosphere-shade.git`,
branch `main`, currently synced with `origin/main` @ `bccbae0`).
Use `./.venv-test/bin/python -m pytest -q` (venv already created) — and if
that venv is missing/broken, recreate it in place (`python3 -m venv .venv-test`
then `./.venv-test/bin/pip install -q pytest`). Do NOT use the system
`python3` directly (no pytest there).

Domain `photosphere_shade`. Deployed live on HA Green (`homeassistant.local`,
oversee/pitboss only contact) as version **0.0.10** (old; this work supersedes
it). You do NOT need ssh ha to develop — local code + tests + git are enough.

## CRITICAL: preserve in-flight uncommitted work

There are uncommitted local changes in this worktree that are PART of the
codebase and must not be lost or reverted. They are a **config entry version 5
migration** that adds per-entry location keys (`latitude` / `longitude` /
`timezone`), an options-flow **site-location** step and **photosphere upload**
step (equirectangular 2:1 validation, JPEG/PNG/WebP, 15 MB cap,
`write_upload`), and a `redetect_horizon` service. Files touched:
`__init__.py`, `config_flow.py`, `const.py`, `coordinator.py`, `services.py`,
`services.yaml`, `strings.json`, `translations/en.json`.

Keep that feature set. First commit it as a clean baseline if not already
committed, e.g.:

```
git add -A && git commit -m "feat: per-entry location + photosphere upload + redetect (WIP baseline)"
```

Do not discard or force-clobber it. Build your new work ON TOP of it.

Home Assistant Green connectivity for the eventual deployment: address
`homeassistant.local`, blocked tools are `shell_command`/`command_line`/
`python_script`/`pyscript`/`hassio`/`rest_command`. Deploying to HA is a
SEPARATE step done by the home agent; you only make the code correct, testable,
and git-committed. Do NOT push to `origin` unless told.

## Context: how the integration works now

- Coordinator `custom_components/photosphere_shade/coordinator.py`: every
  minute computes `solar_position(lat, lon, when, elev_m)` (NOAA, in
  `solar.py`), builds a viewpoint assessment from `viewpoint.py`
  (`assess_viewpoint`: facade incidence, occlusion ranges, horizon curve /
  horizon elevation → `sun_in_open_sky` + `glare_risk`), then calls
  `plan_venetian` (in `planner.py`) which returns a `VenetianPlan`
  (semantic `recommended_tilt` 0–100 closed→open, `ha_tilt` mapped to the
  cover's tilt position, hysteresis + min-dwell gate). Planner only writes when
  mode is not `manual`.
- `select.py` = one mode select per entry (`closed` / `open` / `auto` /
  `manual`), restored across restarts.
- `entity.py` = base `PhotosphereShadeEntity` (unique_id =
  `f"{entry.entry_id}_{key}"`, one device per entry).
- `__init__.py` PLATFORMS = sensor, binary_sensor, select, image. Assistants
  import `select`/`sensor`/`binary_sensor` off the event loop.
- `sphere.py` + `photosphere.py`: equirectangular sun→UV→pixel mapping and
  debug image rendering.

## Shared cross-cutting rule (all items)

The sun-blocking/position logic must remain **pure, HA-free, unit-testable**
(like `planner.py`, `viewpoint.py`, `solar.py`, `sphere.py`) so existing tests
in `tests/` keep working and new tests are trivial. Keep the entity/platform
layer thin. Add tests alongside (tests currently use Python `unittest` +
`importlib` loading, no pytest-HA fixtures — keep that style; update
`requirements-dev.txt` if anything new is needed).

---

## ITEM 1 — Roofline-shadow / sun-lost-the-window → wide open

**Problem.** When direct sunlight genuinely stops reaching the window because
the **roofline / overhang / eave** (or, more generally, any obstruction above
the sill level on the window's own azimuth path) puts the glass fully in
shadow, the integration should stop the glare-cut tilt and switch to a
**nice, wide open** setting (recommended_tilt toward full open, e.g. 100
semantic). Today the planner keys only on `glare_risk` (sun in open sky AND
incidence ≤ 70° AND elevation in 2–75°) and `auto_cut_tilt` — so a low sun
that is *in open sky but geometrically behind/above the roofline so it never
hits the glass* can still command a closed/tilted state all afternoon.

**Do.**
- Read `viewpoint.py` and `planner.py` to integrate this cleanly with the
  existing occlusion/horizon model. Add a per-viewpoint config knob, e.g.
  `sun_blocked_elevation` (default sensible, e.g. off/0 meaning disabled) or a
  small `roofline` curve — pick the minimal honest representation and document
  the choice in `docs/DECISIONS.md` under a new D-number.
- The signal for "sun no longer reaching the window" is elevation (and/or
  site_azimuth) crossing a configured boundary where the roofline cuts it off
  for that window AND/OR incidence exceeding ~90° (sun behind the house). When
  the sun is blocked from the glass, force an **open** plan (semantic
  recommended_tilt = 100, reason like `sun_blocked_open`), overriding any
  glare-cut that would otherwise keep it closed — for both `auto` and
  `manual` (manual still *recommends*; it never writes, as today).
- Add `sun_blocked` to the `ViewpointAssessment` and surface it as a new
  `binary_sensor.*_sun_blocked` (name it consistently with `sun_in_open_sky`).
- Add a new sensor if a distinct numeric signal is meaningful; otherwise the
  binary_sensor + plan reason suffices.
- Unit tests: sun above cutoff + glare risk → OPEN (not cut); sun below →
  still cuts; ensure closed mode still fully closes; invert case.

## ITEM 2 — Verify photosphere directional (azimuth) data accuracy

**Problem.** The azimuth→image mapping is only as good as the photosphere's
directional metadata: what the image assumes about which edge is north and
what the capture heading/pitch was. Need confidence that the reticle landing
(`sensor.*_sun_on_sphere_u/v`, debug image) actually corresponds to the true
sun bearing at the site.

**Do — verify and, where weak, fix/document:**
- Audit `sphere.py` (`sun_to_uv`/`uv_to_az_el`: site az 0° = column 0, i.e.
  left edge = north; elevation linear in v), the `north_offset` handling in
  `viewpoint.py` (`site_az = (true_az + north_offset) % 360`), and the
  cardinal-photo `photo_uv_to_az_el` path. Confirm the math round-trips:
  `uv_to_az_el(sun_to_uv(az, el)) == (az, el)` and add/adjust tests
  (`tests/test_sphere.py`) proving round-trip for edge cases (0°/360° wrap,
  zenith, horizon).
- Investigate what directional tags real photosphere images (Google Photo
  Sphere XMP `GPano` / `CroppedAreaImageWidthPixels` + `PoseHeadingDegrees`,
  and any EXIF GPS `GPSImgDirection`) can supply, and **document in
  `docs/DECISIONS.md`** whether we read them or rely on the user's
  `north_offset`. Do NOT invent a new format. If there is a clear way to *read*
  an embedded `PoseHeadingDegrees`/`GPSImgDirection` to keep north_offset
  honest, implement it; otherwise state plainly that the user must supply
  north_offset and the UI should say so.
- Add `tests/test_sphere.py` round-trip + a known-vector case (e.g. site az
  90°, el 0° → exactly u=0.25, v=0.5 on equirect).
- Add any missing validation already underway: equirect must be 2:1
  (in-progress upload code does this — keep it).

## ITEM 3 — Privacy + Theater override switches (one pair per config entry)

**Problem / spec (user's own words, direct intent).** Build a **pair of switch
entities created whenever a hub (config entry / viewpoint) is added**:

- **`privacy`**: closes the shades to **at most ~20% open** no matter where
  sun angle says they *should* be.
- **`theater`**: fully closes the blinds, again no matter what sun angle says.
- The two **mutually disable one another** (turning one on turns the other
  off; they can never both be on).
- When **both are off**, restore the blinds to whatever the sun/time/weather
  logic computes (the normal planner target).

**Do.**
- New platform `switch.py` (register `Platform.SWITCH` in `__init__.py`
  PLATFORMS). One `switch::privacy` and one `switch::theater` per entry, via
  the existing `PhotosphereShadeEntity` base (unique_ids
  `f"{entry.entry_id}_{'privacy'|'theater'}"`). Restore across restarts
  (`RestoreEntity`, mirror `select.py`).
- Persist the two override states on the coordinator (e.g. `self.privacy` /
  `self.theater`, both default False) and enforce mutual exclusion inside the
  switch handlers (turning privacy on sets theater off, and vice-versa).
- In the coordinator/planner flow: when `theater` on → plan becomes **closed**
  (`mode_closed`-equivalent, write it, reason `override_theater`, bypass dwell
  once). When `privacy` on → plan clamped to **max ~20% open** (semantic
  recommended_tilt ≤ 20; document the exact clamp in DECISIONS), reason
  `override_privacy`. When both off → normal planner path (current behavior).
  Both overrides must win over Item-1's blocked→open only in the sense that
  explicit user overrides are honored, but Item-1 (real sun block, no user
  override) still opens — spell out precedence clearly in DECISIONS + code
  comment and pick the sane default (user override beats auto behavior).
- Ensure overrides are only *applied* when writing, same as the current
  mode-write gate (mode `manual` still never writes).
- Tests: `tests/test_override.py` (or extend planner tests) — theater→closed,
  privacy→clamped, mutual-exclusion in the switch layer, both-off→normal,
  manual-mode does not write.

## ITEM 4 — Diagnose & fix live timing/azimuth misbehavior (validate config)

**Problem (user's field report, most recent, high priority).** Shades stay
**open way too late**, and stay **shut at ~24% from roughly 10 AM until ~7 PM**
— behavior that should not occur. This points at wrong inputs feeding the
planner, not at the planner logic itself. Make it correct.

**Do — build a verification/self-check and fix any config bugs found.**
- Verify the solar inputs actually used on HA are correct and documented: the
  per-entry `latitude`/`longitude`/`timezone` (conf v5, in-flight) must win over
  HA-global, and `coordinator._async_update_data` must read them (it already
  merges `CONF_LATITUDE/LONGITUDE` — extend to use `CONF_TIMEZONE` too; today
  it passes UTC `dt_util.utcnow()` which is fine for NOAA math, but confirm
  the tz string is honored/validated and add an attribute exposing effective
  lat/lon/tz on the solar sensor so a user can eyeball it).
- Add a **diagnostics self-check**: a `diagnostics.py` (already exists — keep
  extending it) block or a clear sensor/attribute set that reports effective
  lat, lon, timezone, facade_azimuth, north_offset, horizon samples, occlusion
  ranges, cover mapping (tilt endpoints / invert / layout / block_side), so a
  wrong value like a bad `facade_azimuth` or `tilt_invert` is immediately
  obvious on the entity attributes.
- Reproduce the reported failure in a unit test with a fixed timestamp:
  e.g. a 41°N / west-facing-ish config across 10:00–19:00 local on a summer
  date, asserting that once real sun goes behind the facade/roofline the plan
  is open (Item-1) and that no stale glare keeps it at ~24% all day. Use the
  pure `solar.py`/`viewpoint.py`/`planner.py` units so it needs no HA.
- Fix any genuine logic bug you find (e.g. glare_keying on wrong azimuth,
  missing `in_front` / occlusion interplay keeping glare on all afternoon, or
  horizon fallback wrongly near 0 letting low sun count as glare). Add the
  guard so "sun behind the house / blocked" ⇒ open, matching reality.
- Keep the NOAA solar math untouched (it is already verified against NREL)
  unless you find a real defect; do not re-derive the epoch.

---

## Acceptance bar (must all pass before you mark done)

1. `./.venv-test/bin/python -m pytest -q` — existing + new tests all green
   (you added the switches / override / sun-blocked / sphere round-trip /
   timing-repro tests).
2. `git diff` shows your feature work committed on `main` ON TOP of the
   preserved in-flight baseline. Provide the commit SHAs.
3. No system `python3` invocation (no pytest there); document in the BUILDLOG any dependency added to `requirements-dev.txt`.
4. `docs/DECISIONS.md` gains new dated D-entries for: roofline/sun-blocked
   representation, switch entities + precedence, override clamps, and the
   photosphere directional-data finding (Item 2).

Write exact steps + results to **`BUILDLOG.md`** at the worktree root as you
go (commands you ran, test counts, commit SHAs, and the config values you
found/would set for this house at lat≈41.0 N / lon≈-112.0 if relevant — do NOT
invent; only report what you verify or mark clearly as "must be confirmed
on site"). Your final summary message is what the user reads — make it a
concrete list of code/test/commit changes and any config items needing George
to confirm on the live house.