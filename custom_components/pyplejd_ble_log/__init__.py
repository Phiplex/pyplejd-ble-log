"""pyplejd BLE log: pyplejd's Bluetooth messages in <config>/.storage/pyplejd_ble.db, with a page to read them."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import HomeAssistant

from . import api, panel
from .capture import Capture
from .const import CONF_DAYS, CONF_DEBUG, DB_NAME, DEFAULT_DAYS, DOMAIN, MAX_ROWS
from .store import Store

PLATFORMS = [Platform.SWITCH]
_WS = f"{DOMAIN}_ws"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    store = Store(hass.config.path(DB_NAME), int(entry.options.get(CONF_DAYS, DEFAULT_DAYS)), MAX_ROWS)
    await hass.async_add_executor_job(store.start)
    capture = Capture(store.add, entry.options.get(CONF_DEBUG, False))
    entry.runtime_data = (capture, store)
    hass.data[DOMAIN] = store
    if not hass.data.get(_WS):
        api.async_register(hass)
        hass.data[_WS] = True
    await panel.async_register_panel(hass)

    async def stop(_event=None) -> None:
        await hass.async_add_executor_job(_stop, capture, store)

    entry.async_on_unload(hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, stop))
    entry.async_on_unload(entry.add_update_listener(_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _stop(capture: Capture, store: Store) -> None:
    capture.stop()
    store.stop()


async def _reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    panel.async_unregister_panel(hass)
    hass.data.pop(DOMAIN, None)
    await hass.async_add_executor_job(_stop, *entry.runtime_data)
    return True
