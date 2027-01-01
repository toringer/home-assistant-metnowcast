"""Binary sensor for expected precipitation."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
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
    """Set up the binary sensor."""
    async_add_entities(
        [PrecipitationExpected(entry.runtime_data, "precipitation_expected")]
    )


class PrecipitationExpected(CountdownEntity, BinarySensorEntity):
    """On when there is precipitation now or in the next 90 minutes."""

    @property
    def is_on(self) -> bool | None:
        """Return if precipitation is expected."""
        return self.coordinator.precipitation_expected
