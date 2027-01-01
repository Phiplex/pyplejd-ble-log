"""Mesh messages in words and byte by byte.

Copied from plejd_panel (hass-plejd-panel/mesh.py) and extended, so a newly understood message has to be added in
both places.
"""

from __future__ import annotations

from datetime import UTC, datetime

from .book import AddressBook

# Names pyplejd has (and the clock, which it sends).
_COMMANDS = {
    0x0015: "ask for buttons",
    0x0016: "button",
    0x001B: "clock",
    0x0021: "scene",
    0x0097: "on/off order",
    0x0098: "state and level",
    0x00C8: "state and level",
    0x0101: "colour temperature",
    0x0420: "sensor data / output command",
    0x0434: "ambient light",
    0x045C: "thermostat setpoint",
    0x045F: "thermostat mode",
    0x0461: "thermostat duty",
    0x047E: "thermostat mode reset",
}
# Names from another project (8408323/ha-plejd, from the Plejd app), not confirmed.
_GUESSED = {
    0x0000: "device type",
    0x0003: "MAC address",
    0x0004: "firmware",
    0x001D: "crash reason",
    0x002B: "fault flags",
    0x0195: "input state and level",
    0x0306: "blind level",
    0x045B: "thermostat temperature",
}
_UNCONFIRMED = "name from another project, not confirmed"
_PACKAGES = {1: "white balance", 3: "source", 6: "light level (lux)", 7: "window control", 16: "channel",
             22: "battery", 24: "tilt"}
# values of a data block that pyplejd explains; other values of these blocks are not understood
_VALUES = {3: {1: "manual", 3: "motion", 8: "app"}, 6: {1: "below the limit", 2: "above the limit"}}
_TYPES = {0x00: " (write)", 0x01: " (ack)", 0x02: ": read request", 0x03: ": reply to a read request",
          0x10: " (no reply wanted)"}


KNOWN = sorted({*_COMMANDS, *_GUESSED})  # command numbers with a name


def unknown(command: int | None) -> bool:
    return command is not None and command not in KNOWN


def command_name(command: int) -> str:
    if command in _COMMANDS:
        return _COMMANDS[command]
    if command in _GUESSED:
        return f"{_GUESSED[command]} ({_UNCONFIRMED})"
    return "meaning not known"


def _on_off(payload: bytes) -> str:
    return ("on" if payload[0] else "off") if payload else "?"


def describe(book: AddressBook, kind: str, data: bytes) -> str:
    """One message as a sentence. `kind`: "rx" received, "tx" sent by Home Assistant, "state" state check."""
    if kind == "state":
        if len(data) < 7:
            return "State check answer"
        level = int.from_bytes(data[5:7], "little")
        shown = f", {round(level * 100 / 65535)}%" if data[1] else ""
        return f"State check: {book.target(data[0])} is {'on' if data[1] else 'off'}{shown}"
    if len(data) < 5:
        return "Message too short to read"
    to, command, payload = data[0], int.from_bytes(data[3:5], "big"), data[5:]
    text = _sentence(book, kind, to, data[2], command, payload)
    return f"Home Assistant sends: {text[0].lower()}{text[1:]}" if kind == "tx" else text


def _sentence(book: AddressBook, kind: str, to: int, type_: int, command: int, payload: bytes) -> str:
    state = _on_off(payload)
    who = "everyone" if to == 0 else book.target(to)
    if type_ == 0x02:
        return f"Request to read {command_name(command)}, {who}"
    if command == 0x0097:
        return f"Order to {who}: {state}"
    if command in (0x0098, 0x00C8):
        level = f", {round(payload[2] * 100 / 255)}%" if state == "on" and len(payload) > 2 else ""
        return f"Set {who}: {state}{level}" if kind == "tx" else f"{who} reports: {state}{level}"
    if command == 0x0016 and len(payload) >= 2:
        action = "released" if len(payload) >= 3 and payload[-1] == 0 else "pressed"
        return f"{book.button(payload[0], payload[1])} {action}"
    if command == 0x0015:
        return "Ask for buttons"
    if command == 0x001B:
        return f"Clock, {who}"
    if command == 0x0021 and payload:
        index, off = payload[0] & 0x7F, bool(payload[0] & 0x80)
        by = ""
        if to == 2 and len(payload) >= 4:
            by = {1: " (started by an input)", 2: " (started by a schedule)"}.get(payload[3], "")
        elif to == 0 and kind == "rx":
            by = " (probably from the Plejd app)"
        return f"Scene {book.scene(index)[0]}{' off' if off else ''}{by}"
    if command == 0x0420:
        return f"Output command to {who}" if kind == "tx" else f"Report from {book.sensor(to)}"
    if command in _COMMANDS:
        return f"{_COMMANDS[command].capitalize()}, {who}"
    if command in _GUESSED:
        return f"{_GUESSED[command].capitalize()}, {who} (0x{command:04x}, {_UNCONFIRMED})"
    named = f" ({who.removeprefix(f'address {to} (').rstrip(')') if who.startswith(f'address {to} (') else who})"
    return f"Message of unknown type 0x{command:04x}, address {to}{named}"


def anatomy(book: AddressBook, kind: str, data: bytes) -> tuple[list[list[str]], list[str], list[int], list[int]]:
    """Byte by byte as [hex, meaning] (some with a note to draw below), and notes about bytes read bit by bit.

    Then the positions (from 0) of the bytes that are not understood, and of those explained only by an unconfirmed guess.
    """
    unclear: list[int] = []
    guessed: list[int] = []
    fields: list[list[str]] = []
    bits: list[str] = []
    rest = data

    def take(count: int, meaning: str, into: list[int] | None = None) -> None:
        nonlocal rest
        if rest:
            if into is not None:
                start = len(data) - len(rest)
                into.extend(range(start, start + len(rest[:count])))
            fields.append([rest[:count].hex(" "), meaning])
            rest = rest[count:]

    def level_note(low_high: bytes) -> str:
        level = int.from_bytes(low_high, "little")  # low byte first
        return f"With decimals: 0x{level:04x} = {level} of 65535 = {level * 100 / 65535:.2f}%"

    if kind == "state":
        if len(data) >= 7:
            name = book.target(data[0])
            take(1, name if name.startswith(f"address {data[0]} (") else f"address {data[0]}: {name}")
            take(1, "state: " + ("on" if data[1] else "off"))
            take(3, "meaning not known", unclear)
            take(1, "decimals of the level (not used by Home Assistant)")
            take(1, f"level, main part: {data[6]} of 255 = {round(data[6] * 100 / 255)}%")
            fields[-2].append(level_note(data[5:7]))
        if rest:
            take(len(rest), "meaning not known", unclear)
        return fields, bits, unclear, guessed
    if len(data) < 5:
        return [[data.hex(" "), "too short to read"]], bits, list(range(len(data))), guessed

    to, command = data[0], int.from_bytes(data[3:5], "big")
    payload = data[5:]
    if command == 0x0016 and to == 0:
        address = "used by all button messages"
    elif command == 0x0021 and to in (0, 2):
        address = "used by scene messages"
    elif command == 0x0420 and kind == "rx":
        address = book.sensor(to)
    else:
        address = "everyone" if to == 0 else book.target(to)
    known = not address.startswith(f"address {to} (")
    take(1, f"address {to}: {address}" if known else address)
    take(1, "version")
    take(1, "message type" + _TYPES.get(data[2], ""))
    take(2, f"command 0x{command:04x}: {command_name(command)}", guessed if command in _GUESSED else None)

    if data[2] == 0x02:
        pass  # a read request's data says what is asked for, not a state
    elif command == 0x0097:
        take(1, f"state: {_on_off(payload)}")
    elif command in (0x0098, 0x00C8):
        take(1, f"state: {_on_off(payload)}")
        take(1, "decimals of the level (not used by Home Assistant)")
        if rest:
            kept = "" if payload[0] else ", kept while off"
            take(1, f"level, main part: {rest[0]} of 255 = {round(rest[0] * 100 / 255)}%{kept}")
        if len(payload) >= 3:
            fields[-2].append(level_note(payload[1:3]))
    elif command == 0x0016 and len(payload) >= 2:
        device = book.devices.get(payload[0])
        take(1, f"the button's device: address {payload[0]}" + (f", {device}" if device else ""))
        take(1, f"input number {payload[1]} ({book.button(payload[0], payload[1])})")
        if len(payload) >= 5:
            take(len(rest) - 1, "extra bytes from a wireless button (maybe battery)", guessed)
        if rest:
            take(1, "released" if rest[0] == 0 else "pressed")
    elif command == 0x0021 and payload:
        scene, off = payload[0] & 0x7F, bool(payload[0] & 0x80)
        bits.append(
            f"{payload[0]:02x} = {payload[0]:08b}. Bit 7 = {int(off)}: {'off' if off else 'on'}. "
            f"Bits 0-6 = {scene}: scene number."
        )
        take(1, f"scene byte: {book.scene(scene)[0]}, {'off' if off else 'on'}")
        if members := book.scene(scene)[1]:
            bits.append("Outputs in the scene (from site data):")
            bits.extend(f"  {address}: {book.target(address)}" for address in sorted(members))
        else:
            bits.append("Outputs in the scene: not known from the site data.")
        if to == 2 and len(payload) >= 4:
            take(2, "unknown", unclear)
            started = {1: "an input", 2: "a schedule"}.get(rest[0], "not known") if rest else ""
            take(1, f"started by: {started}", unclear if started == "not known" else None)
    elif command == 0x001B and len(payload) >= 4 and kind == "rx":
        seconds = int.from_bytes(payload[:4], "little")
        take(4, f"time: {datetime.fromtimestamp(seconds, UTC):%Y-%m-%d %H:%M:%S} (the mesh's local time)")
    elif command == 0x0420 and kind == "rx":
        while rest:
            head = rest[0]
            number, start = head & 0x0F, 1
            if number == 0x0F and len(rest) > 1:
                number, start = 0x0F + rest[1], 2
            size = ((head >> 4) & 0x7) + 1
            value = rest[start : start + size]
            if len(value) < size:
                break
            name = _PACKAGES.get(number, "meaning not known")
            bits.append(
                f"{head:02x} = {head:08b}. Bit 7 = {head >> 7}: flag. Bits 4-6 = {size - 1}: {size} data byte(s). "
                f"Bits 0-3 = {head & 0x0F}: " + (f"type {number}." if start == 1 else f"type is 15 + next byte = {number}.")
            )
            take(start, f"header of a data block, type {number}: {name}")
            amount = int.from_bytes(value, "big")
            said = _VALUES.get(number, {}).get(amount)
            odd = number not in _PACKAGES or (number in _VALUES and said is None)
            take(size, f"{name}: value {amount}" + (f" ({said})" if said else ""), unclear if odd else None)
    if rest:
        # every level report ends in a 00: marking that would mark them all, so it counts only if it ever differs
        spare = command in (0x0098, 0x00C8) and data[2] != 0x02 and rest == b"\x00"
        take(len(rest), "meaning not known", None if spare else unclear)
    return fields, bits, unclear, guessed
