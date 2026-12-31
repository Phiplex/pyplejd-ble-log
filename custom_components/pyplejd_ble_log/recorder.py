"""Copy pyplejd's Bluetooth debug messages to a file. Read only: sends nothing to the mesh.

No Home Assistant code here. start() and stop() touch the disk, so call them outside the event loop.
"""

from __future__ import annotations

import logging
import queue
import re
from functools import partial
from logging.handlers import QueueHandler, QueueListener, RotatingFileHandler

SOURCE = "pyplejd.ble"

# Very frequent lines that say nothing about what happened in the mesh.
_NOISE = ("Saw device", "Writing to plejd mesh:", "Ping(", "Pong(")

# Command numbers that are understood: those pyplejd has a name for, plus the clock (0x001b), which pyplejd
# sends but does not read back. A message with any other number is "unknown".
_KNOWN_COMMANDS = frozenset(
    {
        0x0015,  # ask for buttons
        0x0016,  # button
        0x001B,  # clock
        0x0021,  # scene
        0x0097,  # output state
        0x0098,  # output state and level
        0x00C8,  # output state and level
        0x0101,  # colour temperature
        0x0420,  # sensor and output reports
        0x0434,  # ambient light
        0x045C,  # thermostat setpoint
        0x045F,  # thermostat mode
        0x0461,  # thermostat duty
        0x047E,  # thermostat mode reset
    }
)
# pyplejd writes one such line for every message received: "... lastdata <bytes> - <address> <type> <command> ..."
_RECEIVED = re.compile(r"^RECEIVE: lastdata [0-9a-f]+ - (\d+) \d+ (\d+) ")


class _WarningsToHa(logging.Handler):
    """Keep pyplejd's warnings and errors in the normal Home Assistant log."""

    def emit(self, record: logging.LogRecord) -> None:
        if record.levelno >= logging.WARNING:
            logging.getLogger().handle(record)


def _wanted(record: logging.LogRecord) -> bool:
    name = record.name
    # pyplejd logs per-device lines twice: keep only the copy from "...device.all".
    if name.startswith(f"{SOURCE}.device.") and not name.endswith(".all"):
        return False
    return not str(record.msg).startswith(_NOISE)


def _unknown(record: logging.LogRecord, addresses: frozenset[int] = frozenset()) -> bool:
    """For "only unknown messages". Warnings and this integration's own marks are kept too."""
    message = str(record.msg)
    if record.levelno >= logging.WARNING or message.startswith("---"):
        return True
    received = _RECEIVED.match(message)
    if received is None:
        return False
    address, command = int(received[1]), int(received[2])
    return command not in _KNOWN_COMMANDS or address in addresses


class Recorder:
    def __init__(self, path: str, max_bytes: int, old_files: int, only_unknown: bool = False, addresses: str = "") -> None:
        self.path = path
        self._only_unknown = only_unknown
        self._addresses = frozenset(int(number) for number in re.findall(r"\d+", addresses))
        self._max_bytes = max_bytes
        self._old_files = old_files
        self._running: tuple | None = None

    @property
    def running(self) -> bool:
        return self._running is not None

    def start(self) -> None:
        if self._running:
            return
        file = RotatingFileHandler(
            self.path, maxBytes=self._max_bytes, backupCount=self._old_files, encoding="utf-8"
        )
        file.setFormatter(logging.Formatter("%(asctime)s.%(msecs)03d %(message)s", "%Y-%m-%d %H:%M:%S"))
        # The file is written from its own thread, so Home Assistant is never held up by the disk.
        records: queue.SimpleQueue = queue.SimpleQueue()
        listener = QueueListener(records, file)
        listener.start()
        to_file = QueueHandler(records)
        to_file.addFilter(_wanted)
        if self._only_unknown:
            to_file.addFilter(partial(_unknown, addresses=self._addresses))
        warnings = _WarningsToHa()

        logger = logging.getLogger(SOURCE)
        before = (logger.level, logger.propagate)
        _mark(to_file, "logging started, unknown messages only" if self._only_unknown else "logging started")
        logger.addHandler(to_file)
        logger.addHandler(warnings)
        logger.setLevel(logging.DEBUG)
        logger.propagate = False  # keeps the debug flood out of the Home Assistant log
        self._running = (file, listener, to_file, warnings, before)

    def stop(self) -> None:
        if not self._running:
            return
        file, listener, to_file, warnings, (level, propagate) = self._running
        self._running = None
        logger = logging.getLogger(SOURCE)
        logger.removeHandler(to_file)
        logger.removeHandler(warnings)
        logger.setLevel(level)
        logger.propagate = propagate
        _mark(to_file, "logging stopped")
        listener.stop()  # writes what is still queued
        file.close()


def _mark(handler: logging.Handler, text: str) -> None:
    """A line in the file only, so that a gap can be told apart from a quiet mesh."""
    handler.handle(logging.LogRecord(SOURCE, logging.INFO, __file__, 0, f"--- {text} ---", None, None))
