"""A session dispatched from Claude Code's agent view opened in the app shows on the left and,
when the view ends, is the one selected and attached. The view's claim (`Recorder.claim_view`) starts from the list as
it was when the view OPENED: the last whole read before it, or a read made at the open, before the view's pty starts,
when the app has none yet; never a read merged while the pty opens. While the view runs nothing is selected for what
it dispatches; its end gives the pane and the selection to the newest row claimed from it (by `started_at`), else to
the row it opened over, as before. In the real wiring over the fakes with the real claim policy; every expected value
is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model import own as rules                                           # the real claim policy
from ade.model.driving import PtyKind                                        # the pane's kinds
from ade.model.own import CLAIM_S                                            # the claim's time after the view's end
from ade.model.view import select                                            # a selection moved with no attach
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.start_choice import CHOICE                                        # a start's model and effort
from tests.usecases.rig import entry                                         # a made-up background entry
from tests.usecases.test_agents_pane import FOLDER, ViewRig, pane, view      # the view's rig; the pane; the press

A, B, C, D = "0000000a", "0000000b", "0000000c", "0000000d"                  # background sessions
WORKING = {"state": "working", "status": "busy"}                             # a running row at work


def drawn(rig) -> list:
    """The keys of the pushed rows."""
    return [r["key"] for r in rig.hub.state()["rows"]]                       # what the person sees


async def opened(rig) -> None:
    """One page that owns the size, then the agent view opened in the pane (asserted)."""
    page, _sink = rig.join()                                                 # one page, acknowledging
    rig.terminal.report(page, "input", True)                                 # it owns the size
    answer = await view(rig)                                                 # the panel's press
    assert answer["ok"] is True and pane(rig)["kind"] == "agents", answer    # open


async def dispatched(rig, *extra) -> list:
    """`extra` listed beside A and B (dispatched from the view); one whole read; the keys drawn after it."""
    rig.cli.entries = [entry(A), entry(B), *extra]                           # what Claude Code lists now
    await rig.sessions.poll_once()                                           # the read that lists them
    return drawn(rig)                                                        # what the person sees


def test_a_dispatch_before_the_first_read_after_the_open_is_claimed(tmp_path):
    # Catches: the view's baseline taken from the first whole read after the open.
    async def body():
        rig = ViewRig(tmp_path, [entry(A), entry(B)], claim=rules.claimed)  # strangers to the real rule
        await rig.sessions.poll_once()                                       # the last whole read before the view
        await opened(rig)                                                    # the view open
        return await dispatched(rig, entry(C, **WORKING))                    # C dispatched at once
    assert asyncio.run(body()) == [C]                                        # own, drawn


def test_a_view_opened_before_any_whole_read_takes_its_baseline_at_the_open(tmp_path):
    # Catches: a view opened before the app's first whole read, whose first read after the open became the baseline:
    # a session dispatched before that read was never claimed.
    async def body():
        rig = ViewRig(tmp_path, [entry(A), entry(B)], claim=rules.claimed)  # no read since the start
        await opened(rig)                                                    # the view open at once
        return await dispatched(rig, entry(C, **WORKING))                    # C dispatched before any read
    assert asyncio.run(body()) == [C]                                        # own, drawn; A and B stay elsewhere


def test_a_read_merged_while_the_views_pty_opens_is_not_its_baseline(tmp_path):
    # Catches: the claim opened after the pty, so that a whole read merged during the open (here listing C) became
    # the baseline and C was never claimed.
    async def body():
        rig = ViewRig(tmp_path, [entry(A), entry(B)], claim=rules.claimed)  # strangers to the real rule
        await rig.sessions.poll_once()                                       # the last whole read before the view
        page, _sink = rig.join()                                             # one page
        rig.terminal.report(page, "input", True)                             # it owns the size
        gate = asyncio.Event()                                               # the view's pty starts slowly
        press = asyncio.create_task(view(rig))                               # the panel's press
        for _ in range(20):                                                  # until the view's pty exists
            await asyncio.sleep(0)                                           # one turn
            if rig.ptys:                                                     # made: its open yields once first
                break                                                        # hold it here
        rig.pty.open_gate = gate                                             # its child starts slowly
        await dispatched(rig, entry(C, **WORKING))                           # a whole read during the open lists C
        gate.set()                                                           # the pty opens
        assert (await press)["ok"] is True                                   # the view is open
        return await dispatched(rig, entry(C, **WORKING))                    # the next read
    assert asyncio.run(body()) == [C]                                        # claimed all the same


def test_a_dispatch_with_no_pid_and_no_name_is_claimed_as_any_other(tmp_path):
    # Catches: a dispatched row lost because it first lists with no process or no name (measured: it is not).
    async def body():
        rig = ViewRig(tmp_path, [entry(A), entry(B)], claim=rules.claimed)  # strangers to the real rule
        await rig.sessions.poll_once()                                       # the last whole read before the view
        await opened(rig)                                                    # the view open
        return await dispatched(rig, entry(C, pid=None, name=None))          # no process, no name yet
    assert asyncio.run(body()) == [C]                                        # own, drawn


def test_nothing_is_selected_for_a_claimed_row_while_the_view_runs(tmp_path):
    # Catches: the view closed, or the selection moved, by the claim of what it dispatched.
    async def body():
        rig = ViewRig(tmp_path, [entry(A), entry(B)], claim=rules.claimed)  # strangers to the real rule
        await rig.sessions.poll_once()                                       # the last whole read before the view
        await opened(rig)                                                    # the view open, nothing selected
        await dispatched(rig, entry(C, **WORKING))                           # C claimed
        await rig.clock.advance(1.0)                                         # any rest
        return rig.hub.view.selected, rig.terminal.kind, len(rig.ptys)       # unchanged
    assert asyncio.run(body()) == (None, PtyKind.AGENTS, 1)                  # nothing selected, the view stays


def test_the_views_end_selects_and_attaches_the_newest_row_claimed_from_it(tmp_path):
    # Catches: the view's end giving the pane back to the row it opened over while the person dispatched a session
    # from it (the person's «do not add to the left side as i asked»), or the older of two dispatched.
    async def body():
        rig = ViewRig(tmp_path, [entry(A), entry(B)], claim=rules.claimed)  # strangers to the real rule
        await rig.sessions.poll_once()                                       # the last whole read before the view
        await rig.sessions.record.mark([rig.row(A)])                         # A the app's own
        await rig.sessions.poll_once()                                       # drawn
        rig.hub.apply(lambda v: select(v, A))                                # A selected, no attach asked
        await opened(rig)                                                    # the view open over A
        await dispatched(rig, entry(C, **WORKING), entry(D, **WORKING))      # C, then D (started later), claimed
        rig.pty.end(0)                                                       # the person left the view
        await rig.settle()                                                   # the end's own read and choice
        await rig.clock.advance(0.5)                                         # the rest, the list read again
        return rig.hub.view.selected, rig.pty.opened.argv, sorted(drawn(rig))  # where the pane went; all drawn
    assert asyncio.run(body()) == (D, ("claude", "attach", D), [A, C, D])    # the newest claimed, attached


def test_the_views_end_with_nothing_claimed_gives_the_pane_back_to_the_row_it_opened_over(tmp_path):
    # Catches: the end's new choice moving the selection when nothing was dispatched.
    async def body():
        rig = ViewRig(tmp_path, [entry(A), entry(B)], claim=rules.claimed)  # strangers to the real rule
        await rig.sessions.poll_once()                                       # the last whole read before the view
        await rig.sessions.record.mark([rig.row(A)])                         # A the app's own
        await rig.sessions.poll_once()                                       # drawn
        rig.hub.apply(lambda v: select(v, A))                                # A selected, no attach asked
        await opened(rig)                                                    # the view open over A
        rig.pty.end(0)                                                       # the person left the view
        await rig.settle()                                                   # the end's own read and choice
        await rig.clock.advance(0.5)                                         # the rest, the list read again
        return rig.hub.view.selected, rig.pty.opened.argv                    # as before
    assert asyncio.run(body()) == (A, ("claude", "attach", A))               # the row it opened over


def test_the_claim_lasts_sixty_seconds_after_the_views_end_and_no_more(tmp_path):
    # Catches: a claim cut short at the end (a session the view dispatched, listed a moment later, lost), or one that
    # never ends (measured: the window as designed).
    async def body():
        rig = ViewRig(tmp_path, [entry(A), entry(B)], claim=rules.claimed)  # strangers to the real rule
        await rig.sessions.poll_once()                                       # the last whole read before the view
        await opened(rig)                                                    # the view open
        rig.pty.end(0)                                                       # the person left the view
        await rig.settle()                                                   # the end heard
        await rig.clock.advance(0.0)                                         # the pane given back
        await dispatched(rig)                                                # the read that hears the end
        await rig.clock.advance(CLAIM_S - 1)                                 # 59 s later
        early = await dispatched(rig, entry(C, **WORKING))                   # listed now: claimed
        await rig.clock.advance(2.0)                                         # 61 s after the end
        late = await dispatched(rig, entry(C, **WORKING), entry(D, **WORKING))  # D listed now: not claimed
        return early, late
    assert asyncio.run(body()) == ([C], [C])                                 # C at 59 s; D at 61 s stays elsewhere


def test_a_view_refused_by_a_live_launch_leaves_no_claim(tmp_path):
    # Catches: the claim opened before the view's pty and left behind when the view was refused (a row started
    # elsewhere then made the app's own).
    async def body():
        rig = ViewRig(tmp_path, [entry(A), entry(B)], claim=rules.claimed)  # strangers to the real rule
        await rig.sessions.poll_once()                                       # the last whole read before the view
        page, _sink = rig.join()                                             # one page
        rig.terminal.report(page, "input", True)                             # it owns the size
        start = asyncio.create_task(rig.table.call("start", {"folder": FOLDER, **CHOICE}, PAGE_CALLER))
        await rig.settle()                                                   # the launch holds the pane
        refused = await view(rig)                                            # the view asked meanwhile
        rig.pty.end(1)                                                       # the launch fails
        await asyncio.wait_for(start, 1.0)                                   # its start ends
        listed = await dispatched(rig, entry(C, cwd="/home/user/project-2", **WORKING))  # started elsewhere
        return refused["ok"], listed
    assert asyncio.run(body()) == (False, [])                                # refused; C stays elsewhere


def test_a_selection_moved_during_the_ends_read_is_left_alone(tmp_path):
    # Catches: the view's end taking the selection back from a row the person pressed meanwhile.
    async def body():
        rig = ViewRig(tmp_path, [entry(A), entry(B)], claim=rules.claimed)  # strangers to the real rule
        await rig.sessions.poll_once()                                       # the last whole read before the view
        await rig.sessions.record.mark([rig.row(A), rig.row(B)])             # both the app's own
        await rig.sessions.poll_once()                                       # drawn
        await opened(rig)                                                    # the view open over none
        await dispatched(rig, entry(C, **WORKING))                           # C claimed
        held = asyncio.Event()                                               # the end's read is slow
        real = rig.cli.list_raw                                              # the fake's own read

        async def slow(cwd):
            """The list, once the test let it go."""
            await held.wait()                                                # held
            return await real(cwd)                                           # then read

        rig.cli.list_raw = slow                                              # every read waits
        rig.pty.end(0)                                                       # the person left the view
        turn = asyncio.create_task(rig.clock.advance(0.0))                   # the end's choice starts its read
        await rig.settle()                                                   # it waits on the read
        rig.hub.apply(lambda v: select(v, B))                                # the person pressed B meanwhile
        held.set()                                                           # the read answers
        await asyncio.wait_for(turn, 1.0)                                    # the choice decides
        rig.cli.list_raw = real                                              # reads as usual
        return rig.hub.view.selected                                         # whose
    assert asyncio.run(body()) == B                                          # the person's
