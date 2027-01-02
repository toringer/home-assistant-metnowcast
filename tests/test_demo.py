"""Test the demo data."""
import json
from datetime import datetime

import pytest

from custom_components.metnowcast.const import DEMO_SCENARIOS

WEATHER = "weather.met_no_nowcast_oslo"
EXPECTED = "binary_sensor.met_no_nowcast_oslo_precipitation_expected"
TIME = "sensor.met_no_nowcast_oslo_time_to_precipitation"
DRY = "sensor.met_no_nowcast_oslo_time_to_dry"


@pytest.mark.parametrize(
    ("scenario", "condition", "expected", "minutes", "dry"),
    [
        ("rain_soon", "rainy", "on", "20", "unknown"),
        ("rain_stopping", "rainy", "on", "0", "30"),
        ("snow_soon", "snowy", "on", "20", "unknown"),
        ("dry", "cloudy", "off", "unknown", "unknown"),
        ("radar_unavailable", "cloudy", "unknown", "unknown", "unknown"),
    ],
)
async def test_scenarios(
    hass,
    aioclient_mock,
    freezer,
    make_entry,
    scenario,
    condition,
    expected,
    minutes,
    dry,
):
    """Every entity follows the scenario, without calling met.no."""
    entry = make_entry(options={"demo_data": scenario})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    state = hass.states.get(WEATHER)
    assert state.state == condition
    assert state.attributes["demo_data"] == scenario
    assert state.attributes["radar_online"] is (scenario != "radar_unavailable")
    assert state.attributes["has_precipitation"] is (expected == "on")
    assert hass.states.get(EXPECTED).state == expected
    assert hass.states.get(TIME).state == minutes
    assert hass.states.get(DRY).state == dry
    assert state.attributes["apparent_temperature"] < state.attributes["temperature"]
    assert state.attributes["uv_index"] == 1.2
    assert aioclient_mock.call_count == 0

    forecast = json.loads(state.attributes["forecast_json"])
    first, last = (datetime.fromisoformat(forecast[i]["datetime"]) for i in (0, -1))
    assert (last - first).total_seconds() >= 95 * 60


async def test_changing_the_option_reloads(hass, make_entry):
    """Choosing another scenario takes effect right away."""
    entry = make_entry(options={"demo_data": "dry"})
    assert await hass.config_entries.async_setup(entry.entry_id)
    for scenario in DEMO_SCENARIOS:
        flow = await hass.config_entries.options.async_init(entry.entry_id)
        await hass.config_entries.options.async_configure(
            flow["flow_id"], {"demo_data": scenario}
        )
        await hass.async_block_till_done()
        assert hass.states.get(WEATHER).attributes["demo_data"] == scenario
