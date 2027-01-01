"""Who is who on the mesh: read-only use of the site data and entity names of hass-plejd.

AddressBook is copied from plejd_panel (hass-plejd-panel/site.py). The site data is private to hass-plejd/pyplejd
and may change with an update, so unknown things are shown by number instead of raising.
"""

from __future__ import annotations

import json
import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

PLEJD = "plejd"  # thomasloven/hass-plejd
_SHAPE_ERRORS = (AttributeError, KeyError, TypeError, ValueError)
# start of the model name -> what that is, for devices that have no name
_MODELS = {"WPH": "Wireless button", "WRT": "Rotary button", "WSW": "Weather sensor", "WMS": "Motion sensor",
           "GWY": "Gateway"}


def _scene_type(scene: dict[str, Any]) -> str:
    """Who made the scene: "CreatedByUser", or the kind of schedule it belongs to."""
    try:
        return json.loads(scene.get("settings") or "{}").get("SceneType") or ""
    except _SHAPE_ERRORS:
        return ""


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
        self.scenes: dict[int, tuple[str, set[int]]] = {}  # scene index -> name, addresses of its outputs
        self.schedules: set[int] = set()  # scene numbers that belong to a schedule
        self.devices: dict[int, str] = {}  # device address -> name, or what kind of device it is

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
            if _scene_type(scene) in ("TimeEventScene", "AstroEventScene"):
                self.schedules.add(index)

        self._add_devices(raw)

    def _add_devices(self, raw: dict[str, Any]) -> None:
        models: dict[str, str] = {}
        for device in [*(raw.get("plejdDevices") or []), *(raw.get("gateways") or [])]:
            if not isinstance(device, dict):
                continue
            firmware = next((v for v in (device.get("firmwareObject"), device.get("firmware"))
                             if isinstance(v, dict)), {})
            models[device.get("deviceId")] = firmware.get("notes") or ""
        gateways = {g.get("deviceId") for g in raw.get("gateways") or [] if isinstance(g, dict)}
        for device_id, address in (raw.get("deviceAddress") or {}).items():
            model = models.get(device_id) or ("GWY-01" if device_id in gateways else "")
            name = self.titles.get(device_id) or self._from_inputs(device_id)
            if name and " · " not in name and (room := self.homes.get(device_id)):
                name = f"{name} · {room}"
            if not name:
                kind = _MODELS.get(model[:3], "Device")
                name = f"{kind} ({model})" if model else "Device without a name"
            self.devices[address] = name

    def _from_inputs(self, device_id: str) -> str:
        """A device without outputs has its name on its inputs: "Name 2 · Room" -> "Name · Room"."""
        for uid, name in sorted(self.names.items()):
            if uid.startswith(f"{device_id}:I:"):
                return re.sub(r" \d+(?= · |$)", "", name)
        return ""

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

    def lookup(self, address: int) -> tuple[str, str]:
        """What kind of address it is ("output", "room", "group", "device" or "other") and its name."""
        outputs = [uid for uid, listed in self.groups.items() if address in listed]
        count = f"{len(outputs)} output{'' if len(outputs) == 1 else 's'}"
        if address in self.inputs and (len(outputs) != 1 or outputs[0] != self.outputs.get(address)):
            return "group", f"the group of {self._name(self.inputs[address])} ({count})"
        if address in self.outputs:
            return "output", self._name(self.outputs[address])
        if address in self.rooms:
            return "room", f"room {self.rooms[address]}"
        if address in self.inputs:
            return "device", self._name(self.inputs[address])
        if address in self.devices:
            return "device", self.devices[address]
        if outputs:
            return "group", f"group {address} ({count})"
        return "other", f"address {address} (not in site data)"

    def target(self, address: int) -> str:
        return self.lookup(address)[1]

    def sensor(self, address: int) -> str:
        """The sender of sensor data: the sensor's input rather than the lamps listening to it."""
        return self._name(self.inputs[address]) if address in self.inputs else self.target(address)

    def button(self, device_address: int, number: int) -> str:
        if found := self.buttons.get((device_address, number)):
            return self._name(found[0])
        where = self.devices.get(device_address, f"address {device_address}")
        return f"Input {number + 1} at {where}"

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
