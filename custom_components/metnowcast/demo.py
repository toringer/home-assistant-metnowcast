"""Demo data in the same format as the met.no nowcast API."""
from __future__ import annotations
from datetime import datetime, timedelta
from typing import Any
from .const import (
    DEMO_DRY,
    DEMO_RADAR_UNAVAILABLE,
    DEMO_RAIN_SOON,
    DEMO_RAIN_STOPPING,
    DEMO_SNOW_SOON,
)

STEP = timedelta(minutes=5)
STEPS = 23

# Precipitation rate in mm/h for each five minute step. Missing steps are dry.
STARTS_IN_20_MINUTES = [0, 0, 0, 0, 0.6, 1.8, 3.2, 4.4, 4.8, 4.1, 3.0, 2.2, 1.2, 0.5]
STOPS_IN_30_MINUTES = [3.6, 3.9, 3.1, 2.0, 1.1, 0.4]

# Precipitation rates, symbol, air temperature and what it feels like
SCENARIOS = {
    DEMO_RAIN_SOON: (STARTS_IN_20_MINUTES, "rain", 8.0, 5.5),
    DEMO_RAIN_STOPPING: (STOPS_IN_30_MINUTES, "rain", 8.0, 5.5),
    DEMO_SNOW_SOON: (STARTS_IN_20_MINUTES, "snow", -2.0, -6.5),
    DEMO_DRY: ([], "cloudy", 8.0, 5.5),
    DEMO_RADAR_UNAVAILABLE: (None, "cloudy", 8.0, 5.5),
}


def get_demo_data(scenario: str, now: datetime) -> dict[str, Any]:
    """Return a nowcast for the scenario, starting now."""
    rates, symbol, temperature, feels_like = SCENARIOS[scenario]
    timeseries = []
    for step in range(STEPS):
        details = {}
        if rates is not None:
            details["precipitation_rate"] = rates[step] if step < len(rates) else 0
        timeseries.append(
            {
                "time": (now + step * STEP).isoformat(),
                "data": {"instant": {"details": details}},
            }
        )

    # Like met.no, only the first step has more than precipitation.
    first = timeseries[0]["data"]
    first["instant"]["details"].update(
        air_temperature=temperature,
        apparent_air_temperature=feels_like,
        ultraviolet_index_clear_sky=1.2,
        relative_humidity=85.0,
        wind_from_direction=225.0,
        wind_speed=3.5,
        wind_speed_of_gust=6.0,
    )
    first["next_1_hours"] = {"summary": {"symbol_code": symbol}}

    coverage = "ok" if rates is not None else "temporarily unavailable"
    return {
        "properties": {
            "meta": {"radar_coverage": coverage},
            "timeseries": timeseries,
        }
    }
