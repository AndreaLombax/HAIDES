"""The selection follows the conversation, on the rig: one read of the list where the selected
interactive row (`sid:<S>`) is gone and exactly one background row with `sessionId` S is listed (what `/bg` typed in
the other terminal gives, and what a bring gives) moves the selection to that row in `Sessions._read`, with the tab,
the open file and its panel kept; the followers are re-rooted, the attach rule attaches the row as after an arrow's
select, and nothing is sent to any session. Two such rows, or another row selected: nothing moves.
"""
import asyncio                                                               # the use cases are async

from ade.model.settings import REST_BEFORE_ATTACH_MS                         # the rest before an attach
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes

S = "00000000-0000-4000-8000-0000000000b1"                                   # the conversation (rig.interactive's)
KEY, BG = f"sid:{S}", "000000b1"                                             # its row's key before, and after
HERE = "/home/user/project-2"                                                # its folder
MID = entry("00000002", cwd="/home/user/project-1", startedAt=1794508150000)  # started between the two
OLD = entry("00000001", cwd="/home/user/project-1")                          # the oldest row
MOVED = entry(BG, cwd=HERE, sessionId=S, state="blocked", status="idle", startedAt=1794508200000)  # after `/bg`
TWIN = entry("000000b2", cwd=HERE, sessionId=S, startedAt=1794508300000)     # a second background row of S


async def shown_with_a_file(tmp_path) -> Rig:
    """The rig: the interactive row of S selected by a page, the Diff tab shown, `a.txt` open in the file pane."""
    rig = Rig(tmp_path, [interactive(pid=5151, cwd=HERE), MID, OLD])         # three rows, S between the two
    rig.fs.add_file(f"{HERE}/a.txt", "made-up\n")                            # a file of its checkout
    rig.settings.load()                                                      # the defaults, pushed
    rig.join()                                                               # a page shows the pane
    await rig.sessions.poll_once()                                           # the first read
    await rig.table.call("select", {"session": KEY}, PAGE_CALLER)            # an arrow onto it
    await rig.table.call("tab", {"tab": "diff"}, PAGE_CALLER)                # the Diff tab
    await rig.table.call("open-file", {"path": "a.txt"}, PAGE_CALLER)        # a file open
    await rig.settle()                                                       # the re-roots ran
    assert rig.hub.state()["terminal"]["card"]["kind"] == "elsewhere"        # its card, as today
    return rig                                                               # for the case


def sent(rig) -> list[str]:
    """Every command of `claude` run but the list, by name: what reached a session."""
    return [name for name, _ in rig.cli.calls if name != "list_raw"]         # stop, respawn, resume…


def test_the_selection_follows_with_its_tab_and_its_file_and_the_row_is_attached(tmp_path):
    # Catches: after `/bg` the selection left on a key that is not listed, the card «Open in another
    # terminal» saying what is no longer so; or a follow that closes the open file, returns the tab to Session,
    # loses the panel, moves the row from its place, or sends anything to a session.
    async def case():
        rig = await shown_with_a_file(tmp_path)                              # selected, Diff, a.txt
        rig.cli.entries = [MOVED, MID, OLD]                                  # `/bg` typed in the other terminal
        await rig.sessions.poll_once()                                       # one read
        await rig.settle()                                                   # its listeners
        state, view = rig.hub.state(), rig.hub.view                          # as pushed now
        followed = (view.selected, view.tab.value, view.file, state["panels"]["file"])  # after the follow ran
        order = [row["key"] for row in state["rows"]]                        # the rows' places
        card = state["terminal"]["card"]["kind"]                             # the pane, before the rest
        await rig.clock.advance(REST_BEFORE_ATTACH_MS / 1000)                # the rest of the attach rule
        await rig.settle()                                                   # its fresh read and the attach
        argv = [p.opened.argv for p in rig.ptys if p.opened]                 # what each pty runs
        return followed, order, card, argv, sent(rig)
    followed, order, card, argv, others = asyncio.run(case())
    assert followed == (BG, "diff", "a.txt", {"path": "a.txt", "mode": "text", "note": None, "file_kind": "text"})  # all kept
    assert order == ["00000002", BG, "00000001"]                             # at the place the interactive row had
    assert card == "attaching" and argv == [("claude", "attach", BG)]        # attached as after an arrow's select
    assert others == []                                                      # nothing sent to any session


def test_two_background_rows_of_the_conversation_move_nothing(tmp_path):
    # Catches: a selection moved to one of two candidates by a guess (a copy and the conversation itself).
    async def case():
        rig = await shown_with_a_file(tmp_path)                              # selected, Diff, a.txt
        rig.cli.entries = [TWIN, MOVED, MID, OLD]                            # two rows of S
        await rig.sessions.poll_once()                                       # one read
        await rig.settle()                                                   # its listeners
        return rig.hub.view.selected, rig.hub.view.file, [p.opened for p in rig.ptys]
    assert asyncio.run(case()) == (KEY, "a.txt", [])                         # nothing moved, nothing attached


def test_another_row_selected_moves_nothing(tmp_path):
    # Catches: the person's own selection taken from them because a conversation changed its key elsewhere.
    async def case():
        rig = await shown_with_a_file(tmp_path)                              # selected, Diff, a.txt
        await rig.table.call("select", {"session": "00000002"}, PAGE_CALLER)  # the person moved to another row
        rig.cli.entries = [MOVED, MID, OLD]                                  # `/bg` typed there meanwhile
        await rig.sessions.poll_once()                                       # one read
        await rig.settle()                                                   # its listeners
        return rig.hub.view.selected                                         # theirs
    assert asyncio.run(case()) == "00000002"                                 # their selection kept


def test_a_read_that_is_not_whole_moves_nothing(tmp_path):
    # Catches: a selection moved on a read that dropped a misshapen entry (it may be the interactive row itself).
    async def case():
        rig = await shown_with_a_file(tmp_path)                              # selected, Diff, a.txt
        rig.cli.entries = [MOVED, MID, OLD, {"kind": "interactive", "cwd": HERE, "startedAt": "soon"}]  # misshapen
        await rig.sessions.poll_once()                                       # one read, not whole
        await rig.settle()                                                   # its listeners
        return rig.hub.view.selected, rig.hub.state()["rows_problem"] is not None
    assert asyncio.run(case()) == (KEY, True)                                # nothing moved; the problem said
