"""Met.no API."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime
import logging
from typing import Any
from aiohttp import ClientError, ClientTimeout
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey
from .const import DOMAIN, VERSION, CannotConnect, NotFound


_LOGGER = logging.getLogger(__name__)

BASE_URL = "https://aa015h6buqvih86i1.api.met.no/weatherapi/nowcast/2.0"
REQUEST_HEADER = {
    "User-Agent": f"home-assistant-metnowcast/{VERSION} https://github.com/toringer/home-assistant-metnowcast"
}
REQUEST_TIMEOUT = ClientTimeout(total=10)
# 404 and 422 are returned for coordinates outside the area met.no covers.
OUTSIDE_AREA = (404, 422)


@dataclass
class CachedResponse:
    """The latest response for a location."""

    data: dict[str, Any]
    last_modified: str | None
    expires: datetime | None


class MetApi:
    """Met.no API, shared by all locations."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Init with Home Assistant instance."""
        self._hass = hass
        self._cache: dict[tuple[float, float], CachedResponse] = {}
        self._deprecation_logged = False

    async def get_now_cast(self, lat: float, lon: float) -> dict[str, Any]:
        """Get the nowcast.

        The terms of met.no ask clients not to repeat a request before the
        response expires, and to send If-Modified-Since after that.
        """
        cached = self._cache.get((lat, lon))
        if cached and cached.expires and dt_util.utcnow() < cached.expires:
            return cached.data

        headers = dict(REQUEST_HEADER)
        if cached and cached.last_modified:
            headers["If-Modified-Since"] = cached.last_modified

        session = async_get_clientsession(self._hass)
        try:
            async with session.get(
                url=f"{BASE_URL}/complete",
                params={"lat": lat, "lon": lon},
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            ) as response:
                expires = _parse_date(response.headers.get("Expires"))
                if response.status == 304 and cached:
                    cached.expires = expires
                    return cached.data
                if response.status in OUTSIDE_AREA:
                    raise NotFound(f"Met.no has no data for {lat}, {lon}")
                if response.status not in (200, 203):
                    raise CannotConnect(f"Met.no answered with {response.status}")
                if response.status == 203 and not self._deprecation_logged:
                    self._deprecation_logged = True
                    _LOGGER.warning(
                        "This version of the met.no API is deprecated and will be"
                        " removed. Check for an update of the integration"
                    )
                data = await response.json()
                last_modified = response.headers.get("Last-Modified")
        except (ClientError, TimeoutError) as err:
            raise CannotConnect(f"Could not reach met.no: {err!r}") from err

        self._cache[lat, lon] = CachedResponse(data, last_modified, expires)
        return data


def _parse_date(value: str | None) -> datetime | None:
    """Parse the date of a HTTP header."""
    if not value:
        return None
    try:
        return dt_util.as_utc(parsedate_to_datetime(value))
    except ValueError:
        return None


DATA_API: HassKey[MetApi] = HassKey(DOMAIN)


@callback
def async_get_api(hass: HomeAssistant) -> MetApi:
    """Return the shared client."""
    if DATA_API not in hass.data:
        hass.data[DATA_API] = MetApi(hass)
    return hass.data[DATA_API]
