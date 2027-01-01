"""Timers, one list for every puck.

THE PUCK SHOWS IT AND RINGS IT. A voice puck has timers of its own: told
of one, it counts down on its light ring; told it's over, it rings until
its button is pressed or someone says "stop". Vaani keeps the time and
tells it. A puck without them is told in words instead.

KEPT IN A FILE. A rebuild restarts Vaani, and a pan on the stove doesn't
know. ``timers.json`` holds when each ends, by the clock on the wall, so
one set before a restart still rings after it. A puck that is out of
reach when its timer ends rings as soon as it's back, and says how late
it is; after an hour it is only written in the log.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import time
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from vaani import status

log = logging.getLogger("vaani")

FILE = "timers.json"
#: How often one that couldn't ring is tried again.
RETRY = 2.0
#: A timer this late is no use to anyone.
TOO_LATE = 3600.0


@dataclass
class Timer:
    id: str
    puck: str
    name: str
    total: int
    ends: float                 # time.time()

    def left(self) -> float:
        return self.ends - time.time()


class Timers:
    """``tell(what, timer)``: "started", "updated" or "cancelled", to the
    puck. ``ring(timer)``: True once the puck has been rung."""

    def __init__(self, tell: Callable[[str, Timer], None] = lambda _what, _timer: None,
                 ring: Callable[[Timer], Awaitable[bool]] | None = None) -> None:
        self.tell, self.ring = tell, ring
        self._changed = asyncio.Event()
        self._all: list[Timer] = []
        try:
            self._all = [Timer(**row) for row in json.loads(self._path().read_text())]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError) as exc:
            log.warning("timers: couldn't read %s, so none are kept: %s", self._path(), exc)

    @staticmethod
    def _path() -> Path:
        return status.state() / FILE

    def at(self, puck: str) -> list[Timer]:
        """This puck's running timers, the next to end first."""
        return sorted((t for t in self._all if t.puck == puck and t.left() > 0),
                      key=lambda t: t.ends)

    def add(self, puck: str, total: int, name: str = "") -> Timer:
        timer = Timer(secrets.token_hex(4), puck, name, total, time.time() + total)
        self._all.append(timer)
        self._write()
        self.tell("started", timer)
        return timer

    def more(self, timer: Timer, extra: int) -> None:
        timer.ends += extra
        timer.total += extra
        self._write()
        self.tell("updated", timer)

    def cancel(self, timer: Timer) -> None:
        self._drop(timer)
        self.tell("cancelled", timer)

    def back(self, puck: str) -> None:
        """The puck is connected (again): it has forgotten, so it's told."""
        for timer in self.at(puck):
            self.tell("started", timer)
        self._changed.set()

    async def keep(self) -> None:
        """Ring each as it ends, until cancelled."""
        while True:
            self._changed.clear()
            late = False
            for timer in [t for t in self._all if t.left() <= 0]:
                if timer.left() < -TOO_LATE:
                    log.warning("%s: a timer ended an hour ago and the puck was never back: %s",
                                timer.puck, timer.name or f"{timer.total} s")
                    self._drop(timer)
                    continue
                try:
                    rung = self.ring is not None and await self.ring(timer)
                except Exception as exc:          # noqa: BLE001 -- the others still ring
                    log.warning("%s: couldn't ring a timer: %s", timer.puck, exc)
                    rung = False
                if rung:
                    self._drop(timer)
                late = late or not rung
            waits = [RETRY] if late else []
            waits += [t.left() for t in self._all if t.left() > 0]
            try:
                await asyncio.wait_for(self._changed.wait(),
                                       max(0.0, min(waits)) if waits else None)
            except TimeoutError:
                pass

    def _drop(self, timer: Timer) -> None:
        self._all = [t for t in self._all if t is not timer]
        self._write()

    def _write(self) -> None:
        target = self._path()
        target.parent.mkdir(parents=True, exist_ok=True)
        spare = target.with_name(FILE + ".new")
        with os.fdopen(os.open(spare, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
            json.dump([asdict(t) for t in self._all], out)
        spare.replace(target)
        self._changed.set()
