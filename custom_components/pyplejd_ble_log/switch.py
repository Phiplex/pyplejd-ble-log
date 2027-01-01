"""The switch that turns logging on and off."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN
from .store import Store
from .capture import Capture


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([LoggingSwitch(*entry.runtime_data)])


class LoggingSwitch(SwitchEntity, RestoreEntity):
    _attr_name = "pyplejd BLE logging"
    _attr_unique_id = f"{DOMAIN}_logging"
    _attr_icon = "mdi:bluetooth-transfer"
    _attr_should_poll = False

    def __init__(self, capture: Capture, store: Store) -> None:
        self._capture = capture
        self._path = store.path

    @property
    def is_on(self) -> bool:
        return self._capture.running

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        return {"database": self._path}

    async def async_added_to_hass(self) -> None:
        """Keep the last position after a restart or reload. A new install starts on."""
        last = await self.async_get_last_state()
        if last is None or last.state != STATE_OFF:
            await self.hass.async_add_executor_job(self._capture.start)

    async def async_turn_on(self, **kwargs) -> None:
        await self.hass.async_add_executor_job(self._capture.start)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        await self.hass.async_add_executor_job(self._capture.stop)
        self.async_write_ha_state()
