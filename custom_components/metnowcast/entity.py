"""Shared parts of the entities."""
from __future__ import annotations
from datetime import datetime, timedelta

from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, DOMAIN, NAME
from .coordinator import MetConfigEntry, MetCoordinator


def get_device_info(entry: MetConfigEntry) -> DeviceInfo:
    """Return the device of a location."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        entry_type=DeviceEntryType.SERVICE,
        name=f"{NAME}: {entry.data[CONF_NAME]}",
        manufacturer="Met.no",
        model="Nowcast",
        configuration_url="https://www.met.no/en",
    )


class CountdownEntity(CoordinatorEntity[MetCoordinator]):
    """An entity that depends on the time as well as on the forecast."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(self, coordinator: MetCoordinator, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = get_device_info(entry)

    async def async_added_to_hass(self) -> None:
        """Update every minute, also between forecasts."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_time_interval(
                self.hass, self._async_minute_passed, timedelta(minutes=1)
            )
        )

    @callback
    def _async_minute_passed(self, now: datetime) -> None:
        self.async_write_ha_state()
