"""Fakes the infrared and NFC tests share: a launcher that records, a clock the test moves."""

from __future__ import annotations

import asyncio
from typing import Any


class FakeLauncher:
    """Enough of launch.Launcher for an input's `launch:<template>` action."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []
        self.result: dict[str, Any] = {"ok": True, "note": "Started"}

    def run(self, name: str, source: str = "cli") -> dict[str, Any]:
        self.calls.append((name, source))
        return {"name": name, **self.result}


class Ticker:
    """A clock the test moves, and a sleep that moves it instead of waiting."""

    def __init__(self, start: float = 1000.0) -> None:
        self.t = start
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.t

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += seconds
        await asyncio.sleep(0)


class Tasks:
    """What the daemon's `_background` is to the modules: starts a coroutine, and lets the test
    wait until everything started so far is over."""

    def __init__(self) -> None:
        self.tasks: list[asyncio.Task] = []

    def __call__(self, coro) -> None:
        self.tasks.append(asyncio.ensure_future(coro))

    async def settle(self) -> None:
        while pending := [t for t in self.tasks if not t.done()]:
            await asyncio.gather(*pending)
        for t in self.tasks:
            t.result()  # a background failure fails the test
