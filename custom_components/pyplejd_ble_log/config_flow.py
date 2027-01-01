"""Add the integration from the UI; logging on/off, debug lines and days to keep under Configure."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from .const import CONF_DAYS, CONF_DEBUG, CONF_LOGGING, DEFAULT_DAYS, DOMAIN, NAME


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
                vol.Required(CONF_DEBUG, default=options.get(CONF_DEBUG, False)): bool,
                vol.Required(CONF_DAYS, default=options.get(CONF_DAYS, DEFAULT_DAYS)): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=30)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
