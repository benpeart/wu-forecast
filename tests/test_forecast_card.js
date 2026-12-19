// Tests for custom_components/wu_forecast/www/wu-forecast-card.js rendering logic. Run: node tests/test_forecast_card.js
const fs = require("fs"), vm = require("vm"), assert = require("assert"), path = require("path");
const src = fs.readFileSync(path.join(__dirname, "..", "custom_components", "wu_forecast", "www", "wu-forecast-card.js"), "utf8");
const win = {};
const ctx = { window: win, HTMLElement: class {}, customElements: { get: () => null, define() {} }, Intl, Math, Number, String, Array, Date, isNaN };
vm.createContext(ctx); vm.runInContext(src, ctx);
const { renderHtml, convTemp, convRain, convSnow } = win.__wuForecastCard;

const day = (o) => Object.assign({ day: "Friday", date: "2026-12-18", icon: "mdi:weather-sunny", hi: 41, lo: 26, chance: 5, rain_in: 0, snow_in: 0, ice_in: 0,
  snow_range: "", phrase: "Sunny", sunrise: "2026-12-18T07:28:00-0500", sunset: "2026-12-18T16:59:00-0500" }, o);
const days = [
  day({ phrase: "Partly Cloudy", icon: "mdi:weather-night-partly-cloudy" }),
  day({ date: "2026-12-22", phrase: "Showers Late", icon: "mdi:weather-rainy", hi: 53, lo: 31, chance: 59, rain_in: 0.08 }),
  day({ date: "2026-12-23", phrase: "Rain", icon: "mdi:weather-rainy", hi: 58, lo: 38, chance: 86, rain_in: 1.69 }),
  day({ date: "2026-12-24", phrase: "Snow", icon: "mdi:weather-snowy", hi: 30, lo: 14, chance: 90, snow_in: 3.2 }),
  day({ date: "2026-12-25", phrase: "Wintry <b>mix</b>", icon: "mdi:weather-snowy-rainy", rain_in: 0.25, snow_in: 1.1, ice_in: 0.1 }),
];
const state = { state: "2026-12-18T20:41:11+00:00", attributes: { days } };
const hass = (temp, precip, tf = "12") => ({ config: { unit_system: { temperature: temp, accumulated_precipitation: precip } }, locale: { language: "en-US", time_format: tf }, states: {} });
let n = 0; const t = (name, fn) => { fn(); n++; console.log("ok -", name); };

t("conversion helpers", () => {
  assert.strictEqual(convTemp(41, "°C"), 5); assert.strictEqual(convTemp(26, "°C"), -3); assert.strictEqual(convTemp(41.4, "°F"), 41);
  assert.strictEqual(convTemp(null, "°F"), null);
  assert.ok(Math.abs(convRain(1, "mm").v - 25.4) < 1e-9); assert.strictEqual(convRain(1, "in").u, "in");
  assert.strictEqual(JSON.stringify(convSnow(2, "in")), JSON.stringify({ v: 2, u: "in" })); assert.ok(Math.abs(convSnow(2, "mm").v - 5.08) < 1e-9); assert.strictEqual(convSnow(2, "mm").u, "cm");
});
t("imperial HA: °F and inches", () => {
  const h = renderHtml(hass("°F", "in"), state, { entity: "x" });
  assert.match(h, /41°<\/span> \| <span[^>]*>26°F/); assert.match(h, /0\.08 in/); assert.match(h, /1\.69 in/); assert.match(h, /3\.2 in/);
  assert.match(h, /<span>0 in<\/span>/);               // dry day shows "0 in"
  assert.ok(!/ mm|cm</.test(h));
});
t("metric HA: °C, mm and cm", () => {
  const h = renderHtml(hass("°C", "mm"), state, { entity: "x" });
  assert.match(h, /5°<\/span> \| <span[^>]*>-3°C/); assert.match(h, /2 mm/); assert.match(h, /42\.9 mm/); assert.match(h, /8\.1 cm/);
  assert.ok(!/°F/.test(h) && !/ in</.test(h));
});
t("headers, icons and colours", () => {
  const h = renderHtml(hass("°F", "in"), state, { entity: "x", title: "Forecast" });
  assert.match(h, /<b>Fri<\/b> 12\/18/); assert.match(h, /<b>Tue<\/b> 12\/22/); assert.match(h, /class="title">Forecast/);
  assert.match(h, /class="combo"/);                    // partly cloudy composite icon
  assert.match(h, /mdi:weather-rainy" style="--mdc-icon-size:58px;color:#64b5f6/);
  assert.match(h, /mdi:snowflake"/); assert.match(h, /mdi:snowflake-melt"/);
});
t("sunrise/sunset in 12h and 24h", () => {
  assert.match(renderHtml(hass("°F", "in", "12"), state, { entity: "x" }), /7:28\s?AM/);
  const h24 = renderHtml(hass("°F", "in", "24"), state, { entity: "x" });
  assert.match(h24, /16:59/); assert.ok(!/PM/.test(h24));
});
t("escapes HTML from the data", () => {
  const h = renderHtml(hass("°F", "in"), state, { entity: "x" });
  assert.ok(!h.includes("<b>mix</b>")); assert.match(h, /&lt;b&gt;mix&lt;\/b&gt;/);
});
t("empty and missing states", () => {
  assert.match(renderHtml(hass("°F", "in"), undefined, { entity: "sensor.nope" }), /Entity not found: sensor\.nope/);
  assert.match(renderHtml(hass("°F", "in"), { state: "x", attributes: {} }, { entity: "x" }), /Forecast not available yet/);
  assert.match(renderHtml(hass("°F", "in"), { state: "x", attributes: { days: [] } }, { entity: "x" }), /not available yet/);
});
t("missing temps and times degrade gracefully", () => {
  const h = renderHtml(hass("°F", "in"), { state: "x", attributes: { days: [day({ hi: null, lo: null, sunrise: "", sunset: null })] } }, { entity: "x" });
  assert.match(h, /--<\/span> \| <span[^>]*>--/);
});
console.log(n + " card tests passed");
