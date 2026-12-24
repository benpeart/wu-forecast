"""Weather entity (daily forecast) for the Weather Underground Forecast integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.weather import (
    Forecast,
    SingleCoordinatorWeatherEntity,
    WeatherEntityFeature,
)
from homeassistant.const import UnitOfLength, UnitOfSpeed, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import WUForecastConfigEntry, WUForecastCoordinator
from .entity import ATTRIBUTION, device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WUForecastConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([WUWeather(entry.runtime_data)])


class WUWeather(SingleCoordinatorWeatherEntity[WUForecastCoordinator]):
    """Daily and twice-daily forecasts through the standard weather entity, so any weather card, template or
    ``weather.get_forecasts`` call works. There is no current-conditions data: Weather
    Underground's forecast product only provides the forecast."""

    _attr_has_entity_name = True
    _attr_translation_key = "forecast"
    _attr_attribution = ATTRIBUTION
    _attr_supported_features = (
        WeatherEntityFeature.FORECAST_DAILY | WeatherEntityFeature.FORECAST_TWICE_DAILY
    )
    _attr_native_temperature_unit = UnitOfTemperature.FAHRENHEIT
    _attr_native_precipitation_unit = UnitOfLength.INCHES
    _attr_native_wind_speed_unit = UnitOfSpeed.MILES_PER_HOUR

    def __init__(self, coordinator: WUForecastCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_weather"
        self._attr_device_info = device_info(coordinator)

    @property
    def available(self) -> bool:
        return self.coordinator.data is not None

    @property
    def condition(self) -> str | None:
        days = self.coordinator.data or []
        return days[0]["condition"] if days else None

    @property
    def native_temperature(self) -> float | None:
        return None  # forecast only

    def _async_forecast_daily(self) -> list[Forecast] | None:
        days = self.coordinator.data
        if not days:
            return None
        forecasts: list[Forecast] = []
        for day in days:
            daytime = day["daytime"] or {}
            item: dict[str, Any] = {
                "datetime": day["datetime"],
                "condition": day["condition"],
                "native_temperature": day["hi"],
                "native_templow": day["lo"],
                "native_precipitation": day["qpf_in"],
                "precipitation_probability": day["chance"],
                "native_wind_speed": day["wind_mph"],
                "wind_bearing": day["wind_bearing"],
                "humidity": day["humidity"],
                "uv_index": daytime.get("uv_index"),
                "cloud_coverage": daytime.get("cloud_cover"),
            }
            forecasts.append(Forecast(**{k: v for k, v in item.items() if v is not None}))
        return forecasts

    def _async_forecast_twice_daily(self) -> list[Forecast] | None:
        days = self.coordinator.data
        if not days:
            return None
        forecasts: list[Forecast] = []
        for day in days:
            for key, is_daytime, hour in (("daytime", True, "07"), ("overnight", False, "19")):
                if (half := day[key]) is None:
                    continue
                # "2026-12-18T07:00:00-05:00": the night half starts 12 hours later.
                when = day["datetime"]
                item: dict[str, Any] = {
                    "datetime": f"{when[:11]}{hour}{when[13:]}",
                    "is_daytime": is_daytime,
                    "condition": half["condition"],
                    "native_temperature": half["temp"],
                    "native_apparent_temperature": (
                        half["heat_index"] if is_daytime else half["wind_chill"]
                    ),
                    "native_precipitation": half["qpf_in"],
                    "precipitation_probability": half["chance"],
                    "native_wind_speed": half["wind_mph"],
                    "wind_bearing": half["wind_bearing"],
                    "humidity": half["humidity"],
                    "uv_index": half["uv_index"],
                    "cloud_coverage": half["cloud_cover"],
                }
                forecasts.append(Forecast(**{k: v for k, v in item.items() if v is not None}))
        return forecasts
