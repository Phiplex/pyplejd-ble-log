"""Add the integration from the UI; logging on/off, file size and count under Configure."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_ADDRESSES,
    CONF_FILE_MB,
    CONF_LOGGING,
    CONF_OLD_FILES,
    CONF_ONLY_UNKNOWN,
    DEFAULT_FILE_MB,
    DEFAULT_OLD_FILES,
    DOMAIN,
    NAME,
)


class PyplejdBleLogConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title=NAME, data={})
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return PyplejdBleLogOptionsFlow()


class PyplejdBleLogOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input=None):
        # On/off is the switch entity's position, not a stored option, so that the two can never disagree.
        switch = er.async_get(self.hass).async_get_entity_id("switch", DOMAIN, f"{DOMAIN}_logging")
        state = self.hass.states.get(switch) if switch else None
        if user_input is not None:
            logging_on = user_input.pop(CONF_LOGGING, None)
            if state is not None and logging_on is not None and logging_on != (state.state == "on"):
                service = "turn_on" if logging_on else "turn_off"
                await self.hass.services.async_call("switch", service, {"entity_id": switch}, blocking=True)
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        on_off = {vol.Required(CONF_LOGGING, default=state.state == "on"): bool} if state else {}
        schema = vol.Schema(
            {
                **on_off,
                vol.Required(CONF_ONLY_UNKNOWN, default=options.get(CONF_ONLY_UNKNOWN, False)): bool,
                # a suggested value, not a default, so that the field can be emptied again
                vol.Optional(
                    CONF_ADDRESSES, description={"suggested_value": options.get(CONF_ADDRESSES, "")}
                ): str,
                vol.Required(CONF_FILE_MB, default=options.get(CONF_FILE_MB, DEFAULT_FILE_MB)): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=100)
                ),
                vol.Required(CONF_OLD_FILES, default=options.get(CONF_OLD_FILES, DEFAULT_OLD_FILES)): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=20)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
