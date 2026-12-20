"""No byte reaches a session's pty except a page's input from the page that owns the size, or `keys` under
its rules. The fake pty records every byte; each test compares the record with what the test itself sent.

`agent_keys` is called directly and the switch set through `ViewHub.drive`: the `keys` command and the switch's own
timing are tested in `test_keys_command.py`.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # raised refusals

from ade.model.driving import Refusal, attached, switch_keys                 # the reasons; a clean attach; the switch
from ade.model.view import Tab, select, set_tab, show_subagent               # what the pane shows
from ade.usecases.terminal_types import KeysRefused                          # the refusal
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.start_choice import CHOICE                                        # every start's model and effort

A, B = "0000000a", "0000000b"                                                # two live sessions
ATTACH_A = ("claude", "attach", A)                                           # the attach line of A


async def attached_to_a(tmp_path, *more):
    """A rig with A selected and attached, one page that shows the terminal (visible, on screen)."""
    rig = Rig(tmp_path, [entry(A), entry(B), *more])                         # listed
    await rig.sessions.poll_once()                                           # read
    page, sink = rig.join()                                                  # one page, visible, its terminal on screen
    rig.hub.apply(lambda v: select(v, A))                                    # A selected
    await rig.terminal.attach(rig.row(A), explicit=True)                     # and attached
    return rig, page, sink                                                   # ready


def switch_on(rig):
    """The person's switch, on for an hour (the `keys-switch` command does this with the settings' duration)."""
    now, wall = rig.clock.monotonic(), rig.clock.now()                       # the instant
    rig.hub.drive(lambda d: switch_keys(d, True, now, wall, 3600.0))         # on


async def refused(rig, target: str, reason: Refusal) -> None:
    """`agent_keys` is refused with `reason` and nothing is written anywhere."""
    before = rig.fed()                                                       # the record so far
    with pytest.raises(KeysRefused) as caught:                               # refused
        await rig.terminal.agent_keys(target, b"made-up keys\r")             # a caller's keys
    assert caught.value.reason is reason                                     # for that reason
    assert rig.fed() == before                                               # not one byte


def test_record_equals_sent_bytes(tmp_path):
    # Catches: a byte the app writes on its own (an auto-answer, a reply, a reset), a byte of a page that does not
    # own the size, a byte of an old pty reaching a new one, or bytes written by a start, a selection, a switch,
    # a resize, a poll or a delete.
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(B)])                            # two sessions
        await rig.sessions.poll_once()                                       # listed
        one, two = Sink(), Sink()                                            # two pages
        (p1, _), (p2, _) = rig.join(one), rig.join(two)                      # both open; each acknowledges new ptys
        start = asyncio.create_task(rig.lifecycle.start_for_person("/home/user/project-1", **CHOICE))  # a person's start
        await rig.settle()                                                   # the launch pty is open
        launch = rig.pty                                                     # pty 1
        rig.terminal.report(p1, "input", True)                               # the person pressed a key in page 1
        rig.terminal.send_input(p1, b"1")                                    # answers a dialog of the launch
        rig.terminal.send_input(p2, b"\x1b[I")                               # page 2's widget replies: not the owner
        rig.cli.entries = rig.cli.entries + [entry("0000000c")]              # the supervisor lists the new session
        launch.end(0)                                                        # the launch ends
        await start                                                          # selected and attached: pty 2
        rig.terminal.send_input(p1, b"made-up text\r")                       # typed into the new session
        rig.hub.apply(lambda v: select(v, B))                                # an arrow: B
        await rig.terminal.attach(rig.row(B))                                # closes pty 2 at once
        rig.terminal.send_input(p1, b"lost")                                 # no pty while the selection rests
        await rig.clock.advance(0.4)                                         # rested: pty 3, after a fresh read
        switch_on(rig)                                                       # the keys switch: writes nothing
        rig.terminal.resize(p1, 100, 30)                                     # a resize: a size, not bytes
        await rig.sessions.poll_once()                                       # a poll
        await rig.lifecycle.delete(rig.row(A))                               # a delete of another session
        rig.terminal.send_input(p2, b"x")                                    # page 2 still not the owner
        rig.terminal.send_input(p1, b"\x1b[A")                               # an arrow key in page 1
        assert [p.opened.argv[:2] for p in rig.ptys] == [("claude", "--bg"), ("claude", "attach"), ("claude", "attach")]
        assert [p.fed for p in rig.ptys] == [[b"1"], [b"made-up text\r"], [b"\x1b[A"]]  # exactly what page 1 sent
        assert rig.ptys[2].sizes == [(100, 30)]                              # the resize reached the pty as a size
    asyncio.run(body())


def test_keys_refused_with_switch_off(tmp_path):
    # Catches: a caller typing into a session while the person has not switched outside keys on.
    async def body():
        rig, _page, _sink = await attached_to_a(tmp_path)                    # everything else allows it
        await refused(rig, A, Refusal.SWITCH_OFF)                            # off at every start
        switch_on(rig)                                                       # on
        await rig.clock.advance(3600.0)                                      # its hour is up
        await refused(rig, A, Refusal.SWITCH_OFF)                            # off again at its end
    asyncio.run(body())


def test_keys_refused_in_each_refused_state(tmp_path):
    # Catches: keys written while the pane does not show that session's live terminal to anyone: Diff tab, a
    # subagent shown, a panel over it, no pty yet, no page, a terminal not on screen, a launch pty, the quiet period.
    async def body():
        rig, page, _sink = await attached_to_a(tmp_path)                     # allowed as it stands
        switch_on(rig)                                                       # on
        rig.hub.apply(lambda v: set_tab(v, Tab.DIFF))                        # the Diff tab
        await refused(rig, A, Refusal.DIFF_TAB)
        rig.hub.apply(lambda v: show_subagent(set_tab(v, Tab.SESSION), "a1"))  # a subagent over the terminal
        await refused(rig, A, Refusal.SUBAGENT)
        rig.hub.apply(lambda v: show_subagent(v, None))                      # back to `main`
        rig.terminal.report(page, "on_screen", False)                        # a panel over it
        await refused(rig, A, Refusal.OFF_SCREEN)
        rig.terminal.report(page, "on_screen", True)                         # the panel closed
        rig.terminal.report(page, "visible", False)                          # the window is hidden
        await refused(rig, A, Refusal.OFF_SCREEN)
        rig.terminal.report(page, "visible", True)                           # shown again
        rig.terminal.report(page, "input", False)                            # the person pressed a key in the bar
        await refused(rig, A, Refusal.QUIET)                                 # the person comes first
        await rig.clock.advance(5.0)                                         # the quiet period is over
        await rig.terminal.attach(rig.row(A))                                # selected again: resting, no pty yet
        await refused(rig, A, Refusal.NOT_ATTACHED)
        await rig.clock.advance(0.4)                                         # attached again
        launching = asyncio.create_task(rig.terminal.launch(rig.cli.launch_argv("/home/user/project-1", {}, **CHOICE)))
        await rig.settle()                                                   # a launch pty in the pane
        await refused(rig, A, Refusal.LAUNCH)
        rig.pty.end(0)                                                       # the launch ends
        await launching                                                      # done
        await rig.terminal.leave(page)                                       # the last page closes
        await refused(rig, A, Refusal.SWITCH_OFF)                            # and the switch ended with it
        switch_on(rig)                                                       # on again, with no page at all
        await refused(rig, A, Refusal.NOT_ATTACHED)                          # no page: no pty
    asyncio.run(body())


def test_keys_refused_for_another_session(tmp_path):
    # Catches: keys meant for one session landing in another: a target that is not the selected row, or a pty
    # still attached to the previous row between a selection and its attach.
    async def body():
        rig, _page, _sink = await attached_to_a(tmp_path)                    # A attached
        switch_on(rig)                                                       # on
        await refused(rig, B, Refusal.NOT_SELECTED)                          # B is not selected
        rig.hub.apply(lambda v: select(v, B))                                # B selected by the view alone
        await refused(rig, B, Refusal.NOT_ATTACHED)                          # the pty is still A's
        await refused(rig, A, Refusal.NOT_SELECTED)                          # and A is no longer selected
    asyncio.run(body())


def test_reattach_before_keys_after_any_input(tmp_path):
    # Catches: a caller's keys written into a pty that has taken input since its attach (the pane may show agent
    # view or another session), without the attach redone first; or a reattach that keeps the old pty.
    async def body():
        rig, page, _sink = await attached_to_a(tmp_path)                     # A attached: pty 1
        switch_on(rig)                                                       # on
        await rig.terminal.agent_keys(A, b"one")                             # no input since the attach
        assert len(rig.ptys) == 1 and rig.ptys[0].fed == [b"one"]            # written as it is
        task = asyncio.create_task(rig.terminal.agent_keys(A, b"two"))       # a caller's keys were input too
        await rig.settle()                                                   # the attach is redone at once
        assert len(rig.ptys) == 2 and rig.ptys[0].closed and rig.ptys[1].opened.argv == ATTACH_A
        assert rig.ptys[1].fed == []                                         # nothing before the repaint
        await rig.clock.advance(2.5)                                         # the client repainted
        await task                                                           # then the keys
        assert [p.fed for p in rig.ptys] == [[b"one"], [b"two"]]             # each pty got only its own
        rig.terminal.report(page, "input", True)                             # the person pressed a key in the pane
        await rig.clock.advance(5.0)                                         # after the quiet period
        task = asyncio.create_task(rig.terminal.agent_keys(A, b"three"))     # keys again
        await rig.settle()                                                   # the attach is redone
        rig.terminal.report(page, "input", False)                            # the person presses meanwhile
        await rig.clock.advance(2.5)                                         # the repaint's wait
        with pytest.raises(KeysRefused) as caught:                           # asked again before writing
            await task                                                       # refused
        assert caught.value.reason is Refusal.QUIET                          # the person comes first
        assert [p.opened.argv for p in rig.ptys] == [ATTACH_A] * 3           # a new attach each time
        assert [p.fed for p in rig.ptys] == [[b"one"], [b"two"], []]         # nothing after the press
    asyncio.run(body())


def test_a_press_in_the_terminal_makes_keys_reattach_and_one_in_the_bar_does_not(tmp_path):
    # Catches: the press of a page reaching the hub without «in the terminal», so that a
    # caller's keys land in a pty the person has led elsewhere (agent view, another session) without a new attach.
    async def body():
        rig, page, _sink = await attached_to_a(tmp_path)                     # A attached: pty 1
        switch_on(rig)                                                       # on
        rig.terminal.report(page, "input", False)                            # a key in the bar
        await rig.clock.advance(5.0)                                         # after the quiet period
        await rig.terminal.agent_keys(A, b"one")                             # no input in the pane: written as is
        assert len(rig.ptys) == 1 and rig.ptys[0].fed == [b"one"]            # no new attach
        rig.hub.drive(attached)                                              # (the caller's own keys count as input)
        rig.terminal.report(page, "input", True)                             # a key in the pane itself
        await rig.clock.advance(5.0)                                         # after the quiet period
        task = asyncio.create_task(rig.terminal.agent_keys(A, b"two"))       # keys again
        await rig.settle()                                                   # the attach is redone first
        assert len(rig.ptys) == 2 and rig.ptys[1].opened.argv == ATTACH_A and rig.ptys[1].fed == []
        await rig.clock.advance(2.5)                                         # the repaint
        await task                                                           # then the keys
        assert [p.fed for p in rig.ptys] == [[b"one"], [b"two"]]             # the new pty only
    asyncio.run(body())
