"""Turn pyplejd's Bluetooth debug lines into rows. Read only: sends nothing to the mesh.

pyplejd logs every message it receives (also the ones it does nothing with), the state check answers and what is
written to the mesh, so its logger is the one place that has all of it.
"""

from __future__ import annotations

import ast
import logging
import re
import time
from collections.abc import Callable

from .plejd_words import CMD_BUTTON
from .store import Row

SOURCE = "pyplejd.ble"

# Very frequent lines that say nothing about what happened in the mesh.
_NOISE = ("Saw device", "Writing to plejd mesh:", "Ping(", "Pong(")
_LASTDATA = re.compile(r"^RECEIVE: lastdata ([0-9a-f]+) - ")
_LIGHTLEVEL = re.compile(r"^RECEIVE: lightlevel bytearray\((b.*)\)$", re.S)
_WRITE = re.compile(r"^Write: (\(.*\))$", re.S)


def about(data: bytes) -> tuple[int | None, int | None]:
    """The address a message is about and its command. A button message names its device in the data."""
    if len(data) < 5:
        return None, None
    command = int.from_bytes(data[3:5], "big")
    return (data[5] if command == CMD_BUTTON and len(data) > 5 else data[0]), command


def message_row(ts: float, kind: str, data: bytes) -> Row:
    address, command = about(data)
    return Row(ts, kind, data.hex(), address, command, "")


def rows(ts: float, message: str, debug: bool) -> list[Row]:
    """The rows for one log line. A line that cannot be read is kept as text, so that nothing is lost silently."""
    try:
        if found := _LASTDATA.match(message):
            return [message_row(ts, "rx", bytes.fromhex(found[1]))]
        if found := _LIGHTLEVEL.match(message):
            data = ast.literal_eval(found[1])
            return [
                Row(ts, "state", chunk.hex(), chunk[0], None, "")
                for chunk in (data[i : i + 10] for i in range(0, len(data), 10))
            ]
        if found := _WRITE.match(message):
            sent = ast.literal_eval(found[1])
            return [message_row(ts, "tx", bytes.fromhex(text.replace(" ", ""))) for text in sent]
    except (ValueError, SyntaxError, TypeError, AttributeError):
        return [Row(ts, "debug", "", None, None, message[:2000])]
    return [Row(ts, "debug", "", None, None, message[:2000])] if debug else []


class _Handler(logging.Handler):
    def __init__(self, add: Callable[[Row], None], debug: bool) -> None:
        super().__init__()
        self._add = add
        self._debug = debug

    def emit(self, record: logging.LogRecord) -> None:
        try:
            name = record.name
            # pyplejd logs per-device lines twice: keep only the copy from "...device.all".
            if name.startswith(f"{SOURCE}.device.") and not name.endswith(".all"):
                return
            message = record.getMessage()
            if message.startswith(_NOISE):
                return
            if record.levelno >= logging.WARNING:
                logging.getLogger().handle(record)  # keep it in the normal Home Assistant log too
                self._add(Row(record.created, "debug", "", None, None, f"{record.levelname}: {message}"[:2000]))
                return
            for row in rows(record.created, message, self._debug):
                self._add(row)
        except Exception:  # noqa: BLE001 - never get in the way of pyplejd
            self.handleError(record)


class Capture:
    """Listening to pyplejd's logger, on or off."""

    def __init__(self, add: Callable[[Row], None], debug: bool) -> None:
        self._add = add
        self._debug = debug
        self._running: tuple | None = None

    @property
    def running(self) -> bool:
        return self._running is not None

    def start(self) -> None:
        if self._running:
            return
        handler = _Handler(self._add, self._debug)
        logger = logging.getLogger(SOURCE)
        before = (logger.level, logger.propagate)
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        logger.propagate = False  # keeps the debug flood out of the Home Assistant log
        self._running = (handler, before)
        self._mark("logging started")

    def stop(self) -> None:
        if not self._running:
            return
        self._mark("logging stopped")
        handler, (level, propagate) = self._running
        self._running = None
        logger = logging.getLogger(SOURCE)
        logger.removeHandler(handler)
        logger.setLevel(level)
        logger.propagate = propagate

    def _mark(self, text: str) -> None:
        """So that a gap can be told apart from a quiet mesh."""
        self._add(Row(time.time(), "mark", "", None, None, text))
