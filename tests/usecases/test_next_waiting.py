"""`next-waiting` through the table over the fakes: the orange rows by their wait,
longest first, round after the last, nothing when the only one is selected; it is an arrow's select, so it wakes
nothing and opens nothing: no pty before the selection rested (`REST_BEFORE_ATTACH_MS`), none for a row that is not
running. The fake clock gives every instant; every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model.settings import REST_BEFORE_ATTACH_MS                         # the rest before an attach
from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

OLD, NEW, ASLEEP, CALM = "0000000a", "0000000b", "0000000c", "0000000d"      # two waits, one not running, one calm


def waits(key: str, **fields) -> dict:
    """A background row that waits on a permission prompt."""
    return entry(key, state="blocked", status="waiting", waitingFor="permission prompt", **fields)


def attaches(rig) -> list:
    """The ids each pty was attached to, in order (`claude attach <id>`)."""
    return [p.opened.argv[2] for p in rig.ptys if p.opened and p.opened.argv[1] == "attach"]


async def go(rig) -> dict:
    """`next-waiting` from the page; its answer."""
    return await rig.table.call("next-waiting", {}, PAGE_CALLER)             # as `w` sends it


def test_longest_wait_first_then_round(tmp_path):
    # Catches: `w` going by the list's order (NEW is listed first, OLD waited longer), never round, or to a calm row.
    async def body():
        rig = Rig(tmp_path, [entry(CALM), waits(OLD)])                       # OLD waits first
        await rig.sessions.poll_once()
        await rig.clock.advance(60)
        rig.cli.entries = [entry(CALM), waits(OLD), waits(NEW, startedAt=1794509000000)]  # NEW waits a minute later
        await rig.sessions.poll_once()
        order = [r["key"] for r in rig.hub.state()["rows"]]                  # the list: NEW on top
        selected = []                                                        # after each `w`
        for _ in range(3):
            answer = await go(rig)
            selected.append((answer["ok"], rig.hub.view.selected, answer["result"]["selected"]))
        return order, selected
    order, selected = asyncio.run(body())
    assert order == [NEW, CALM, OLD]                                         # by the first start
    assert selected == [(True, OLD, OLD), (True, NEW, NEW), (True, OLD, OLD)]  # by the wait, then round


def test_nothing_with_the_only_waiting_row_selected_or_none_waiting(tmp_path):
    # Catches: the view moved (and the panels emptied) when there is nowhere else to go; and
    # `w` answered as a success that says nothing (read as broken in use), or the two reasons swapped.
    async def body():
        rig = Rig(tmp_path, [entry(CALM), waits(OLD)])
        await rig.sessions.poll_once()
        first = await go(rig)                                                # to OLD
        again = await go(rig)                                                # the only one, selected: refused
        kept = rig.hub.view.selected                                         # still OLD
        rig.cli.entries = [entry(CALM), entry(OLD)]                          # answered: nobody waits
        await rig.sessions.poll_once()
        await rig.table.call("select", {"session": CALM}, PAGE_CALLER)
        none = await go(rig)
        return first["result"]["selected"], again, kept, none, rig.hub.view.selected
    first, again, kept, none, last = asyncio.run(body())
    assert first == OLD and again == {"ok": False, "error": "no other session needs you"} and kept == OLD
    assert none == {"ok": False, "error": "no session needs you"} and last == CALM


def test_an_arrows_select_no_pty_before_the_rest_none_for_a_row_not_running(tmp_path):
    # Catches: `w` opening a pty at once (an explicit open) or waking a session that is not running (attaching
    # restarts it): it is the select an arrow makes, nothing more.
    async def body():
        rig = Rig(tmp_path, [waits(ASLEEP, pid=None), waits(OLD)])           # both wait from the first poll
        rig.join()                                                           # a page: an attach may happen
        await rig.sessions.poll_once()
        await go(rig)                                                        # equal waits: the list's order, ASLEEP
        await rig.clock.advance(1.0)                                         # well past the rest
        asleep = (rig.hub.view.selected, attaches(rig))
        await go(rig)                                                        # the other one, running
        at_once = (rig.hub.view.selected, attaches(rig))
        await rig.clock.advance(REST_BEFORE_ATTACH_MS / 1000 - 0.01)         # not rested yet
        before_rest = attaches(rig)
        await rig.clock.advance(0.02)                                        # rested
        return asleep, at_once, before_rest, attaches(rig)
    asleep, at_once, before_rest, rested = asyncio.run(body())
    assert asleep == (ASLEEP, [])                                            # not running: never attached
    assert at_once == (OLD, []) and before_rest == []                        # no pty before the rest
    assert rested == [OLD]                                                   # a running row: attached after its rest
