# Decision log (lightweight)

Record choices as we lock them. Newest first.

## 2026-09-26 — HA-green field fix bundle (coder)

### D25: Timing bug is config, not planner; diagnostics expose it

**Decision:** The "shut ~24% ~10AM–7PM / open too late" report was reproduced
on the *pure* units (41.0 N / −112.0 E, 2026-06-21, west-facing facade). No
correct config produces a flat ~24% all day — the correct west-facade plan is
open all morning (sun behind the house), glare-cut only when the high beam
actually hits the glass (~15:00–17:00), and should open again once the low
sun drops below the roofline. Two config faults reproduce the field symptoms:
a wrong `north_offset`/~facade makes `glare_risk` stay on most of the day, and
with no roofline concept a sub-roofline low sun (~7° elevation, incidence ~9°)
keeps `glare_risk` on and the tilt near-shut until sunset. Fix: Item-1
roofline (`sun_blocked_elevation`) + a full diagnostics self-check. The solar
sensor attributes and the diagnostics download now report effective lat, lon,
**timezone** (per-entry conf-v5 wins over HA-global; invalid IANA names fall
back to the HA zone with a warning), facade_azimuth, north_offset,
horizon_elevation, horizon_curve, occlusion_ranges, sun_blocked_elevation,
sun_blocked, privacy/theater, and the full cover mapping (tilt_layout,
tilt_invert, tilt_closed, tilt_open, tilt_closed_up, block_side). The NOAA
solar math is untouched.

### D24: Photosphere direction — keep user `north_offset`, do not read XMP

**Decision:** We do **not** auto-read Google Photo Sphere XMP
`GPano/PoseHeadingDegrees` or EXIF `GPSImgDirection`. Site azimuth 0° stays at
column 0 (left edge) per D16, and the user supplies `north_offset` to align
the capture's north to that column.

**Why:** (1) The annotations genuinely disagree about what the heading points
at (camera forward vs. the left edge) — Google Photo Sphere historically
freezes orientation and the spec is ambiguous; (2) reading EXIF/XMP would add
an image-dependency to a deliberately HA-deployable, pure-math integration;
(3) there is already a calibration surface (numeric `north_offset` + the
reticle debug image + `sun_on_sphere_u/v`). We document the assumption in the
UI (`photosphere_path` help: "Site north is the left edge") and the
`uv_to_az_el(sun_to_uv(az, el)) == (az, el)` round-trip is now locked by tests
for 0°/360° wrap, zenith, nadir, and horizon.

### D23: Privacy / theater clamps

**Decision:** `privacy` clamps **semantic recommended_tilt to ≤ 20% open**
(`PRIVACY_MAX_OPEN = 20.0`), applied as `min(plan_tilt, 20)` so a sun-forced
close is never pushed back open. `theater` forces semantic 0 (full close) and
drops (position 0) when `drop_when_closed`. Both only *write* when the mode
would write (never in `manual`). Both bypass the min-dwell gate once (the
coordinator sets `_force_write` on toggle, mirroring the mode select).

### D22: Switch entities + precedence

**Decision:** One `switch::privacy` and one `switch::theater` per config
entry, restored across restarts via `RestoreEntity`. They are **mutually
exclusive** (turning one on clears the other — enforced inside the coordinator
with the pure `next_override_state` helper). Precedence (highest wins):

1. `theater`   → full close (reason `override_theater`)
2. `privacy`   → clamp to ≤20% open (reason `override_privacy`)
3. night (sun elevation < 0) → full close (reason `auto_night_close`)
4. `sun_blocked` → wide open (reason `sun_blocked_open`) — **daytime only**
5. normal mode logic (closed / open / auto glare-cut)

Explicit user overrides (1–2) win over night close and Item-1's blocked→open.
Night close beats `sun_blocked`: after sunset the sun is "behind the house"
so D21 would otherwise force the slats open. `manual` mode still never writes.

Matter Blind Tilt (and any position-only cover: `supported_features` has
`SET_POSITION` but not `SET_TILT_POSITION`) is commanded with
`cover.set_cover_position` using `ha_tilt`. Tilt-only BLE covers keep
`set_cover_tilt_position`.

### D21: Roofline / sun-blocked closed→open

**Decision:** Add `sun_blocked_elevation` (degrees, default **0 = disabled**)
to the viewpoint config. When the sun is **in front** of the facade
(incidence < 90°) **and at or below** this elevation, the roofline/eave puts
the glass in shadow, so the beam cannot reach it. That condition, plus sun
**behind** the house (incidence ≥ 90°), sets a new `ViewpointAssessment.sun_blocked`
flag and a `binary_sensor.*_sun_blocked`. In `auto`/`manual` the planner then
forces **wide open** (semantic 100, reason `sun_blocked_open` /
`manual_would_open`), overriding any glare-cut that would otherwise keep it
shut. Explicit `closed` mode still closes. The choice is the *minimal honest
representation*: a single roofline cutoff per window beats a full curve — the
existing `horizon_curve`/occlusion already handle azimuth-dependent skyline,
and the roofline is the one missing above-window obstruction.

**Why:** A sub-roofline low sun (on the glass's own azimuth path) is
geometrically incapable of shining through the window, yet fell in the glare
band (2–75° el, incidence ≤ 70°) and kept the shade cut to ~24% into the
evening. Default off (0) means no behaviour change until the homeowner
measures the actual eave elevation (marked "confirm on site").

## 2026-08-22 — Phase 6 click-to-mark skyline

### D20: One curve, three capture UIs

**Decision:** The calibration panel clicks write `horizon_curve` (`az:el` samples). A 360 uses equirect UV → az/el. A DIY phone shot uses pinhole FOV around the photo’s heading (cardinals default 0/90/180/270). No second sun model. Sidebar panel is the v1 editor; numeric curve remains for power users.

**Why:** Wasatch delayed sunrise is “the ridge is *that* high over *there*.” Four phone photos (or just east) are enough to digitize it. Stitching a 360 is optional, not required.

## 2026-08-21 — Center-open venetian motors

### D19: Three-stop tilt (closed-up / open / closed-down)

**Decision:** Planner still thinks in semantic 0 = closed / 100 = open. Cover mapping is a **layout**:

- `endpoints` (default) — `tilt_closed` and `tilt_open` are HA `tilt_position` ends; `tilt_invert` flips the result. Existing 0/100 installs unchanged.
- `center_open` — open is in the middle of the motor range. `tilt_closed` = closed-down, `tilt_open` = flat, `tilt_closed_up` = closed-up (typical 0 / 50 / 100). Invert is ignored. `block_side` is `down`, `up`, or `sun` (close up below 45° elevation, down at/above 45°).

**Why:** Many venetians (including the author’s) are not a two-end closed↔open slider. Forcing “open = 100” cannot represent flat-at-50. Auto still lerps from closed→open with elevation; `sun` picks which closed end so glare can drive toward 0 *or* 100.

## 2026-08-21 — Product: free HACS for “my skyline”

### D18: Mass product, three capture paths, one engine

**Decision:** Ship as a **free HACS integration** (MIT). Geometry is always: facade + **horizon curve** + optional occlusion. Capture methods:

1. Typed `az:el` samples (power users; unblocks east-bench today)  
2. Equirectangular photosphere (best heading/pitch)  
3. DIY pack: several phone photos from the window (cardinals or just “toward the ridge”), later traced in UI  

(3) is how most people will calibrate. (2) is not required. Do not grow a second sun model for DIY shots.

**Why:** The mass bug is “HA sun says up, my room is still dark / still glary.” Mountains, trees, and neighbors are the same bug. Author’s Wasatch bench is the acceptance test.

## 2026-08-21 — Skyline / DIY capture

### D17: Horizon is a curve vs azimuth, not one number

**Decision:** `sun_in_open_sky` compares solar elevation to an interpolated **ridgeline** (`horizon_curve` as `az:el` samples), falling back to a single `horizon_elevation`. Photosphere remains one capture path. **DIY cardinal (or N-shot) photos** are a later capture UI that *writes the same curve* — they are not a second geometry engine. A full 360 is unnecessary if only the eastern Wasatch matters.

**Why:** East-bench Ogden: astronomical sunrise is not local sunrise. A constant 0° horizon is wrong. Four phone photos are a fine way to *digitize* the ridge later; the data is the polyline.

## 2026-08-21 — Phase 5 photosphere mapping

### D16: Equirectangular, site-north at column 0

**Decision:** After `north_offset`, site azimuth 0° is the left edge of the image, clockwise to the right. Elevation +90° is the top row, −90° the bottom. User drops a JPEG/PNG under `/config` (typically `photosphere_shade/<name>.jpg`); no annotation UI yet — rotate with north offset if the capture heading is not north-at-left.

**Why:** Matches the existing numeric north_offset; Google Photo Sphere “forward at center” is a Phase 6 calibration job.

## 2026-08-21 — Phase 4 venetian planner

### D14: Semantic tilt 0 = closed, invert for backwards motors

**Decision:** Planner thinks in semantic percent (0 closed / 100 open). `tilt_invert` flips that onto HA `tilt_position`. Default hysteresis 8% and 300s dwell; mode changes bypass dwell.

**Why:** Cover integrations disagree on which end is 0. Chatter would kill motors.

### D15: Auto cut-beam maps elevation onto tilt

**Decision:** When `glare_risk` and mode is auto, semantic tilt goes from closed at 0° elevation to open at 90°. No glare → open. Position is optional (`auto_position`); closed mode drops (HA position 0) by default.

**Why:** Classic “cut the sun, keep the sky” without slat-geometry config yet.

## 2026-08-21 — Phase 3 numeric viewpoint

### D12: Vertical-window incidence, 0° = sun dead-on the glass

**Decision:** Incidence is the angle between the sun vector and the outward *horizontal* facade normal. Facade azimuth is the compass direction the window faces (180 = south-facing).

**Why:** Matches “is the beam punching into this aperture?” for venetian tilt later. Sun behind the house is incidence > 90° (open sky can still be true; glare is not).

### D13: Glare is open-sky + in front + not grazing

**Decision:** `glare_risk` is on when the sun is in open sky, in front of the facade (incidence < 90°), elevation 2–75°, and incidence ≤ 70°. Occlusion ranges and local horizon elevation can force it off. No photosphere.

**Why:** Hand-entered geometry is enough to drive a real window before image calibration exists.

## 2026-08-16 — Phase 2 solar sensors

### D10: NOAA solar math, no extra Python deps

**Decision:** Compute azimuth/elevation in-tree (`solar.py`) using the NOAA GML solar calculator. No `astral` / NREL SPA dependency. Coordinator reads HA home lat/lon every minute.

**Why:** Unit-testable without HA; accurate to a few arcminutes (verified against the NREL SPA 2003-10-17 fixture). Enough for glare/blinds. Apparent elevation includes NOAA refraction.

### D11: Horizon binary sensor is apparent elevation > 0

**Decision:** `binary_sensor.*_sun_above_horizon` is on iff apparent (refraction-corrected) elevation > 0°.

**Why:** Matches what you see at the horizon; Phase 3 glare/open-sky will add facade + occlusion on top.

## 2026-08-09 — Phase 1 skeleton

### D9: Version 0.0.1, config entry by name only

**Decision:** First code release is a loadable integration with a single-step config flow (display name). No platforms until Phase 2.

**Why:** Proves HACS/layout and config entry lifecycle with minimal surface area before solar math.

## 2026-08-09 — Venetian priority + private repo

### D7: Venetian / tilt-first for v1

**Decision:** Primary cover type is **venetian (tilting) blinds**. Planner optimizes **tilt** first; **position** is secondary (e.g. leave dropped and tilt, or user-fixed height). Roller/position-only profiles are explicitly later.

**Why:** User priority; tilt preserves view and daylight better than dropping a solid shade for glare.

### D8: Private GitHub repository

**Decision:** Version control under private GitHub repo `photosphere-shade` (account Fyrhtu). May go public later for HACS distribution.

**Why:** Early prep; publish when ready for HACS custom-repo / store.

## 2026-08-09 — Prep kickoff

### D1: Integration, not Supervisor add-on

**Decision:** Ship as a HACS **custom integration** (`custom_components/photosphere_shade`).

**Why:** Cover control, modes, and sensors belong in HA’s entity model. User wants HACS download. A Docker add-on would only make sense later for heavy offline CV, which is not required for v1.

### D2: Working name

**Decision:** Project `photosphere-shade`, domain `photosphere_shade`, friendly name “Photosphere Shade”.

**Why:** Descriptive; can rebrand before first public tag.

### D3: Control existing covers

**Decision:** Do not replace hardware integrations; call `cover.*` services.

**Why:** Maximum hardware coverage; matches how Adaptive Cover-style projects work.

### D4: Modes

**Decision:** Support `closed`, `open`, `auto`, `manual` as first-class mode select.

**Why:** Explicit user request; clear override semantics.

### D5: Images after math

**Decision:** Roadmap prioritizes solar sensors + numeric calibration before photosphere annotation UI.

**Why:** Reduces risk; proves control loop without frontend complexity.

### D6: Local-only images by default

**Decision:** No third-party upload of photospheres for core features.

**Why:** Privacy; HA-local storage is enough.
