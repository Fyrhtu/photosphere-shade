# Vision

## One-liner

Drive blinds from **this window’s real skyline** (ridge, trees, neighbor), not from a flat-earth sunrise table.

## Product

**Free** Home Assistant custom integration, MIT, distributed via **HACS** (custom repo first, store later). No account, no cloud, no paid tier. Images stay on the HA box.

The author’s east-bench Ogden house (Wasatch delays sunrise until mid-morning) is the **reference install**, not a one-off. Anyone whose local sunrise is not astronomical — mountains, trees, a three-story next door — is the same user.

## Primary user

Homeowner with:

- Home Assistant + HACS  
- Motorized **venetian / tilting** blinds as `cover.*` (tilt required; position optional)  
- A phone camera (360 photosphere *nice*, not required)  
- Desire for daylight + view, not “closed whenever the almanac says the sun is up”

## Jobs to be done

1. **Calibrate place** — one of: type a ridgeline (`az:el`), drop a 360 photosphere, or shoot a few window photos (cardinals / toward the obstruction) and mark the skyline. All three write the **same** horizon curve + facade.  
2. **Know the sun relative to reality** — given lat/lon/time, compute sun az/el and map it onto the calibrated sphere; decide if the sun is in open sky for that viewpoint.  
3. **Act on covers** — in **auto**, **tilt** linked venetian blinds to block direct incidence while maximizing view and ambient daylight; use position only when needed; honor **closed / open / manual** overrides.  
4. **Trust the system** — sensors and diagnostics so the user can see *why* blinds moved (sun in sector, below horizon, mode override, etc.).

## Success criteria (v1 aspirational)

- User can configure a viewpoint with GPS + calibration data (UI may still be rough).  
- Integration exposes clear sensors: sun az/el, “sun in open sky for viewpoint”, suggested cover target.  
- In **auto**, at least one linked **venetian** cover receives sensible **tilt** updates (and optional position) on a schedule or sun-change trigger.  
- Modes **closed / open / auto / manual** behave predictably and survive HA restarts.  
- Installable via HACS as a custom repository.  
- A non-photosphere user (phone snapshots or typed ridge) can get a believable “sun is actually up for *this* window.”

## Non-goals (for early versions)

| Non-goal | Why |
|----------|-----|
| Replacing the cover hardware integration | We **control** existing entities, not talk to motors ourselves |
| Perfect photometric accuracy / professional daylighting | “Good enough glare avoidance” beats lab precision |
| Cloud / weather ML from the photosphere image | Photosphere is geometry/skyline, not live weather; optional weather *sensors* later |
| Full multi-room 3D BIM of the house | Viewpoints + simple facade orientation first |
| Supervisor Docker add-on as the core product | Integration is the right HA surface for entities + UI hooks |
| Automatic photosphere capture from HA | User provides images from a phone |
| 360-only calibration | Photosphere is one path; DIY shots + numeric curve are first-class |
| Paid / cloud / accounts | HACS + MIT; local files |

## Product pillars

1. **Site-true** — decisions use *this* yard’s skyline, not a flat infinite horizon.  
2. **Daylight-first** — default bias: block **direct** beam, keep ambient and view.  
3. **Mode honesty** — auto never silently fights “manual” or “closed for movie night.”  
4. **HA-native** — config entries, entities, services, options; HACS distribution.  
5. **Incremental** — solar + sensors before fancy UI; manual calibration numbers before polished annotation canvas.

## Key user flows (target)

### A. First-time setup

1. Install via HACS → restart → Add Integration “Photosphere Shade”.  
2. Create a **Site** (or use HA home lat/lon).  
3. Add a **Viewpoint** (e.g. “Living room south window”).  
4. Upload photosphere; mark N/S/E/W and horizon (or enter calibration).  
5. Link one or more `cover.*` entities; set mode default to **auto**.  

### B. Daily auto operation

1. On interval / significant sun movement: recompute sun position.  
2. Hit-test sun against calibrated open-sky sectors (and later window aperture).  
3. If glare risk: set cover position/tilt to strategy targets.  
4. If sun blocked by exterior or below useful elevation: open (or hold) toward daylight.  
5. Respect mode overrides and optional quiet hours / occupancy later.

### C. Override

- **Closed** — force fully closed (or user-defined closed %).  
- **Open** — force fully open.  
- **Manual** — integration stops writing to covers; user (or other automations) own them.  
- **Auto** — resume strategy.

## Open product questions (decide later)

- One photosphere per **window** vs one outdoor sphere shared by multiple facades?  
- ~~Tilt-only blinds vs drop shades~~ → **Venetian / tilt-first is locked for v1**; roller/position-only later.  
- Should “glare” consider interior depth / seating position, or only exterior beam into aperture?  
- Multi-story / courtyard geometry — v2+?  
- Privacy: store images only on HA disk; never upload to third parties by default.

## Related ecosystem (not dependencies)

- **Adaptive Cover** — solar + blind geometry; possible future interoperability.  
- **Cover Control Automation (CCA)** blueprints — time/sun/weather rules; different layer.  
- HA core **Sun** integration — useful for coarse elevation; we still need precise az/el + sphere mapping.  
- Weather integrations — optional cloud cover factor later.
