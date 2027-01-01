from datetime import timedelta
import logging

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import CONF_DEMO_DATA, DEMO_OFF, NotFound
from .demo import get_demo_data

_LOGGER = logging.getLogger(__name__)


class MetCoordinator(DataUpdateCoordinator):
    """Met coordinator."""

    def __init__(self, hass, config_entry, name, lat, long, met_api):
        """Initialize my coordinator."""
        self.demo_scenario = config_entry.options.get(CONF_DEMO_DATA, DEMO_OFF)
        is_demo = self.demo_scenario != DEMO_OFF
        super().__init__(
            hass,
            _LOGGER,
            # Name of the data. For logging purposes.
            name=name,
            config_entry=config_entry,
            # Polling interval. Will only be polled if there are subscribers.
            # Demo data is relative to now, so it is refreshed more often.
            update_interval=timedelta(minutes=1 if is_demo else 7),
        )
        self._metApi = met_api
        self.lat = lat
        self.long = long


    async def _async_update_data(self):
        """Fetch data from API endpoint."""
        if self.demo_scenario != DEMO_OFF:
            return get_demo_data(self.demo_scenario, dt_util.utcnow())
        _LOGGER.debug("Fetching data from %s, %s", self.lat, self.long)
        try:
            # TimeoutError and aiohttp.ClientError are already handled by
            # the data update coordinator.
            return await self._metApi.get_now_cast(self.lat, self.long)
        except NotFound as err:
            raise UpdateFailed("Met.no returned an error response") from err
