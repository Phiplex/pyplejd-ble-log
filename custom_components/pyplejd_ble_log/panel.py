"""Serve www/page.js and add the sidebar entry."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN, PAGE_URL, STATIC_URL

WWW = Path(__file__).parent / "www"
_STATIC_KEY = f"{DOMAIN}_static"


async def async_register_panel(hass: HomeAssistant) -> None:
    if not hass.data.get(_STATIC_KEY):
        await hass.http.async_register_static_paths([StaticPathConfig(STATIC_URL, str(WWW), cache_headers=False)])
        hass.data[_STATIC_KEY] = True
    changed = await hass.async_add_executor_job(lambda: int((WWW / "page.js").stat().st_mtime))
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PAGE_URL,
        webcomponent_name="pyplejd-ble-log-page",
        sidebar_title="Plejd BLE",
        sidebar_icon="mdi:bluetooth-transfer",
        module_url=f"{STATIC_URL}/page.js?v={changed}",
        require_admin=True,
    )


def async_unregister_panel(hass: HomeAssistant) -> None:
    frontend.async_remove_panel(hass, PAGE_URL, warn_if_unknown=False)
