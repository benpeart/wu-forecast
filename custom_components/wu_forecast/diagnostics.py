"""Diagnostics for the Weather Underground Forecast integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant

from .const import CONF_API_KEY
from .coordinator import WUForecastConfigEntry

TO_REDACT = {CONF_API_KEY, CONF_LATITUDE, CONF_LONGITUDE}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: WUForecastConfigEntry
) -> dict[str, Any]:
    coordinator = entry.runtime_data
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "days": coordinator.data,
        "last_success": coordinator.last_success.isoformat() if coordinator.last_success else None,
        "last_error": coordinator.last_error,
        "has_problem": coordinator.has_problem,
    }
