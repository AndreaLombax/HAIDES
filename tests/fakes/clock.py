"""A clock a test can advance: nothing happens until `advance` is awaited."""
from __future__ import annotations

import asyncio                                                               # a callback run as a task
import inspect                                                               # is a callback's result awaitable?

from ade.adapters.clock import Callback, Clock, Timer                        # the adapter it stands for


class FakeTimer:
    """One pending call of the fake clock."""

    def __init__(self, due: float, interval: float | None, callback: Callback):
        """`interval` is None for a call that happens once."""
        self.due, self.interval, self.callback, self.cancelled = due, interval, callback, False  # its whole state

    def cancel(self) -> None:
        """Withdraw it."""
        self.cancelled = True                                                # never called again


class FakeClock:
    """Time stands still between two `advance` calls."""
    ADAPTER = Clock                                                          # checked against it

    def __init__(self, wall: float = 1_800_000_000.0, monotonic: float = 1_000.0):
        """A made-up instant; both clocks move together."""
        self._wall, self._monotonic = wall, monotonic                        # the two readings
        self._timers: list[FakeTimer] = []                                   # pending calls

    def now(self) -> float:
        """The made-up wall clock."""
        return self._wall                                                    # moves only with `advance`

    def monotonic(self) -> float:
        """The made-up monotonic clock."""
        return self._monotonic                                               # moves only with `advance`

    def call_later(self, delay_s: float, callback: Callback) -> Timer:
        """Called once `advance` passes `delay_s`."""
        timer = FakeTimer(self._monotonic + delay_s, None, callback)         # due at that instant
        self._timers.append(timer)                                           # pending
        return timer                                                         # to cancel it

    def every(self, interval_s: float, callback: Callback) -> Timer:
        """Called each time `advance` passes another `interval_s`; a non-positive interval is refused, as the real
        clock refuses it (it would never let `advance` end)."""
        if not interval_s > 0:                                               # zero, negative or NaN
            raise ValueError(f"an interval must be positive, got {interval_s!r}")  # the real clock's refusal
        timer = FakeTimer(self._monotonic + interval_s, interval_s, callback)  # first due one interval from now
        self._timers.append(timer)                                           # pending
        return timer                                                         # to cancel it

    async def advance(self, seconds: float, concurrent: bool = False) -> None:
        """Move both clocks forward, running every call that falls due, in order, each at its own instant. With
        `concurrent`, a callback's awaitable runs as a task, as the real clock runs it, instead of being awaited
        to its end (a race between a timer and a command can then be shown)."""
        target = self._monotonic + seconds                                   # where time ends up
        while True:                                                          # one due call per turn
            self._timers = [t for t in self._timers if not t.cancelled]      # withdrawn ones are forgotten
            due = min((t for t in self._timers if t.due <= target), key=lambda t: t.due, default=None)  # the next
            if due is None:                                                  # nothing more falls due
                break                                                        # time just passes
            self._wall += due.due - self._monotonic                          # the wall clock follows
            self._monotonic = due.due                                        # the instant of this call
            if due.interval is None:                                         # a call that happens once
                due.cancelled = True                                         # used up
            else:                                                            # a repeating one
                due.due += due.interval                                      # due again one interval later
            result = due.callback()                                          # run it
            if inspect.isawaitable(result) and concurrent:                   # as the real clock: a task
                asyncio.ensure_future(result)                                # runs beside the caller
            elif inspect.isawaitable(result):                                # a coroutine: awaited to its end
                await result                                                 # so two runs never overlap
        self._wall += target - self._monotonic                               # the rest of the time passes
        self._monotonic = target                                             # both clocks at the target
