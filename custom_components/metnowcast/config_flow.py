"""Config flow for Met.no Nowcast integration."""
from __future__ import annotations
import logging
from typing import Any
import voluptuous as vol
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
    OptionsFlowWithReload,
)
from homeassistant.const import (
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LONGITUDE,
    CONF_NAME,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    LocationSelector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
from .const import (
    CONF_DEMO_DATA,
    DEMO_OFF,
    DEMO_SCENARIOS,
    DOMAIN,
    CannotConnect,
    NoCoverage,
    NotFound,
)
from .met_api import async_get_api

_LOGGER = logging.getLogger(__name__)
LOCATION_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): TextSelector(),
        vol.Required(CONF_LOCATION): LocationSelector(),
    }
)


async def validate_location(hass: HomeAssistant, lat: float, lon: float) -> None:
    """Check that met.no has a nowcast for the location."""
    forecast = await async_get_api(hass).get_now_cast(lat, lon)
    if forecast["properties"]["meta"]["radar_coverage"] == "no coverage":
        raise NoCoverage


class MetNowcastConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Nowcast."""

    VERSION = 2
    MINOR_VERSION = 3

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Create the options flow."""
        return MetNowcastOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add a location. Suggests the home location."""
        config = self.hass.config
        return await self._async_location_step(
            "user",
            user_input,
            {
                CONF_NAME: config.location_name,
                CONF_LATITUDE: config.latitude,
                CONF_LONGITUDE: config.longitude,
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Rename or move a location."""
        return await self._async_location_step(
            "reconfigure", user_input, self._get_reconfigure_entry().data
        )

    async def _async_location_step(
        self, step_id: str, user_input: dict[str, Any] | None, current: dict[str, Any]
    ) -> ConfigFlowResult:
        """Ask for a location, and check it."""
        errors: dict[str, str] = {}
        if user_input is not None:
            # reduce to 4 decimals for privacy
            lat = round(user_input[CONF_LOCATION][CONF_LATITUDE], 4)
            lon = round(user_input[CONF_LOCATION][CONF_LONGITUDE], 4)
            current = {
                CONF_NAME: user_input[CONF_NAME],
                CONF_LATITUDE: lat,
                CONF_LONGITUDE: lon,
            }
            unique_id = f"{lat}{lon}"
            existing = await self.async_set_unique_id(unique_id)
            if existing and not (
                self.source == SOURCE_RECONFIGURE
                and existing.entry_id == self._get_reconfigure_entry().entry_id
            ):
                return self.async_abort(reason="already_configured")

            try:
                await validate_location(self.hass, lat, lon)
            except NotFound:
                errors["base"] = "not_found"
            except NoCoverage:
                errors["base"] = "no_coverage"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                if self.source == SOURCE_RECONFIGURE:
                    return self.async_update_reload_and_abort(
                        self._get_reconfigure_entry(),
                        unique_id=unique_id,
                        title=current[CONF_NAME],
                        data=current,
                    )
                return self.async_create_entry(title=current[CONF_NAME], data=current)

        suggested = {
            CONF_NAME: current[CONF_NAME],
            CONF_LOCATION: {
                CONF_LATITUDE: current[CONF_LATITUDE],
                CONF_LONGITUDE: current[CONF_LONGITUDE],
            },
        }
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(LOCATION_SCHEMA, suggested),
            errors=errors,
        )


class MetNowcastOptionsFlow(OptionsFlowWithReload):
    """Handle options for a location."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose demo data."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        current = self.config_entry.options.get(CONF_DEMO_DATA, DEMO_OFF)
        selector = SelectSelector(
            SelectSelectorConfig(
                options=[DEMO_OFF, *DEMO_SCENARIOS],
                mode=SelectSelectorMode.LIST,
                translation_key=CONF_DEMO_DATA,
            )
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {vol.Required(CONF_DEMO_DATA, default=current): selector}
            ),
        )
