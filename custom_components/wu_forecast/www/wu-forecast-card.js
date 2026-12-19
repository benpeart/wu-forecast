/*
 * Weather Underground forecast card
 * A scrolling day-by-day forecast strip: date, high | low, a large coloured icon, the
 * weather phrase, rain / snow amounts and sunrise / sunset.
 *
 * Data comes from the forecast sensor of the Weather Underground Forecast integration,
 * whose `days` attribute is always imperial (°F, inches). This card converts for display
 * using Home Assistant's configured unit system (hass.config.unit_system), so the units
 * follow whatever HA is set to.
 *
 * Card config:
 *   type: custom:wu-forecast-card
 *   entity: sensor.weather_underground_forecast   # your forecast sensor
 *   title: Optional heading
 */

const ICON_COLORS = {
  "weather-sunny": "#ffb300",
  "weather-sunny-alert": "#ff7043",
  "weather-cloudy": "#b0bec5",
  "weather-rainy": "#64b5f6",
  "weather-pouring": "#42a5f5",
  "weather-lightning-rainy": "#9575cd",
  "weather-snowy": "#b3e5fc",
  "weather-snowy-heavy": "#b3e5fc",
  "weather-snowy-rainy": "#81d4fa",
  "weather-hail": "#90caf9",
  "weather-fog": "#b0bec5",
  "weather-hazy": "#b0bec5",
  "weather-windy": "#b0bec5",
  "weather-tornado": "#ef5350",
  "weather-hurricane": "#ef5350",
  "snowflake-thermometer": "#4fc3f7",
  "weather-night": "#ffe082",
};

const RAIN_BLUE = "#42a5f5";
const DRY_GREY = "#9e9e9e";
const SNOW_BLUE = "#81d4fa";
const HI_RED = "#ef5350";
const LO_BLUE = "#42a5f5";

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

/** Display units from Home Assistant's configured unit system. */
function unitsOf(hass) {
  const u = (hass && hass.config && hass.config.unit_system) || {};
  return { temp: u.temperature || "\u00b0F", precip: u.accumulated_precipitation || "in" };
}

function convTemp(f, unit) {
  if (f === null || f === undefined) return null;
  if (unit === "\u00b0C") return Math.round(((f - 32) * 5) / 9);
  if (unit === "K") return Math.round(((f - 32) * 5) / 9 + 273.15);
  return Math.round(f);
}

/** Rain / liquid amount: forecast data is in inches. */
function convRain(inches, unit) {
  if (inches === null || inches === undefined) return { v: null, u: unit };
  if (unit === "mm") return { v: inches * 25.4, u: "mm" };
  if (unit === "cm") return { v: inches * 2.54, u: "cm" };
  return { v: inches, u: "in" };
}

/** Snowfall depth: inches, or centimetres wherever HA uses a metric precipitation unit. */
function convSnow(inches, unit) {
  if (inches === null || inches === undefined) return { v: null, u: unit === "in" ? "in" : "cm" };
  return unit === "in" ? { v: inches, u: "in" } : { v: inches * 2.54, u: "cm" };
}

function numberFormatter(hass, maxFraction) {
  const lang = (hass && hass.locale && hass.locale.language) || "en";
  return new Intl.NumberFormat(lang, { minimumFractionDigits: 0, maximumFractionDigits: maxFraction });
}

function dateParts(hass, isoDate) {
  const lang = (hass && hass.locale && hass.locale.language) || "en";
  const [y, m, d] = String(isoDate).split("-").map(Number);
  if (!y || !m || !d) return { weekday: esc(isoDate), md: "" };
  const dt = new Date(y, m - 1, d);
  return {
    weekday: new Intl.DateTimeFormat(lang, { weekday: "short" }).format(dt),
    md: new Intl.DateTimeFormat(lang, { month: "numeric", day: "numeric" }).format(dt),
  };
}

function timeLabel(hass, iso) {
  if (!iso) return "";
  const dt = new Date(iso);
  if (isNaN(dt)) return "";
  const lang = (hass && hass.locale && hass.locale.language) || "en";
  // HA's time_format setting: "12", "24", or "language" / "system" (use the locale's default).
  const tf = hass && hass.locale && hass.locale.time_format;
  const opts = { hour: "numeric", minute: "2-digit" };
  if (tf === "12") opts.hour12 = true;
  else if (tf === "24") opts.hour12 = false;
  return new Intl.DateTimeFormat(lang, opts).format(dt);
}

function iconBlock(mdi) {
  const name = String(mdi || "").replace(/^mdi:/, "");
  const big = (icon, color) =>
    `<ha-icon icon="mdi:${esc(icon)}" style="--mdc-icon-size:58px;color:${color}"></ha-icon>`;
  if (name === "weather-partly-cloudy" || name === "weather-night-partly-cloudy") {
    const back = name === "weather-partly-cloudy" ? ["weather-sunny", "#ffb300"] : ["weather-night", "#90caf9"];
    return (
      `<div class="combo">` +
      `<ha-icon class="back" icon="mdi:${back[0]}" style="--mdc-icon-size:44px;color:${back[1]}"></ha-icon>` +
      `<ha-icon class="front" icon="mdi:weather-cloudy" style="--mdc-icon-size:46px;color:#cfd8dc"></ha-icon>` +
      `</div>`
    );
  }
  return big(name || "help-circle-outline", ICON_COLORS[name] || DRY_GREY);
}

function dayHtml(hass, day, units) {
  const { weekday, md } = dateParts(hass, day.date);
  const hi = convTemp(day.hi, units.temp);
  const lo = convTemp(day.lo, units.temp);
  const tempUnit = units.temp.replace("\u00b0", "");
  const rain = convRain(day.rain_in, units.precip);
  const snow = convSnow(day.snow_in, units.precip);
  const ice = convRain(day.ice_in, units.precip);
  const rainFmt = numberFormatter(hass, rain.u === "in" ? 2 : 1);
  const snowFmt = numberFormatter(hass, 1);
  const hasRain = rain.v !== null && day.rain_in >= 0.01;
  const hasSnow = snow.v !== null && day.snow_in > 0;
  const hasIce = ice.v !== null && day.ice_in > 0;

  const lines = [];
  lines.push(
    `<div class="amt"><ha-icon icon="mdi:water" style="--mdc-icon-size:18px;color:${hasRain ? RAIN_BLUE : DRY_GREY}"></ha-icon>` +
      `<span>${esc(hasRain ? rainFmt.format(rain.v) : "0")} ${esc(rain.u)}</span></div>`
  );
  if (hasSnow) {
    lines.push(
      `<div class="amt"><ha-icon icon="mdi:snowflake" style="--mdc-icon-size:18px;color:${SNOW_BLUE}"></ha-icon>` +
        `<span>${esc(snowFmt.format(snow.v))} ${esc(snow.u)}</span></div>`
    );
  }
  if (hasIce) {
    lines.push(
      `<div class="amt"><ha-icon icon="mdi:snowflake-melt" style="--mdc-icon-size:18px;color:${SNOW_BLUE}"></ha-icon>` +
        `<span>${esc(rainFmt.format(ice.v))} ${esc(ice.u)}</span></div>`
    );
  }
  const chance = Number(day.chance) > 0 ? `<div class="chance">${esc(day.chance)}%</div>` : `<div class="chance">&nbsp;</div>`;

  const sunrise = timeLabel(hass, day.sunrise);
  const sunset = timeLabel(hass, day.sunset);
  const sun =
    `<div class="sun">` +
    `<div><ha-icon icon="mdi:weather-sunset-up" style="--mdc-icon-size:18px;color:#ffb300"></ha-icon><span>${esc(sunrise)}</span></div>` +
    `<div><ha-icon icon="mdi:weather-sunset-down" style="--mdc-icon-size:18px;color:#ff7043"></ha-icon><span>${esc(sunset)}</span></div>` +
    `</div>`;

  return (
    `<div class="day">` +
    `<div class="date"><b>${esc(weekday)}</b> ${esc(md)}</div>` +
    `<div class="temps"><span style="color:${HI_RED}">${hi === null ? "--" : hi + "\u00b0"}</span>` +
    ` | <span style="color:${LO_BLUE}">${lo === null ? "--" : lo + "\u00b0" + esc(tempUnit)}</span></div>` +
    `<div class="icon">${iconBlock(day.icon)}</div>` +
    `<div class="phrase">${esc(day.phrase)}</div>` +
    `<div class="precip">${lines.join("")}${chance}</div>` +
    sun +
    `</div>`
  );
}

const STYLE = `
  :host { display: block; }
  ha-card { padding: 8px 0 4px; }
  .title { padding: 4px 16px 8px; font-size: 1.1em; font-weight: 500; }
  .strip { display: flex; overflow-x: auto; padding: 0 8px; scrollbar-width: thin; }
  .day { flex: 1 0 104px; min-width: 104px; padding: 6px 6px 8px; text-align: center;
         border-right: 1px solid var(--divider-color, #444); display: flex; flex-direction: column; align-items: center; }
  .day:last-child { border-right: none; }
  .date { white-space: nowrap; color: var(--primary-text-color); }
  .temps { margin-top: 4px; white-space: nowrap; font-weight: 500; }
  .icon { height: 70px; display: flex; align-items: center; justify-content: center; margin: 4px 0; }
  .combo { position: relative; width: 64px; height: 56px; }
  .combo .back { position: absolute; top: 0; right: 0; }
  .combo .front { position: absolute; bottom: 0; left: 0; }
  .phrase { min-height: 2.7em; line-height: 1.3em; font-size: 0.95em; color: var(--primary-text-color); display: flex; align-items: center; justify-content: center; }
  .precip { margin-top: 8px; min-height: 3.2em; font-size: 0.9em; color: var(--primary-text-color); }
  .amt { display: flex; align-items: center; justify-content: center; gap: 2px; white-space: nowrap; }
  .chance { font-size: 0.8em; color: var(--secondary-text-color); }
  .sun { margin-top: 8px; display: flex; gap: 6px; justify-content: center; font-size: 0.75em; color: var(--secondary-text-color); }
  .sun > div { display: flex; flex-direction: column; align-items: center; white-space: nowrap; }
  .foot { padding: 6px 16px 2px; font-size: 0.75em; color: var(--secondary-text-color); }
  .empty { padding: 16px; color: var(--secondary-text-color); }
`;

function renderHtml(hass, stateObj, config) {
  const title = config.title ? `<div class="title">${esc(config.title)}</div>` : "";
  let body;
  if (!stateObj) {
    body = `<div class="empty">Entity not found: ${esc(config.entity)}</div>`;
  } else {
    const days = stateObj.attributes && stateObj.attributes.days;
    if (!Array.isArray(days) || days.length === 0) {
      body = `<div class="empty">Forecast not available yet.</div>`;
    } else {
      const units = unitsOf(hass);
      const updated = timeLabel(hass, stateObj.state);
      body =
        `<div class="strip">${days.map((d) => dayHtml(hass, d, units)).join("")}</div>` +
        `<div class="foot">Weather Underground${updated ? " \u00b7 updated " + esc(updated) : ""}</div>`;
    }
  }
  return `<style>${STYLE}</style><ha-card>${title}${body}</ha-card>`;
}

class WUForecastCard extends HTMLElement {
  setConfig(config) {
    if (!config || !config.entity) throw new Error("entity is required");
    this._config = config;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._lastKey = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 5;
  }

  getGridOptions() {
    return { columns: "full", min_columns: 6, rows: 5 };
  }

  static getStubConfig(hass) {
    // Offer the first sensor that carries a forecast.
    const found = Object.keys((hass && hass.states) || {}).find(
      (id) => id.startsWith("sensor.") && Array.isArray(hass.states[id].attributes.days)
    );
    return { entity: found || "sensor.weather_underground_forecast" };
  }

  _render() {
    if (!this._config || !this._hass || !this.shadowRoot) return;
    const stateObj = this._hass.states[this._config.entity];
    const u = (this._hass.config && this._hass.config.unit_system) || {};
    // Re-render only when this entity or the unit / locale settings change.
    const key = [stateObj, u.temperature, u.accumulated_precipitation, this._hass.locale && this._hass.locale.language];
    const last = this._lastKey;
    if (last && last.length === key.length && key.every((v, i) => v === last[i])) return;
    this._lastKey = key;
    this.shadowRoot.innerHTML = renderHtml(this._hass, stateObj, this._config);
  }
}

if (typeof customElements !== "undefined" && !customElements.get("wu-forecast-card")) {
  customElements.define("wu-forecast-card", WUForecastCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "wu-forecast-card",
    name: "Vantage forecast",
    description: "Day-by-day forecast strip with rain and snow amounts, in Home Assistant's configured units.",
    preview: false,
  });
}

// Test hook (used by tests/test_forecast_card.js; harmless in the browser).
if (typeof window !== "undefined") {
  window.__wuForecastCard = { renderHtml, convTemp, convRain, convSnow, unitsOf };
}
