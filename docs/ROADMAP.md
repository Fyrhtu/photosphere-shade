# Roadmap

Phased so early value does not wait on a full photosphere editor.

## Phase 0 — Prep

- [x] Project folder under `~/grok/photosphere-shade`  
- [x] Vision / architecture / roadmap docs  
- [x] HACS-oriented empty layout + stubs  
- [x] **Venetian / tilt-first** as primary cover strategy for v1  
- [x] Repo name: `photosphere-shade`  
- [x] Private git + GitHub remote  

**Exit:** docs agreed enough to scaffold real integration files.

## Phase 1 — HA skeleton (still thin)

- [x] `manifest.json`, `const.py`, config_flow (name only)  
- [x] Installable locally by copying to HA `custom_components/`  
- [x] `hacs.json` stub + version `0.0.1`  
- [x] Versioning scheme (`0.0.x` pre-release)  

**Exit:** HA shows “Photosphere Shade” as a (minimal) integration.

## Phase 2 — Solar sensors only

- [x] Use HA home lat/lon  
- [x] Coordinator computes solar azimuth & elevation (NOAA, 1 min)  
- [x] Sensors + `sun_above_horizon` + config-entry diagnostics  
- [x] Unit tests with fixed timestamps (NREL SPA reference + solstice fixtures)  

**Exit:** dashboard shows live sun angles without any images.

## Phase 3 — Viewpoint model + numeric calibration

- [x] Config entry: viewpoint name, facade azimuth, horizon elevation, north offset  
- [x] Optional occlusion as list of azimuth ranges (`120-160, 350-20`)  
- [x] Sensors: incidence angle, sun_in_open_sky, glare_risk  
- [x] No image UI yet — numbers only  
- [x] Options flow + migrate 0.0.2 entries  

**Exit:** believable glare boolean for a real window using hand-entered geometry.

## Phase 4 — Venetian cover control + modes

- [x] Link `cover` entities that support **tilt**  
- [x] Config: tilt invert, closed/open tilt endpoints, **center-open** (closed-down / open / closed-up), optional fixed position while auto  
- [x] `select` mode: closed / open / auto / manual (restored across restarts)  
- [x] **Venetian planner** with hysteresis + min dwell → `set_cover_tilt_position`  
- [x] Sensors: recommended_tilt (primary), recommended_position (secondary)  

**Exit:** one real venetian blind tracks auto tilt strategy without thrashing.

Semantic tilt: 0 = closed / block, 100 = open / view. Endpoints layout maps that onto HA 0–100 (invert if the motor is backwards). Center-open layout maps onto three HA stops (typical 0 closed-down, 50 flat, 100 closed-up); `block_side` chooses which closed end, including `sun` (up when low, down when high). Auto+glare cuts the beam using sun elevation (horizon punch → closed; high sun → more open). No glare → open view. Manual still *shows* the recommendation but does not write.

## Phase 5 — Photosphere assets (current)

- [x] Store equirectangular image path per viewpoint (`/config/photosphere_shade/…`)  
- [x] Persist path in config entry options  
- [x] Map sun to image UV / pixels (site az 0 = left edge, zenith = top)  
- [x] Debug `image` entity with a sun reticle (Pillow, already in HA)  

**Exit:** sun position projectable onto stored sphere server-side.

## Phase 6 — Annotation UI

- [x] Frontend: view photosphere **or DIY cardinal/pack shots**, mark the **ridgeline** (sidebar panel + optional Lovelace card)  
- [x] Digitize horizon curve (az→el) from those clicks; writes the same `horizon_curve`  
- [x] Write calibration back via `set_horizon_curve` / `mark_horizon`  
- [ ] Time scrubber: “show sun at 15:00”  
- [ ] Paint occlusion ranges on the image  

**Exit (partial):** user can calibrate without hand-editing degrees. Numeric `horizon_curve` still works. Occlusion painting and time scrubber remain.

## Phase 7 — Polish & multi-viewpoint

- [ ] Multiple viewpoints / rooms  
- [ ] Optional slat geometry refinements for venetian cut-off  
- [ ] Secondary strategy profile: roller / position-only (after venetian is solid)  
- [ ] Weather entity soft-factor (cloud cover)  
- [ ] Options: quiet hours, occupancy gate  
- [ ] README install for HACS custom repo  
- [ ] Release tagging for HACS  

**Exit:** comfortable daily driver for the author’s house (venetian-first).

## Phase 8 — Community / HACS store (optional)

- [ ] Screenshots, GIF of annotation  
- [ ] Default repository submission if desired  
- [ ] Issue templates, changelog  

## Suggested first coding spike (when leaving prep)

Smallest vertical slice:

1. Config entry with lat/lon defaults from HA.  
2. Two sensors: solar az, solar el.  
3. One binary sensor: elevation > 0.  

That proves packaging before any sphere math. Next thin slice after sensors: **recommended tilt** from elevation/incidence (even before photosphere), then wire one real venetian cover.

## Explicitly deferred ideas

- HVAC coupling  
- ML sky extraction  
- Phone companion for capture guidance  
- Automatic multi-sphere stitching  
- Supervisor add-on packaging  
