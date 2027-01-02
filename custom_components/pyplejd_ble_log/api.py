"""The websocket commands of the page."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from . import plejd_words as words
from .const import DOMAIN
from .store import Row, Store, Stored

KINDS = ("rx", "tx", "state", "debug", "mark", "note")
EXPORT_MAX = 50000  # lines in one export
FOLLOW = 5  # seconds after a scene in which its outputs' reports belong to it
_SCAN_MAX = 20000  # rows looked at for one page of a search

_FILTERS = {
    vol.Optional("start"): cv.string,
    vol.Optional("end"): cv.string,
    vol.Optional("kinds"): [vol.In(KINDS)],
    vol.Optional("addresses"): vol.All([vol.All(int, vol.Range(min=0, max=255))], vol.Length(max=256)),
    vol.Optional("scenes"): vol.All([vol.All(int, vol.Range(min=0, max=127))], vol.Length(max=128)),
    vol.Optional("follow", default=False): bool,
    vol.Optional("commands"): vol.All([vol.All(int, vol.Range(min=0, max=65535))], vol.Length(max=100)),
    vol.Optional("hidden"): vol.All([vol.All(int, vol.Range(min=0, max=65535))], vol.Length(max=100)),
    vol.Optional("unknown", default=False): bool,
    vol.Optional("changes", default=False): bool,
    vol.Optional("search", default=""): vol.All(str, vol.Length(max=100)),
}


def _time(text: str | None) -> float | None:
    if not text:
        return None
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_util.get_default_time_zone())
    return parsed.timestamp()


class _Reader:
    """One request: the names and site data as they are now, applied to stored rows."""

    def __init__(self, hass: HomeAssistant, msg: dict[str, Any]) -> None:
        self.store: Store = hass.data[DOMAIN]
        self.book = words.address_book(hass, words.entity_names(hass))
        self.select = {
            "start": _time(msg.get("start")),
            "end": _time(msg.get("end")),
            "kinds": msg.get("kinds"),
            "addresses": msg.get("addresses") or None,
            "scenes": {n: self.book.scene(n)[1] for n in msg.get("scenes") or []} or None,
            "follow": FOLLOW if msg.get("follow") else 0,
            "hidden": msg.get("hidden") or None,
            "commands": msg.get("commands") or None,
            "changes": msg.get("changes", False),
            "known": words.KNOWN if msg.get("unknown") else None,
        }
        self.search = msg.get("search", "").strip().lower()

    def text(self, row: Stored) -> str:
        return words.describe(self.book, row.kind, bytes.fromhex(row.hex)) if row.hex else row.text

    def fits(self, row: Stored, text: str) -> bool:
        # Notes are the user's own marks, so the message filters never hide them.
        if row.kind == "note":
            return True
        return not self.search or self.search in f"{text} {row.hex}".lower()


def _listed(book: words.AddressBook, address: int) -> tuple[str, str]:
    """Group and name of an address, for the list to pick from."""
    group, name = book.lookup(address)
    if group == "other":
        special = {0: "everyone", 1: "used by clock messages", 2: "used by scene messages"}
        name = special.get(address, "unknown, not in site data")
    return group, name


def _item(reader: _Reader, row: Stored, text: str) -> dict[str, Any]:
    item = {"id": row.id, "ts": row.ts, "kind": row.kind, "hex": row.hex, "text": text,
            "unknown": words.unknown(row.command),
            "command": row.command}
    if row.hex:
        item["fields"], item["bits"], item["unclear"], item["guess"] = words.anatomy(
            reader.book, row.kind, bytes.fromhex(row.hex))
    return item


def _page(reader: _Reader, limit: int, before: tuple[float, int] | None) -> dict[str, Any]:
    reader.store.flush()
    items: list[dict[str, Any]] = []
    cursor = searched = None
    for scanned, row in enumerate(reader.store.select(**reader.select, before=before), 1):
        text = reader.text(row)
        if reader.fits(row, text):
            items.append(_item(reader, row, text))
        if len(items) >= limit or scanned >= _SCAN_MAX:
            cursor = [row.ts, row.id]
            if len(items) < limit:
                searched = row.ts  # a word search stopped here without filling the page
            break
    return {"items": items, "more": cursor, "searched": searched}


def _export(reader: _Reader, count_only: bool) -> dict[str, Any]:
    reader.store.flush()
    lines: list[str] = []
    count, cut = 0, False
    for row in reader.store.select(**reader.select, newest_first=False):
        text = reader.text(row)
        if not reader.fits(row, text):
            continue
        if count >= EXPORT_MAX:
            cut = True
            break
        count += 1
        if count_only:
            continue
        when = dt_util.as_local(dt_util.utc_from_timestamp(row.ts)).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        if row.kind == "note":
            lines.append(f"{when} NOTE  {row.text}")
        elif row.hex:
            lines.append(f"{when} {row.kind.upper():5} {row.hex}  | {text}")
        else:
            lines.append(f"{when} {row.kind.upper():5} {text}")
    return {"count": count, "cut": cut, "text": "\n".join(lines) + "\n" if lines else ""}


def _loaded(hass, connection, msg) -> bool:
    if DOMAIN not in hass.data:
        connection.send_error(msg["id"], "not_loaded", "pyplejd BLE log is not loaded")
        return False
    return True


async def _run(hass, connection, msg, job) -> None:
    if not _loaded(hass, connection, msg):
        return
    try:
        reader = _Reader(hass, msg)
    except ValueError:
        connection.send_error(msg["id"], "invalid_time", "start/end must be ISO times")
        return
    connection.send_result(msg["id"], await hass.async_add_executor_job(job, reader))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/list",
        vol.Optional("limit", default=200): vol.All(int, vol.Range(min=1, max=1000)),
        vol.Optional("before"): vol.All([vol.Coerce(float)], vol.Length(min=2, max=2)),
        **_FILTERS,
    }
)
@websocket_api.async_response
async def ws_list(hass, connection, msg) -> None:
    before = (msg["before"][0], int(msg["before"][1])) if "before" in msg else None
    await _run(hass, connection, msg, lambda reader: _page(reader, msg["limit"], before))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/export", vol.Optional("count_only", default=False): bool, **_FILTERS}
)
@websocket_api.async_response
async def ws_export(hass, connection, msg) -> None:
    await _run(hass, connection, msg, lambda reader: _export(reader, msg["count_only"]))


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/seen"})
@websocket_api.async_response
async def ws_seen(hass, connection, msg) -> None:
    def job(reader: _Reader) -> dict[str, Any]:
        addresses, commands = reader.store.seen()
        return {
            "addresses": [[a, *_listed(reader.book, a)] for a in addresses],
            "scenes": sorted(([n, name.strip("“”"), n in reader.book.schedules]
                              for n, (name, _) in reader.book.scenes.items()),
                             key=lambda scene: scene[1].casefold()),
            "commands": [[c, f"0x{c:04x} {words.command_name(c)}"] for c in commands],
        }

    await _run(hass, connection, msg, job)


def _overview(reader: _Reader) -> dict[str, Any]:
    reader.store.flush()
    totals, parts = reader.store.overview(reader.select["start"])

    def figures(count: int, different: int, last: float) -> dict[str, Any]:
        return {"count": count, "different": different, "last": last}

    # the different contents that hold something not understood, or only guessed, per kind and per kind and address
    unclear: dict[tuple[int, int | None], set[str]] = {}
    guessed: set[int] = set()
    seen: dict[tuple, tuple[bool, bool]] = {}
    for command, address, kind, hex_ in reader.store.contents(reader.select["start"]):
        key = (kind, address == 2, hex_[4:])  # what is understood does not depend on the address, but for scenes
        if key not in seen:
            _, _, odd, guess = words.anatomy(reader.book, kind, bytes.fromhex(hex_))
            seen[key] = (bool(odd), bool(guess))
        odd, guess = seen[key]
        if odd:
            unclear.setdefault((command, None), set()).add(hex_[4:])
            unclear.setdefault((command, address), set()).add(hex_[4:])
        if guess:
            guessed.add(command)

    devices: dict[int, list[dict[str, Any]]] = {}
    for command, address, *rest in parts:
        # sensor data comes from the sensor, not from the lamps that listen to its address
        name = reader.book.sensor(address) if command == words.CMD_SENSOR else _listed(reader.book, address)[1]
        devices.setdefault(command, []).append({"address": address, "name": name, **figures(*rest),
                                            "unclear": len(unclear.get((command, address), ()))})
    kinds = [
        {"command": command, "name": words.command_name(command), "unknown": words.unknown(command), **figures(*rest),
         "unclear": len(unclear.get((command, None), ())), "guess": command in guessed,
         "devices": sorted(devices[command], key=lambda d: d["address"])}
        for command, *rest in totals
    ]
    return {"kinds": sorted(kinds, key=lambda k: (not k["unknown"], k["command"]))}


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/overview", vol.Optional("start"): cv.string})
@websocket_api.async_response
async def ws_overview(hass, connection, msg) -> None:
    await _run(hass, connection, msg, _overview)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/variants",
        vol.Required("command"): vol.All(int, vol.Range(min=0, max=65535)),
        vol.Required("address"): vol.All(int, vol.Range(min=0, max=255)),
        vol.Optional("start"): cv.string,
    }
)
@websocket_api.async_response
async def ws_variants(hass, connection, msg) -> None:
    def job(reader: _Reader) -> dict[str, Any]:
        reader.store.flush()
        found = reader.store.variants(msg["command"], msg["address"], reader.select["start"])
        return {"items": [_item(reader, row, reader.text(row)) for row in found]}

    await _run(hass, connection, msg, job)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/note",
        vol.Required("text"): vol.All(str, vol.Length(min=1, max=500)),
        vol.Optional("ts"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_note(hass, connection, msg) -> None:
    """A note of the user's, placed at the moment it is about. Kept also while logging is off."""
    if not _loaded(hass, connection, msg):
        return
    store: Store = hass.data[DOMAIN]
    store.add(Row(msg.get("ts", time.time()), "note", "", None, None, msg["text"]))
    await hass.async_add_executor_job(store.flush)
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/note/delete", vol.Required("row"): int})
@websocket_api.async_response
async def ws_note_delete(hass, connection, msg) -> None:
    if not _loaded(hass, connection, msg):
        return
    await hass.async_add_executor_job(hass.data[DOMAIN].delete_note, msg["row"])
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/note/edit",
        vol.Required("row"): int,
        vol.Required("text"): vol.All(str, vol.Length(min=1, max=500)),
    }
)
@websocket_api.async_response
async def ws_note_edit(hass, connection, msg) -> None:
    """A note's new text. Its time stays."""
    if not _loaded(hass, connection, msg):
        return
    await hass.async_add_executor_job(hass.data[DOMAIN].edit_note, msg["row"], msg["text"])
    connection.send_result(msg["id"])


def async_register(hass: HomeAssistant) -> None:
    for command in (ws_list, ws_export, ws_seen, ws_overview, ws_variants, ws_note, ws_note_edit, ws_note_delete):
        websocket_api.async_register_command(hass, command)
