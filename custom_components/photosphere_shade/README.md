# `photosphere_shade` integration package

Home Assistant custom component domain for Photosphere Shade.

## Current (0.0.3)

- Config flow: name + numeric viewpoint (facade azimuth, horizon, north offset, occlusion ranges)
- Platforms: `sensor` (azimuth, elevation, incidence), `binary_sensor` (horizon, open sky, glare)
- Solar math: NOAA in `solar.py`; viewpoint math in `viewpoint.py`

## Install (dev)

Copy or symlink this folder into HA:

```text
config/custom_components/photosphere_shade/
```

Restart HA → Settings → Devices & services → Add integration → **Photosphere Shade**.

Or install the GitHub repo via HACS as a custom **Integration** repository (private repo needs HACS + GitHub access as appropriate).

See repo root [README](../../README.md) and [docs/ROADMAP.md](../../docs/ROADMAP.md).
