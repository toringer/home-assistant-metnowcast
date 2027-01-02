"""Shared fixtures."""
from datetime import timedelta

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.metnowcast.const import DOMAIN
from custom_components.metnowcast.met_api import BASE_URL

URL = f"{BASE_URL}/complete"


def nowcast(rates, coverage="ok", symbol="rain", start=None, **details):
    """Return a met.no response with one rate for every five minutes."""
    start = start or dt_util.utcnow()
    timeseries = []
    for index, rate in enumerate(rates):
        values = {} if rate is None else {"precipitation_rate": rate}
        time = start + index * timedelta(minutes=5)
        timeseries.append(
            {"time": time.isoformat(), "data": {"instant": {"details": values}}}
        )
    first = timeseries[0]["data"]
    first["instant"]["details"].update(
        {
            "air_temperature": 8.0,
            "apparent_air_temperature": 5.5,
            "relative_humidity": 85.0,
            "ultraviolet_index_clear_sky": 1.2,
            "wind_from_direction": 225.0,
            "wind_speed": 3.5,
            "wind_speed_of_gust": 6.0,
            **details,
        }
    )
    if symbol:
        first["next_1_hours"] = {"summary": {"symbol_code": symbol}}
    return {
        "properties": {
            "meta": {"radar_coverage": coverage},
            "timeseries": timeseries,
        }
    }


@pytest.fixture
def make_entry(hass):
    """Return a factory for config entries."""

    def factory(name="Oslo", lat=59.91, lon=10.75, **kwargs):
        entry = MockConfigEntry(
            domain=DOMAIN,
            title=name,
            unique_id=f"{lat}{lon}",
            data={"name": name, "latitude": lat, "longitude": lon},
            **{"version": 2, "minor_version": 3, **kwargs},
        )
        entry.add_to_hass(hass)
        return entry

    return factory
