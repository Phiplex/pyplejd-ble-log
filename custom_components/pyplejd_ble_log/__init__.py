"""pyplejd BLE log: pyplejd's Bluetooth messages in <config>/pyplejd_ble.log, with an on/off switch."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import HomeAssistant

from .const import (
    CONF_ADDRESSES,
    CONF_FILE_MB,
    CONF_OLD_FILES,
    CONF_ONLY_UNKNOWN,
    DEFAULT_FILE_MB,
    DEFAULT_OLD_FILES,
    FILE_NAME,
)
from .recorder import Recorder

PLATFORMS = [Platform.SWITCH]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    recorder = Recorder(
        hass.config.path(FILE_NAME),
        int(entry.options.get(CONF_FILE_MB, DEFAULT_FILE_MB)) * 1_000_000,
        int(entry.options.get(CONF_OLD_FILES, DEFAULT_OLD_FILES)),
        entry.options.get(CONF_ONLY_UNKNOWN, False),
        entry.options.get(CONF_ADDRESSES, ""),
    )
    entry.runtime_data = recorder

    async def stop(_event=None) -> None:
        await hass.async_add_executor_job(recorder.stop)

    entry.async_on_unload(hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, stop))
    entry.async_on_unload(entry.add_update_listener(_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await hass.async_add_executor_job(entry.runtime_data.stop)
    return True
