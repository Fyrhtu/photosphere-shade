# Architecture (outline)

Status: Phase 6 started — numeric viewpoint, venetian planner, 360 + DIY cardinal photos, click-to-mark ridgeline panel writing `horizon_curve`.

## Packaging decision

**HACS custom integration**, domain `photosphere_shade`.

| Piece | Role |
|-------|------|
| `custom_components/photosphere_shade/` | Core: config entry, coordinators, entities, services, solar + sphere math |
| `www/` or bundled frontend | Future: photosphere viewer + annotation (panel or Lovelace card) |
| Supervisor add-on | Out of scope for v1 |

Rationale: covers, modes, and sensors are first-class HA entities; HACS is the expected install path the user asked for.

## Conceptual model

```text
Home / Site
  lat, lon, elevation (optional)
  timezone (from HA)

  Viewpoint  (e.g. "Kitchen window")
    photosphere asset(s)
    calibration:
      - north azimuth in image space (or cardinal marks)
      - horizon elevation curve / pitch
      - optional: facade normal (wall azimuth)
      - optional: window FOV mask / open-sky mask
    linked covers[]
    strategy: **venetian** (v1 default) — tilt primary; aggressiveness, slat geometry notes
    mode: closed | open | auto | manual
```

### Cover type priority

| Priority | Type | v1 |
|----------|------|----|
| **1 (primary)** | **Venetian / tilting** | Yes — design and planner assume `set_cover_tilt_position` |
| 2 | Roller / position-only | Later profile |
| 3 | Multi-layer (sheer + blackout) | Later |

Linked covers should report tilt support when possible; integration may still set position (e.g. fully down with open slats) as a secondary lever.

### Entity sketch (v1-ish)

| Entity | Purpose |
|--------|---------|
| `select.*_mode` | closed / open / auto / manual |
| `sensor.*_solar_azimuth` | degrees |
| `sensor.*_solar_elevation` | degrees |
| `sensor.*_incidence_angle` | angle relative to facade normal or aperture (define precisely in impl) |
| `binary_sensor.*_sun_in_open_sky` | sun maps into unoccluded sector |
| `binary_sensor.*_glare_risk` | open sky + elevation/incidence thresholds |
| `sensor.*_recommended_tilt` | **primary** target (0–100 tilt or degrees — lock units in impl) |
| `sensor.*_recommended_position` | secondary (e.g. keep fully dropped while tilting) |
| `image` or media reference | last photosphere (optional) |

Control: integration **calls** existing cover services — primarily `cover.set_cover_tilt_position`; optionally `cover.set_cover_position`, open/close. It does not invent a new motor protocol.

## Data flow

```text
                    ┌────────────────────┐
  HA time + latlon  │ Solar engine       │
  ─────────────────▶│ az, el (and later  │
                    │ refraction opts)   │
                    └─────────┬──────────┘
                              │
  Calibration +               ▼
  photosphere metadata  ┌────────────────────┐
  ─────────────────────▶│ Sphere mapper      │
                        │ equirect → bearing │
                        │ hit-test open sky  │
                        └─────────┬──────────┘
                                  │
                                  ▼
                        ┌────────────────────┐
  Strategy profile      │ Cover planner      │
  + current mode        │ targets + actions  │
  ─────────────────────▶│                    │
                        └─────────┬──────────┘
                                  │
                    mode==auto    ▼
                        cover.set_* on linked entities
```

### Coordinator pattern (HA-typical)

One `DataUpdateCoordinator` (or per-viewpoint) on a short interval (e.g. 1–5 min) and/or when sun azimuth/elevation changes beyond a delta. Publishes computed state to sensors; planner applies cover commands only when mode is `auto` and targets change beyond hysteresis.

## Photosphere & calibration

### Image assumptions (v1)

- Equirectangular 360° projection (standard photosphere / Google Camera export).  
- Full sphere or at least full azimuth + useful elevation band.  
- Stored under HA config storage / media dir (local only).

### Calibration primitives

| Mark | Meaning |
|------|---------|
| Cardinal (N at minimum) | Rotates image longitude so 0° = true north (or known bearing) |
| Horizon | Separates sky vs ground; corrects pitch/roll of capture if possible |
| Optional facade normal | Compass direction the *window faces* (for incidence angle) |
| Optional FOV / mask | Which part of the sphere is “this aperture’s sky” vs irrelevant sides of the house |

**Incidence angle (working definition):** angle between sun vector and the inward/outward facade normal (or window plane normal). Exact convention to be locked when implementing sensors so “0° = sun normal to glass” is documented.

### From sun to pixel (sketch)

Given sun azimuth \(A_s\) and elevation \(E_s\), and calibration that maps image longitude/latitude to true az/el:

1. Convert \((A_s, E_s)\) → equirectangular \((u, v)\) or spherical sample.  
2. Test against open-sky mask (initially: “above horizon and not in user-painted occlusion”; later automated sky segmentation).  
3. If also constrained by window FOV mask, AND with that mask.  
4. Result → `sun_in_open_sky`, plus geometric incidence for tilt/position heuristics.

**Note:** Early MVP can skip image *processing* entirely and use **numeric calibration only** (north offset, horizon elevation, facade azimuth) with an optional simple “occlusion azimuth ranges” list entered by hand. Photosphere UI comes once the control loop is real.

## Cover strategy — venetian first (v1)

Goals when mode = **auto** (venetian / tilting blinds):

1. If sun not in open sky for viewpoint → prefer **open tilt** (slats horizontal / max view) and open position if used.  
2. If sun in open sky and incidence suggests glare → compute **slat tilt** that blocks the direct beam while leaving as much view/daylight as possible (classic “cut the sun, keep the sky” behavior).  
3. **Position** is secondary: typically leave blinds fully dropped (or at a fixed “in use” height) and only change tilt; optional later: raise fully when no sun risk all day.  
4. Hysteresis + min dwell time on **tilt** to avoid motor chatter.  
5. Optional later: cloud cover from weather entity reduces aggressiveness (more open tilt).  

**Closed / open modes (venetian):**

| Mode | Typical targets |
|------|-----------------|
| `closed` | Tilt fully closed (+ optional position fully down) |
| `open` | Tilt fully open / horizontal (+ optional position up or down per user pref) |
| `auto` | Planner tilt (and secondary position) |
| `manual` | No writes |

Profiles (later, after venetian is solid):

- `venetian` — **default / v1** — tilt primary, position secondary  
- `roller` — position only  
- `sheer_plus_blackout` — multi-cover scenes  

### Venetian planner inputs (sketch)

| Input | Use |
|-------|-----|
| Sun elevation + facade incidence | Geometric slat angle to shade |
| `sun_in_open_sky` | Whether to shade at all |
| Slat width / spacing (optional advanced) | More accurate cut-off angle; start with simpler incidence→tilt map |
| Cover tilt range, layout & invert | Endpoints: HA 0/100 closed↔open, optional invert. Center-open: HA 0 closed-down, 50 open, 100 closed-up; `block_side` picks which closed end |

## Modes

| Mode | Integration writes covers? | Behavior |
|------|----------------------------|----------|
| `closed` | Yes | Drive to configured closed target |
| `open` | Yes | Drive to configured open target |
| `auto` | Yes | Planner targets |
| `manual` | No | Observe only; sensors still update |

Optional: “manual until next sunrise” or timeout — not required for outline.

## Frontend (later)

1. **Config flow / options** — site, viewpoint, entity links, thresholds (YAML-free).  
2. **Annotation UI** — load image, place N/horizon, paint sky vs blocked (panel or custom card talking to integration websocket/HTTP).  
3. **Debug view** — sun reticle on photosphere for current time + scrubber for “what if at 3pm”.

Frontend is the highest UX cost; keep it behind a solid backend model.

## Dependencies (candidates, not chosen)

| Need | Options |
|------|---------|
| Solar position | pure math, `astral`, or HA’s own sun helpers where sufficient |
| Image I/O | stdlib + Pillow if masks needed |
| Frontend | vanilla lit/HA frontend patterns; no heavy cloud APIs |

Avoid requiring external internet services for core loop.

## Security & privacy

- Images stay on the HA instance by default.  
- No Google account integration required after the user already has the image file.  
- Validate uploads (type/size) when media APIs exist.

## Testing strategy (when coding starts)

- Unit tests for solar + sphere mapping with fixed lat/lon/time fixtures.  
- Golden cases: sun below horizon, sun behind building azimuth range, sun dead-on facade.  
- HA integration tests via pytest-homeassistant-custom-component (later).

## Repository / HACS layout (when filled in)

```text
custom_components/photosphere_shade/
  manifest.json      # domain, version, requirements, config_flow
  __init__.py
  const.py
  config_flow.py
  coordinator.py
  solar.py           # az/el
  sphere.py          # mapping + hit-test
  planner.py         # cover targets
  select.py          # mode
  sensor.py
  binary_sensor.py
  services.yaml
  strings.json
  translations/
hacs.json            # name, render_readme, homeassistant min version
```

## Risks & hard parts

| Risk | Mitigation |
|------|------------|
| Photosphere capture not level / bad north | Calibration UX + diagnostics reticle |
| Equirectangular distortion near poles | Don’t require zenith accuracy for blinds |
| Interior depth (glare on TV vs floor) | v1 = aperture/facade only; seating profiles later |
| Motor wear from frequent adjusts | Hysteresis, min interval, delta thresholds |
| Overlap with Adaptive Cover users | Document complement; optional “sensor-only” mode |
| “Add-on” vs “integration” confusion | README terminology table |

## Out of scope for architecture v0

- Live video glare detection  
- ML sky segmentation (nice later)  
- Multi-home / multi-tenant cloud  
- Energy optimization of HVAC via blinds (interesting, later)
