# Photosphere files

Phase 6 will host a viewer here. **Phase 5** does not use this folder on the HA host.

On the Home Assistant machine, copy an equirectangular JPEG/PNG to:

```text
/config/photosphere_shade/kitchen.jpg
```

Then in the integration: **Configure → Photosphere image path** → `photosphere_shade/kitchen.jpg`.

Convention: site azimuth 0° (after north offset) is the **left edge**; zenith is the **top**; horizon is halfway down.
