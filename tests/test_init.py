"""Test setup, unload and migration."""
import pytest
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr, entity_registry as er

from custom_components.metnowcast.const import DOMAIN

from .conftest import URL, nowcast


def card_urls(hass):
    return [url for url in hass.data[DATA_EXTRA_MODULE_URL].urls if DOMAIN in url]


async def test_card_is_loaded_until_the_last_location_is_removed(
    hass, aioclient_mock, make_entry
):
    aioclient_mock.get(URL, json=nowcast([0] * 20))
    first, second = make_entry(), make_entry("Bergen", 60.39, 5.32)
    assert await hass.config_entries.async_setup(first.entry_id)
    await hass.async_block_till_done()
    assert second.state is ConfigEntryState.LOADED
    assert len(card_urls(hass)) == 1

    assert await hass.config_entries.async_unload(first.entry_id)
    assert len(card_urls(hass)) == 1
    assert await hass.config_entries.async_unload(second.entry_id)
    assert not card_urls(hass)
    assert await hass.config_entries.async_setup(first.entry_id)
    assert len(card_urls(hass)) == 1


async def test_setup_is_retried(hass, aioclient_mock, make_entry):
    aioclient_mock.get(URL, status=500)
    entry = make_entry()
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_two_locations_with_the_same_name(hass, aioclient_mock, make_entry):
    aioclient_mock.get(URL, json=nowcast([0] * 20))
    entries = [make_entry(), make_entry(lat=59.95)]
    await hass.config_entries.async_setup(entries[0].entry_id)
    await hass.async_block_till_done()
    assert len(hass.states.async_all("weather")) == 2


@pytest.mark.parametrize("version", [(1, 1), (2, 0), (2, 1), (2, 2)])
async def test_migration_keeps_entities(hass, aioclient_mock, make_entry, version):
    """Entities and devices used to be identified by the location name."""
    aioclient_mock.get(URL, json=nowcast([0] * 20))
    entry = make_entry(lat=59.912345, version=version[0], minor_version=version[1])
    registry, devices = er.async_get(hass), dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, "Oslo")}
    )
    entity = registry.async_get_or_create(
        "weather",
        DOMAIN,
        "nowcast-Oslo",
        config_entry=entry,
        device_id=device.id,
        suggested_object_id="my_own_id",
    )

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert (entry.version, entry.minor_version) == (2, 3)
    migrated = registry.async_get(entity.entity_id)
    assert migrated.unique_id == entry.entry_id
    assert migrated.device_id == device.id
    assert hass.states.get("weather.my_own_id").state == "rainy"
    assert len(dr.async_entries_for_config_entry(devices, entry.entry_id)) == 1
    if version[0] == 1:
        assert entry.data["latitude"] == 59.9123


async def test_migration_separates_locations_with_the_same_name(
    hass, aioclient_mock, make_entry
):
    """The second location never got an entity, but shared the device."""
    aioclient_mock.get(URL, json=nowcast([0] * 20))
    first = make_entry(minor_version=2)
    second = make_entry(lat=59.95, minor_version=2)
    registry, devices = er.async_get(hass), dr.async_get(hass)
    for entry in (first, second):
        device = devices.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={(DOMAIN, "Oslo")}
        )
    registry.async_get_or_create(
        "weather", DOMAIN, "nowcast-Oslo", config_entry=first, device_id=device.id
    )

    await hass.config_entries.async_setup(first.entry_id)
    await hass.async_block_till_done()

    assert second.state is ConfigEntryState.LOADED
    assert len(hass.states.async_all("weather")) == 2
    device_ids = set()
    for entry in (first, second):
        linked = dr.async_entries_for_config_entry(devices, entry.entry_id)
        assert [item.identifiers for item in linked] == [{(DOMAIN, entry.entry_id)}]
        device_ids.add(linked[0].id)
    assert len(device_ids) == 2


@pytest.mark.parametrize(
    ("name", "minor_version", "options"),
    [
        ("debug", 1, {"demo_data": "rain_soon"}),
        ("debug", 2, {}),
        ("Oslo", 1, {}),
    ],
)
async def test_debug_location_gets_demo_data(
    hass, aioclient_mock, make_entry, name, minor_version, options
):
    aioclient_mock.get(URL, json=nowcast([0] * 20))
    entry = make_entry(name, minor_version=minor_version)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.options == options
