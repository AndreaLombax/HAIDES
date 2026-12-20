"""The `keys` command and the keys switch, through the table as either way in sends them: the text and
the named keys become bytes written out here byte by byte; one call of `Terminal.agent_keys`; every refusal is the
rule's own words and nothing is written; the switch goes on for the settings' duration and ends on time, when
switched off, and with the last page. The rules themselves (`model.driving`, `Terminal.agent_keys`) are tested apart.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # a setting changed for one test

from ade.model.driving import Refusal                                        # the rule's words
from ade.model.settings import Settings                                      # the defaults
from ade.model.view import Tab, select, set_tab, show_subagent               # what the pane shows
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the two ways in
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.start_choice import CHOICE                                        # every start's model and effort

A, B = "0000000a", "0000000b"                                                # two live sessions
CALLER = Caller(Via.CONTROL, None, "a script")                               # an outside caller with no session
ALL_KEYS = ["enter", "newline", "esc", "tab", "shift-tab", "backspace", "up", "down", "right", "left", "pgup", "pgdn",
            "ctrl-c", "ctrl-o", "ctrl-b", "ctrl-r"]                          # every named key, in this order
ALL_BYTES = (b"\r" b"\n" b"\x1b" b"\t" b"\x1b[Z" b"\x7f" b"\x1b[A" b"\x1b[B" b"\x1b[C" b"\x1b[D" b"\x1b[5~" b"\x1b[6~"
             b"\x03" b"\x0f" b"\x02" b"\x12")                                # what a terminal sends for each, in order


async def attached_to_a(tmp_path) -> "tuple[Rig, int]":
    """A rig with A selected and attached, one page that shows the terminal (visible, on screen)."""
    rig = Rig(tmp_path, [entry(A), entry(B)])                                # listed
    await rig.sessions.poll_once()                                           # read
    page, _sink = rig.join()                                                 # one page, visible, its terminal on screen
    rig.hub.apply(lambda v: select(v, A))                                    # A selected
    await rig.terminal.attach(rig.row(A), explicit=True)                     # and attached: pty 1
    return rig, page                                                         # ready


async def switch(rig, on: bool = True) -> dict:
    """The person's switch, as the page sends it."""
    return await rig.table.call("keys-switch", {"on": on}, PAGE_CALLER)      # from the settings panel


def test_text_and_named_keys_encoded_byte_by_byte(tmp_path):
    # Catches: text not sent as UTF-8, an Enter added after the text, a named key's bytes wrong or out of order,
    # or the keys sent before the text.
    async def body():
        rig, _page = await attached_to_a(tmp_path)                           # A attached
        assert (await switch(rig))["ok"] is True                             # the person switched it on
        answer = await rig.table.call("keys", {"session": A, "text": "héllo ✓\n", "keys": ALL_KEYS}, CALLER)
        assert answer == {"ok": True, "result": {"session": A, "bytes": 43}}  # 11 bytes of text, 32 of keys
        assert rig.fed() == [b"h\xc3\xa9llo \xe2\x9c\x93\n" + ALL_BYTES]     # one write, text first, no Enter added
    asyncio.run(body())


def test_text_alone_and_keys_alone(tmp_path):
    # Catches: an Enter added to a text sent alone, or a text required when only keys are sent.
    async def body():
        rig, _page = await attached_to_a(tmp_path)                           # A attached: pty 1
        await switch(rig)                                                    # on
        assert (await rig.table.call("keys", {"session": A, "text": "y"}, CALLER))["ok"] is True  # the text alone
        task = asyncio.create_task(rig.table.call("keys", {"session": "made-up text 0000000a",  # by its name
                                                           "keys": ["enter", "enter"]}, CALLER))  # keys alone
        await rig.settle()                                                   # the attach is redone (input since)
        await rig.clock.advance(2.5)                                         # the repaint's wait
        assert (await task) == {"ok": True, "result": {"session": A, "bytes": 2}}  # written to the new attach
        assert [p.fed for p in rig.ptys] == [[b"y"], [b"\r\r"]]              # each as sent, nothing added
    asyncio.run(body())


def test_one_call_of_agent_keys_per_command(tmp_path):
    # Catches: a second writer, a retry after a refusal, or a fallback that writes another way.
    async def body():
        rig, _page = await attached_to_a(tmp_path)                           # A attached
        calls, real = [], rig.terminal.agent_keys                            # every call the command makes
        async def spy(target, data):                                         # the same method, counted
            calls.append((target, data))                                     # what it was given
            return await real(target, data)                                  # the rule decides, as always
        rig.terminal.agent_keys = spy                                        # seen by the handler at its next call
        refused = await rig.table.call("keys", {"session": A, "text": "x"}, CALLER)  # the switch is off
        assert refused == {"ok": False, "error": Refusal.SWITCH_OFF.value} and calls == [(A, b"x")]  # once, no retry
        await switch(rig)                                                    # on
        typed = await rig.table.call("keys", {"session": "made-up text 0000000a", "keys": ["enter"]}, CALLER)
        assert typed["ok"] is True and calls == [(A, b"x"), (A, b"\r")]      # once more, for the row's key
        assert rig.fed() == [b"\r"]                                          # only what was allowed
    asyncio.run(body())


async def refused_with(rig, args: dict, error: str, caller: Caller = CALLER) -> None:
    """`keys` with `args` is answered `{ok: false, error}` with these words, and nothing is written anywhere."""
    before = rig.fed()                                                       # the record so far
    assert await rig.table.call("keys", args, caller) == {"ok": False, "error": error}  # said
    assert rig.fed() == before                                               # not one byte


def test_each_refusal_answered_and_nothing_written(tmp_path):
    # Catches: a refusal answered as success, a refusal in other words than the rule's, or a byte written before
    # (or despite) the refusal.
    async def body():
        rig, page = await attached_to_a(tmp_path)                            # allowed as it stands, but for the switch
        keys = {"session": A, "text": "made-up"}                             # the same keys each time
        await refused_with(rig, keys, Refusal.SWITCH_OFF.value)              # off at every start
        await switch(rig)                                                    # on
        await refused_with(rig, {"session": B, "text": "x"}, Refusal.NOT_SELECTED.value)  # not the selected one
        await refused_with(rig, {"session": "made-up nobody", "text": "x"}, "no single session is named 'made-up nobody'")
        await refused_with(rig, {"session": A, "keys": ["f13"]}, "keys: unknown key 'f13'; the named keys are "
                           + ", ".join(ALL_KEYS))                            # a name the table does not know
        await refused_with(rig, {"session": A}, "keys: nothing to type: give a text, keys, or both")
        await refused_with(rig, {"session": A, "text": "", "keys": []}, "keys: nothing to type: give a text, keys, or both")
        rig.hub.apply(lambda v: set_tab(v, Tab.DIFF))                        # the Diff tab
        await refused_with(rig, keys, Refusal.DIFF_TAB.value)
        rig.hub.apply(lambda v: show_subagent(set_tab(v, Tab.SESSION), "a1"))  # a subagent over the terminal
        await refused_with(rig, keys, Refusal.SUBAGENT.value)
        rig.hub.apply(lambda v: show_subagent(v, None))                      # back to `main`
        rig.terminal.report(page, "on_screen", False)                        # a panel over it
        await refused_with(rig, keys, Refusal.OFF_SCREEN.value)
        rig.terminal.report(page, "on_screen", True)                         # the panel closed
        rig.terminal.report(page, "input", False)                            # the person pressed a key in the bar
        await refused_with(rig, keys, Refusal.QUIET.value)                   # from outside: the table's check
        await refused_with(rig, keys, Refusal.QUIET.value, PAGE_CALLER)      # from the page: the rule's, same words
        await rig.clock.advance(5.0)                                         # the quiet period is over
        rig.hub.apply(lambda v: select(v, B))                                # B selected by the view alone
        await refused_with(rig, {"session": B, "text": "x"}, Refusal.NOT_ATTACHED.value)  # the pty is still A's
        rig.hub.apply(lambda v: select(v, A))                                # A again
        launching = asyncio.create_task(rig.terminal.launch(rig.cli.launch_argv("/home/user/project-1", {}, **CHOICE)))
        await rig.settle()                                                   # a launch pty in the pane
        await refused_with(rig, keys, Refusal.LAUNCH.value)
        rig.pty.end(0)                                                       # the launch ends
        await launching                                                      # done
        assert rig.fed() == []                                               # nothing, ever, in this test
    asyncio.run(body())


def test_the_switch_goes_on_for_the_settings_duration_and_ends_on_time(tmp_path):
    # Catches: a switch that never ends, ends at another time than the setting says, is ended early by the timer of
    # an earlier switch, or shows an end that is not the one it has.
    async def body():
        rig, _page = await attached_to_a(tmp_path)                           # a page open
        wall = rig.clock.now()                                               # the made-up wall clock now
        assert await switch(rig) == {"ok": True, "result": {"keys_on": True, "keys_until": wall + 3600.0,
                                                            "outside": None}}  # 60 minutes by default
        assert rig.hub.state()["driving"]["keys_on"] is True                 # pushed
        await rig.clock.advance(3599.0)                                      # a second before its end
        assert rig.hub.state()["driving"]["keys_on"] is True                 # still on
        await rig.clock.advance(1.0)                                         # its end
        assert rig.hub.state()["driving"] == {"keys_on": False, "keys_until": None, "outside": None}  # off, pushed
        await switch(rig)                                                    # on again at T
        await rig.clock.advance(1800.0)                                      # half an hour later
        renewed = await switch(rig)                                          # switched on again: a new hour from now
        assert renewed["result"]["keys_until"] == wall + 3600.0 + 1800.0 + 3600.0  # the new end
        await rig.clock.advance(1800.0)                                      # the first switch's end passes
        assert rig.hub.state()["driving"]["keys_on"] is True                 # the earlier timer ended nothing
        await rig.clock.advance(1800.0)                                      # the renewed end
        assert rig.hub.state()["driving"]["keys_on"] is False                # off
        rig.settings.get = lambda: replace(Settings(), keys_minutes=2)       # the person set two minutes
        assert (await switch(rig))["result"]["keys_until"] == rig.clock.now() + 120.0  # the setting's duration
        await rig.clock.advance(120.0)                                       # two minutes
        assert rig.hub.state()["driving"]["keys_on"] is False                # off on time
    asyncio.run(body())


def test_the_switch_ends_when_switched_off_and_with_the_last_page(tmp_path):
    # Catches: a switch that stays on after the person switched it off, or after the last page closed (nobody
    # would see what a caller types), or that a pending timer turns on again.
    async def body():
        rig, page = await attached_to_a(tmp_path)                            # one page
        await switch(rig)                                                    # on
        assert await switch(rig, False) == {"ok": True, "result": {"keys_on": False, "keys_until": None,
                                                                   "outside": None}}  # off at once
        await rig.clock.advance(3600.0)                                      # the old end passes
        assert rig.hub.state()["driving"]["keys_on"] is False                # still off
        await switch(rig)                                                    # on again
        await rig.terminal.leave(page)                                       # the last page closes
        assert rig.hub.state()["driving"]["keys_on"] is False                # off with it
        await rig.clock.advance(3600.0)                                      # its timer runs
        assert rig.hub.state()["driving"]["keys_on"] is False                # and ends nothing more
    asyncio.run(body())
