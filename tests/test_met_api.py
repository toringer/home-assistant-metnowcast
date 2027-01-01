"""Test the met.no client."""
from datetime import timedelta

import pytest
from homeassistant.util import dt as dt_util

from custom_components.metnowcast.const import CannotConnect, NotFound
from custom_components.metnowcast.met_api import MetApi

from .conftest import URL, nowcast

LAST_MODIFIED = "Fri, 01 Jan 2027 12:00:00 GMT"


def http_date(offset):
    return (dt_util.utcnow() + offset).strftime("%a, %d %b %Y %H:%M:%S GMT")


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (404, NotFound),
        (422, NotFound),
        (403, CannotConnect),
        (429, CannotConnect),
        (500, CannotConnect),
    ],
)
async def test_errors(hass, aioclient_mock, status, error):
    aioclient_mock.get(URL, status=status)
    with pytest.raises(error):
        await MetApi(hass).get_now_cast(59.91, 10.75)


async def test_connection_error(hass, aioclient_mock):
    aioclient_mock.get(URL, exc=TimeoutError)
    with pytest.raises(CannotConnect):
        await MetApi(hass).get_now_cast(59.91, 10.75)


async def test_deprecated_version_still_works(hass, aioclient_mock, caplog):
    """Met.no answers 203 for a while before it removes an API version."""
    aioclient_mock.get(URL, status=203, json=nowcast([0]))
    api = MetApi(hass)
    assert (await api.get_now_cast(59.91, 10.75))["properties"]
    await api.get_now_cast(59.91, 10.75)
    assert caplog.text.count("will be removed") == 1


async def test_no_request_before_expires(hass, aioclient_mock, freezer):
    aioclient_mock.get(
        URL,
        json=nowcast([0]),
        headers={
            "Expires": http_date(timedelta(minutes=3)),
            "Last-Modified": LAST_MODIFIED,
        },
    )
    api = MetApi(hass)
    first = await api.get_now_cast(59.91, 10.75)
    assert await api.get_now_cast(59.91, 10.75) == first
    assert aioclient_mock.call_count == 1

    # Another location is not served from the cache.
    await api.get_now_cast(60.39, 5.32)
    assert aioclient_mock.call_count == 2

    # When expired, met.no is asked whether anything changed.
    freezer.tick(timedelta(minutes=4))
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        URL, status=304, headers={"Expires": http_date(timedelta(minutes=3))}
    )
    assert await api.get_now_cast(59.91, 10.75) == first
    assert aioclient_mock.mock_calls[0][3]["If-Modified-Since"] == LAST_MODIFIED
    await api.get_now_cast(59.91, 10.75)
    assert aioclient_mock.call_count == 1
