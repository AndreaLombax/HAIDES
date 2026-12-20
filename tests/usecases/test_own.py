"""The app lists and remembers only its own sessions, in the real wiring over the
fakes with the real claim policy (`model.own.claimed`): a launch's row is own (marked, then shown, then selected),
a launch with none leaves a claim, a resume's copy is own, a `/clear` keeps an own row; a listed stranger is not
shown, counted, notified, judged or recorded, and leaves no trace; the start «as left» lets one go. Every expected
value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                     # the start «as left»
from ade.model import own as rules                                           # the real policy
from ade.model.own import CLAIM_S                                            # a claim's time
from ade.model.view import select                                            # a selection left
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.start_choice import CHOICE                                        # every start's model and effort
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes
from tests.usecases.wake_rig import COPY, HERE, KEY, PID, bring, until_done  # a bring's pieces

A, B, C, D = "0000000a", "0000000b", "0000000c", "0000000d"                  # background rows
FOLDER = "/home/user/project-1"                                              # where the sessions run


def sid(key: str) -> str:
    """A key's made-up conversation id (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # as `rig.entry` writes it


def real(tmp_path, entries) -> Rig:
    """The rig over these entries with the real claim policy: nobody's session is own until the app makes it so."""
    return Rig(tmp_path, entries, claim=rules.claimed)                       # no record: every row a stranger


def keys(rig) -> list:
    """The rows' keys as pushed."""
    return [r["key"] for r in rig.hub.state()["rows"]]                       # what the page draws


async def started(rig, *new, wait: bool = True):
    """A person's start in `FOLDER` whose launch lists `new` when it ends; the selection and the pushed keys seen
    when the terminal is asked to attach (mark, then poll, then select)."""
    seen, attach = [], rig.terminal.attach                                   # what the attach saw

    async def watched(row, explicit=False):
        """The pushed keys at the moment of the attach."""
        seen.append((None if row is None else row.key, keys(rig)))           # drawn already?
        return await attach(row, explicit=explicit)
    rig.terminal.attach = watched
    rig.join()                                                               # a page: the launch runs in the pane
    task = asyncio.create_task(rig.lifecycle.start_for_person(FOLDER, **CHOICE))
    await rig.settle()                                                       # its launch runs
    rig.cli.entries = [*rig.cli.entries, *new]                               # what the supervisor lists
    rig.pty.end(0)                                                           # the launch ends
    return (await task) if wait else task, seen


def test_a_persons_start_marks_its_row_own_then_shows_it_then_selects_it(tmp_path):
    # Catches: the person's own start left out of the list (not own), or selected while not drawn yet (the order
    # mark, poll, select broken: the pane rooted on a row the list does not show).
    async def body():
        rig = real(tmp_path, [entry(A)])                                     # A: started outside the app
        await rig.sessions.load_record()
        await rig.sessions.poll_once()
        start, seen = await started(rig, entry(C))
        return rig, start, seen
    rig, start, seen = asyncio.run(body())
    assert start.row.key == C and start.selected and rig.hub.view.selected == C
    assert seen == [(C, [C])]                                                # drawn before the attach; A never
    assert sorted(rig.adapters.record.record.entries) == [sid(C)]            # recorded: the app's own


def test_several_new_rows_of_a_launch_are_all_own(tmp_path):
    # Catches: the person's own launch lost because a stranger started in the same folder in the same seconds.
    async def body():
        rig = real(tmp_path, [entry(A)])
        await rig.sessions.poll_once()
        start, _seen = await started(rig, entry(C), entry(D))
        return rig, start
    rig, start = asyncio.run(body())
    assert start.row is None and sorted(keys(rig)) == [C, D] and rig.hub.view.selected is None


def test_a_launch_that_lists_nothing_claims_its_folder_for_sixty_seconds(tmp_path):
    # Catches: the person's start listed after the five reads shown under «elsewhere» as started outside the app; or
    # a claim that takes every later session of the folder for ever.
    async def body():
        rig = real(tmp_path, [entry(A)])
        await rig.sessions.poll_once()
        task, _seen = await started(rig, wait=False)                         # nothing new after the reads
        for _ in range(6):                                                   # its five reads, a second apart
            await rig.clock.advance(1.0)
            await rig.settle()
        start = await task
        rig.cli.entries = [entry(A), entry(C)]                               # listed late
        await rig.clock.advance(10)
        await rig.sessions.poll_once()
        late = keys(rig)                                                     # C claimed
        await rig.clock.advance(CLAIM_S)
        rig.cli.entries = [entry(A), entry(C), entry(D)]                     # after the claim's time
        await rig.sessions.poll_once()
        return start, late, keys(rig)
    start, late, last = asyncio.run(body())
    assert start.row is None and late == [C] and last == [C]


def test_a_listed_stranger_is_not_shown_counted_notified_judged_or_recorded_and_leaves_no_trace(tmp_path):
    # Catches: a session of another terminal (or started outside the app) in the list, in «n need you», in a
    # notification, in `seen.json`, in `record.json`, or in the history once it ends.
    async def body():
        rig = real(tmp_path, [entry(A)])
        await rig.sessions.load_record()
        await rig.sessions.poll_once()                                       # the first read: compared with nothing
        rig.cli.entries = [entry(A), entry(B, state="blocked", status="waiting", waitingFor="input needed"),
                           interactive()]                                    # B asks; a plain terminal
        await rig.clock.advance(5)
        await rig.sessions.poll_once()
        state = rig.hub.state()
        during = (keys(rig), state["need_you"], state["events"], state["panels"]["folders"])
        rig.cli.entries = []                                                 # every one ends
        await rig.sessions.poll_once()
        return rig, during
    rig, (shown, need, events, folders) = asyncio.run(body())
    assert (shown, need, events, folders) == ([], 0, [], [])
    assert rig.adapters.seen.waits == {}                                     # nothing judged
    assert [(w.entries, w.pending) for w in rig.adapters.record.writes] == [({}, frozenset())]  # its folder only
    assert rig.backend.sessions.record.hidden() == ()                        # no history


def test_a_clear_on_an_own_row_keeps_it_in_the_list(tmp_path):
    # Catches: a `/clear` in a session the app started dropping it from the list (its new conversation has no entry).
    async def body():
        rig = real(tmp_path, [entry(A)])
        await rig.sessions.load_record()
        await rig.sessions.poll_once()
        await rig.backend.sessions.record.mark([rig.row(A)])                 # the app's own
        cleared = entry(A, sessionId="00000000-0000-4000-8000-0000000000a2")  # the same short id, a new conversation
        rig.cli.entries = [cleared]
        await rig.sessions.poll_once()
        return rig
    rig = asyncio.run(body())
    assert keys(rig) == [A] and rig.adapters.record.record.entries[sid(A)].state == "hidden"


def test_a_resumes_copy_is_own(tmp_path):
    # Catches: the copy a bring started (another conversation listed in the folder) shown under «elsewhere», though
    # the app started it.
    async def body():
        rig = Rig(tmp_path, [interactive(pid=PID, cwd=HERE)], claim=rules.claimed)  # a plain terminal's session
        rig.adapters.process_end.cli = rig.cli                               # a hang-up ends its entry
        rig.settings.load()
        rig.join()
        await rig.sessions.load_record()
        await rig.sessions.poll_once()
        await rig.backend.sessions.record.mark([rig.row(KEY)])               # adopted: the app's own
        await rig.sessions.poll_once()
        await rig.table.call("select", {"session": KEY}, PAGE_CALLER)
        await rig.settle()
        rig.cli.outcomes["resume"] = (0, "", "", COPY)                       # the resume lists a copy
        answer = await until_done(rig, bring(rig))
        return rig, answer
    rig, answer = asyncio.run(body())
    assert answer["ok"] is False and "000000c1" in keys(rig)                 # the copy, in the list
    assert sid("000000c1") in rig.adapters.record.record.entries             # recorded: the app's own


def test_the_start_as_left_lets_a_selection_that_is_not_own_go(tmp_path):
    # Catches: a plain terminal's session (now not own) left selected at the first start after the change, its
    # card shown while the list selects nothing.
    async def body():
        rig = real(tmp_path, [entry(A), interactive()])
        rig.hub.apply(lambda v: select(v, A))                                # left selected by the last run
        await launcher.start(rig.backend)                                    # «as left», the default
        rig.sessions.stop()                                                  # no timers left behind
        return rig
    rig = asyncio.run(body())
    assert rig.hub.view.selected is None and rig.ptys == []


def test_the_other_rows_counts_are_refreshed_for_own_rows_only(tmp_path):
    # Catches: a status run in every folder of every session of the machine, the strangers' included.
    async def body():
        rig = real(tmp_path, [entry(A), entry(B, cwd="/home/user/project-2")])
        await rig.sessions.poll_once()
        await rig.backend.sessions.record.mark([rig.row(A)])                 # A only
        await rig.sessions.poll_once()
        asked = []
        rig.backend.changes.refresh = lambda row: asked.append(row.key) or asyncio.sleep(0)
        await rig.backend.sessions._refresh_counts()                         # noqa: SLF001 — the timer's call
        return asked
    assert asyncio.run(body()) == [A]
