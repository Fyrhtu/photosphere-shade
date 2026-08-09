# Decision log (lightweight)

Record choices as we lock them. Newest first.

## 2026-08-09 — Venetian priority + private repo

### D7: Venetian / tilt-first for v1

**Decision:** Primary cover type is **venetian (tilting) blinds**. Planner optimizes **tilt** first; **position** is secondary (e.g. leave dropped and tilt, or user-fixed height). Roller/position-only profiles are explicitly later.

**Why:** User priority; tilt preserves view and daylight better than dropping a solid shade for glare.

### D8: Private GitHub repository

**Decision:** Version control under private GitHub repo `photosphere-shade` (account Fyrhtu). May go public later for HACS distribution.

**Why:** Early prep; publish when ready for HACS custom-repo / store.

## 2026-08-09 — Prep kickoff

### D1: Integration, not Supervisor add-on

**Decision:** Ship as a HACS **custom integration** (`custom_components/photosphere_shade`).

**Why:** Cover control, modes, and sensors belong in HA’s entity model. User wants HACS download. A Docker add-on would only make sense later for heavy offline CV, which is not required for v1.

### D2: Working name

**Decision:** Project `photosphere-shade`, domain `photosphere_shade`, friendly name “Photosphere Shade”.

**Why:** Descriptive; can rebrand before first public tag.

### D3: Control existing covers

**Decision:** Do not replace hardware integrations; call `cover.*` services.

**Why:** Maximum hardware coverage; matches how Adaptive Cover-style projects work.

### D4: Modes

**Decision:** Support `closed`, `open`, `auto`, `manual` as first-class mode select.

**Why:** Explicit user request; clear override semantics.

### D5: Images after math

**Decision:** Roadmap prioritizes solar sensors + numeric calibration before photosphere annotation UI.

**Why:** Reduces risk; proves control loop without frontend complexity.

### D6: Local-only images by default

**Decision:** No third-party upload of photospheres for core features.

**Why:** Privacy; HA-local storage is enough.
