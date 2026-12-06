# Photosphere Shade

**Status: work in progress (v0.0.11).** This is a Home Assistant custom integration, not a finished 1.0 release. The control loop below is implemented and covered by unit tests. It started as a design outline and has grown into running code. It is not in the HACS default store, there are no release tags or screenshots, and several items in the roadmap are still open. Expect rough edges.

Free, local, venetian-blind control: sun position from GPS, plus a horizon you trace from a 360 photosphere or ordinary photos, decides how far to tilt the slats.

Built with help from Grok.

## What it does

Astronomical sunrise is often wrong for a real window. A ridge, trees, a neighbor, or the eave can keep the sun off the glass long after Home Assistant says the sun is up, or let a low beam punch in between obstructions.

Photosphere Shade asks, once a minute:

1. Where is the sun right now (azimuth and elevation) for this site?
2. Does that direction clear the horizon you calibrated, and is the beam in front of this facade?
3. If it is glaring, how closed should the slats be? If the beam cannot reach the glass, or it is night, what should the cover do instead?

The primary cover type is a **venetian / tilting blind**. Tilt is the main output. Cover position is written only in the cases described under configuration. Roller-only shades, weather, and occupancy are not implemented.

Images and the coordinates you enter stay on the Home Assistant machine. This integration does not upload them anywhere.

## How it works

```text
per-entry lat/lon/timezone (or HA home location)
        │
        ▼
NOAA solar azimuth & elevation          every 60 seconds
        │
        ▼
viewpoint: facade azimuth, north offset,
horizon curve (or a single horizon elevation),
occlusion azimuth ranges, roofline cutoff
        │
        ▼
glare?  sun blocked by roof/house?  night?
        │
        ▼
venetian planner → semantic tilt 0–100
        │
        ▼
optional cover write (tilt, and position when needed)
```

**Sun.** `solar.py` is an in-tree NOAA solar calculator. No `astral` or NREL SPA dependency. Elevation of the site (meters) comes from Home Assistant’s home elevation. Per-entry latitude, longitude, and timezone override the HA home values when set. An invalid timezone name falls back to the HA zone.

**Horizon.** You either type `azimuth:elevation` samples (`80:18, 90:28, 120:12`) or click the ridgeline on a photo. Clicks become the same `horizon_curve`. A 360 image is equirectangular: after north offset, site azimuth 0° is the left edge, zenith is the top, horizon is halfway down. A normal photo is treated as a pinhole frame around that photo’s heading (defaults 0° / 90° / 180° / 270° for north / east / south / west) with a configurable field of view and pitch. The sun is “in open sky” only when it is above the astronomical horizon, above the interpolated ridgeline, and outside any occlusion ranges you typed.

There is no automatic skyline detection. The service `redetect_horizon` only drops the cached debug image and refreshes the coordinator so the sun marker is drawn again. It does not trace a ridge from pixels. EXIF and Photo Sphere XMP headings are not read; you set north offset yourself.

**Glare.** Glare is on when the sun is in open sky, in front of the facade, between 2° and 75° elevation, and within 70° of straight-on to the glass. Incidence of 0° is the beam in the plane of the horizon aimed at the glass. Incidence of 90° or more means the sun is behind the facade.

**Roofline.** `sun_blocked_elevation` defaults to 0, which disables the roofline cutoff. Set it to the elevation where the eave puts this window in shadow. While the sun is up, the planner treats the glass as fully shaded when the sun is behind the house or in front but at or below that cutoff, and it opens the slats. After sunset, night close wins over that “open because the sun is behind the house” rule.

**Tilt.** Semantic tilt is 0 = closed (block the beam) and 100 = open (view). In auto, glare maps elevation linearly onto that range (0° elevation → closed, 90° → open). No glare and not night → open. This is not a slat-width / slat-gap cutoff angle. That geometry is still planned.

**Modes and overrides**, highest priority first:

| Priority | Signal | Effect |
|----------|--------|--------|
| 1 | Theater switch | Full close (semantic 0). Drops the blind if “drop when closed” is on. |
| 2 | Privacy switch | Caps semantic tilt at 20% open. Does not force a closed blind back open. |
| 3 | Night (elevation &lt; 0) | Full close. |
| 4 | Sun blocked (daytime) | Wide open. |
| 5 | Mode | closed / open / auto glare-cut, as above. |

Privacy and theater are mutually exclusive: turning one on turns the other off. **Manual** still computes a recommendation and shows it on the sensors, but it does not write the cover. The other modes do.

Writes are gated by hysteresis (default 8 percentage points) and a minimum dwell (default 5 minutes) so the motor is not commanded every minute. Toggling mode or an override bypasses that gate once.

**Cover command.** If the linked cover supports tilt position, the integration calls `cover.set_cover_tilt_position`. If it supports position but not tilt (Matter Blind Tilt reports the slat as position), it calls `cover.set_cover_position` with the same mapped value. A cover that supports both can also get a position write when the plan has one (closed mode with “drop when closed”, open mode with “raise when open”, or a fixed auto position).

Two slat layouts:

| Layout | Typical HA positions | Notes |
|--------|----------------------|--------|
| Endpoints | 0 closed, 100 open | Invert if your motor is backwards. |
| Center open | 0 closed-down, 50 flat, 100 closed-up | “Close toward” is down, up, or sun (up when the sun is low, down when it is high). Invert is ignored. |

## What is implemented

Version in `manifest.json` is **0.0.11**. Config entry version is **5**.

- Config flow: name, location, numeric viewpoint, optional cover. Options flow can edit location, viewpoint, cover, photo paths, and upload a 360 image (JPEG, PNG, or WebP, 15 MB max, about 2:1 for the options-flow upload).
- Sidebar panel **Photosphere Shade** (admin only): pick a direction or the 360, upload a photo, click the ridgeline, save. Files are stored under `/config/photosphere_shade/`.
- Services: `set_horizon_curve`, `mark_horizon`, `clear_horizon`, `redetect_horizon` (cache refresh only, see above).
- Platforms: sensor, binary sensor, select, image, switch.
- Diagnostics download includes the effective location, timezone, facade, horizon, occlusion, roofline cutoff, privacy/theater, and the cover mapping.
- Unit tests for solar position, viewpoint, planner, sphere mapping, capture clicks, and the privacy/theater pair. No Home Assistant test harness in this repo.

### Entities

Names are prefixed with the config entry. One entry is one viewpoint.

| Entity | Meaning |
|--------|---------|
| `sensor.*_solar_azimuth` | Degrees clockwise from true north |
| `sensor.*_solar_elevation` | Apparent degrees above the horizon |
| `sensor.*_incidence_angle` | Sun vs the outward facade normal |
| `sensor.*_recommended_tilt` | Semantic percent (0 closed, 100 open) |
| `sensor.*_recommended_position` | Cover position percent, or unknown if the plan has none |
| `sensor.*_sun_sphere_u` / `_v` | Sun on the 360 image, 0–1, when a photosphere path is set |
| `binary_sensor.*_sun_above_horizon` | Apparent elevation &gt; 0° |
| `binary_sensor.*_sun_in_open_sky` | Above the local ridgeline and not in an occlusion range |
| `binary_sensor.*_glare_risk` | Open sky, in front, inside the glare band |
| `binary_sensor.*_sun_blocked` | Behind the house, or under the roofline cutoff |
| `select.*_mode` | `closed` / `open` / `auto` / `manual` (restored after restart) |
| `switch.*_privacy` / `*_theater` | Overrides above (restored after restart) |
| `image.*_photosphere` | Debug still of the 360 with a sun marker, when a path is set and Pillow can read it |

## Installation

The repository layout is a HACS custom integration: `hacs.json` at the root and the component under `custom_components/photosphere_shade/`. It is **not** published in the HACS default store. There is no Supervisor add-on.

`hacs.json` declares Home Assistant **2024.1.0** or newer and HACS **1.34.0** or newer. A later change stopped using the removed `UnitOfAngle` constant so setup can succeed on Home Assistant 2026.8. That is a code fix, not a full compatibility matrix.

### HACS custom repository

1. In HACS, open **Integrations** → the menu → **Custom repositories**.
2. Add `https://github.com/Fyrhtu/photosphere-shade` with category **Integration**.
3. Download **Photosphere Shade** and restart Home Assistant.
4. **Settings → Devices & services → Add integration → Photosphere Shade.**

HACS can only fetch the repo if GitHub will serve it to HACS (a public repo, or a private repo with HACS GitHub credentials). This project does not change that for you.

### Manual copy

Copy `custom_components/photosphere_shade/` to `config/custom_components/photosphere_shade/` on the Home Assistant host, restart, then add the integration the same way.

## Configuration

Add the integration once per window. The name becomes the entry title and must be unique.

1. **Location.** Latitude, longitude, and IANA timezone. Defaults come from **Settings → System → General**. Stored on the config entry, not only read from HA at runtime.
2. **Viewpoint.** Facade azimuth (degrees, the direction the glass faces), fallback horizon elevation, north offset, occlusion ranges such as `120-160, 350-20`, an optional typed horizon curve, and roofline cutoff (`sun_blocked_elevation`, 0 = off).
3. **Cover (optional).** Leave the cover blank for sensors only. Otherwise pick a `cover.*` and the slat layout, endpoints or center-open stops, invert (endpoints only), close-toward, hysteresis, minimum dwell, whether closed mode drops the blind, whether open mode raises it, and an optional fixed position while auto.

Then either type the horizon curve or open the **Photosphere Shade** sidebar and click the ridge. Cardinal headings and phone field of view live under **Configure → Skyline images**. A 360 path can also be set or uploaded under **Configure**.

Site elevation in meters is always Home Assistant’s configured elevation. There is no per-entry elevation field.

## Roadmap

Checked items are in the tree today. Unchecked items are not.

**Done**

- Installable integration, config flow, and options flow
- NOAA sun sensors and diagnostics
- Numeric viewpoint: facade, horizon, occlusion, incidence, glare
- Azimuth-dependent horizon curve
- Venetian planner, mode select, endpoint and center-open layouts, optional cover writes
- Night close, roofline “sun blocked → open”, privacy and theater switches
- Position writes for covers that expose slat angle as position (Matter Blind Tilt)
- Equirectangular sun projection and debug image
- Sidebar click-to-mark calibration for a 360 or cardinal photos, plus photo upload

**Not done**

- Time scrubber (“show the sun at 15:00”) and painting occlusion on the image (occlusion is typed text only)
- Slat width and gap, so the cutoff angle is geometric instead of a linear elevation map
- Roller / position-only shades as their own strategy
- Weather or cloud cover, quiet hours, occupancy
- Several windows as one device (today each window is its own config entry)
- Automatic horizon tracing, photo stitching, or a phone capture app
- Reading camera heading from EXIF or XMP (deliberately not done)
- HACS default-store submission, release tags, changelog, screenshots, issue templates
- Supervisor add-on packaging

Design notes that go further than the code live in [docs/VISION.md](docs/VISION.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DECISIONS.md](docs/DECISIONS.md), and [docs/ROADMAP.md](docs/ROADMAP.md). Where those docs and this README disagree, this README follows the code at v0.0.11. Some decision-log entries still describe an earlier phase (for example, “no annotation UI yet”).

## Tests

Pure Python tests, no Home Assistant runtime:

```bash
python3 -m unittest discover -s tests -v
```

`requirements-dev.txt` lists `pytest>=8` if you prefer pytest. There is no CI workflow in the repo.

## Contributing

Issues and pull requests are welcome on GitHub: [Fyrhtu/photosphere-shade](https://github.com/Fyrhtu/photosphere-shade). Please keep sun, viewpoint, and planner math free of Home Assistant imports so the unit tests can load those modules directly, and add or update a test when you change that math.

There is no code of conduct file and no issue template yet.

## License

MIT. See [LICENSE](LICENSE). Copyright (c) 2026 Photosphere Shade contributors.
