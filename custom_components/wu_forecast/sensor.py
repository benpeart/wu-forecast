"""Forecast sensor for the Weather Underground Forecast integration."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import WUForecastConfigEntry, WUForecastCoordinator
from .entity import WUForecastEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WUForecastConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([WUForecastSensor(entry.runtime_data)])


class WUForecastSensor(WUForecastEntity, SensorEntity):
    """State: when the forecast was last fetched. Attribute ``days``: one dict per day.

    Each day has: day, date, datetime, icon (mdi:...), condition, hi, lo, chance (% of
    precipitation), rain_in, snow_in, ice_in, qpf_in, snow_range, phrase, wind_mph,
    wind_bearing, humidity, sunrise, sunset, narrative, moon_phase, moon_phase_code,
    moon_phase_day, moonrise, moonset, and ``daytime`` / ``overnight`` dicts with everything
    the API says about that half (see forecast.py; None once a half has passed). Always °F
    and inches; the bundled ``custom:wu-forecast-card`` converts to Home Assistant's unit system.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:weather-partly-rainy"
    # The forecast list is large and replaced on every fetch; keep it out of the database.
    _unrecorded_attributes = frozenset({"days"})

    def __init__(self, coordinator: WUForecastCoordinator) -> None:
        super().__init__(coordinator, "forecast_days")

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.last_success

    @property
    def extra_state_attributes(self) -> Mapping[str, Any]:
        return {"days": self.coordinator.data or []}
