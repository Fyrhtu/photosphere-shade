/* Photosphere Shade calibration panel + Lovelace card.
 * Click the ridgeline on a 360 or a cardinal phone photo; Save writes horizon_curve.
 */
(function () {
  const DOMAIN = "photosphere_shade";

  function css() {
    return `
      :host { display: block; }
      .wrap { padding: 16px; max-width: 1100px; margin: 0 auto; color: var(--primary-text-color); }
      h1 { font-size: 1.4rem; font-weight: 500; margin: 0 0 8px; }
      p.lead { opacity: 0.8; margin: 0 0 16px; }
      .row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
      select, button {
        font: inherit; padding: 8px 12px; border-radius: 8px;
        border: 1px solid var(--divider-color, #444);
        background: var(--card-background-color, #1c1c1c);
        color: var(--primary-text-color);
      }
      button.primary { background: var(--primary-color, #03a9f4); color: #fff; border: none; }
      button.warn { background: #8b2e2e; color: #fff; border: none; }
      button:disabled { opacity: 0.5; }
      input[type="file"] { display: none; }
      .stage {
        position: relative; background: #111; border-radius: 12px; overflow: hidden;
        min-height: 200px; cursor: crosshair;
      }
      .stage img { display: block; width: 100%; height: auto; user-select: none; }
      .mark {
        position: absolute; width: 12px; height: 12px; margin: -6px 0 0 -6px;
        border: 2px solid #ffd200; border-radius: 50%; box-shadow: 0 0 0 1px #000;
        pointer-events: none;
      }
      .hint { font-size: 0.9rem; opacity: 0.75; margin: 8px 0; }
      ul.samples { list-style: none; padding: 0; margin: 8px 0 0; }
      ul.samples li {
        display: flex; justify-content: space-between; gap: 8px;
        padding: 4px 0; border-bottom: 1px solid var(--divider-color, #333);
        font-variant-numeric: tabular-nums;
      }
      .status { margin-top: 8px; min-height: 1.2em; }
      .empty { padding: 48px 16px; text-align: center; opacity: 0.7; }
    `;
  }

  function viewpointEntries(hass) {
    const devices = Object.values(hass.devices || {});
    const out = [];
    for (const d of devices) {
      const ids = d.identifiers || [];
      const match = ids.some((pair) => pair && pair[0] === DOMAIN);
      if (!match) continue;
      const entryId = (d.config_entries && d.config_entries[0]) || d.primary_config_entry;
      if (!entryId) continue;
      out.push({ entryId, name: d.name_by_user || d.name || "Photosphere Shade" });
    }
    out.sort((a, b) => a.name.localeCompare(b.name));
    return out;
  }

  class PhotosphereShadeCalibrate extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._hass = null;
      this._entryId = null;
      this._source = null;
      this._cal = null;
      this._samples = [];
      this._objectUrl = null;
      this._imgNatural = { w: 1, h: 1 };
      this._status = "";
      this._dirty = false;
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first) this._boot();
    }

    setConfig(config) {
      this._config = config || {};
      if (this._config.entry_id) this._entryId = this._config.entry_id;
    }

    getCardSize() {
      return 10;
    }

    async _boot() {
      this._renderShell();
      const entries = viewpointEntries(this._hass);
      if (!this._entryId && entries.length) this._entryId = entries[0].entryId;
      if (this._entryId) await this._load();
      else this._renderShell();
    }

    async _load() {
      if (!this._hass || !this._entryId) return;
      this._status = "Loading…";
      this._renderShell();
      try {
        this._cal = await this._hass.callApi(
          "GET",
          `photosphere_shade/${this._entryId}/calibration`
        );
        this._samples = (this._cal.samples || []).map((s) => ({
          azimuth: s.azimuth,
          elevation: s.elevation,
        }));
        const sources = this._cal.sources || [];
        if (!this._source || !sources.some((s) => s.id === this._source)) {
          const available = sources.filter((s) => s.available);
          this._source = (available[0] || sources[0] || {}).id || "east";
        }
        this._dirty = false;
        this._status = sources.some((s) => s.available)
          ? "Click along the ridgeline. Save writes the horizon curve."
          : "Upload a phone photo (east toward the ridge is enough) or a 360.";
        await this._loadPhoto();
      } catch (err) {
        this._status = `Failed to load: ${err}`;
        this._renderShell();
      }
    }

    async _loadPhoto() {
      if (this._objectUrl) {
        URL.revokeObjectURL(this._objectUrl);
        this._objectUrl = null;
      }
      const src = (this._cal && this._cal.sources || []).find((s) => s.id === this._source);
      if (!this._source || !src || !src.available) {
        this._renderShell();
        return;
      }
      const url = this._hass.hassUrl(
        `/api/photosphere_shade/${this._entryId}/photo/${this._source}`
      );
      const resp = await fetch(url, {
        headers: { Authorization: `Bearer ${this._hass.auth.data.access_token}` },
      });
      if (!resp.ok) {
        this._status = `Image missing (${resp.status}). Check the path in Configure → Skyline images.`;
        this._renderShell();
        return;
      }
      const blob = await resp.blob();
      this._objectUrl = URL.createObjectURL(blob);
      this._renderShell();
    }

    _currentSource() {
      return (this._cal && this._cal.sources || []).find((s) => s.id === this._source);
    }

    _clickToSample(u, v) {
      const src = this._currentSource();
      if (!src) return null;
      if (src.kind === "equirect") {
        const az = ((u * 360) % 360 + 360) % 360;
        const el = Math.max(-90, Math.min(90, 90 - v * 180));
        return { azimuth: az, elevation: el, u, v };
      }
      const hFov = this._cal.photo_h_fov || 70;
      const vFov = this._cal.photo_v_fov || 53;
      const pitch = this._cal.photo_pitch || 0;
      const heading = src.heading == null ? 0 : src.heading;
      const x = (u - 0.5) * 2;
      const y = (0.5 - v) * 2;
      const az =
        (((heading +
          (Math.atan(x * Math.tan((hFov / 2) * Math.PI / 180)) * 180) / Math.PI) %
          360) +
          360) %
        360;
      const el = Math.max(
        -90,
        Math.min(
          90,
          pitch + (Math.atan(y * Math.tan((vFov / 2) * Math.PI / 180)) * 180) / Math.PI
        )
      );
      return { azimuth: az, elevation: el, u, v };
    }

    _sampleToUv(sample) {
      const src = this._currentSource();
      if (!src) return null;
      if (src.kind === "equirect") {
        return { u: (sample.azimuth % 360) / 360, v: (90 - sample.elevation) / 180 };
      }
      const hFov = this._cal.photo_h_fov || 70;
      const vFov = this._cal.photo_v_fov || 53;
      const pitch = this._cal.photo_pitch || 0;
      const heading = src.heading == null ? 0 : src.heading;
      let daz = ((sample.azimuth - heading + 540) % 360) - 180;
      const del = sample.elevation - pitch;
      const halfH = Math.tan((hFov / 2) * Math.PI / 180);
      const halfV = Math.tan((vFov / 2) * Math.PI / 180);
      const u = 0.5 + Math.tan((daz * Math.PI) / 180) / (2 * halfH);
      const v = 0.5 - Math.tan((del * Math.PI) / 180) / (2 * halfV);
      if (u < 0 || u > 1 || v < 0 || v > 1) return null;
      return { u, v };
    }

    _onClick(ev) {
      const img = this.shadowRoot.getElementById("shot");
      if (!img || !img.naturalWidth) return;
      const rect = img.getBoundingClientRect();
      const u = (ev.clientX - rect.left) / rect.width;
      const v = (ev.clientY - rect.top) / rect.height;
      if (u < 0 || u > 1 || v < 0 || v > 1) return;
      const sample = this._clickToSample(u, v);
      if (!sample) return;
      const replace = 4;
      this._samples = this._samples.filter((s) => {
        const d = Math.min(
          Math.abs(s.azimuth - sample.azimuth) % 360,
          360 - (Math.abs(s.azimuth - sample.azimuth) % 360)
        );
        return d > replace;
      });
      this._samples.push(sample);
      this._samples.sort((a, b) => a.azimuth - b.azimuth);
      this._dirty = true;
      this._status = `Marked ${sample.azimuth.toFixed(1)}° / ${sample.elevation.toFixed(1)}°`;
      this._renderShell();
    }

    _undo() {
      this._samples.pop();
      this._dirty = true;
      this._status = "Removed last mark";
      this._renderShell();
    }

    _clear() {
      this._samples = [];
      this._dirty = true;
      this._status = "Cleared local marks (Save to write)";
      this._renderShell();
    }

    _curveText() {
      return this._samples
        .map((s) => `${+s.azimuth.toFixed(2)}:${+s.elevation.toFixed(2)}`)
        .join(", ");
    }

    async _save() {
      this._status = "Saving…";
      this._renderShell();
      try {
        await this._hass.callService(DOMAIN, "set_horizon_curve", {
          config_entry_id: this._entryId,
          horizon_curve: this._curveText(),
        });
        this._dirty = false;
        this._status = this._samples.length
          ? `Saved ${this._samples.length} ridge sample(s).`
          : "Saved empty curve (flat fallback horizon).";
      } catch (err) {
        this._status = `Save failed: ${err}`;
      }
      this._renderShell();
    }

    async _onEntryChange(ev) {
      this._entryId = ev.target.value;
      this._source = null;
      await this._load();
    }

    async _onSourceChange(ev) {
      this._source = ev.target.value;
      this._status = "";
      await this._loadPhoto();
    }

    _pickFile() {
      const input = this.shadowRoot.getElementById("file");
      if (input) input.click();
    }

    async _onFile(ev) {
      const file = ev.target.files && ev.target.files[0];
      ev.target.value = "";
      if (!file || !this._entryId || !this._source) return;
      this._status = `Uploading ${file.name}…`;
      this._renderShell();
      try {
        const body = new FormData();
        body.append("file", file, file.name);
        const url = this._hass.hassUrl(
          `/api/photosphere_shade/${this._entryId}/photo/${this._source}`
        );
        const resp = await fetch(url, {
          method: "POST",
          headers: { Authorization: `Bearer ${this._hass.auth.data.access_token}` },
          body,
        });
        const text = await resp.text();
        if (!resp.ok) {
          throw new Error(text || `HTTP ${resp.status}`);
        }
        this._cal = JSON.parse(text);
        const label = (this._currentSource() && this._currentSource().label) || this._source;
        this._status = `Uploaded ${label}. Click the ridgeline.`;
        await this._loadPhoto();
      } catch (err) {
        this._status = `Upload failed: ${err}`;
        this._renderShell();
      }
    }

    _renderShell() {
      const entries = this._hass ? viewpointEntries(this._hass) : [];
      const sources = (this._cal && this._cal.sources) || [];
      const marks = this._samples
        .map((s) => {
          const uv = this._sampleToUv(s);
          if (!uv) return "";
          return `<div class="mark" style="left:${uv.u * 100}%;top:${uv.v * 100}%"></div>`;
        })
        .join("");
      const options = entries
        .map(
          (e) =>
            `<option value="${e.entryId}" ${e.entryId === this._entryId ? "selected" : ""}>${this._esc(e.name)}</option>`
        )
        .join("");
      const sourceOpts = sources
        .map((s) => {
          const heading = s.heading != null ? ` (${s.heading}°)` : "";
          const missing = s.available ? "" : " — no photo";
          return `<option value="${s.id}" ${s.id === this._source ? "selected" : ""}>${this._esc(s.label)}${heading}${missing}</option>`;
        })
        .join("");
      const list = this._samples
        .map(
          (s) =>
            `<li><span>${s.azimuth.toFixed(1)}° az</span><span>${s.elevation.toFixed(1)}° el</span></li>`
        )
        .join("");
      this.shadowRoot.innerHTML = `
        <style>${css()}</style>
        <div class="wrap">
          <h1>Calibrate skyline</h1>
          <p class="lead">Click the ridge, trees, or neighbor roofline. All capture paths write the same horizon curve the blinds already use.</p>
          <div class="row">
            <label>Viewpoint <select id="entry">${options || "<option>No viewpoint</option>"}</select></label>
            <label>Image <select id="source">${sourceOpts || "<option>None</option>"}</select></label>
            <input id="file" type="file" accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp" />
            <button id="upload" ${this._entryId && this._source ? "" : "disabled"}>Upload photo</button>
            <button class="primary" id="save" ${this._entryId ? "" : "disabled"}>Save curve</button>
            <button id="undo" ${this._samples.length ? "" : "disabled"}>Undo</button>
            <button class="warn" id="clear" ${this._samples.length ? "" : "disabled"}>Clear</button>
          </div>
          <div class="stage" id="stage">
            ${
              this._objectUrl
                ? `<img id="shot" alt="Skyline" src="${this._objectUrl}" />${marks}`
                : `<div class="empty"><p>No photo for this source yet.</p><button class="primary" id="upload-empty">Upload photo</button></div>`
            }
          </div>
          <p class="hint">${this._esc(this._status || "")}${this._dirty ? " • unsaved" : ""}</p>
          <ul class="samples">${list || "<li>No samples yet</li>"}</ul>
        </div>
      `;
      const entrySel = this.shadowRoot.getElementById("entry");
      const sourceSel = this.shadowRoot.getElementById("source");
      const img = this.shadowRoot.getElementById("shot");
      const save = this.shadowRoot.getElementById("save");
      const undo = this.shadowRoot.getElementById("undo");
      const clear = this.shadowRoot.getElementById("clear");
      const file = this.shadowRoot.getElementById("file");
      const upload = this.shadowRoot.getElementById("upload");
      const uploadEmpty = this.shadowRoot.getElementById("upload-empty");
      if (entrySel) entrySel.addEventListener("change", (e) => this._onEntryChange(e));
      if (sourceSel) sourceSel.addEventListener("change", (e) => this._onSourceChange(e));
      if (img) img.addEventListener("click", (e) => this._onClick(e));
      if (save) save.addEventListener("click", () => this._save());
      if (undo) undo.addEventListener("click", () => this._undo());
      if (clear) clear.addEventListener("click", () => this._clear());
      if (file) file.addEventListener("change", (e) => this._onFile(e));
      if (upload) upload.addEventListener("click", () => this._pickFile());
      if (uploadEmpty) uploadEmpty.addEventListener("click", () => this._pickFile());
    }

    _esc(s) {
      return String(s)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
    }
  }

  class PhotosphereShadePanel extends HTMLElement {
    constructor() {
      super();
      this._inner = new PhotosphereShadeCalibrate();
    }
    set hass(hass) {
      this._inner.hass = hass;
    }
    connectedCallback() {
      if (!this._inner.isConnected) this.appendChild(this._inner);
    }
  }

  if (!customElements.get("photosphere-shade-calibrate")) {
    customElements.define("photosphere-shade-calibrate", PhotosphereShadeCalibrate);
  }
  if (!customElements.get("photosphere-shade-panel")) {
    customElements.define("photosphere-shade-panel", PhotosphereShadePanel);
  }
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "photosphere-shade-calibrate",
    name: "Photosphere Shade Calibrate",
    description: "Click the ridgeline on a 360 or cardinal photo",
  });
})();
