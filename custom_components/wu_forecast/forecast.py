"""Weather Underground / The Weather Company daily forecast: request and response handling.

Home Assistant independent on purpose, so it can be unit tested without Home Assistant.

Endpoint: https://api.weather.com/v3/wx/forecast/daily/5day  (up to 6 calendar days incl. today)
All values are requested in imperial units (units=e): °F, inches, mph.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

ENDPOINT = "https://api.weather.com/v3/wx/forecast/daily/5day"
STATION_ENDPOINT = "https://api.weather.com/v2/pws/observations/current"

# The Weather Company icon code -> Material Design Icons weather icon (without the "mdi:" prefix).
ICONS: dict[int, str] = {
    0: "weather-tornado", 1: "weather-hurricane", 2: "weather-hurricane",
    3: "weather-lightning-rainy", 4: "weather-lightning-rainy",
    5: "weather-snowy-rainy", 6: "weather-snowy-rainy", 7: "weather-snowy-rainy", 8: "weather-snowy-rainy",
    9: "weather-rainy", 10: "weather-snowy-rainy", 11: "weather-rainy", 12: "weather-rainy",
    13: "weather-snowy", 14: "weather-snowy", 15: "weather-snowy-heavy", 16: "weather-snowy",
    17: "weather-hail", 18: "weather-snowy-rainy", 19: "weather-hazy", 20: "weather-fog",
    21: "weather-hazy", 22: "weather-hazy", 23: "weather-windy", 24: "weather-hazy",
    25: "snowflake-thermometer", 26: "weather-cloudy", 27: "weather-cloudy", 28: "weather-cloudy",
    29: "weather-night-partly-cloudy", 30: "weather-partly-cloudy", 31: "weather-night",
    32: "weather-sunny", 33: "weather-night", 34: "weather-sunny", 35: "weather-hail",
    36: "weather-sunny-alert", 37: "weather-lightning-rainy", 38: "weather-lightning-rainy",
    39: "weather-rainy", 40: "weather-pouring", 41: "weather-snowy", 42: "weather-snowy-heavy",
    43: "weather-snowy-heavy", 44: "help-circle-outline", 45: "weather-rainy", 46: "weather-snowy",
    47: "weather-lightning-rainy",
}
UNKNOWN_ICON = "help-circle-outline"

# MDI icon -> Home Assistant weather condition (for the weather entity).
CONDITIONS: dict[str, str] = {
    "weather-sunny": "sunny", "weather-sunny-alert": "sunny", "weather-night": "clear-night",
    "weather-partly-cloudy": "partlycloudy", "weather-night-partly-cloudy": "partlycloudy",
    "weather-cloudy": "cloudy", "weather-rainy": "rainy", "weather-pouring": "pouring",
    "weather-lightning-rainy": "lightning-rainy", "weather-snowy": "snowy",
    "weather-snowy-heavy": "snowy", "weather-snowy-rainy": "snowy-rainy", "weather-hail": "hail",
    "weather-fog": "fog", "weather-hazy": "fog", "weather-windy": "windy",
    "weather-tornado": "exceptional", "weather-hurricane": "exceptional",
    "snowflake-thermometer": "exceptional",
}


class ForecastError(Exception):
    """The forecast could not be fetched or understood."""


class AuthError(ForecastError):
    """Weather Underground rejected the API key."""


def build_params(latitude: float, longitude: float, api_key: str, language: str = "en-US") -> dict[str, str]:
    """Query parameters for one request."""
    return {
        "geocode": f"{latitude:.4f},{longitude:.4f}",
        "format": "json",
        "units": "e",
        "language": language,
        "apiKey": api_key,
    }


def build_station_params(station_id: str, api_key: str) -> dict[str, str]:
    """Query parameters to look up a personal weather station."""
    return {"stationId": station_id, "format": "json", "units": "e", "apiKey": api_key}


def parse_station(status: int, body: str) -> tuple[float, float]:
    """Return the (latitude, longitude) of a station from its current observation.

    Raises AuthError if the key is rejected, ForecastError if the station is unknown or not reporting.
    """
    if status in (401, 403):
        raise AuthError("Weather Underground rejected the API key")
    if status in (204, 404):
        raise ForecastError("Weather Underground has no recent data for this station")
    if status != 200:
        raise ForecastError(f"HTTP {status}: {(body or '').strip()[:200] or 'empty reply'}")
    try:
        observation = json.loads(body)["observations"][0]
        latitude, longitude = float(observation["lat"]), float(observation["lon"])
    except (ValueError, KeyError, IndexError, TypeError) as err:
        raise ForecastError("Weather Underground sent a station reply without a location") from err
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ForecastError("Weather Underground sent an impossible station location")
    return latitude, longitude


def redact(text: str, *secrets: str) -> str:
    """Remove secrets from text that may end up in logs or the UI."""
    for secret in secrets:
        if secret:
            text = text.replace(secret, "***")
    return text


_TZ = re.compile(r"([+-])(\d{2})(\d{2})$")


def iso(value: str | None) -> str:
    """Weather Company timestamps end in -0500; make that a standard -05:00 offset."""
    return _TZ.sub(r"\1\2:\3", value) if value else ""


def _at(values: Any, index: int) -> Any:
    try:
        return values[index]
    except (TypeError, IndexError, KeyError):
        return None


# Output name -> API name, for everything the API says about one half of a day.
_HALF_FIELDS = {
    "name": "daypartName",
    "narrative": "narrative",
    "phrase": "wxPhraseLong",
    "phrase_short": "wxPhraseShort",
    "chance": "precipChance",
    "precip_type": "precipType",
    "temp": "temperature",
    "heat_index": "temperatureHeatIndex",
    "wind_chill": "temperatureWindChill",
    "humidity": "relativeHumidity",
    "cloud_cover": "cloudCover",
    "wind_mph": "windSpeed",
    "wind_bearing": "windDirection",
    "wind_cardinal": "windDirectionCardinal",
    "wind_phrase": "windPhrase",
    "uv_index": "uvIndex",
    "uv_description": "uvDescription",
    "thunder": "thunderCategory",
    "thunder_index": "thunderIndex",
    "qpf_in": "qpf",
    "rain_in": "qpfRain",
    "snow_in": "qpfSnow",
    "ice_in": "qpfIce",
    "snow_range": "snowRange",
    "qualifier": "qualifierPhrase",
    "qualifier_code": "qualifierCode",
    "icon_code": "iconCode",
    "icon_code_extend": "iconCodeExtend",
}


def _half(dp: Mapping[str, Any], index: int) -> dict[str, Any] | None:
    """One day or night half, or None once the API has dropped it."""
    code = _at(dp.get("iconCode"), index)
    if code is None:
        return None
    half = {name: _at(dp.get(source), index) for name, source in _HALF_FIELDS.items()}
    half["icon"] = "mdi:" + ICONS.get(code, UNKNOWN_ICON)
    half["condition"] = CONDITIONS.get(ICONS.get(code, UNKNOWN_ICON))
    return half


def parse_daily(payload: Mapping[str, Any], today: str) -> list[dict[str, Any]]:
    """Turn the API payload into one dict per day.

    ``today`` is Home Assistant's local date (YYYY-MM-DD); that day is labelled "Today".
    Raises ForecastError if the payload has no usable forecast.
    """
    try:
        days_of_week = payload["dayOfWeek"]
        dp = payload["daypart"][0]
    except (KeyError, IndexError, TypeError) as err:
        raise ForecastError("The reply does not contain a daily forecast") from err
    if not isinstance(days_of_week, list) or not days_of_week:
        raise ForecastError("The reply does not contain a daily forecast")

    days: list[dict[str, Any]] = []
    for i in range(len(days_of_week)):
        parts: list[dict[str, Any]] = []
        for k in (2 * i, 2 * i + 1):  # day half, then night half
            code = _at(dp.get("iconCode"), k)
            if code is not None:
                parts.append({
                    "icon": ICONS.get(code, UNKNOWN_ICON),
                    "chance": int(_at(dp.get("precipChance"), k) or 0),
                    "k": k,
                })

        rain = float(_at(payload.get("qpfRain"), i) or 0)
        snow = float(_at(payload.get("qpfSnow"), i) or 0)
        ice = float(_at(payload.get("qpfIce"), i) or 0)

        # Like the Weather Underground website: the day half describes the day (icon, phrase,
        # chance, wind); only when the day half is already over (today, late in the day) does the
        # night half stand in.
        pick = parts[0] if parts else {"icon": UNKNOWN_ICON, "chance": 0, "k": None}
        icon = pick["icon"]

        k = pick["k"]
        date = (_at(payload.get("validTimeLocal"), i) or "")[:10]
        # The website's high is the daytime high and its low is the overnight low that follows it
        # (temperatureMin), not the lowest reading between midnight and midnight. The calendar-day
        # values are only a fallback for when today's daytime high is already over.
        hi = _at(payload.get("temperatureMax"), i)
        lo = _at(payload.get("temperatureMin"), i)
        days.append({
            "day": "Today" if date == today else days_of_week[i],
            "date": date,
            "datetime": iso(_at(payload.get("validTimeLocal"), i)),
            "icon": "mdi:" + icon,
            "condition": CONDITIONS.get(icon),
            "hi": hi if hi is not None else _at(payload.get("calendarDayTemperatureMax"), i),
            "lo": lo if lo is not None else _at(payload.get("calendarDayTemperatureMin"), i),
            "chance": pick["chance"],
            "rain_in": rain,
            "snow_in": snow,
            "ice_in": ice,
            "qpf_in": float(_at(payload.get("qpf"), i) or 0),
            "snow_range": _at(dp.get("snowRange"), 2 * i) or _at(dp.get("snowRange"), 2 * i + 1) or "",
            "phrase": (_at(dp.get("wxPhraseLong"), k) if k is not None else "") or "",
            "wind_mph": _at(dp.get("windSpeed"), k) if k is not None else None,
            "wind_bearing": _at(dp.get("windDirection"), k) if k is not None else None,
            "humidity": _at(dp.get("relativeHumidity"), k) if k is not None else None,
            "sunrise": iso(_at(payload.get("sunriseTimeLocal"), i)),
            "sunset": iso(_at(payload.get("sunsetTimeLocal"), i)),
            "narrative": _at(payload.get("narrative"), i) or "",
            "moon_phase": _at(payload.get("moonPhase"), i) or "",
            "moon_phase_code": _at(payload.get("moonPhaseCode"), i) or "",
            "moon_phase_day": _at(payload.get("moonPhaseDay"), i),
            "moonrise": iso(_at(payload.get("moonriseTimeLocal"), i)),
            "moonset": iso(_at(payload.get("moonsetTimeLocal"), i)),
            "daytime": _half(dp, 2 * i),
            "overnight": _half(dp, 2 * i + 1),
        })
    return days


def parse_response(status: int, body: str, today: str) -> list[dict[str, Any]]:
    """Classify a reply and parse it. Raises AuthError or ForecastError."""
    if status in (401, 403):
        raise AuthError("Weather Underground rejected the API key, or the key is not allowed to use the forecast")
    if status == 204:
        raise ForecastError("Weather Underground has no forecast for this location")
    if status != 200:
        raise ForecastError(f"HTTP {status}: {(body or '').strip()[:200] or 'empty reply'}")
    try:
        payload = json.loads(body)
    except ValueError as err:
        raise ForecastError("Weather Underground sent a reply that is not valid JSON") from err
    if not isinstance(payload, dict):
        raise ForecastError("Weather Underground sent an unexpected reply")
    return parse_daily(payload, today)
