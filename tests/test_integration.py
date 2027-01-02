"""Runs the integration in a real Home Assistant core, fed with lines as pyplejd logs them."""

import logging
import time
import types
from pathlib import Path

from homeassistant.core import State
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_restore_cache

from custom_components.pyplejd_ble_log import capture
from custom_components.pyplejd_ble_log import plejd_words as words
from custom_components.pyplejd_ble_log.const import CONF_DAYS, CONF_DEBUG, CONF_LOGGING, DB_NAME, DOMAIN
from custom_components.pyplejd_ble_log.store import Row, Store

SWITCH = "switch.pyplejd_ble_logging"


def say(name, message, level=logging.DEBUG):
    logging.getLogger(name).log(level, message)


def heard(hexed):
    say("pyplejd.ble.device.all", f"RECEIVE: lastdata {hexed} - 1 16 151 bytearray(b'')")


async def setup(hass, **options):
    Path(hass.config.path(DB_NAME)).unlink(missing_ok=True)
    entry = MockConfigEntry(domain=DOMAIN, options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def ask(client, what, **data):
    await client.send_json_auto_id({"type": f"{DOMAIN}/{what}", **data})
    answer = await client.receive_json()
    assert answer["success"], answer
    return answer["result"]


def plejd(hass):
    raw = {
        "devices": [{"deviceId": "d", "title": "Lamp", "roomId": "r"}],
        "rooms": [{"roomId": "r", "title": "Hall"}],
        "outputAddress": {"d": {"0": 42}},
    }
    hass.data["plejd"] = {"x": types.SimpleNamespace(
        manager=types.SimpleNamespace(cloud=types.SimpleNamespace(_details_raw=raw)))}


async def test_config_flow(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert hass.states.get(SWITCH).state == "on"
    entry = result["result"]
    form = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        form["flow_id"], {CONF_LOGGING: False, CONF_DEBUG: True, CONF_DAYS: 3})
    await hass.async_block_till_done()
    assert entry.options == {CONF_DEBUG: True, CONF_DAYS: 3}
    assert hass.states.get(SWITCH).state == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_messages_are_stored_read_and_exported(hass, hass_ws_client, caplog):
    logger = logging.getLogger("pyplejd.ble")
    before = (logger.level, logger.propagate, list(logger.handlers))
    plejd(hass)
    entry = await setup(hass)
    client = await hass_ws_client(hass)

    heard("2a0110009701")
    say("pyplejd.ble.device.42", "RECEIVE 42: BUTTON")  # pyplejd's own comment: a debug line
    say("pyplejd.ble", "Write: ('2a011000c8 01ffff',)")
    say("pyplejd.ble.device.all", r"RECEIVE: lightlevel bytearray(b'*\x01\x00\x00\x00$%\x00\x00\x00')")
    heard("330103003 81b00".replace(" ", ""))
    say("pyplejd.ble.connection", "lost it", logging.WARNING)
    await ask(client, "note", text="pressed the switch", ts=time.time())

    items = (await ask(client, "list"))["items"][::-1]
    assert [x["kind"] for x in items] == ["mark", "rx", "tx", "state", "rx", "debug", "note"], items
    texts = [x["text"] for x in items]
    assert texts[1] == "Order to Lamp · Hall: on"
    assert texts[2].startswith("Home Assistant sends: set Lamp · Hall: on, 100%"), texts[2]
    assert texts[3] == "State check: Lamp · Hall is on, 15%"
    assert items[4]["unknown"] and "address 51" in texts[4]
    assert texts[5] == "WARNING: lost it" and "lost it" in caplog.text
    assert not [r for r in caplog.records if r.name.startswith("pyplejd") and r.levelno < logging.WARNING and r.name != "pyplejd.ble.device.all"]
    assert "RECEIVE: lastdata" not in caplog.text  # the debug flood stays out of HA's log
    for item in items:
        if item["hex"]:  # the byte view covers every byte, in order
            assert "".join(h.replace(" ", "") for h, *_ in item["fields"]) == item["hex"]

    unknown = (await ask(client, "list", unknown=True))["items"]
    assert [x["kind"] for x in unknown] == ["note", "rx"]
    assert [x["kind"] for x in (await ask(client, "list", addresses=[51]))["items"]] == ["note", "rx"]
    assert [x["text"] for x in (await ask(client, "list", search="order to", kinds=["rx"]))["items"]] == [texts[1]]
    assert (await ask(client, "seen"))["addresses"][0] == [42, "output", "Lamp · Hall"]
    kept = (await ask(client, "list", hidden=[0x0097, 0x00C8]))["items"]
    assert not {0x0097, 0x00C8} & {x["command"] for x in kept} and any(x["kind"] == "note" for x in kept)
    assert len((await ask(client, "list", hidden=[]))["items"]) == 7

    first = await ask(client, "list", limit=2)
    rest = await ask(client, "list", before=first["more"])
    assert len(first["items"]) == 2 and len(rest["items"]) == 5 and rest["more"] is None

    export = await ask(client, "export")
    assert export["count"] == 7 and "NOTE  pressed the switch" in export["text"]
    assert "RX    2a0110009701  | Order to Lamp · Hall: on" in export["text"]
    assert (await ask(client, "export", count_only=True))["text"] == ""
    await ask(client, "note/delete", row=items[-1]["id"])
    assert (await ask(client, "export", count_only=True))["count"] == 6

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert (logger.level, logger.propagate, list(logger.handlers)) == before


async def test_debug_lines_are_kept_when_asked(hass, hass_ws_client):
    entry = await setup(hass, **{CONF_DEBUG: True})
    client = await hass_ws_client(hass)
    say("pyplejd.ble.device.all", "RECEIVE 42: BUTTON")
    say("pyplejd.ble.device.42", "RECEIVE 42: BUTTON")  # the per-device copy is left out
    say("pyplejd.ble.connection", "Saw device x")
    items = (await ask(client, "list", kinds=["debug"]))["items"]
    assert [x["text"] for x in items] == ["RECEIVE 42: BUTTON"]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_off_is_remembered(hass):
    mock_restore_cache(hass, [State(SWITCH, "off")])
    entry = await setup(hass)
    assert hass.states.get(SWITCH).state == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)


def test_old_rows_are_pruned(tmp_path):
    store = Store(str(tmp_path / "a.db"), 1, 3)
    store.start()
    store.add(Row(time.time() - 90000, "rx", "00", None, None, ""))
    for n in range(5):
        store.add(Row(time.time() + n, "note", "", None, None, str(n)))
    store.stop()
    store.start()  # pruned again on the next start
    store.add(Row(time.time() + 9, "note", "", None, None, "last"))
    store.flush()
    # only the newest three are kept, and the day-old row is gone
    assert [r.text for r in store.select(newest_first=False)] == ["3", "4", "last"]
    store.stop()


def test_unreadable_lines_are_kept_as_text():
    assert capture.rows(1.0, "Write: (oops)", False)[0].kind == "debug"
    assert words.describe(words.AddressBook({}), "rx", bytes.fromhex("000110002b")).startswith("Fault flags, everyone")


async def test_scenes_and_their_reports(hass, hass_ws_client):
    entry = await setup(hass)
    client = await hass_ws_client(hass)
    heard("020110002103000001")  # scene 3
    heard("2a0110009801242500")
    heard("000110002184")  # scene 4, off
    got = (await ask(client, "list", scenes=[3]))["items"]
    assert [x["hex"] for x in got] == ["020110002103000001"]
    assert [x["hex"] for x in (await ask(client, "list", scenes=[4]))["items"]] == ["000110002184"]
    assert await hass.config_entries.async_unload(entry.entry_id)
    store = Store(hass.config.path(DB_NAME), 7, 100)
    store.start()
    found = [r.hex for r in store.select(scenes={3: {42}}, follow=5, newest_first=False, kinds=["rx"])]
    assert found == ["020110002103000001", "2a0110009801242500"]
    store.stop()


def test_devices_without_outputs_are_named():
    site = words.AddressBook({"b:I:0": "Table button 1 · Kitchen"})
    site.add({"devices": [], "deviceAddress": {"a": 196, "b": 199, "c": 7},
              "plejdDevices": [{"deviceId": "a", "firmware": {"notes": "WPH-01-LC"}}],
              "gateways": [{"deviceId": "c"}]})
    assert site.target(196) == "Wireless button (WPH-01-LC)"
    assert site.target(199) == "Table button · Kitchen"
    assert site.target(7) == "Gateway (GWY-01)"
    assert site.target(190) == "address 190 (not in site data)"
    assert "address 190 (not in site data)" == words.anatomy(site, "rx", bytes.fromhex("be0110009801"))[0][0][1]


def test_schedules_are_told_from_scenes():
    site = words.AddressBook({})
    site.add({"devices": [], "sceneIndex": {"a": 3, "b": 34},
              "scenes": [{"sceneId": "a", "title": "Mine", "settings": '{"SceneType":"CreatedByUser"}'},
                         {"sceneId": "b", "title": "Auto", "settings": '{"SceneType":"TimeEventScene"}'}]})
    assert site.schedules == {34} and set(site.scenes) == {3, 34}


async def test_only_changes(hass, hass_ws_client):
    await setup(hass)
    client = await hass_ws_client(hass)
    on, off, other = "2a0110009801242500", "2a0110009800242500", "2b0110009801242500"
    for line in (on, on, other, off, off, on):
        heard(line)
    shown = (await ask(client, "list", changes=True, kinds=["rx"]))["items"]
    assert [x["hex"] for x in shown] == [on, off, other, on]
    heard("010110001b3b4e376b01")
    hexes = [x["hex"] for x in (await ask(client, "list", changes=True, kinds=["rx"]))["items"]]
    assert "010110001b3b4e376b01" not in hexes and len(hexes) == 4
    assert len((await ask(client, "list", kinds=["rx"]))["items"]) == 7


async def test_search_limit(hass, hass_ws_client, monkeypatch):
    await setup(hass)
    client = await hass_ws_client(hass)
    heard("33010300381b00")
    for _ in range(6):
        heard("2a0110009801242500")
    monkeypatch.setattr("custom_components.pyplejd_ble_log.api._SCAN_MAX", 3)
    # only unknown looks through the whole log
    found = await ask(client, "list", unknown=True, kinds=["rx"])
    assert [x["command"] for x in found["items"]] == [0x38] and found["searched"] is None
    # a word search says how far it got, and goes on from there
    first = await ask(client, "list", search="330103", kinds=["rx"])
    assert not first["items"] and first["searched"] and first["more"]
    items, more = [], first["more"]
    while more:
        page = await ask(client, "list", search="330103", kinds=["rx"], before=more)
        items += page["items"]
        more = page["more"]
    assert [x["command"] for x in items] == [0x38]


async def test_overview_and_variants(hass, hass_ws_client):
    await setup(hass)
    client = await hass_ws_client(hass)
    on, off, other = "2a0110009801242500", "2a0110009800242500", "2b0110009801242500"
    for line in ("390102003800", "39010300381c0022", "39010300381c0022", on, off, on, other):
        heard(line)
    kinds = (await ask(client, "overview"))["kinds"]
    assert [k["command"] for k in kinds] == [0x38, 0x98]  # unknown on top
    assert (kinds[0]["count"], kinds[0]["different"], len(kinds[0]["devices"])) == (3, 2, 1)
    assert (kinds[1]["count"], kinds[1]["different"]) == (4, 2)  # the same contents from another address
    assert [(d["address"], d["count"], d["different"]) for d in kinds[1]["devices"]] == [(42, 3, 2), (43, 1, 1)]
    items = (await ask(client, "variants", command=0x98, address=42))["items"]
    assert [x["hex"] for x in items] == [off, on] and items[0]["fields"]
    assert (await ask(client, "overview", start="2100-01-01T00:00:00+00:00"))["kinds"] == []
    rows = (await ask(client, "list", addresses=[43], commands=[0x98], kinds=["rx", "tx"]))["items"]
    assert [x["hex"] for x in rows] == [other]


async def test_not_understood(hass, hass_ws_client):
    await setup(hass)
    client = await hass_ws_client(hass)
    # a sensor report with source 14 and a block of unknown type, a motion report, and a plain level report
    odd, motion = "b901100420030e0f0b005e00f6", "ad0110042003031f0700b10f08460601"
    for line in (odd, motion, "2a0110009801242500", "390102003800"):
        heard(line)
    items = {x["hex"]: x for x in (await ask(client, "list", kinds=["rx"]))["items"]}
    assert items["2a0110009801242500"]["unclear"] == []
    assert items[odd]["unclear"] == [6, 9, 10, 11, 12]  # the source's value and the unknown block's
    assert 6 not in items[motion]["unclear"]  # motion is an explained source
    assert any("value 3 (motion)" in field[1] for field in items[motion]["fields"])
    kinds = {k["command"]: k for k in (await ask(client, "overview"))["kinds"]}
    assert kinds[0x98]["unclear"] == 0 and kinds[0x38]["unclear"] == 1
    assert {d["address"]: d["unclear"] for d in kinds[0x420]["devices"]}[0xB9] == 1


async def test_note_at_a_message_and_edit(hass, hass_ws_client):
    await setup(hass)
    client = await hass_ws_client(hass)
    heard("2a0110009701")
    heard("2a0110009801242500")
    rows = (await ask(client, "list", kinds=["rx", "note"]))["items"]
    order = next(x for x in rows if x["command"] == 0x97)
    await ask(client, "note", text="cause: app", ts=order["ts"])
    rows = (await ask(client, "list", kinds=["rx", "note"]))["items"]  # newest first
    i = next(k for k, x in enumerate(rows) if x["kind"] == "note")
    assert rows[i + 1]["id"] == order["id"]  # the note comes right after the message it is about
    await ask(client, "note/edit", row=rows[i]["id"], text="cause: Google Home")
    rows = (await ask(client, "list", kinds=["note"]))["items"]
    assert [(x["text"], x["ts"]) for x in rows] == [("cause: Google Home", order["ts"])]
