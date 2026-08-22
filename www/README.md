# Photosphere files

The calibration panel JS lives in `custom_components/photosphere_shade/www/` (served by the integration). This folder is leftover notes.

On the Home Assistant machine, copy an equirectangular JPEG/PNG to:

```text
/config/photosphere_shade/kitchen.jpg
```

Then in the integration: **Configure → Photosphere image path** → `photosphere_shade/kitchen.jpg`.

Convention: site azimuth 0° (after north offset) is the **left edge**; zenith is the **top**; horizon is halfway down.
