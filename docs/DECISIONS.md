# Decision log (lightweight)

Record choices as we lock them. Newest first.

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
