# Photosphere Shade

**Status:** Phase 5 (`0.0.8`) — photosphere mapping plus a **horizon curve** (ridgeline vs azimuth) so local sunrise can be later than astronomical. Venetian motors can be **endpoints** (closed↔open) or **center-open** (closed-down / open / closed-up). Annotation UI is still Phase 6.

Free HACS integration: blinds follow **this window’s real skyline** (ridge, trees, neighbor), not a flat-earth sunrise. Optional 360 photosphere or typed/DIY photos; MIT; images stay on the HA box.

**Primary cover type (v1):** **venetian / tilting blinds** — tilt is the main control axis; drop/position is secondary. Roller/shade-only profiles are deferred.

## What this is (and is not)

| Term people say | What we are building |
|-----------------|----------------------|
| “HA add-on” (casual) | **HACS custom integration** (+ optional Lovelace/panel UI later) |
| Supervisor **Add-on** (Docker on HA OS) | **Not planned** for v1 — no separate container required |

HACS installs this under `custom_components/photosphere_shade/`. Distribution: GitHub repo → HACS custom repository (Integration type) → later default/HACS store if desired.

## Problem

Sun position alone is not enough: trees, buildings, eaves, and terrain block or open lines of sight to the sun. Generic “tilt with elevation” automations ignore the **actual skyline** outside a window. A photosphere, a few phone shots, or typed ridge samples all feed the same curve. With that and home GPS, we can ask:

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

## Current entities (0.0.8)

| Entity | Meaning |
|--------|---------|
| `sensor.*_solar_azimuth` | Degrees clockwise from true north |
| `sensor.*_solar_elevation` | Apparent degrees above the horizon |
| `sensor.*_incidence_angle` | Sun vs outward facade normal (0° = dead-on the glass) |
| `binary_sensor.*_sun_above_horizon` | On when apparent elevation > 0° |
| `binary_sensor.*_sun_in_open_sky` | Above local horizon and not in an occlusion azimuth range |
| `binary_sensor.*_glare_risk` | Open sky, in front of the facade, direct-beam band |
| `sensor.*_recommended_tilt` | Semantic % (0 = closed, 100 = open) |
| `sensor.*_recommended_position` | HA cover position % if the planner wants one |
| `select.*_mode` | closed / open / auto / manual |
| `sensor.*_sun_sphere_u` / `_v` | Sun location on the photosphere (0–1) |
| `image.*_photosphere` | Debug still with a yellow sun marker |

Location comes from **Settings → System → General** (HA home lat/lon). Facade/horizon/occlusion are set in the config flow (and **Configure** afterward). Recalculated every minute.

**Incidence:** 0° = sun on the horizon punching straight at the glass. >90° = sun behind the house.

**Cover:** link a tilt-capable `cover.*` in the config flow (or Configure → Venetian cover). Two slat layouts:

| Layout | Typical HA `tilt_position` | When to use |
|--------|----------------------------|-------------|
| **Endpoints** | 0 closed, 100 open (or invert) | Motor has one closed end and one open end |
| **Center open** | 0 closed-down, 50 flat/open, 100 closed-up | Slats close both ways; open is in the middle |

On center-open, **Close toward** is down, up, or **sun** (close up when the sun is low, down when it is high). Invert is endpoints-only. Mode **auto** writes tilt when the sun’s plan moves more than 8% and at least 5 minutes have passed. **Manual** is observe-only.

**Photosphere:** copy an equirectangular JPEG to `/config/photosphere_shade/kitchen.jpg` on the HA host, then **Configure → Photosphere image path** → `photosphere_shade/kitchen.jpg`. Site north is the left edge; use **north offset** if the capture isn’t lined up. The image entity shows a yellow reticle at the sun.

**Horizon curve (east-bench / Wasatch):** a single horizon number is not enough when the ridge is high only in some directions. In calibration, `horizon_curve` is `az:el` samples, e.g. `80:18, 90:28, 120:12`. Sun is “up” only once it clears the interpolated ridgeline. Four cardinal photos later are just a way to *draw* that curve.

## Tests

```bash
PYTHONPATH=. python3 -m unittest tests.test_solar tests.test_viewpoint tests.test_planner tests.test_sphere -v
```

## Explicitly not in this release

- Photosphere upload / annotation UI  
- Slat-geometry (width/gap) refinements  
- Weather/cloud factor  

## Working name / domain

| Item | Value |
|------|--------|
| Project folder | `photosphere-shade` |
| HA domain | `photosphere_shade` |
| Friendly name | Photosphere Shade |

Names can change before first public release.

## License

MIT (see [LICENSE](LICENSE)) — typical for HA community integrations; revisit if needed before publish.
