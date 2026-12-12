"""Config flow and options flow for Elica Getup integration."""
from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ElicaApiClient, ElicaAuthError, ElicaConnectionError
from .const import (
    CONF_APP_UUID,
    CONF_AUTO_CLOSE_ON_FAN_OFF,
    CONF_DEVICE_NAME,
    CONF_MOVEMENT_DURATION,
    CONF_SCAN_INTERVAL,
    DEFAULT_AUTO_CLOSE_ON_FAN_OFF,
    DEFAULT_DEVICE_NAME,
    DEFAULT_MOVEMENT_DURATION,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(
            CONF_USERNAME,
            description={"suggested_value": "your.email@example.com"},
        ): str,
        vol.Required(CONF_PASSWORD): str,
        vol.Required(
            CONF_APP_UUID,
            description={"suggested_value": "af3c7b5d2f17b6da"},
        ): str,
        vol.Required(CONF_DEVICE_NAME, default=DEFAULT_DEVICE_NAME): str,
    }
)


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    """Validate user input by authenticating against the Elica cloud API."""
    session = async_get_clientsession(hass)
    client = ElicaApiClient(
        session=session,
        username=data[CONF_USERNAME],
        password=data[CONF_PASSWORD],
        app_uuid=data[CONF_APP_UUID],
    )
    try:
        await client.async_authenticate(force=True)
    except ElicaAuthError as err:
        raise InvalidAuth from err
    except ElicaConnectionError as err:
        raise CannotConnect from err

    return {"title": data.get(CONF_DEVICE_NAME) or DEFAULT_DEVICE_NAME}


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Elica Getup."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> ElicaOptionsFlowHandler:
        """Create the options flow handler."""
        return ElicaOptionsFlowHandler()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial configuration step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                info = await validate_input(self.hass, user_input)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception during Elica setup")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(user_input[CONF_USERNAME].strip().lower())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=info["title"], data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> FlowResult:
        """Handle re-authentication when Elica credentials stop working."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm updated credentials for an existing entry."""
        errors: dict[str, str] = {}
        reauth_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        if reauth_entry is None:
            return self.async_abort(reason="reauth_failed")

        if user_input is not None:
            updated_data = {**reauth_entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]}
            try:
                await validate_input(self.hass, updated_data)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception during Elica reauth")
                errors["base"] = "unknown"
            else:
                self.hass.config_entries.async_update_entry(
                    reauth_entry, data=updated_data
                )
                await self.hass.config_entries.async_reload(reauth_entry.entry_id)
                return self.async_abort(reason="reauth_successful")

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            description_placeholders={
                CONF_USERNAME: reauth_entry.data.get(CONF_USERNAME, "")
            },
            errors=errors,
        )


class ElicaOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options flow for Elica Getup."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage Elica Getup options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(vol.Coerce(int), vol.Range(min=15, max=300)),
                vol.Required(
                    CONF_MOVEMENT_DURATION,
                    default=options.get(
                        CONF_MOVEMENT_DURATION, DEFAULT_MOVEMENT_DURATION
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=5, max=60)),
                vol.Required(
                    CONF_AUTO_CLOSE_ON_FAN_OFF,
                    default=options.get(
                        CONF_AUTO_CLOSE_ON_FAN_OFF, DEFAULT_AUTO_CLOSE_ON_FAN_OFF
                    ),
                ): bool,
            }
        )

        return self.async_show_form(step_id="init", data_schema=schema)


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(HomeAssistantError):
    """Error to indicate there is invalid auth."""
