"""Runs the integration in a real Home Assistant core, fed through pyplejd's own logger names."""

import logging
from pathlib import Path

from homeassistant.core import State
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_restore_cache

from custom_components.pyplejd_ble_log.const import CONF_FILE_MB, CONF_LOGGING, CONF_OLD_FILES, DOMAIN, FILE_NAME

SWITCH = "switch.pyplejd_ble_logging"


def say(name, message, level=logging.DEBUG):
    logging.getLogger(name).log(level, message)


async def switch(hass, service):
    await hass.services.async_call("switch", service, {"entity_id": SWITCH}, blocking=True)


async def test_config_flow(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert hass.states.get(SWITCH).state == "on"

    entry = result["result"]
    options = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(options["flow_id"], {CONF_FILE_MB: 2, CONF_OLD_FILES: 3})
    await hass.async_block_till_done()
    assert entry.options == {CONF_FILE_MB: 2, CONF_OLD_FILES: 3}
    assert hass.states.get(SWITCH).state == "on"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_on_off_and_filtering(hass, caplog):
    logger = logging.getLogger("pyplejd.ble")
    before = (logger.level, logger.propagate, list(logger.handlers))
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    say("pyplejd.ble.device.all", "RECEIVE: lastdata 2a0110001601")
    say("pyplejd.ble.device.42", "RECEIVE 42: once")
    say("pyplejd.ble.device.all", "RECEIVE 42: once")
    say("pyplejd.ble", "Write: ('a',)")
    say("pyplejd.ble", "Writing to plejd mesh: ff")
    say("pyplejd.ble.connection", "Saw device x")
    say("pyplejd.ble.connection", "lost it", logging.WARNING)
    await switch(hass, "turn_off")
    say("pyplejd.ble.device.all", "while off")
    assert (logger.level, logger.propagate, list(logger.handlers)) == before

    path = Path(hass.config.path(FILE_NAME))
    text = path.read_text()
    assert "lastdata 2a0110001601" in text and "Write: ('a',)" in text and "lost it" in text
    assert text.count("RECEIVE 42: once") == 1
    for unwanted in ("Writing to", "Saw device", "while off"):
        assert unwanted not in text
    assert "lost it" in caplog.text and "2a0110001601" not in caplog.text

    await switch(hass, "turn_on")
    say("pyplejd.ble.device.all", "on again")
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert "on again" in path.read_text()
    assert (logger.level, logger.propagate, list(logger.handlers)) == before
    path.unlink()


async def test_off_is_remembered(hass):
    mock_restore_cache(hass, [State(SWITCH, "off")])
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SWITCH).state == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_on_off_in_configure(hass):
    entry = MockConfigEntry(domain=DOMAIN, options={CONF_FILE_MB: 5, CONF_OLD_FILES: 5})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    async def configure(on, size):
        form = await hass.config_entries.options.async_init(entry.entry_id)
        default = next(k.default() for k in form["data_schema"].schema if k == CONF_LOGGING)
        await hass.config_entries.options.async_configure(
            form["flow_id"], {CONF_LOGGING: on, CONF_FILE_MB: size, CONF_OLD_FILES: 5}
        )
        await hass.async_block_till_done()
        assert hass.states.get(SWITCH).state == ("on" if on else "off")
        assert entry.options == {CONF_FILE_MB: size, CONF_OLD_FILES: 5}
        return default

    assert await configure(False, 5) is True
    assert await configure(True, 5) is False
    assert await configure(False, 7) is True  # together with a size change, which reloads
    assert await hass.config_entries.async_unload(entry.entry_id)
