# Photosphere Shade

**Status:** Phase 3 (`0.0.3`) — live solar az/el plus numeric viewpoint: facade incidence, sun-in-open-sky, glare risk. No photospheres or cover control yet.

Home Assistant custom integration (HACS) that uses Google Camera **Photosphere** (360°) images of a real location, plus GPS, to estimate **solar incidence / glare risk**, then drive existing smart blinds/covers so they block direct sun while keeping as much daylight and view as possible.

**Primary cover type (v1):** **venetian / tilting blinds** — tilt is the main control axis; drop/position is secondary. Roller/shade-only profiles are deferred.

## What this is (and is not)

| Term people say | What we are building |
|-----------------|----------------------|
| “HA add-on” (casual) | **HACS custom integration** (+ optional Lovelace/panel UI later) |
| Supervisor **Add-on** (Docker on HA OS) | **Not planned** for v1 — no separate container required |

HACS installs this under `custom_components/photosphere_shade/`. Distribution: GitHub repo → HACS custom repository (Integration type) → later default/HACS store if desired.

## Problem

Sun position alone is not enough: trees, buildings, eaves, and terrain block or open lines of sight to the sun. Generic “tilt with elevation” automations ignore the **actual skyline** outside a window. Photospheres capture that skyline; with cardinal/horizon calibration and home GPS, we can ask:

> At this time, is the sun in an open sky sector for *this* viewpoint, and at what angle relative to the facade / blinds?

Then set cover **tilt** (and optionally position) under modes: **closed / open / auto / manual**. Venetian strategy: tilt slats to cut the beam while staying as open as possible for view and ambient light.

## High-level product shape

```text
Photosphere image(s)
        +
Cardinal + horizon marks (calibration)
        +
HA location (lat/lon) or per-site GPS
        │
        ▼
┌───────────────────┐     ┌────────────────────┐
│ Solar position    │────▶│ Sky sector / glare │
│ (az, el) @ time   │     │ hit-test on sphere │
└───────────────────┘     └─────────┬──────────┘
                                    │
                                    ▼
                          Venetian strategy
                          (primary: tilt; secondary: position)
                                    │
                                    ▼
                          Existing cover.* entities
                          + mode: closed|open|auto|manual
```

## Differentiator vs existing projects

Projects like [Adaptive Cover](https://github.com/basbruss/adaptive-cover) and sun-based blueprints optimize **blind geometry vs pure solar angles**. Photosphere Shade aims to add **site-specific occlusion** from real imagery (skyline / nearby structures), not only abstract facade math.

These approaches can complement each other later (photosphere “is sun visible?” × adaptive tilt math).

## Repo layout (intended)

```text
photosphere-shade/
├── README.md                 # this file
├── hacs.json                 # HACS metadata (stub)
├── LICENSE
├── .gitignore
├── docs/
│   ├── VISION.md             # goals, users, non-goals
│   ├── ARCHITECTURE.md       # components, data model, control loop
│   └── ROADMAP.md            # phased build plan
├── custom_components/
│   └── photosphere_shade/    # HA integration domain (empty for now)
└── www/                      # future frontend assets / panel / card
```

## Docs to read next

1. [docs/VISION.md](docs/VISION.md) — product intent  
2. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — system outline  
3. [docs/ROADMAP.md](docs/ROADMAP.md) — what we build first  

## Current entities (0.0.3)

| Entity | Meaning |
|--------|---------|
| `sensor.*_solar_azimuth` | Degrees clockwise from true north |
| `sensor.*_solar_elevation` | Apparent degrees above the horizon |
| `sensor.*_incidence_angle` | Sun vs outward facade normal (0° = dead-on the glass) |
| `binary_sensor.*_sun_above_horizon` | On when apparent elevation > 0° |
| `binary_sensor.*_sun_in_open_sky` | Above local horizon and not in an occlusion azimuth range |
| `binary_sensor.*_glare_risk` | Open sky, in front of the facade, direct-beam band |

Location comes from **Settings → System → General** (HA home lat/lon). Facade/horizon/occlusion are set in the config flow (and **Configure** afterward). Recalculated every minute.

**Incidence:** 0° = sun on the horizon punching straight at the glass. >90° = sun behind the house.

## Tests

```bash
PYTHONPATH=. python3 -m unittest tests.test_solar tests.test_viewpoint -v
```

## Explicitly not in this release

- Photosphere upload / annotation UI  
- Facade / occlusion / glare sensors (Phase 3)  
- Venetian cover control and modes (Phase 4)  

## Working name / domain

| Item | Value |
|------|--------|
| Project folder | `photosphere-shade` |
| HA domain | `photosphere_shade` |
| Friendly name | Photosphere Shade |

Names can change before first public release.

## License

MIT (see [LICENSE](LICENSE)) — typical for HA community integrations; revisit if needed before publish.
