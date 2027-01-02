"""Coordinator for the met.no nowcast."""
from __future__ import annotations
from datetime import datetime, timedelta
from itertools import pairwise
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    TimestampDataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from .const import CONF_DEMO_DATA, DEMO_OFF, DOMAIN, CannotConnect, NotFound
from .demo import get_demo_data
from .met_api import async_get_api

_LOGGER = logging.getLogger(__name__)

# The card shows the same period.
WINDOW = timedelta(minutes=90)
STEP = timedelta(minutes=5)

type MetConfigEntry = ConfigEntry[MetCoordinator]


class MetCoordinator(TimestampDataUpdateCoordinator[dict[str, Any]]):
    """Met coordinator."""

    config_entry: MetConfigEntry

    def __init__(self, hass: HomeAssistant, config_entry: MetConfigEntry) -> None:
        """Initialize my coordinator."""
        self.demo_scenario = config_entry.options.get(CONF_DEMO_DATA, DEMO_OFF)
        is_demo = self.demo_scenario != DEMO_OFF
        super().__init__(
            hass,
            _LOGGER,
            # Name of the data. For logging purposes.
            name=config_entry.data[CONF_NAME],
            config_entry=config_entry,
            # Polling interval. Will only be polled if there are subscribers.
            # Demo data is relative to now, so it is refreshed more often.
            update_interval=timedelta(minutes=1 if is_demo else 7),
        )
        self._api = async_get_api(hass)
        self.lat: float = config_entry.data[CONF_LATITUDE]
        self.lon: float = config_entry.data[CONF_LONGITUDE]

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from API endpoint."""
        if self.demo_scenario != DEMO_OFF:
            return get_demo_data(self.demo_scenario, dt_util.utcnow())
        try:
            data = await self._api.get_now_cast(self.lat, self.lon)
        except (CannotConnect, NotFound) as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        if not data.get("properties", {}).get("timeseries"):
            raise UpdateFailed(
                translation_domain=DOMAIN, translation_key="no_forecast"
            )
        return data

    @property
    def timeseries(self) -> list[dict[str, Any]]:
        """Return the steps of the forecast."""
        return self.data["properties"]["timeseries"]

    @property
    def radar_coverage(self) -> str | None:
        """Return the status of the radar."""
        return self.data["properties"].get("meta", {}).get("radar_coverage")

    @property
    def radar_online(self) -> bool:
        """Return if there is radar data for the location."""
        return self.radar_coverage == "ok"

    def _rates(self) -> list[tuple[datetime, float | None]]:
        """Return the rate in mm/h for every step."""
        return [
            (
                dt_util.parse_datetime(step["time"], raise_on_error=True),
                step["data"]["instant"]["details"].get("precipitation_rate"),
            )
            for step in self.timeseries
        ]

    def _upcoming_rates(self) -> list[tuple[datetime, float | None]]:
        """Return the rate now, followed by those for the next 90 minutes.

        The first step from met.no can be a few minutes ahead. It is then used
        as the rate now, like on the card.
        """
        now = dt_util.utcnow()
        points = self._rates()
        started = sum(time <= now for time, _ in points)
        points = points[max(0, started - 1) :]
        return [point for point in points if point[0] <= now + WINDOW]

    @property
    def precipitation_expected(self) -> bool | None:
        """Return if there is precipitation now or in the next 90 minutes."""
        rates = [rate for _, rate in self._upcoming_rates()]
        if not self.radar_online or not rates:
            return None
        if any(rates):
            return True
        # Missing data is not the same as dry.
        return None if None in rates else False

    @property
    def precipitation_amount(self) -> float | None:
        """Return the precipitation in mm in the next 90 minutes.

        The rate changes evenly between the steps, like on the card.
        """
        now = dt_util.utcnow()
        end = now + WINDOW
        points = self._rates()
        if not self.radar_online or points[-1][0] < end - STEP:
            return None
        total = 0.0
        for (time, rate), (next_time, next_rate) in pairwise(points):
            start, stop = max(time, now), min(next_time, end)
            if start >= stop:
                continue
            if rate is None or next_rate is None:
                # Missing data is not the same as dry.
                return None
            middle = start + (stop - start) / 2
            share = (middle - time) / (next_time - time)
            average = rate + (next_rate - rate) * share
            total += average * ((stop - start) / timedelta(hours=1))
        return round(total, 2)

    @property
    def minutes_to_precipitation(self) -> int | None:
        """Return minutes until precipitation, 0 during precipitation."""
        if not self.radar_online:
            return None
        for index, (time, rate) in enumerate(self._upcoming_rates()):
            if rate:
                return _minutes_until(time) if index else 0
        return None

    @property
    def minutes_to_dry(self) -> int | None:
        """Return minutes until the precipitation that is falling now stops."""
        if self.minutes_to_precipitation != 0:
            return None
        for time, rate in self._upcoming_rates():
            if not rate:
                # Missing data is not the same as dry.
                return None if rate is None else _minutes_until(time)
        return None


def _minutes_until(time: datetime) -> int:
    """Return whole minutes until a later time, at least 1."""
    return max(1, round((time - dt_util.utcnow()).total_seconds() / 60))
