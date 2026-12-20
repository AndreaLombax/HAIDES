"""H5 (C6 of the look's second round), the backend's half: `usecases/diff_seen` in the real wiring over the fakes. A row's `+n,-n` is
seen (`counts_seen`) while its sums equal the sums the person last had in view on its Diff tab; the `tab` and `select`
commands put the rows again at once; the marks live in memory while the tab is in view and are written when it stops
being in view, at the backend's end, and at most once every 30 s while in view (H-3); nothing is marked while no
window is visible (M-6); a store that cannot be read is said once in the log and everything counts as unseen (M-5); a
key that moves takes its mark (M-8); what one start writes the next start reads (M-3, the real store in the test's own
folder). The rows' sums are given by the case (`Changes.counts` replaced on the instance). Expected values written out.
"""
import asyncio                                                               # the use cases are async
from pathlib import Path                                                     # the test's folders

from ade import launcher                                                     # the backend's end
from ade.adapters.diff_seen_store import DiffSeenStore                       # the real store, in the test's folder
from ade.adapters.env import Env                                             # a made-up environment
from ade.model.changes import Counts                                         # a row's `+n,-n`
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.usecases.rig import Rig, entry, interactive                      # the real wiring over the fakes

A, B = "0000000a", "0000000b"                                                # two background rows
S = "00000000-0000-4000-8000-0000000000b1"                                   # a conversation (rig.interactive's)
KEY, BG = f"sid:{S}", "000000b1"                                             # its row's key before, and after
MOVED = entry(BG, cwd="/home/user/project-2", sessionId=S, state="blocked", status="idle", startedAt=1794508200000)
SUMS = {A: Counts(3, 1), B: Counts(7, 0)}                                    # the rows' sums at first


def environ(root: Path) -> dict[str, str]:
    """The app's folders under the test's own folder; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


def counted(rig: Rig, sums: dict) -> dict:
    """The rows' sums from now on, as the Diff tab's reads would give them (the dict, kept by the case)."""
    rig.backend.changes.counts = lambda row: sums.get(row.key)               # the one source of `counts`
    return sums                                                              # changed in place by the case


def drawn(rig: Rig) -> dict:
    """Each pushed row's (sums, seen), by key: what both pages draw from."""
    return {r["key"]: (None if r["counts"] is None else (r["counts"]["added"], r["counts"]["removed"]), r["counts_seen"])
            for r in rig.hub.state()["rows"]}


async def tab(rig: Rig, name: str) -> None:
    """The `tab` command, as a page sends it."""
    assert (await rig.table.call("tab", {"tab": name}, PAGE_CALLER))["ok"]  # shown


async def looking(root: Path, visible: bool = True, store=None) -> "tuple[Rig, dict]":
    """Two rows listed with their sums, a page open (its window `visible` or not), A selected by the page."""
    rig = Rig(root, [entry(A), entry(B)], diff_seen=store)                   # two sessions; the fake file, or the case's
    sums = counted(rig, dict(SUMS))                                          # their sums
    rig.join(visible=visible)                                                # a page
    await rig.sessions.poll_once()                                           # listed
    assert (await rig.table.call("select", {"session": A}, PAGE_CALLER))["ok"]  # the person selected A
    return rig, sums                                                         # for the case


def test_the_diff_tab_shown_hides_the_sums_until_they_change(tmp_path):
    # Catches: numbers that stick after the Diff tab was shown, that wait for a poll to go, that come back on the
    # Session tab with the same sums, or that stay hidden once the sums changed.
    async def case():
        rig, sums = await looking(tmp_path)                                  # A selected, the Session tab
        seen = [drawn(rig)]                                                  # never in view
        await tab(rig, "diff"); seen.append(drawn(rig))                      # in view: no poll
        await tab(rig, "session"); await rig.sessions.poll_once(); seen.append(drawn(rig))  # the same sums
        sums[A] = Counts(4, 1); await rig.sessions.poll_once(); seen.append(drawn(rig))  # changed since
        return seen
    assert asyncio.run(case()) == [
        {A: ((3, 1), False), B: ((7, 0), False)}, {A: ((3, 1), True), B: ((7, 0), False)},
        {A: ((3, 1), True), B: ((7, 0), False)}, {A: ((4, 1), False), B: ((7, 0), False)}]


def test_sums_changed_in_view_stay_seen_and_are_written_at_most_once_in_30_s(tmp_path):
    # Catches: a disk write at every poll while an agent edits files in view (H-3), sums changed in view drawn again,
    # or the last marks never written once the tab is left.
    async def case():
        rig, sums = await looking(tmp_path)                                  # A selected
        store = rig.adapters.diff_seen                                       # the fake file
        await tab(rig, "diff"); await rig.settle()                           # in view: the first mark
        first = len(store.writes)                                            # written once
        for n in range(10):                                                  # ten edits in view, a poll each
            sums[A] = Counts(4 + n, 1); await rig.clock.advance(2.0); await rig.sessions.poll_once()
        await rig.settle()
        during, still = len(store.writes), drawn(rig)[A]                     # writes; A as pushed
        await tab(rig, "session"); await rig.settle()                        # left: the last marks written
        return first, during, still, store.writes[-1]
    assert asyncio.run(case()) == (1, 1, ((13, 1), True), {A: (13, 1)})


def test_in_view_for_30_s_writes_again(tmp_path):
    # Catches: marks kept only in memory for as long as the person keeps the Diff tab open (lost at a crash).
    async def case():
        rig, sums = await looking(tmp_path)                                  # A selected
        await tab(rig, "diff"); await rig.settle()                           # the first write
        sums[A] = Counts(5, 2); await rig.clock.advance(31.0); await rig.sessions.poll_once(); await rig.settle()
        return rig.adapters.diff_seen.writes
    assert asyncio.run(case()) == [{A: (3, 1)}, {A: (5, 2)}]


def test_the_backends_end_writes_what_was_not_written(tmp_path):
    # Catches: the marks of the last half minute lost when the app quits with the Diff tab open.
    async def case():
        rig, sums = await looking(tmp_path)                                  # A selected
        await tab(rig, "diff"); await rig.settle()                           # the first write
        sums[A] = Counts(6, 1); await rig.clock.advance(2.0); await rig.sessions.poll_once()  # not due yet
        before = list(rig.adapters.diff_seen.writes)                         # as written so far
        await launcher.stop(rig.backend)                                     # the backend ends
        return before, rig.adapters.diff_seen.writes
    assert asyncio.run(case()) == ([{A: (3, 1)}], [{A: (3, 1)}, {A: (6, 1)}])


def test_a_hidden_window_marks_nothing_and_one_visible_page_of_two_marks(tmp_path):
    # Catches: sums marked seen while no window is visible (they would vanish unseen), or a second hidden page that
    # stops the visible one from marking.
    async def case():
        hidden, _s = await looking(tmp_path / "hidden", visible=False)       # the only page hidden
        await tab(hidden, "diff")
        two, _s = await looking(tmp_path / "two", visible=False)             # a hidden page …
        two.join(visible=True)                                               # … and a visible one
        await tab(two, "diff")
        return drawn(hidden)[A], drawn(two)[A], hidden.adapters.diff_seen.writes
    assert asyncio.run(case()) == (((3, 1), False), ((3, 1), True), [])


def test_another_row_selected_on_the_diff_tab_writes_and_marks_it(tmp_path):
    # Catches: the old row's mark left unwritten when the selection moves, or the new row's Diff tab not marking it.
    async def case():
        rig, _sums = await looking(tmp_path)                                 # A selected
        await tab(rig, "diff"); await rig.settle()                           # A in view, written
        assert (await rig.table.call("select", {"session": B}, PAGE_CALLER))["ok"]  # B, never picked: Session tab
        await tab(rig, "diff")                                               # B's own Diff tab, marked
        assert (await rig.table.call("select", {"session": A}, PAGE_CALLER))["ok"]  # A again, its Diff tab kept
        await rig.settle()
        return drawn(rig), rig.adapters.diff_seen.writes
    assert asyncio.run(case()) == ({A: ((3, 1), True), B: ((7, 0), True)}, [{A: (3, 1)}, {A: (3, 1), B: (7, 0)}])


def test_what_one_start_writes_the_next_start_reads(tmp_path):
    # Catches: marks kept in memory only (every seen `+n,-n` back after a restart), or a gone session's mark kept
    # for ever in the file.
    async def case():
        store = DiffSeenStore(Env(environ(tmp_path / "home")))               # one data folder for both starts
        first, _s = await looking(tmp_path / "1", store=store)               # A selected
        await tab(first, "diff")                                             # A seen, written
        assert (await first.table.call("select", {"session": B}, PAGE_CALLER))["ok"]  # B, never picked: Session tab
        await tab(first, "diff")                                             # B seen, written when it leaves view
        await tab(first, "session"); await first.backend.diff_seen.flush()   # its writes (worker threads) ended
        kept = await store.read()                                            # what the next start finds
        second = Rig(tmp_path / "2", [entry(A)], diff_seen=store)            # the next start: B is gone
        sums = counted(second, dict(SUMS))                                   # the same sums
        await second.backend.diff_seen.load()                                # read once at start
        second.join(); await second.sessions.poll_once()                     # a page; listed
        after = drawn(second)                                                # A unchanged: still seen
        sums[A] = Counts(4, 1); await second.sessions.poll_once()            # A changed: seen again below
        assert (await second.table.call("select", {"session": A}, PAGE_CALLER))["ok"]
        await tab(second, "diff"); await second.backend.diff_seen.flush()    # written: B dropped
        return kept, after, await store.read()
    assert asyncio.run(case()) == ({A: (3, 1), B: (7, 0)}, {A: ((3, 1), True)}, {A: (4, 1)})


def test_an_unreadable_store_is_logged_once_and_every_sum_counts_unseen(tmp_path):
    # Catches: a damaged file that stops the start, hides sums by a guess, or is said at every poll.
    async def case():
        rig = Rig(tmp_path, [entry(A), entry(B)])                            # two sessions
        rig.adapters.diff_seen.unreadable = "made-up damage"                 # the file cannot be read
        counted(rig, dict(SUMS))
        await rig.backend.diff_seen.load()                                   # read once at start
        await rig.sessions.poll_once(); await rig.sessions.poll_once()       # two polls
        said = [fields["error"] for kind, fields in rig.log.events if kind == "diff_seen.unreadable"]
        return said, drawn(rig)
    assert asyncio.run(case()) == (["DiffSeenStoreError: diff_seen.json: made-up damage"],
                                   {A: ((3, 1), False), B: ((7, 0), False)})


def test_a_followed_session_keeps_its_mark(tmp_path):
    # Catches: the numbers back after a resume (the same conversation under its new key, `view.follow_row`).
    async def case():
        rig = Rig(tmp_path, [interactive(pid=5151), entry("00000001")])     # the interactive row of S
        counted(rig, {KEY: Counts(2, 2), BG: Counts(2, 2)})                  # the same checkout's sums
        rig.join()                                                           # a page
        await rig.sessions.poll_once()                                       # the first read
        assert (await rig.table.call("select", {"session": KEY}, PAGE_CALLER))["ok"]  # selected
        await tab(rig, "diff"); await tab(rig, "session")                    # seen, left
        rig.cli.entries = [MOVED, entry("00000001")]                         # its conversation, now a background row
        await rig.sessions.poll_once(); await rig.settle()                   # one read: the selection follows
        return rig.hub.view.selected, drawn(rig)[BG]
    assert asyncio.run(case()) == (BG, ((2, 2), True))
