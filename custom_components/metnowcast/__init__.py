"""met.no now cast component."""
from __future__ import annotations
import logging
from pathlib import Path
from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.typing import ConfigType
from .const import CONF_DEMO_DATA, DEMO_RAIN_SOON, DOMAIN, VERSION
from .coordinator import MetConfigEntry, MetCoordinator

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.SENSOR,
    Platform.WEATHER,
]
_LOGGER = logging.getLogger(__name__)
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD_URL = "/metnowcast/metnowcast-card.js"
CARD_PATH = Path(__file__).parent / "frontend" / "metnowcast-card.js"
# The version makes browsers load the new file after an update
CARD_SCRIPT = f"{CARD_URL}?v={VERSION}"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard card."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(CARD_PATH), cache_headers=False)]
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: MetConfigEntry) -> bool:
    """Set up Met.no Nowcast entry."""
    # Load the card first, so dashboards can show it while met.no is unavailable.
    add_extra_js_url(hass, CARD_SCRIPT)

    coordinator = MetCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: MetConfigEntry) -> bool:
    """Handle removal of an entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded and not any(
        other.state is ConfigEntryState.LOADED
        for other in hass.config_entries.async_entries(DOMAIN)
        if other.entry_id != entry.entry_id
    ):
        remove_extra_js_url(hass, CARD_SCRIPT)
    return unloaded


async def async_migrate_entry(hass: HomeAssistant, entry: MetConfigEntry) -> bool:
    """Migrate old entry."""
    if entry.version > 2:
        # Downgraded from a newer, incompatible version
        return False

    _LOGGER.debug(
        "Migrating configuration from version %s.%s", entry.version, entry.minor_version
    )

    if entry.version == 1:
        data = {**entry.data}
        data[CONF_LATITUDE] = round(data[CONF_LATITUDE], 4)
        data[CONF_LONGITUDE] = round(data[CONF_LONGITUDE], 4)
        hass.config_entries.async_update_entry(
            entry, data=data, minor_version=0, version=2
        )

    if entry.minor_version < 2:
        # Demo data used to be enabled by naming the location "debug".
        options = {**entry.options}
        if entry.data[CONF_NAME] == "debug":
            options.setdefault(CONF_DEMO_DATA, DEMO_RAIN_SOON)
        hass.config_entries.async_update_entry(entry, options=options, minor_version=2)

    if entry.minor_version < 3:
        _migrate_identifiers(hass, entry)
        hass.config_entries.async_update_entry(entry, minor_version=3)

    _LOGGER.debug(
        "Migration to configuration version %s.%s successful",
        entry.version,
        entry.minor_version,
    )
    return True


@callback
def _migrate_identifiers(hass: HomeAssistant, entry: MetConfigEntry) -> None:
    """Identify the entity and device by the entry instead of by the name.

    Locations with the same name used to share a device, and only the first of
    them got an entity. That one keeps the device.
    """
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    has_entity = False
    for entity in er.async_entries_for_config_entry(entities, entry.entry_id):
        has_entity = True
        entities.async_update_entity(entity.entity_id, new_unique_id=entry.entry_id)

    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        if has_entity or len(device.config_entries) == 1:
            devices.async_update_device(
                device.id, new_identifiers={(DOMAIN, entry.entry_id)}
            )
        else:
            devices.async_update_device(
                device.id, remove_config_entry_id=entry.entry_id
            )
