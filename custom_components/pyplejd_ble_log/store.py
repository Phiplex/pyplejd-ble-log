"""The messages and notes in a SQLite file. No Home Assistant code; every call here touches the disk."""

from __future__ import annotations

import logging
import os
import queue
import sqlite3
import threading
import time
from collections.abc import Iterator
from contextlib import closing
from typing import NamedTuple

_LOGGER = logging.getLogger(__name__)
_PRUNE_EVERY = 600.0


class Row(NamedTuple):
    ts: float  # seconds since 1970
    kind: str  # rx, tx, state, debug, mark (logging on/off), note
    hex: str
    address: int | None
    command: int | None
    text: str  # debug lines and notes


class Stored(NamedTuple):
    id: int
    ts: float
    kind: str
    hex: str
    address: int | None
    command: int | None
    text: str


def _scene_clause(scenes: dict[int, set[int]], follow: float) -> tuple[str, list]:
    """The scene messages (command 0x0021) of these scene numbers, and with `follow` also what their outputs
    report during that many seconds afterwards. Notes always fit."""
    any_of, args = ["kind = 'note'"], []
    for number, outputs in scenes.items():
        codes = [f"{number:02x}", f"{number | 0x80:02x}"]  # bit 7 means "off"
        any_of.append("(command = 33 AND substr(hex, 11, 2) IN (?, ?))")
        args.extend(codes)
        if follow and outputs:
            any_of.append(
                f"(address IN ({','.join('?' * len(outputs))}) AND kind IN ('rx', 'state') AND EXISTS ("
                "SELECT 1 FROM log AS s WHERE s.ts BETWEEN log.ts - ? AND log.ts AND s.command = 33"
                " AND substr(s.hex, 11, 2) IN (?, ?)))"
            )
            args.extend([*sorted(outputs), follow, *codes])
    return f"({' OR '.join(any_of)})", args


# Not a report (0x0098, 0x00c8) or state check answer that says what the one before it from that output said.
_CHANGES = (
    "NOT ((kind = 'state' OR (kind = 'rx' AND command IN (152, 200))) AND hex IS (SELECT p.hex FROM log AS p"
    " WHERE p.address = log.address AND p.kind = log.kind AND p.command IS log.command"
    " AND (p.ts, p.id) < (log.ts, log.id) ORDER BY p.ts DESC, p.id DESC LIMIT 1))"
    # the clock says something new every time, so it never repeats, but it is not a change either
    " AND NOT (kind IN ('rx', 'tx') AND command IS 27)"
)


class Store:
    """Rows are written by a thread of its own, so that Home Assistant is never held up by the disk."""

    def __init__(self, path: str, days: int, max_rows: int) -> None:
        self.path = path
        self._keep = days * 86400
        self._max_rows = max_rows
        self._queue: queue.SimpleQueue = queue.SimpleQueue()
        self._thread: threading.Thread | None = None

    def _open(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=30)
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=NORMAL")
        return db

    def start(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with closing(self._open()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS log (id INTEGER PRIMARY KEY, ts REAL NOT NULL, kind TEXT NOT NULL,"
                " hex TEXT NOT NULL, address INTEGER, command INTEGER, text TEXT NOT NULL)"
            )
            db.execute("CREATE INDEX IF NOT EXISTS log_ts ON log (ts)")
            db.execute("CREATE INDEX IF NOT EXISTS log_address ON log (address, ts)")
            db.execute("CREATE INDEX IF NOT EXISTS log_command ON log (command)")  # the page's lists of kinds
        self._thread = threading.Thread(target=self._write, name="pyplejd_ble_log", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._thread:
            self._queue.put(None)
            self._thread.join(timeout=30)
            self._thread = None

    def add(self, row: Row) -> None:
        self._queue.put(row)

    def flush(self) -> None:
        """Wait until everything added so far is on disk."""
        if self._thread is None:
            return  # stopped (Home Assistant shutting down): nothing more is written, so don't wait for it
        done = threading.Event()
        self._queue.put(done)
        done.wait(timeout=30)

    def _write(self) -> None:
        pruned = 0.0
        stopping = False
        with closing(self._open()) as db:
            while not stopping:
                items = [self._queue.get()]
                time.sleep(0.2)  # collect a burst into one commit
                while not self._queue.empty():
                    items.append(self._queue.get())
                stopping = None in items
                rows = [i for i in items if isinstance(i, Row)]
                try:
                    with db:
                        db.executemany(
                            "INSERT INTO log (ts, kind, hex, address, command, text) VALUES (?, ?, ?, ?, ?, ?)", rows
                        )
                        if time.monotonic() - pruned > _PRUNE_EVERY or not pruned:
                            pruned = time.monotonic()
                            self._prune(db)
                except sqlite3.Error:
                    _LOGGER.warning("Could not write to %s", self.path, exc_info=True)
                for item in items:
                    if isinstance(item, threading.Event):
                        item.set()

    def _prune(self, db: sqlite3.Connection) -> None:
        # Notes age out with the messages they explain.
        db.execute("DELETE FROM log WHERE ts < ?", (time.time() - self._keep,))
        db.execute("DELETE FROM log WHERE id <= (SELECT MAX(id) FROM log) - ?", (self._max_rows,))

    def select(
        self,
        *,
        start: float | None = None,
        end: float | None = None,
        kinds: list[str] | None = None,
        addresses: list[int] | None = None,
        hidden: list[int] | None = None,
        changes: bool = False,
        known: list[int] | None = None,
        commands: list[int] | None = None,
        scenes: dict[int, set[int]] | None = None,
        follow: float = 0,
        before: tuple[float, int] | None = None,
        newest_first: bool = True,
    ) -> Iterator[Stored]:
        """Rows that fit. `before` continues a newest-first list after the row with that (ts, id)."""
        where, args = [], []
        # Notes are the user's own marks: the message filters never hide them.
        for clause, value in (("ts >= ?", start), ("ts <= ?", end)):
            if value is not None:
                where.append(clause)
                args.append(value)
        if addresses is not None:
            where.append(f"(address IN ({','.join('?' * len(addresses))}) OR kind = 'note')")
            args.extend(addresses)
        if scenes is not None:
            clause, values = _scene_clause(scenes, follow)
            where.append(clause)
            args.extend(values)
        if commands is not None:
            where.append(f"command IN ({','.join('?' * len(commands))})")
            args.extend(commands)
        if hidden is not None:
            where.append(f"(command IS NULL OR command NOT IN ({','.join('?' * len(hidden))}))")
            args.extend(hidden)
        if changes:
            where.append(_CHANGES)
        if known is not None:  # only unknown: asked of the database, so that a page's search limit never hides one
            where.append(f"(kind = 'note' OR (command IS NOT NULL AND command NOT IN ({','.join('?' * len(known))})))")
            args.extend(known)
        if kinds is not None:
            where.append(f"kind IN ({','.join('?' * len(kinds))})")
            args.extend(kinds)
        if before is not None:
            where.append("(ts, id) < (?, ?)")
            args.extend(before)
        order = "DESC" if newest_first else "ASC"
        sql = "SELECT id, ts, kind, hex, address, command, text FROM log"
        if where:
            sql += " WHERE " + " AND ".join(where)
        with closing(self._open()) as db:
            for found in db.execute(f"{sql} ORDER BY ts {order}, id {order}", args):
                yield Stored(*found)

    def seen(self) -> tuple[list[int], list[int]]:
        """The addresses and command numbers that occur, for the filters."""
        with closing(self._open()) as db:
            return tuple(
                [r[0] for r in db.execute(f"SELECT DISTINCT {col} FROM log WHERE {col} IS NOT NULL ORDER BY {col}")]
                for col in ("address", "command")
            )

    def overview(self, start: float | None = None) -> tuple[list[tuple], list[tuple]]:
        """Per message kind, and per kind and address: rows, different contents and last time. Received and sent only.

        "Contents" is the message without its address: type, command and data (hex from the 5th character).
        """
        where, args = "kind IN ('rx', 'tx') AND command IS NOT NULL", []
        if start is not None:
            where += " AND ts >= ?"
            args.append(start)
        figures = "COUNT(*), COUNT(DISTINCT substr(hex, 5)), MAX(ts)"
        with closing(self._open()) as db:
            return (
                db.execute(f"SELECT command, {figures} FROM log WHERE {where} GROUP BY command", args).fetchall(),
                db.execute(
                    f"SELECT command, address, {figures} FROM log WHERE {where} GROUP BY command, address", args
                ).fetchall(),
            )

    def contents(self, start: float | None = None) -> list[tuple[int, int, str, str]]:
        """Each different message once: command, address, kind and one hex of it. For finding what is not understood."""
        where, args = "kind IN ('rx', 'tx') AND command IS NOT NULL", []
        if start is not None:
            where += " AND ts >= ?"
            args.append(start)
        with closing(self._open()) as db:
            return db.execute(
                f"SELECT command, address, kind, MIN(hex) FROM log WHERE {where}"
                " GROUP BY command, address, kind, substr(hex, 5)", args
            ).fetchall()

    def variants(self, command: int, address: int, start: float | None = None, limit: int = 20) -> list[Stored]:
        """The latest different contents of one message kind from one address, oldest first."""
        where, args = "kind IN ('rx', 'tx') AND command = ? AND address = ?", [command, address]
        if start is not None:
            where += " AND ts >= ?"
            args.append(start)
        with closing(self._open()) as db:
            # with MAX(), SQLite takes the other columns from the row that has it: the latest of each contents
            found = db.execute(
                f"SELECT id, MAX(ts) AS latest, kind, hex, address, command, text FROM log WHERE {where}"
                " GROUP BY substr(hex, 5) ORDER BY latest DESC LIMIT ?", [*args, limit]
            ).fetchall()
        return [Stored(*row) for row in reversed(found)]

    def edit_note(self, row_id: int, text: str) -> None:
        with closing(self._open()) as db, db:
            db.execute("UPDATE log SET text = ? WHERE id = ? AND kind = 'note'", (text, row_id))

    def delete_note(self, row_id: int) -> None:
        with closing(self._open()) as db, db:
            db.execute("DELETE FROM log WHERE id = ? AND kind = 'note'", (row_id,))
