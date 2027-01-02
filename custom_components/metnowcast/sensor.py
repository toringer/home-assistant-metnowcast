"""Sensors for a location."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfPrecipitationDepth, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import MetConfigEntry
from .entity import CountdownEntity

# The coordinator fetches the data, so updates need no limit
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MetConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    async_add_entities(
        [
            TimeToPrecipitation(entry.runtime_data, "time_to_precipitation"),
            TimeToDry(entry.runtime_data, "time_to_dry"),
            PrecipitationAmount(entry.runtime_data, "precipitation_amount"),
        ]
    )


class CountdownSensor(CountdownEntity, SensorEntity):
    """A number of minutes."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_display_precision = 0


class TimeToPrecipitation(CountdownSensor):
    """Minutes until precipitation, 0 during precipitation."""

    @property
    def native_value(self) -> int | None:
        """Return the number of minutes."""
        return self.coordinator.minutes_to_precipitation


class TimeToDry(CountdownSensor):
    """Minutes until the precipitation that is falling now stops."""

    @property
    def native_value(self) -> int | None:
        """Return the number of minutes."""
        return self.coordinator.minutes_to_dry


class PrecipitationAmount(CountdownEntity, SensorEntity):
    """Precipitation in the next 90 minutes."""

    _attr_device_class = SensorDeviceClass.PRECIPITATION
    _attr_native_unit_of_measurement = UnitOfPrecipitationDepth.MILLIMETERS
    _attr_suggested_display_precision = 1

    @property
    def native_value(self) -> float | None:
        """Return the amount."""
        return self.coordinator.precipitation_amount
