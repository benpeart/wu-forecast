"""Problem indicator for the Weather Underground Forecast integration."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import WUForecastConfigEntry, WUForecastCoordinator
from .entity import WUForecastEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WUForecastConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([WUForecastProblem(entry.runtime_data)])


class WUForecastProblem(WUForecastEntity, BinarySensorEntity):
    """On when the forecast has not been refreshed for the configured time.

    Use it to trigger your own notifications, e.g. an automation or the Alert integration.
    """

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: WUForecastCoordinator) -> None:
        super().__init__(coordinator, "forecast_problem")

    @property
    def available(self) -> bool:
        return True  # this sensor exists to report trouble, so it never hides it

    @property
    def is_on(self) -> bool:
        return self.coordinator.has_problem

    @property
    def extra_state_attributes(self) -> Mapping[str, Any]:
        return {
            "last_error": self.coordinator.last_error,
            "last_success": self.coordinator.last_success,
            "problem_after_minutes": int(self.coordinator.problem_after.total_seconds() // 60),
        }
