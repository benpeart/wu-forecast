# Weather Underground Forecast

A Home Assistant integration that adds a **daily forecast with rain and snow amounts** from
[Weather Underground](https://www.wunderground.com), plus a ready-made dashboard card.

![The forecast card: six days with highs, lows, conditions, rain amounts, chance of rain and sunrise/sunset](docs/images/forecast-card.png)

The card follows your Home Assistant unit system. The same data with metric units:

![The forecast card with metric units](docs/images/forecast-card-metric.png)

## Features

- Set up from the UI with an API key and a location (defaults to your Home Assistant home), or with a
  Weather Underground station ID whose coordinates are looked up for you.
- A standard **weather entity** with **daily and day / night forecasts** (`weather.get_forecasts`, any
  weather card, voice, templates), including UV index, cloud cover and feels-like temperature.
  Units follow your Home Assistant unit system automatically.
- A **forecast sensor** whose `days` attribute carries everything per day: high / low, chance of
  precipitation, **rain, snow and ice amounts**, a description and narrative, an icon, sunrise and sunset,
  moon phase, moonrise and moonset, and `daytime` / `overnight` details (temperature, heat index, wind
  chill, wind, cloud cover, UV, thunder risk, precipitation type and more).
- A bundled **`custom:wu-forecast-card`**: a scrolling strip of days with coloured icons, red high and
  blue low, a droplet with the precipitation amount, and sunrise / sunset. Amounts and temperatures are
  shown in Home Assistant's configured units. The card is registered automatically; nothing to copy.
- A **Forecast problem** binary sensor and a Repairs entry when the forecast stops refreshing. The last
  good forecast stays on screen meanwhile.
- Asks for a new key if Weather Underground rejects it; Reconfigure changes the key, location or station;
  diagnostics downloads hide the key and location.

## Installation

Requires Home Assistant 2025.2 or newer (developed and tested on 2026.12).

### HACS (custom repository)

1. HACS, three-dot menu, **Custom repositories**, add this repository as category **Integration**.
2. Install **Weather Underground Forecast** and restart Home Assistant.

### Manual

Copy `custom_components/wu_forecast` into your `config/custom_components/` folder and restart.

## Setup

1. Get an API key: sign in at wunderground.com, **Member Settings, API Keys**. A key created for a
   personal weather station works too.
2. **Settings, Devices & services, Add integration, Weather Underground Forecast.**
3. Enter the key, check the location, and choose a language for the descriptions. Optionally enter a Weather
   Underground **station ID** (for example `KABCD123`) instead of using the map: the integration looks up the
   station's coordinates and forecasts for that point. (Forecasts are for a location, not a station, so this
   only saves you finding the coordinates. The station must be reporting, and your key must be allowed to read it.)

<img src="docs/images/setup-form.png" alt="The setup form: API key, location, optional station ID and language" width="420">

Use **Configure** to change the refresh interval (default 30 minutes), the problem threshold and the language,
and **Reconfigure** to change the key, location or station.

## The card

Add a card to any dashboard (**Add card, Custom: Weather Underground forecast card**) or in YAML:

```yaml
type: custom:wu-forecast-card
entity: sensor.weather_underground_forecast   # the "Forecast" sensor of this integration
title: Forecast                               # optional
```

The integration also provides a standard `weather` entity, so the built-in weather cards and the forecast
dialog work too:

<img src="docs/images/weather-entity.png" alt="The weather entity's more-info dialog" width="420">

Everything is grouped on one device, with a problem sensor you can alert on:

<img src="docs/images/device.png" alt="The device page: forecast timestamp sensor, weather entity and problem sensor" width="560">

## Limits

- Weather Underground's free forecast covers **today plus 5 days (6 days)**.
- There are no current conditions; use your own station for those.
- Your key's daily request limit applies. The default interval uses about 50 requests a day.

## Notifications

For example with the Alert integration (use your own entity ids):

```yaml
alert:
  wu_forecast:
    name: Weather forecast is not updating
    entity_id: binary_sensor.weather_underground_forecast_problem
    repeat: [60, 240, 720]
    notifiers:
      - mobile_app_your_phone
```

## Notes

- This is an independent project, not affiliated with or endorsed by Weather Underground or The Weather Company.
- Forecast data belongs to Weather Underground; follow their terms of use for your key.

## Development

The parsing is independent of Home Assistant and tested: `python -m unittest discover -s tests`
and `node tests/test_forecast_card.js`.

## License

[MIT](LICENSE)
