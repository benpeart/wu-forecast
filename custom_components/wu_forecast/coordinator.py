"""Forecast fetching for the Weather Underground Forecast integration."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CONF_API_KEY,
    CONF_INTERVAL,
    CONF_LANGUAGE,
    CONF_PROBLEM_AFTER,
    DEFAULT_INTERVAL,
    DEFAULT_LANGUAGE,
    DEFAULT_PROBLEM_AFTER,
    DOMAIN,
    REQUEST_TIMEOUT,
)
from .forecast import ENDPOINT, AuthError, ForecastError, build_params, parse_response, redact

_LOGGER = logging.getLogger(__name__)

type WUForecastConfigEntry = ConfigEntry[WUForecastCoordinator]


class WUForecastCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """Fetches the daily forecast. The last good forecast is kept while fetches fail."""

    config_entry: WUForecastConfigEntry

    def __init__(self, hass: HomeAssistant, entry: WUForecastConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.entry_id}",
            update_interval=timedelta(minutes=entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL)),
        )
        self._key: str = entry.data[CONF_API_KEY]
        self.started = dt_util.utcnow()
        self.last_success: datetime | None = None
        self.last_error: str | None = None

    @property
    def problem_after(self) -> timedelta:
        return timedelta(
            minutes=self.config_entry.options.get(CONF_PROBLEM_AFTER, DEFAULT_PROBLEM_AFTER)
        )

    @property
    def has_problem(self) -> bool:
        """True when there has been no successful fetch for ``problem_after``."""
        baseline = max(self.started, self.last_success) if self.last_success else self.started
        return dt_util.utcnow() - baseline > self.problem_after

    async def _async_update_data(self) -> list[dict[str, Any]]:
        entry = self.config_entry
        params = build_params(
            entry.data[CONF_LATITUDE],
            entry.data[CONF_LONGITUDE],
            self._key,
            entry.options.get(CONF_LANGUAGE, DEFAULT_LANGUAGE),
        )
        session = async_get_clientsession(self.hass)
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                async with session.get(ENDPOINT, params=params) as response:
                    status, body = response.status, await response.text()
            days = parse_response(status, body, dt_util.now().strftime("%Y-%m-%d"))
        except AuthError as err:
            self._note_failure(str(err))
            raise ConfigEntryAuthFailed(str(err)) from err
        except ForecastError as err:
            self._note_failure(str(err))
            raise UpdateFailed(str(err)) from err
        except (aiohttp.ClientError, TimeoutError) as err:
            message = redact(f"Could not reach Weather Underground: {err!r}", self._key)
            self._note_failure(message)
            raise UpdateFailed(message) from err

        self.last_success = dt_util.utcnow()
        self.last_error = None
        self._update_repair_issue()
        return days

    def _note_failure(self, message: str) -> None:
        self.last_error = message
        self._update_repair_issue()

    def _update_repair_issue(self) -> None:
        """Show a Repairs entry while the forecast stays out of date."""
        issue_id = f"forecast_stale_{self.config_entry.entry_id}"
        if self.has_problem:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="forecast_stale",
                translation_placeholders={
                    "minutes": str(int(self.problem_after.total_seconds() // 60)),
                    "error": self.last_error or "no reply",
                },
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    def clear_repair_issue(self) -> None:
        ir.async_delete_issue(self.hass, DOMAIN, f"forecast_stale_{self.config_entry.entry_id}")
