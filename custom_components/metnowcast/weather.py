"""Support for met.no nowcast weather service."""
from __future__ import annotations
import json
from typing import Any

from homeassistant.components.weather import (
    Forecast,
    SingleCoordinatorWeatherEntity,
    WeatherEntityFeature,
)
from homeassistant.const import (
    UnitOfPrecipitationDepth,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    ATTR_DEMO_DATA,
    ATTR_FORECAST_JSON,
    ATTR_HAS_PRECIPITATION,
    ATTR_LAT,
    ATTR_LONG,
    ATTR_RADAR_COVERAGE,
    ATTR_RADAR_ONLINE,
    ATTRIBUTION,
    CONDITIONS_MAP,
)
from .coordinator import MetConfigEntry, MetCoordinator
from .entity import get_device_info

# The coordinator fetches the data, so updates need no limit
PARALLEL_UPDATES = 0

# Met.no gives the rate in mm/h, for every five minutes.
STEPS_PER_HOUR = 12


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MetConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Setup weather platform."""
    async_add_entities([NowcastWeather(entry.runtime_data)])


def format_condition(condition: str) -> str:
    """Return condition from dict CONDITIONS_MAP."""
    for key, value in CONDITIONS_MAP.items():
        if condition in value:
            return key
    return condition


def get_details(step: dict[str, Any]) -> dict[str, Any]:
    """Return the values of a step. Met.no may leave out any of them."""
    return step["data"]["instant"]["details"]


def get_condition(step: dict[str, Any]) -> str | None:
    """Return the condition of a step."""
    summary = step["data"].get("next_1_hours", {}).get("summary", {})
    symbol = summary.get("symbol_code")
    return format_condition(symbol) if symbol else None


class NowcastWeather(SingleCoordinatorWeatherEntity[MetCoordinator]):
    """Representation of the nowcast for a location."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True
    _attr_name = None
    _attr_native_precipitation_unit = UnitOfPrecipitationDepth.MILLIMETERS
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_wind_speed_unit = UnitOfSpeed.METERS_PER_SECOND
    _attr_supported_features = WeatherEntityFeature.FORECAST_HOURLY
    _unrecorded_attributes = frozenset({ATTR_FORECAST_JSON, ATTR_LAT, ATTR_LONG})

    def __init__(self, coordinator: MetCoordinator) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = get_device_info(entry)

    @property
    def _current(self) -> dict[str, Any]:
        """Return the current values."""
        return get_details(self.coordinator.timeseries[0])

    @property
    def condition(self) -> str | None:
        """Return the current condition."""
        return get_condition(self.coordinator.timeseries[0])

    @property
    def native_temperature(self) -> float | None:
        """Return the temperature."""
        return self._current.get("air_temperature")

    @property
    def native_apparent_temperature(self) -> float | None:
        """Return what the temperature feels like."""
        return self._current.get("apparent_air_temperature")

    @property
    def uv_index(self) -> float | None:
        """Return the UV index for a clear sky. Met.no does not include clouds."""
        return self._current.get("ultraviolet_index_clear_sky")

    @property
    def humidity(self) -> float | None:
        """Return the humidity."""
        return self._current.get("relative_humidity")

    @property
    def native_wind_speed(self) -> float | None:
        """Return the wind speed."""
        return self._current.get("wind_speed")

    @property
    def native_wind_gust_speed(self) -> float | None:
        """Return the wind gust speed."""
        return self._current.get("wind_speed_of_gust")

    @property
    def wind_bearing(self) -> float | None:
        """Return the wind direction."""
        return self._current.get("wind_from_direction")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the state attributes."""
        coordinator = self.coordinator
        return {
            ATTR_RADAR_COVERAGE: coordinator.radar_coverage,
            ATTR_HAS_PRECIPITATION: any(
                get_details(step).get("precipitation_rate")
                for step in coordinator.timeseries
            ),
            ATTR_RADAR_ONLINE: coordinator.radar_online,
            ATTR_FORECAST_JSON: self._forecast_json(),
            ATTR_DEMO_DATA: coordinator.demo_scenario,
            ATTR_LONG: coordinator.lon,
            ATTR_LAT: coordinator.lat,
        }

    def _forecast_json(self) -> str:
        """Return the forecast for cards. Precipitation is the rate in mm/h.

        Dashboards depend on these names and units, so keep them as they are.
        """
        forecast = []
        for step in self.coordinator.timeseries:
            details = get_details(step)
            item = {
                "temperature": details.get("air_temperature"),
                "precipitation": details.get("precipitation_rate"),
                "datetime": step["time"],
            }
            if item["temperature"] is not None:
                item.update(
                    relative_humidity=details.get("relative_humidity"),
                    wind_bearing=details.get("wind_from_direction"),
                    wind_speed=details.get("wind_speed"),
                    wind_speed_of_gust=details.get("wind_speed_of_gust"),
                    condition=get_condition(step),
                )
            forecast.append(item)
        return json.dumps(forecast)

    @callback
    def _async_forecast_hourly(self) -> list[Forecast] | None:
        """Return the forecast in native units. Precipitation is an amount."""
        forecast = []
        for step in self.coordinator.timeseries:
            details = get_details(step)
            rate = details.get("precipitation_rate")
            forecast.append(
                Forecast(
                    datetime=step["time"],
                    condition=get_condition(step),
                    native_temperature=details.get("air_temperature"),
                    native_apparent_temperature=details.get(
                        "apparent_air_temperature"
                    ),
                    uv_index=details.get("ultraviolet_index_clear_sky"),
                    native_precipitation=(
                        None if rate is None else round(rate / STEPS_PER_HOUR, 3)
                    ),
                    humidity=details.get("relative_humidity"),
                    wind_bearing=details.get("wind_from_direction"),
                    native_wind_speed=details.get("wind_speed"),
                    native_wind_gust_speed=details.get("wind_speed_of_gust"),
                )
            )
        return forecast
