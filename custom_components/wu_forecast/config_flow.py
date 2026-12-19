"""Config flow for the Weather Underground Forecast integration."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import (
    CONF_API_KEY,
    CONF_INTERVAL,
    CONF_LANGUAGE,
    CONF_PROBLEM_AFTER,
    DEFAULT_INTERVAL,
    DEFAULT_LANGUAGE,
    DEFAULT_NAME,
    DEFAULT_PROBLEM_AFTER,
    CONF_STATION,
    DOMAIN,
    MAX_INTERVAL,
    MAX_PROBLEM_AFTER,
    MIN_INTERVAL,
    MIN_PROBLEM_AFTER,
    REQUEST_TIMEOUT,
)
from .forecast import (
    ENDPOINT,
    STATION_ENDPOINT,
    AuthError,
    ForecastError,
    build_params,
    build_station_params,
    parse_response,
    parse_station,
)

_LOGGER = logging.getLogger(__name__)


async def _async_check(hass: HomeAssistant, lat: float, lon: float, key: str, language: str) -> str | None:
    """Return an error code, or None if the forecast can be fetched with these settings."""
    session = async_get_clientsession(hass)
    try:
        async with asyncio.timeout(REQUEST_TIMEOUT):
            async with session.get(ENDPOINT, params=build_params(lat, lon, key, language)) as response:
                status, body = response.status, await response.text()
        parse_response(status, body, dt_util.now().strftime("%Y-%m-%d"))
    except AuthError:
        return "invalid_auth"
    except ForecastError:
        return "no_forecast"
    except (aiohttp.ClientError, TimeoutError):
        return "cannot_connect"
    except Exception:  # noqa: BLE001 - never leave the user with a stack trace
        _LOGGER.exception("Unexpected error checking the forecast settings")
        return "unknown"
    return None


async def _async_station_location(
    hass: HomeAssistant, station_id: str, key: str
) -> tuple[float, float] | str:
    """Look up a station's coordinates. Returns (latitude, longitude) or an error code."""
    session = async_get_clientsession(hass)
    try:
        async with asyncio.timeout(REQUEST_TIMEOUT):
            async with session.get(STATION_ENDPOINT, params=build_station_params(station_id, key)) as response:
                status, body = response.status, await response.text()
        return parse_station(status, body)
    except AuthError:
        return "invalid_auth"
    except ForecastError:
        return "station_not_found"
    except (aiohttp.ClientError, TimeoutError):
        return "cannot_connect"
    except Exception:  # noqa: BLE001 - never leave the user with a stack trace
        _LOGGER.exception("Unexpected error looking up the weather station")
        return "unknown"


async def _async_resolve_location(
    hass: HomeAssistant, user_input: Mapping[str, Any], key: str
) -> tuple[float, float] | str:
    """Coordinates from the station ID if one was given, otherwise from the map picker."""
    station = (user_input.get(CONF_STATION) or "").strip().upper()
    if station:
        return await _async_station_location(hass, station, key)
    location = user_input[CONF_LOCATION]
    return location[CONF_LATITUDE], location[CONF_LONGITUDE]


def _station_field() -> dict[Any, Any]:
    return {vol.Optional(CONF_STATION): str}


def _key_field() -> selector.TextSelector:
    return selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))


def _location_default(hass: HomeAssistant, data: Mapping[str, Any]) -> dict[str, float]:
    return {
        CONF_LATITUDE: data.get(CONF_LATITUDE, hass.config.latitude),
        CONF_LONGITUDE: data.get(CONF_LONGITUDE, hass.config.longitude),
    }


def _options_schema(current: Mapping[str, Any]) -> dict[Any, Any]:
    def minutes(low: int, high: int) -> selector.NumberSelector:
        return selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=low, max=high, step=1, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX
            )
        )

    return {
        vol.Required(CONF_INTERVAL, default=current.get(CONF_INTERVAL, DEFAULT_INTERVAL)): minutes(MIN_INTERVAL, MAX_INTERVAL),
        vol.Required(CONF_PROBLEM_AFTER, default=current.get(CONF_PROBLEM_AFTER, DEFAULT_PROBLEM_AFTER)): minutes(MIN_PROBLEM_AFTER, MAX_PROBLEM_AFTER),
        vol.Required(CONF_LANGUAGE, default=current.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)): str,
    }


def _clean_options(user_input: Mapping[str, Any]) -> dict[str, Any]:
    cleaned = dict(user_input)
    for key in (CONF_INTERVAL, CONF_PROBLEM_AFTER):
        cleaned[key] = int(cleaned[key])
    cleaned[CONF_LANGUAGE] = cleaned[CONF_LANGUAGE].strip() or DEFAULT_LANGUAGE
    return cleaned


def _unique_id(lat: float, lon: float) -> str:
    return f"{lat:.2f},{lon:.2f}"


class WUForecastConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip() or DEFAULT_NAME
            key = user_input[CONF_API_KEY].strip()
            language = user_input[CONF_LANGUAGE].strip() or DEFAULT_LANGUAGE
            resolved = await _async_resolve_location(self.hass, user_input, key)
            if isinstance(resolved, str):
                errors["base"] = resolved
            else:
                lat, lon = resolved
                await self.async_set_unique_id(_unique_id(lat, lon))
                self._abort_if_unique_id_configured()
                error = await _async_check(self.hass, lat, lon, key, language)
                if error is None:
                    return self.async_create_entry(
                        title=name,
                        data={CONF_NAME: name, CONF_API_KEY: key, CONF_LATITUDE: lat, CONF_LONGITUDE: lon},
                        options={CONF_LANGUAGE: language},
                    )
                errors["base"] = error

        defaults = user_input or {}
        schema = vol.Schema({
            vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)): str,
            vol.Required(CONF_API_KEY): _key_field(),
            vol.Required(
                CONF_LOCATION,
                default=defaults.get(CONF_LOCATION, _location_default(self.hass, {})),
            ): selector.LocationSelector(),
            **_station_field(),
            vol.Required(CONF_LANGUAGE, default=defaults.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)): str,
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    # -- new key (reauth) or new key/location (reconfigure) -------------------------------
    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            error = await _async_check(
                self.hass, entry.data[CONF_LATITUDE], entry.data[CONF_LONGITUDE], key,
                entry.options.get(CONF_LANGUAGE, DEFAULT_LANGUAGE),
            )
            if error is None:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_API_KEY: key})
            errors["base"] = error
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): _key_field()}),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            resolved = await _async_resolve_location(self.hass, user_input, key)
            if isinstance(resolved, str):
                errors["base"] = resolved
            else:
                lat, lon = resolved
                unique_id = _unique_id(lat, lon)
                if any(
                    other.unique_id == unique_id and other.entry_id != entry.entry_id
                    for other in self._async_current_entries(include_ignore=False)
                ):
                    errors["base"] = "already_configured"
                else:
                    error = await _async_check(
                        self.hass, lat, lon, key, entry.options.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)
                    )
                    if error is None:
                        return self.async_update_reload_and_abort(
                            entry,
                            unique_id=unique_id,
                            data_updates={CONF_API_KEY: key, CONF_LATITUDE: lat, CONF_LONGITUDE: lon},
                        )
                    errors["base"] = error
        schema = vol.Schema({
            vol.Required(CONF_API_KEY): _key_field(),
            vol.Required(
                CONF_LOCATION, default=_location_default(self.hass, entry.data)
            ): selector.LocationSelector(),
            **_station_field(),
        })
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return WUForecastOptionsFlow()


class WUForecastOptionsFlow(OptionsFlow):
    """Update interval, problem threshold and language."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=_clean_options(user_input))
        return self.async_show_form(
            step_id="init", data_schema=vol.Schema(_options_schema(self.config_entry.options))
        )
