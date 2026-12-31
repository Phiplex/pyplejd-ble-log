"""Copy pyplejd's Bluetooth debug messages to a file. Read only: sends nothing to the mesh.

No Home Assistant code here. start() and stop() touch the disk, so call them outside the event loop.
"""

from __future__ import annotations

import logging
import queue
from logging.handlers import QueueHandler, QueueListener, RotatingFileHandler

SOURCE = "pyplejd.ble"

# Very frequent lines that say nothing about what happened in the mesh.
_NOISE = ("Saw device", "Writing to plejd mesh:", "Ping(", "Pong(")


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


class Recorder:
    def __init__(self, path: str, max_bytes: int, old_files: int) -> None:
        self.path = path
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
        warnings = _WarningsToHa()

        logger = logging.getLogger(SOURCE)
        before = (logger.level, logger.propagate)
        _mark(to_file, "logging started")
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
