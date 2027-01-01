"""Test adding and changing a location."""
import pytest
from homeassistant.data_entry_flow import FlowResultType

from custom_components.metnowcast.const import DOMAIN

from .conftest import URL, nowcast

OSLO = {"name": "Oslo", "location": {"latitude": 59.912345, "longitude": 10.75}}


async def test_add_location(hass, aioclient_mock):
    aioclient_mock.get(URL, json=nowcast([0] * 20))
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    home = {
        key.schema: (key.description or {}).get("suggested_value")
        for key in flow["data_schema"].schema
    }
    assert home == {
        "name": hass.config.location_name,
        "location": {
            "latitude": hass.config.latitude,
            "longitude": hass.config.longitude,
        },
    }
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], OSLO)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Oslo"
    assert result["data"] == {"name": "Oslo", "latitude": 59.9123, "longitude": 10.75}


@pytest.mark.parametrize(
    ("response", "error"),
    [
        ({"status": 422}, "not_found"),
        ({"status": 500}, "cannot_connect"),
        ({"exc": TimeoutError}, "cannot_connect"),
        ({"json": nowcast([None], coverage="no coverage")}, "no_coverage"),
        ({"json": {}}, "unknown"),
    ],
)
async def test_errors_can_be_corrected(hass, aioclient_mock, response, error):
    aioclient_mock.get(URL, **response)
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], OSLO)
    assert result["errors"] == {"base": error}

    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, json=nowcast([0] * 20))
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], OSLO)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_location_can_only_be_added_once(hass, aioclient_mock, make_entry):
    aioclient_mock.get(URL, json=nowcast([0] * 20))
    make_entry(lat=59.9123)
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], OSLO)
    assert result["reason"] == "already_configured"


async def test_reconfigure(hass, aioclient_mock, make_entry):
    """A location can be renamed and moved, and keeps its entity."""
    aioclient_mock.get(URL, json=nowcast([0] * 20))
    entry = make_entry()
    other = make_entry("Bergen", 60.39, 5.32)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    flow = await entry.start_reconfigure_flow(hass)
    taken = {"name": "X", "location": {"latitude": 60.39, "longitude": 5.32}}
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], taken)
    assert result["reason"] == "already_configured"
    assert other.title == "Bergen"

    flow = await entry.start_reconfigure_flow(hass)
    moved = {"name": "Cabin", "location": {"latitude": 61.1, "longitude": 10.4}}
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], moved)
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.title == "Cabin"
    assert entry.data == {"name": "Cabin", "latitude": 61.1, "longitude": 10.4}
    assert entry.unique_id == "61.110.4"
    state = hass.states.get("weather.met_no_nowcast_oslo")
    assert state.attributes["latitude"] == 61.1
    assert state.attributes["friendly_name"] == "Met.no Nowcast: Cabin"
