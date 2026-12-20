"""Each session's centre back at a pick, on the real wiring over the fakes: a kept Shell tab and a kept drawer come back
as they were left (alive with the same shell while it lives, else the existing words), a session never picked shows
the Session tab and no drawer, no pty is opened by a pick; the recalled file's panel after the re-root, in its mode,
and a file that is gone closed with no words; and the three starts over the hub (`ViewHub.restore`), with «Resume
where I left». Expected values are written out here, never produced by the code under test.
"""
import asyncio                                                               # the use cases are async

from ade.model.shell_state import NO_SHELL_WORDS                             # the words where none runs
from ade.model.state import CountsState, DiffPanel, FileState                # the Diff tab as pushed
from ade.model.view import Tab, Wing, open_file, select, set_widths, set_wing  # the view's transitions
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from ade.usecases.file_back import FileBack                                  # under test, alone
from ade.usecases.view import ViewHub                                        # the starts, under test
from tests.fakes.clock import FakeClock                                      # a clock that stands still
from tests.fakes.log import FakeLog                                          # the log in memory
from tests.fakes.settings_store import FakeSettingsStore                      # the layout in memory
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.tab_shell_rig import KEYS, TabShellRig                   # the rig with both kinds of shell

A, B = KEYS[0], KEYS[1]                                                      # two sessions in project-1
ONE, TWO = "/home/user/project-1", "/home/user/project-2"                    # their folders, in the file's cases
LEFT = {"selected": A, "tab": "diff", "file": "a.py", "shell": True, "wings": ["bar"], "last": A}  # A left so


def since_last_reset(sink) -> bytes:
    """The bytes a page was sent after its last reset: the tail of the shell shown then."""
    at = max(i for i, (what, m) in enumerate(sink.got) if what == "frame" and m.get("type") == "reset")  # the last
    return b"".join(m for what, m in sink.got[at + 1:] if what == "bytes")   # the tail's bytes


async def pick(rig, key: str) -> None:
    """The page's `select` (an arrow onto `key`), then the shells' turn."""
    assert (await rig.table.call("select", {"session": key}, PAGE_CALLER))["ok"]  # selected
    await rig.clock.advance(0)                                               # the shells follow
    await rig.settle()                                                       # what it started


def test_a_kept_shell_tab_comes_back_with_the_same_live_shell(tmp_path):
    # Catches: A's Shell tab drawn empty on B (the person's bug), A's tab lost by a pick, or a pick opening a pty.
    async def body():
        rig = TabShellRig(tmp_path)                                          # three rows
        sink, _ = await rig.tab_shown(A)                                     # A's Shell tab, its shell started
        rig.made_since(0)[0].emit(b"made-up tab line\r\n")                   # it prints
        await pick(rig, B)                                                   # B, never picked
        on_b = (rig.hub.view.tab, rig.part()["running"], rig.part()["session"])  # B's centre
        await pick(rig, A)                                                   # A again
        shells = rig.made_since(0)                                           # every login shell made
        return on_b, rig.hub.view.tab, rig.part(), shells, since_last_reset(sink)
    on_b, tab, part, shells, text = asyncio.run(body())                      # one run
    assert on_b == (Tab.SESSION, False, B)                                   # B: the Session tab, no shell of its own
    assert tab is Tab.SHELL and part["running"] is True and part["session"] == A  # A's tab, alive
    assert len(shells) == 1 and shells[0].closed is False                    # the same shell; none opened by a pick
    assert text == b"made-up tab line\r\n"                                  # shown again with its tail


def test_a_kept_shell_tab_with_no_live_shell_comes_back_with_its_words(tmp_path):
    # Catches: a Shell tab with no shell flipped to the Session tab, or a pick starting the shell the place needs.
    async def body():
        rig = TabShellRig(tmp_path)                                          # three rows
        await rig.tab_joined()                                               # a page
        await rig.selected(A)                                                # A
        for _ in range(2):                                                   # the `tab` key: Diff, then Shell
            await rig.tab(None)                                              # no shell started by the key
        await pick(rig, B)                                                   # B
        await pick(rig, A)                                                   # A again
        return rig.hub.view.tab, rig.part(), len(rig.made_since(0))
    tab, part, count = asyncio.run(body())                                   # one run
    assert tab is Tab.SHELL and count == 0                                   # the place remembered; nothing started
    assert part == {"running": False, "session": A, "scrollback": 5000, "words": NO_SHELL_WORDS, "note": None}


def test_a_kept_drawer_comes_back_alive_and_b_shows_none(tmp_path):
    # Catches: A's drawer drawn empty over B, A's drawer closed by a pick, A's shell ended by a pick, or a new one.
    async def body():
        rig = TabShellRig(tmp_path)                                          # three rows
        sink, _ = await rig.shown(A)                                         # A's drawer, its shell started
        rig.shell_ptys()[0].emit(b"made-up drawer line\r\n")                 # it prints
        await pick(rig, B)                                                   # B, never picked
        on_b = (rig.hub.view.shell, rig.hub.state()["shell"]["running"])     # B: no drawer, no shell
        resets = len(sink.frames("reset"))                                   # so far
        await pick(rig, A)                                                   # A again
        return on_b, rig.hub.view.shell, rig.hub.state()["shell"], rig.shell_ptys(), resets, sink
    on_b, shown, part, ptys, resets, sink = asyncio.run(body())              # one run
    assert on_b == (False, False)                                            # B shows no drawer
    assert shown is True and part["running"] is True and part["session"] == A  # A's drawer, alive
    assert len(ptys) == 1 and ptys[0].closed is False                        # the same shell, still running
    assert len(sink.frames("reset")) > resets and since_last_reset(sink) == b"made-up drawer line\r\n"  # its tail


def test_a_kept_drawer_whose_shell_ended_meanwhile_shows_the_line(tmp_path):
    # Catches: a drawer kept open over nothing with no words, or a pick that starts a shell in it.
    async def body():
        rig = TabShellRig(tmp_path)                                          # three rows
        await rig.shown(A)                                                   # A's drawer and shell
        await pick(rig, B)                                                   # B
        rig.shell_ptys()[0].end(0)                                           # A's shell ends while B is selected
        await rig.clock.advance(1)                                           # the shells' turn
        await pick(rig, A)                                                   # A again
        return rig.hub.view.shell, rig.hub.state()["shell"], len(rig.shell_ptys())
    shown, part, count = asyncio.run(body())                                 # one run
    assert shown is True and count == 1                                      # the place remembered; none started
    assert part["running"] is False and part["words"] == NO_SHELL_WORDS      # the existing line


def file_rig(tmp_path) -> "tuple[Rig, list]":
    """Two sessions in two folders, `a.txt` in A's; the re-root tasks of every pick kept, to await them."""
    rig = Rig(tmp_path, [entry(A, cwd=ONE), entry(B, cwd=TWO)])              # two live sessions
    rig.fs.add_file(f"{ONE}/a.txt", "made-up\n")                             # a file of A's folder
    tasks, soon = [], rig.sessions.follow_soon                               # the real call, spied on
    def spy():
        """The real call, its task kept."""
        task = soon()                                                        # started
        tasks.append(task)                                                   # kept
        return task                                                          # as the caller expects
    rig.sessions.follow_soon = spy                                           # `select` calls it by attribute
    return rig, tasks                                                        # for the case


async def picked(rig, tasks: list, key: str) -> None:
    """`pick`, then every re-root it started, ended."""
    await pick(rig, key)                                                     # selected
    await asyncio.gather(*tasks)                                             # the followers, the file's last


def test_the_recalled_file_gets_its_panel_after_the_re_root(tmp_path):
    # Catches: A's file back in the view with no panel (an empty pane), or a panel of another mode than the rule's.
    async def body():
        rig, tasks = file_rig(tmp_path)                                      # two sessions
        await rig.sessions.poll_once()                                       # listed
        await picked(rig, tasks, A)                                          # A
        await rig.table.call("open-file", {"path": "a.txt"}, PAGE_CALLER)    # its file
        await picked(rig, tasks, B)                                          # B
        on_b = (rig.hub.view.file, rig.hub.state()["panels"]["file"])        # nothing of A's
        await picked(rig, tasks, A)                                          # A again
        return on_b, rig.hub.view.file, rig.hub.state()["panels"]["file"]
    on_b, file, panel = asyncio.run(body())                                  # one run
    assert on_b == (None, None)                                              # B shows no file
    assert file == "a.txt" and panel == {"path": "a.txt", "mode": "text", "note": None, "file_kind": "text"}


def test_a_recalled_file_that_is_gone_is_closed_with_no_words(tmp_path):
    # Catches: a pane left open on a file that is no longer there, or a note said about it.
    async def body():
        rig, tasks = file_rig(tmp_path)                                      # two sessions
        await rig.sessions.poll_once()                                       # listed
        await picked(rig, tasks, A)                                          # A
        await rig.table.call("open-file", {"path": "a.txt"}, PAGE_CALLER)    # its file
        await picked(rig, tasks, B)                                          # B
        del rig.fs.files[f"{ONE}/a.txt"]                                     # removed meanwhile
        await picked(rig, tasks, A)                                          # A again
        return rig.hub.view, rig.hub.state()["panels"]["file"], rig.log.events
    view, panel, events = asyncio.run(body())                                # one run
    assert (view.file, view.centre, panel) == (None, True, None)             # closed, the session shown
    assert view.centres == () and not [k for k, _ in events if k == "follow.failed"]  # nothing kept, nothing said


class OnDisk:
    """`Changes.on_disk` and nothing else: a file is there or not."""

    def __init__(self, there: bool):
        """Every file there, or none."""
        self.there, self.asked = there, []                                   # the answer; what was asked

    async def on_disk(self, row, path: str) -> bool:
        """The answer, the question kept."""
        self.asked.append((row.key, path))                                   # asked
        return self.there                                                    # there or not


def test_the_file_s_panel_takes_the_diff_mode_and_acts_only_when_needed(tmp_path):
    # Catches: a changed file shown as text, a re-root of a followed conversation pushing the panel again, a
    # follow of nothing or a moved selection acting.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        await rig.sessions.poll_once()                                       # listed
        row, disk = rig.row(A), OnDisk(True)                                 # A; every file there
        back = FileBack(rig.hub, disk)                                       # under test
        rig.hub.apply(lambda v: select(v, A))                                # A selected
        await back.follow(row)                                               # no file: nothing asked
        rig.hub.apply(lambda v: open_file(v, "src/app.py"))                 # a file recalled, no panel yet
        rig.hub.put("panels.diff", DiffPanel(label="", first=[FileState(path="src/app.py", status="modified",
                    counts=None, old_path=None, drawable=True)], listed=[], second=[],
                    counts=CountsState(added=0, removed=0), notes=[]))       # the Diff tab lists it
        await back.follow(None)                                              # a re-root of nothing
        await back.follow(row)                                               # the re-root
        first = rig.hub.state()["panels"]["file"]                            # its panel
        await back.follow(row)                                               # again: pushed already
        return first, disk.asked
    first, asked = asyncio.run(body())                                       # one run
    assert first == {"path": "src/app.py", "mode": "diff", "note": None, "file_kind": "code"}  # the rule's mode
    assert asked == [(A, "src/app.py")]                                      # asked once, for the open file only


def hub(layout: dict) -> "tuple[ViewHub, FakeSettingsStore]":
    """A hub over a store that holds `layout`."""
    store = FakeSettingsStore()                                              # in memory
    store.layout = dict(layout)                                              # what the last run left
    return ViewHub(FakeClock(), store, FakeLog()), store                     # under test


def restarted(store: FakeSettingsStore, start: str) -> ViewHub:
    """Another start over the same store (a quit, then the app again)."""
    h = ViewHub(FakeClock(), store, FakeLog())                               # a new process
    h.restore(start=start)                                                   # the start under test
    return h                                                                 # for the case


def test_each_start_then_a_pick_of_the_last_brings_the_centre_back():
    # Catches (C2): the session left at quit losing its Diff tab, file and drawer in the person's own setting.
    for start in ("as_left", "start_screen", "session_alone"):              # each mode
        h, _ = hub(LEFT)                                                     # A left on its Diff tab, file, drawer
        h.restore(start=start)                                               # a start
        h.apply(lambda v: select(v, v.last))                                 # «Resume where I left»
        v = h.view                                                           # as it is now
        assert (v.selected, v.tab, v.file, v.shell, v.wings) == (A, Tab.DIFF, "a.py", True, frozenset({Wing.BAR})), start


def test_session_alone_keeps_the_frame_and_its_mark_lives_one_run():
    # Catches (D6, C5): the widths thrown away by «the session alone», a mark lost by an apply and a quit, a mark
    # read by a start that hid nothing, or a wing shown by hand hidden by the resume.
    h, store = hub({**LEFT, "widths": {"bar": 300}, "collapsed": ["files"], "wings": ["bar", "menu"]})  # a frame
    h.restore(start="session_alone")                                         # the start
    assert (h.view.selected, h.view.wings, h.view.widths.bar) == (None, frozenset(), 300)  # alone, the frame kept
    h.apply(lambda v: set_widths(v, bar=320))                                # a drag, then a quit
    again = restarted(store, "session_alone")                                # a second start, alone again
    again.apply(lambda v: select(v, A))                                      # the last row picked
    assert (again.view.wings, again.view.widths.bar) == (frozenset({Wing.BAR, Wing.MENU}), 320)  # both back
    h, store = hub({**LEFT, "wings": ["bar", "menu"]})                       # the same, then the start screen
    h.restore(start="session_alone")                                         # the wings hidden by the start
    h.apply(lambda v: set_widths(v, bar=320))                                # a drag, then a quit
    screen = restarted(store, "start_screen")                                # a start that hides nothing
    screen.apply(lambda v: select(v, A))                                     # the last row picked
    assert screen.view.wings == frozenset() and screen.view.remembered.start is False  # where the layout says
    h, _ = hub(LEFT)                                                         # the bar left shown
    h.restore(start="session_alone")                                         # hidden by the start
    h.apply(lambda v: set_wing(v, Wing.MENU, True))                          # the menu shown by hand
    h.apply(lambda v: select(v, A))                                          # «Resume where I left»
    assert h.view.wings == frozenset({Wing.BAR, Wing.MENU})                  # both
