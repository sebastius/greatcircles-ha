// Entities-card row with a native colour picker for a Great Circles colour
// (a text entity holding "#rrggbb").  Usage in an entities card:
//   - type: custom:greatcircles-color-row
//     entity: text.great_circles_lorenz_color_a
class GreatCirclesColorRow extends HTMLElement {
  setConfig(config) {
    if (!config.entity) throw new Error("entity is required");
    this._config = config;
    if (this._row) this._row.config = this._rowConfig();
  }

  _rowConfig() {
    return { icon: "mdi:palette", ...this._config };
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._row) this._build();
    this._row.hass = hass;
    const state = hass.states[this._config.entity];
    const value = state && /^#[0-9a-f]{6}$/i.test(state.state) ? state.state.toLowerCase() : null;
    this._input.disabled = value === null;
    // Don't fight the user while the picker is open.
    if (value && document.activeElement !== this._input && this._input.value !== value) {
      this._input.value = value;
    }
  }

  _build() {
    this._row = document.createElement("hui-generic-entity-row");
    this._row.config = this._rowConfig();
    this._input = document.createElement("input");
    this._input.type = "color";
    Object.assign(this._input.style, {
      width: "48px", height: "32px", padding: "0", border: "none",
      background: "none", cursor: "pointer",
    });
    // "change" fires once when the picker closes; "input" would flood the lamp.
    this._input.addEventListener("change", (ev) => {
      this._hass.callService("text", "set_value", {
        entity_id: this._config.entity,
        value: ev.target.value,
      });
    });
    this._input.addEventListener("click", (ev) => ev.stopPropagation());
    this._row.appendChild(this._input);
    this.appendChild(this._row);
  }
}

if (!customElements.get("greatcircles-color-row")) {
  customElements.define("greatcircles-color-row", GreatCirclesColorRow);
}
