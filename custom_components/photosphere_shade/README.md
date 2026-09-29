# `photosphere_shade` integration package

Home Assistant custom component domain for Photosphere Shade.

## Current (0.0.11)

- Config flow: name + numeric viewpoint + optional venetian cover + photosphere path
- Platforms: `sensor`, `binary_sensor`, `select`, `image`
- `sphere.py` maps site az/el → equirect UV; debug JPEG stamps the sun

## Install (dev)

Copy or symlink this folder into HA:

```text
config/custom_components/photosphere_shade/
```

Restart HA → Settings → Devices & services → Add integration → **Photosphere Shade**.

Or install the GitHub repo via HACS as a custom **Integration** repository (private repo needs HACS + GitHub access as appropriate).

See repo root [README](../../README.md) and [docs/ROADMAP.md](../../docs/ROADMAP.md).
