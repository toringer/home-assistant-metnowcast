"""Test the entities with data from met.no."""
import json
from datetime import timedelta

import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.metnowcast.weather import NowcastWeather

from .conftest import URL, nowcast

WEATHER = "weather.met_no_nowcast_oslo"
EXPECTED = "binary_sensor.met_no_nowcast_oslo_precipitation_expected"
TIME = "sensor.met_no_nowcast_oslo_time_to_precipitation"
DRY = "sensor.met_no_nowcast_oslo_time_to_dry"
AMOUNT = "sensor.met_no_nowcast_oslo_precipitation_next_90_minutes"


async def setup(hass, aioclient_mock, make_entry, data):
    aioclient_mock.get(URL, json=data)
    assert await hass.config_entries.async_setup(make_entry().entry_id)
    await hass.async_block_till_done()


async def tick(hass, freezer, **delta):
    freezer.tick(timedelta(**delta))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_weather(hass, aioclient_mock, make_entry):
    await setup(hass, aioclient_mock, make_entry, nowcast([0, 3, None]))
    state = hass.states.get(WEATHER)
    assert state.state == "rainy"
    assert state.attributes["friendly_name"] == "Met.no Nowcast: Oslo"
    assert state.attributes["temperature"] == 8
    assert state.attributes["apparent_temperature"] == 5.5
    assert state.attributes["uv_index"] == 1.2
    assert state.attributes["humidity"] == 85
    assert state.attributes["wind_bearing"] == 225
    assert state.attributes["wind_gust_speed"] == 21.6

    # The attribute used by the card stays in mm/h.
    rates = [x["precipitation"] for x in json.loads(state.attributes["forecast_json"])]
    assert rates == [0, 3, None]

    response = await hass.services.async_call(
        "weather",
        "get_forecasts",
        {"entity_id": WEATHER, "type": "hourly"},
        blocking=True,
        return_response=True,
    )
    forecast = response[WEATHER]["forecast"]
    # 3 mm/h for five minutes is 0.25 mm.
    assert [item.get("precipitation") for item in forecast] == [0, 0.25, None]
    assert forecast[0]["temperature"] == 8
    assert forecast[0]["apparent_temperature"] == 5.5
    assert forecast[0]["uv_index"] == 1.2
    assert forecast[0]["humidity"] == 85
    assert forecast[0]["wind_gust_speed"] == 21.6


async def test_missing_values(hass, aioclient_mock, make_entry):
    """Met.no may leave out values. The entity then stays available."""
    data = nowcast([None], coverage="temporarily unavailable", symbol=None)
    data["properties"]["timeseries"][0]["data"]["instant"]["details"] = {}
    await setup(hass, aioclient_mock, make_entry, data)
    state = hass.states.get(WEATHER)
    assert state.state == "unknown"
    assert state.attributes.get("temperature") is None
    assert state.attributes.get("apparent_temperature") is None
    assert state.attributes.get("uv_index") is None
    assert hass.states.get(EXPECTED).state == "unknown"
    assert hass.states.get(TIME).state == "unknown"


async def test_forecast_is_pushed(
    hass, aioclient_mock, freezer, make_entry, hass_ws_client
):
    """Open dashboards get every new forecast."""
    await setup(hass, aioclient_mock, make_entry, nowcast([0] * 20))
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {
            "type": "weather/subscribe_forecast",
            "entity_id": WEATHER,
            "forecast_type": "hourly",
        }
    )
    assert (await client.receive_json())["success"]
    first = (await client.receive_json())["event"]["forecast"]
    assert first[0]["precipitation"] == 0

    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, json=nowcast([12] * 20))
    await tick(hass, freezer, minutes=8)
    second = (await client.receive_json())["event"]["forecast"]
    assert second[0]["precipitation"] == 1


async def test_countdown(hass, aioclient_mock, freezer, make_entry):
    """The countdown runs between updates from met.no."""
    await setup(hass, aioclient_mock, make_entry, nowcast([0, 0, 0, 1, 0, 0]))
    assert hass.states.get(EXPECTED).state == "on"
    assert hass.states.get(TIME).state == "15"
    assert hass.states.get(TIME).attributes["unit_of_measurement"] == "min"
    await tick(hass, freezer, minutes=2)
    assert hass.states.get(TIME).state == "13"


async def test_precipitation_after_90_minutes_is_not_counted(
    hass, aioclient_mock, make_entry
):
    await setup(hass, aioclient_mock, make_entry, nowcast([0] * 20 + [1]))
    assert hass.states.get(EXPECTED).state == "off"
    assert hass.states.get(TIME).state == "unknown"


async def test_unavailable_when_met_no_fails(
    hass, aioclient_mock, freezer, make_entry
):
    await setup(hass, aioclient_mock, make_entry, nowcast([0] * 20))
    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, status=500)
    await tick(hass, freezer, minutes=8)
    for entity_id in (WEATHER, EXPECTED, TIME, DRY, AMOUNT):
        assert hass.states.get(entity_id).state == "unavailable"


def test_large_attributes_are_not_recorded():
    assert "forecast_json" in NowcastWeather._unrecorded_attributes


@pytest.mark.parametrize(
    ("rates", "to_precipitation", "to_dry"),
    [
        ([0] * 20, "unknown", "unknown"),
        # Only counts for precipitation that is falling now
        ([0, 0, 1, 0, 0], "10", "unknown"),
        ([1, 1, 1, 0, 0], "0", "15"),
        # A short break counts, like on the card
        ([1, 0, 1, 1, 1], "0", "5"),
        ([1] * 23, "0", "unknown"),
        ([1] * 20 + [0], "0", "unknown"),
        # Missing data is not the same as dry
        ([1, None, 0], "0", "unknown"),
    ],
)
async def test_time_to_dry(
    hass, aioclient_mock, freezer, make_entry, rates, to_precipitation, to_dry
):
    await setup(hass, aioclient_mock, make_entry, nowcast(rates))
    assert hass.states.get(TIME).state == to_precipitation
    assert hass.states.get(DRY).state == to_dry


async def test_time_to_dry_counts_down(hass, aioclient_mock, freezer, make_entry):
    await setup(hass, aioclient_mock, make_entry, nowcast([1, 1, 0, 0]))
    assert hass.states.get(DRY).state == "10"
    await tick(hass, freezer, minutes=3)
    assert hass.states.get(DRY).state == "7"


async def test_first_step_is_now(hass, aioclient_mock, freezer, make_entry):
    """The first step from met.no can be a few minutes ahead."""
    start = dt_util.utcnow() + timedelta(minutes=3)
    await setup(hass, aioclient_mock, make_entry, nowcast([1, 1, 0], start=start))
    assert hass.states.get(TIME).state == "0"
    assert hass.states.get(DRY).state == "13"


@pytest.mark.parametrize(
    ("rates", "amount"),
    [
        ([0] * 23, 0),
        # 90 minutes of 2 mm/h
        ([2] * 23, 3),
        # Precipitation after 90 minutes is not counted
        ([0] * 19 + [12] * 4, 0),
        # Missing data is not the same as dry
        ([1, None] + [1] * 21, None),
        ([1] * 10, None),
        # Missing data after the period does not matter
        ([2] * 20 + [None], 3),
    ],
)
async def test_precipitation_amount(
    hass, aioclient_mock, freezer, make_entry, rates, amount
):
    await setup(hass, aioclient_mock, make_entry, nowcast(rates))
    state = hass.states.get(AMOUNT)
    assert state.attributes["device_class"] == "precipitation"
    assert state.attributes["unit_of_measurement"] == "mm"
    if amount is None:
        assert state.state == "unknown"
    else:
        assert float(state.state) == amount


async def test_precipitation_amount_follows_the_time(
    hass, aioclient_mock, freezer, make_entry
):
    """Only what is left of the precipitation is counted."""
    await setup(hass, aioclient_mock, make_entry, nowcast([6, 6, 6] + [0] * 20))
    # Ten minutes of 6 mm/h, and five minutes while it falls to zero
    assert float(hass.states.get(AMOUNT).state) == 1.25
    await tick(hass, freezer, minutes=5)
    assert float(hass.states.get(AMOUNT).state) == 0.75


async def test_precipitation_amount_needs_the_radar(hass, aioclient_mock, make_entry):
    data = nowcast([1] * 23, "temporarily unavailable")
    await setup(hass, aioclient_mock, make_entry, data)
    assert hass.states.get(AMOUNT).state == "unknown"
