# `photosphere_shade` integration package

Home Assistant custom component domain for Photosphere Shade.

## Current (0.0.2)

- Config flow: create a named site entry
- Platforms: `sensor` (azimuth, elevation), `binary_sensor` (sun above horizon)
- Solar math: NOAA calculator in `solar.py`, HA home lat/lon, 1-minute coordinator

## Install (dev)

Copy or symlink this folder into HA:

```text
config/custom_components/photosphere_shade/
```

Restart HA → Settings → Devices & services → Add integration → **Photosphere Shade**.

Or install the GitHub repo via HACS as a custom **Integration** repository (private repo needs HACS + GitHub access as appropriate).

See repo root [README](../../README.md) and [docs/ROADMAP.md](../../docs/ROADMAP.md).
