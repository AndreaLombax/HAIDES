"""Contract of `adapters.clock`: the real clock on the running loop and `FakeClock`, through the same assertions
where they are comparable. Real waits are bounded and generous; no test here asserts how fast anything came."""
import asyncio                                                               # the loop the real clock runs on
import math                                                                  # a NaN interval
import time                                                                  # the reference instants

import pytest                                                                # parametrised clocks

from ade.adapters.clock import Clock                                         # under test
from tests.fakes.clock import FakeClock                                      # under test, the same contract

KINDS = ("real", "fake")                                                     # each comparable test runs on both


def make(kind: str):
    """A clock of the kind, and how to let `seconds` pass on it."""
    if kind == "real":                                                       # the loop's own time
        return Clock(), asyncio.sleep                                        # time passes by waiting
    clock = FakeClock(wall=100.0, monotonic=10.0)                            # made-up instants
    return clock, clock.advance                                              # time passes when told


async def until(condition, step, bound_s: float = 5.0) -> None:
    """Let time pass in small steps until `condition` holds; fail after a generous bound."""
    for _ in range(int(bound_s / 0.01)):                                     # at most the bound
        if condition():                                                      # reached
            return                                                           # done
        await step(0.01)                                                     # a little more time
    assert condition(), "the expected calls did not come within the generous bound"


@pytest.mark.parametrize("kind", KINDS)
def test_call_later_fires_once_and_a_cancelled_one_never(kind):
    """A one-off fires once; a twin due at the same instant but cancelled (twice) never fires.
    Would catch: `cancel` not withdrawing the call, or a one-off firing again."""
    async def run():
        clock, step = make(kind)                                             # the clock under test
        seen = []                                                            # what fired
        clock.call_later(0.05, lambda: seen.append("once"))                  # kept
        twin = clock.call_later(0.05, lambda: seen.append("cancelled"))      # withdrawn below
        twin.cancel()                                                        # withdrawn
        twin.cancel()                                                        # twice is harmless
        await until(lambda: seen, step)                                      # the kept one fired
        await step(0.15)                                                     # three more delays pass
        assert seen == ["once"]                                              # once, and only the kept one
    asyncio.run(run())


@pytest.mark.parametrize("kind", KINDS)
def test_every_repeats_until_cancelled(kind):
    """`every` calls again and again; after `cancel` it never calls again.
    Would catch: a series that does not repeat, or one that outlives its cancel."""
    async def run():
        clock, step = make(kind)                                             # the clock under test
        ticks = []                                                           # one entry per call
        timer = clock.every(0.02, lambda: ticks.append(1))                   # a sync callback
        await until(lambda: len(ticks) >= 3, step)                           # it repeats
        timer.cancel()                                                       # withdrawn
        count = len(ticks)                                                   # where it stopped
        await step(0.1)                                                      # five more intervals
        assert len(ticks) == count                                           # none after the cancel
    asyncio.run(run())


@pytest.mark.parametrize("kind", KINDS)
def test_every_never_overlaps_a_slow_run(kind):
    """A run still going when the next is due makes that one wait: at most one run at a time.
    Would catch: overlapping polls (two `claude agents` at once, two status calls on one checkout)."""
    async def run():
        clock, step = make(kind)                                             # the clock under test
        state = {"now": 0, "most": 0, "done": 0}                             # runs going, the most at once, ended

        async def slow():
            """Longer than three intervals on the real clock."""
            state["now"] += 1                                                # one more going
            state["most"] = max(state["most"], state["now"])                 # the peak
            await asyncio.sleep(0.05)                                        # real time, on both clocks
            state["now"] -= 1                                                # ended
            state["done"] += 1                                               # counted

        timer = clock.every(0.01, slow)                                      # due five times per run
        await until(lambda: state["done"] >= 3, step)                        # three whole runs
        timer.cancel()                                                       # withdrawn
        await asyncio.sleep(0.1)                                             # a run still going ends
        assert state["most"] == 1                                            # never two at once
    asyncio.run(run())


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("interval", [0.0, -1.0, math.nan])
def test_every_refuses_an_interval_that_would_spin(kind, interval):
    """A zero, negative or NaN interval is refused at once, by both clocks.
    Would catch: a timer that spins the loop (real) or never lets `advance` end (fake)."""
    async def run():
        clock, _ = make(kind)                                                # the clock under test
        with pytest.raises(ValueError, match="positive"):                    # the same refusal
            clock.every(interval, lambda: None)
    asyncio.run(run())


def test_real_clock_reads_the_system_clocks():
    """`now` is the wall clock in seconds since the epoch; `monotonic` never goes back.
    Would catch: the two clocks swapped, or milliseconds for seconds."""
    clock = Clock()                                                          # no loop needed to read
    assert abs(clock.now() - time.time()) < 5.0                              # the same wall clock, generously
    first, second = clock.monotonic(), clock.monotonic()                     # two readings
    assert second >= first and abs(first - time.monotonic()) < 5.0           # forward only, the same clock


def test_real_failing_runs_are_reported_and_the_series_goes_on():
    """A callback that raises (sync or async) reaches the loop's exception handler, and the series continues.
    Would catch: an error swallowed in silence, or one failure ending the poll for good."""
    async def run():
        clock, reported = Clock(), []                                        # the real clock; what the loop heard
        asyncio.get_running_loop().set_exception_handler(lambda _loop, ctx: reported.append(ctx.get("exception")))
        calls = {"sync": 0, "async": 0}                                      # how often each was called

        def sync_fail():
            """Fails every time."""
            calls["sync"] += 1                                               # counted first
            raise RuntimeError("sync failure")                               # then fails

        async def async_fail():
            """Fails every time."""
            calls["async"] += 1                                              # counted first
            raise RuntimeError("async failure")                              # then fails

        timers = [clock.every(0.01, sync_fail), clock.every(0.01, async_fail)]  # both kinds
        await until(lambda: min(calls.values()) >= 3, asyncio.sleep)         # each called three times
        for timer in timers:                                                 # withdrawn
            timer.cancel()                                                   # both
        messages = {str(error) for error in reported}                        # what the handler was given
        assert messages == {"sync failure", "async failure"}                 # both reported, nothing else
    asyncio.run(run())


def test_fake_clock_fires_due_calls_in_order_at_their_own_instants():
    """The fake's important half: one `advance` fires every call that falls due, ordered by instant (creation
    order on a tie), each seeing its own instant; a call made during `advance` and due before its end fires too;
    a series cancelled from inside its own callback stops. Would catch: a fake that fires out of order, at the
    wrong instant, or keeps firing after a cancel."""
    clock, seen = FakeClock(wall=100.0, monotonic=10.0), []                  # made-up instants

    def tick():
        """Records itself, then cancels its own series after the second call."""
        seen.append(("tick", clock.monotonic()))                             # its instant
        if len([s for s in seen if s[0] == "tick"]) == 2:                    # the second call
            series.cancel()                                                  # from inside

    series = clock.every(1.0, tick)                                          # due at 11, 12, 13…
    clock.call_later(1.0, lambda: seen.append(("tie", clock.monotonic())))   # due at 11, made after the series
    clock.call_later(1.5, lambda: clock.call_later(0.25, lambda: seen.append(("made inside", clock.monotonic()))))
    asyncio.run(clock.advance(5.0))                                          # to 15
    assert seen == [("tick", 11.0), ("tie", 11.0), ("made inside", 11.75), ("tick", 12.0)]
    assert (clock.monotonic(), clock.now()) == (15.0, 105.0)                 # both clocks moved by five seconds
