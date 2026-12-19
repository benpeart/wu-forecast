"""Base entity for the Weather Underground Forecast integration."""

from __future__ import annotations

from homeassistant.const import CONF_NAME
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEFAULT_NAME, DOMAIN
from .coordinator import WUForecastCoordinator

ATTRIBUTION = "Data provided by Weather Underground (The Weather Company)"


def device_info(coordinator: WUForecastCoordinator) -> DeviceInfo:
    entry = coordinator.config_entry
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.data.get(CONF_NAME, DEFAULT_NAME),
        manufacturer="Weather Underground",
        model="Daily forecast",
        entry_type=DeviceEntryType.SERVICE,
    )


class WUForecastEntity(CoordinatorEntity[WUForecastCoordinator]):
    """Entities stay available while a failed fetch leaves older forecast data in place;
    the problem sensor and the Repairs entry report the staleness."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: WUForecastCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = device_info(coordinator)

    @property
    def available(self) -> bool:
        return self.coordinator.data is not None
