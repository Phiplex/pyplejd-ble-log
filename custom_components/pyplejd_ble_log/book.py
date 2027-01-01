"""Who is who on the mesh: read-only use of the site data and entity names of hass-plejd.

AddressBook is copied from plejd_panel (hass-plejd-panel/site.py). The site data is private to hass-plejd/pyplejd
and may change with an update, so unknown things are shown by number instead of raising.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

PLEJD = "plejd"  # thomasloven/hass-plejd
_SHAPE_ERRORS = (AttributeError, KeyError, TypeError, ValueError)


def entity_names(hass: HomeAssistant) -> dict[str, str]:
    """hass-plejd unique_id (without ":press") -> "name · room" as Home Assistant has them."""
    names = {}
    for entry in er.async_get(hass).entities.values():
        if entry.platform != PLEJD or not (state := hass.states.get(entry.entity_id)):
            continue
        name = state.attributes.get("friendly_name") or entry.entity_id
        if entry.domain in ("light", "switch", "cover", "climate", "fan"):
            uid = entry.unique_id
        elif entry.unique_id.endswith(":press"):
            uid, name = entry.unique_id.removesuffix(":press"), name.removesuffix(" pressed")
        else:
            continue
        area_id = entry.area_id
        if not area_id and entry.device_id and (device := dr.async_get(hass).async_get(entry.device_id)):
            area_id = device.area_id
        area = ar.async_get(hass).async_get_area(area_id) if area_id else None
        names[uid] = f"{name} · {area.name}" if area else name
    return names


class AddressBook:
    """Who is who on the mesh, for putting messages into words. Unknown things are shown by number."""

    def __init__(self, names: dict[str, str]) -> None:
        self.names = names  # unique_id (without ":press") -> name in Home Assistant
        self.groups: dict[str, set[int]] = {}  # output unique_id -> addresses it listens to
        self.outputs: dict[int, str] = {}  # own address -> output unique_id
        self.inputs: dict[int, str] = {}  # group address -> input unique_id
        self.buttons: dict[tuple[int, int], tuple[str, int | None]] = {}  # (device address, input) -> uid, group
        self.rooms: dict[int, str] = {}
        self.titles: dict[str, str] = {}  # deviceId -> title
        self.homes: dict[str, str] = {}  # deviceId -> Plejd room
        self.scenes: dict[int, tuple[str, set[int]]] = {}  # scene index -> name, addresses of its lamps

    def add(self, raw: dict[str, Any]) -> None:
        self.titles.update({d["deviceId"]: d.get("title") or "" for d in raw.get("devices") or []})
        for device_id, outputs in (raw.get("outputAddress") or {}).items():
            for o, address in outputs.items():
                uid = f"{device_id}:O:{o}"
                self.outputs[address] = uid
                self.groups.setdefault(uid, set()).add(address)
        for device_id, outputs in (raw.get("outputGroups") or {}).items():
            for o, listed in outputs.items():
                self.groups.setdefault(f"{device_id}:O:{o}", set()).update(listed)
        for device_id, device_address in (raw.get("deviceAddress") or {}).items():
            for number, address in (raw.get("inputAddress") or {}).get(device_id, {}).items():
                uid = f"{device_id}:I:{number}"
                group = None if address == 255 else address
                self.buttons[(device_address, int(number))] = (uid, group)
                if group is not None:
                    self.inputs[group] = uid
        titles = {r.get("roomId"): r.get("title") for r in raw.get("rooms") or []}
        for device in raw.get("devices") or []:
            if room := titles.get(device.get("roomId")):
                self.homes[device["deviceId"]] = room
        for room_id, address in (raw.get("roomAddress") or {}).items():
            self.rooms[address] = titles.get(room_id) or "?"
        for scene in raw.get("scenes") or []:
            index = (raw.get("sceneIndex") or {}).get(scene.get("sceneId"))
            if index is None:
                continue
            lamps: set[int] = set()
            for step in raw.get("sceneSteps") or []:
                if isinstance(step, dict) and step.get("sceneId") == scene.get("sceneId"):
                    for address, uid in self.outputs.items():
                        if uid.startswith(f"{step.get('deviceId')}:O:") and step.get("output") in (None, int(uid[-1])):
                            lamps.add(address)
            self.scenes[index] = (f"“{scene.get('title')}”", lamps)

    def _name(self, uid: str) -> str:
        if uid in self.names:
            return self.names[uid]
        device_id, kind, number = uid.split(":")
        title = self.titles.get(device_id) or "unnamed device"
        name = f"{title} input {int(number) + 1}" if kind == "I" else title
        room = self.homes.get(device_id)
        return f"{name} · {room}" if room else name

    def listens(self, uid: str) -> set[int]:
        return self.groups.get(uid, set())

    def target(self, address: int) -> str:
        lamps = [uid for uid, listed in self.groups.items() if address in listed]
        if address in self.inputs and (len(lamps) != 1 or lamps[0] != self.outputs.get(address)):
            return f"the group of {self._name(self.inputs[address])} ({len(lamps)} light{'' if len(lamps) == 1 else 's'})"
        if address in self.outputs:
            return self._name(self.outputs[address])
        if address in self.rooms:
            return f"room {self.rooms[address]}"
        if address in self.inputs:
            return self._name(self.inputs[address])
        return f"group {address} ({len(lamps)} lights)" if lamps else f"address {address}"

    def sensor(self, address: int) -> str:
        """The sender of sensor data: the sensor's input rather than the lamps listening to it."""
        return self._name(self.inputs[address]) if address in self.inputs else self.target(address)

    def button(self, device_address: int, number: int) -> str:
        if found := self.buttons.get((device_address, number)):
            return self._name(found[0])
        return f"Input {number + 1} at address {device_address}"

    def button_addresses(self, device_address: int, number: int) -> set[int]:
        group = self.buttons.get((device_address, number), ("", None))[1]
        return set() if group is None else {group}

    def scene(self, index: int) -> tuple[str, set[int]]:
        return self.scenes.get(index, (f"number {index}", set()))


def address_book(hass: HomeAssistant, names: dict[str, str]) -> AddressBook:
    book = AddressBook(names)
    try:
        for site in hass.data.get(PLEJD, {}).values():
            raw = site.manager.cloud._details_raw
            book.add(raw)
    except _SHAPE_ERRORS:
        pass  # whatever was read before the odd part is still useful
    return book
