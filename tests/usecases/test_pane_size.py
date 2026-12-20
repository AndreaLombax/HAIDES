"""`usecases/pane_size` on the rig's clock: the attach a start left waiting for a page opens once that page told its
size (never on a size no page told), within a bound; and the three log lines that let a start be read afterwards.
Each check forces one order of the frames and runs it once."""
import asyncio                                                               # the use cases are async

from ade.model.view import select                                            # the selection
from ade.usecases.terminal_types import DEFAULT_COLS, DEFAULT_ROWS           # the size before any page told one
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes

A = "0000000a"                                                               # a live session
SIZE = (100, 30)                                                             # the size a page tells


def events(rig, kind: str) -> list[dict]:
    """The fields of every logged event of `kind`, in order."""
    return [fields for k, fields in rig.log.events if k == kind]             # as logged


def changes(rig) -> list[dict]:
    """Every `pty.resize` that changed the pty's size."""
    return [e for e in events(rig, "pty.resize") if e["state"] == "changed"]  # a SIGWINCH each


def opens(rig) -> list[tuple[int, int]]:
    """The size each pty opened at, from the `pty.open` lines."""
    return [(e["cols"], e["rows"]) for e in events(rig, "pty.open")]         # in order


def page(rig, sink: "Sink | None" = None) -> int:
    """A page opens its terminal socket and reports visible and on screen, telling no size."""
    sink = sink or Sink()                                                    # what it is sent
    number = rig.terminal.join(sink)                                         # its number
    sink.attach(rig.terminal, number)                                        # acknowledges each reset
    rig.terminal.report(number, "visible", True)                             # its window
    rig.terminal.report(number, "on_screen", True)                           # its terminal in sight
    return number                                                            # for the test


async def left_waiting(tmp_path) -> Rig:
    """A start «as left»: the row listed and selected, its attach asked with no page open (it waits for one)."""
    rig = Rig(tmp_path, [entry(A)])                                          # one live session
    await rig.sessions.poll_once()                                           # listed
    rig.hub.apply(lambda v: select(v, A))                                    # selected, as left
    await rig.terminal.attach(rig.row(A), explicit=False)                    # no page: it waits
    assert rig.ptys == []                                                    # nothing opened yet
    return rig                                                               # for the check


def test_a_size_told_at_130_ms_is_the_one_the_attach_opens_at(tmp_path):
    # Catches: the waiting attach opened before the page's first size and resized after (a SIGWINCH on its first paint).
    async def body():
        rig = await left_waiting(tmp_path)                                   # waiting for a page
        number = page(rig)                                                   # the page joins
        await rig.clock.advance(0.13)                                        # its first fit, 120 ms after the state
        rig.terminal.resize(number, *SIZE)                                   # its size told
        await rig.clock.advance(3.0)                                         # the rest, the open, three seconds
        await rig.settle()                                                   # every task to its end
        assert opens(rig) == [SIZE] and len(rig.ptys) == 1                   # ONE open, at the told size
        assert changes(rig) == []                                            # no size change in its first 3 s
    asyncio.run(body())


def test_no_size_told_opens_at_the_bound_at_the_size_held(tmp_path):
    # Catches: an attach that waits for ever for a page that never tells (a start on the Diff tab), or one that
    # opens before the bound.
    async def body():
        rig = await left_waiting(tmp_path)                                   # waiting for a page
        page(rig)                                                            # the page joins and tells nothing
        await rig.clock.advance(0.99)                                        # just before the bound
        await rig.settle()                                                   # every task to its end
        assert rig.ptys == [] and events(rig, "terminal.size_untold") == []  # nothing opened, nothing said
        await rig.clock.advance(0.01)                                        # the bound
        await rig.settle()                                                   # the open
        assert opens(rig) == [(DEFAULT_COLS, DEFAULT_ROWS)]                  # one open, at the size held
        assert len(events(rig, "terminal.size_untold")) == 1                 # said once
    asyncio.run(body())


def test_a_size_told_after_the_rest_is_waited_for(tmp_path):
    # Catches: the attach opened at its rest (400 ms) at 120x36 though the page tells its size at 600 ms.
    async def body():
        rig = await left_waiting(tmp_path)                                   # waiting for a page
        number = page(rig)                                                   # the page joins
        await rig.clock.advance(0.6)                                         # past the rest
        await rig.settle()                                                   # every task to its end
        rig.terminal.resize(number, *SIZE)                                   # the size, late
        await rig.clock.advance(3.0)                                         # the open, three seconds
        await rig.settle()                                                   # every task to its end
        assert opens(rig) == [SIZE] and changes(rig) == []                   # none at 120x36, no change after
    asyncio.run(body())


def test_the_last_page_leaving_first_cancels_the_wait(tmp_path):
    # Catches: the bound's timer opening a pty with no page, or saying the size untold for a page that left.
    async def body():
        rig = await left_waiting(tmp_path)                                   # waiting for a page
        number = page(rig)                                                   # the page joins
        await rig.clock.advance(0.2)                                         # before the rest
        await rig.terminal.leave(number)                                     # and leaves
        await rig.clock.advance(2.0)                                         # past the rest and the bound
        await rig.settle()                                                   # every task to its end
        assert rig.ptys == [] and events(rig, "terminal.size_untold") == []  # no pty, nothing said
        assert [t for t in rig.clock._timers if not t.cancelled and t.interval is None] == []  # no timer left
    asyncio.run(body())


def test_the_three_lines_and_a_refusals_reason(tmp_path):
    # Catches: a start that cannot be read afterwards: a frame taken or refused unsaid, a refusal without its
    # reason, a pty told a size it already had counted as a change.
    async def body():
        rig = await left_waiting(tmp_path)                                   # waiting for a page
        one = page(rig)                                                      # the first page: the attach waited
        two = page(rig)                                                      # a second page
        assert events(rig, "terminal.join") == [{"page": one, "count": 1, "state": "waited"},
                                                {"page": two, "count": 2, "state": "none"}]
        rig.terminal.resize(one, *SIZE)                                      # taken: nobody owns the size
        await rig.clock.advance(1.0)                                         # the attach opens at it
        await rig.settle()                                                   # every task to its end
        rig.terminal.report(two, "input", True)                              # page 2 now owns the size
        rig.terminal.resize(one, 90, 20)                                     # not the owner's
        rig.terminal.resize(two, 0, 20)                                      # a zero-size container
        rig.terminal.resize(two, *SIZE)                                      # the size the pty holds
        rig.terminal.resize(two, 80, 24)                                     # another size
        await rig.terminal.leave(one)                                        # page 1 closes
        rig.terminal.resize(one, 80, 24)                                     # a frame after its close
        assert events(rig, "terminal.resize") == [
            {"page": one, "cols": 100, "rows": 30, "state": "taken"},
            {"page": one, "cols": 90, "rows": 20, "state": "refused", "reason": "not-owner"},
            {"page": two, "cols": 0, "rows": 20, "state": "refused", "reason": "no-size"},
            {"page": two, "cols": 100, "rows": 30, "state": "taken"},
            {"page": two, "cols": 80, "rows": 24, "state": "taken"},
            {"page": one, "cols": 80, "rows": 24, "state": "refused", "reason": "gone"}]
        assert events(rig, "pty.resize") == [{"cols": 100, "rows": 30, "state": "same"},
                                             {"cols": 80, "rows": 24, "state": "changed"}]
        assert rig.pty.sizes == [SIZE, (80, 24)]                             # every call reaches the pty
    asyncio.run(body())
