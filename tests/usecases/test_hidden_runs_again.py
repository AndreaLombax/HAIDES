"""A session the person hid that runs again comes back in the list (`model.record`, the «held» rule), in the real
wiring over the fakes with the real claim policy (`model.own.claimed`): a held hidden background entry that a whole
read after the hide listed stopped, then listed running, is drawn again at its place, open, its label kept, and the
state it has at that read raises no notification. The hide's own path never brings the row back: the mark comes
before the stop, the stop's read may still list the old process, and a later read lists none. Every expected value
is written out here; the fake clock moves between the hide and the later reads, as the real one does.
"""
import asyncio                                                               # the use cases are async

from ade.model import own as rules                                           # the real claim policy
from ade.model.record import HIDDEN, OPEN, Record                            # the states; the record
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes

TOP, MID, LOW = "0000000c", "0000000b", "0000000a"                           # the list's order, newest first
WORKING = {"state": "working", "status": "busy"}                             # a running row at work
WAITS = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # orange: needs the person
RESUMED = 4343                                                               # the process of a resume


def sid(key: str) -> str:
    """A key's made-up conversation id (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # as `rig.entry` writes it


def drawn(rig) -> list:
    """The keys of the pushed rows."""
    return [r["key"] for r in rig.hub.state()["rows"]]                       # what the person sees


def record(rig) -> Record:
    """The record as the fake file holds it (written whenever a state changed)."""
    return rig.adapters.record.record                                        # `record.json`, in memory


def stops_of(rig) -> list:
    """The ids `claude stop` was run with."""
    return [line.argv[2] for line in rig.cli.lines if line.argv[1] == "stop"]  # in order


def events(rig) -> list:
    """The kinds and keys of the notification events pushed so far."""
    return [(e["kind"], e["key"]) for e in rig.hub.state()["events"]]        # what a page would notify


async def owned(tmp_path, *extra, **mid) -> Rig:
    """TOP, MID (running, at work unless given), LOW and `extra` listed and made the app's own by its mark (as a
    launch marks its row), MID selected, the record loaded; the real claim policy."""
    rig = Rig(tmp_path, [entry(TOP), entry(MID, **(mid or WORKING)), entry(LOW), *extra], claim=rules.claimed)
    await rig.sessions.load_record()                                         # a first start: written from here on
    await rig.sessions.poll_once()                                           # listed: strangers to the real rule
    await rig.sessions.record.mark(rig.sessions.rows())                      # made the app's own
    await rig.sessions.poll_once()                                           # drawn
    await rig.table.call("select", {"session": MID}, PAGE_CALLER)            # the person's selection
    return rig


async def hidden_then_stopped(rig) -> list:
    """MID hidden by the person (stopped; the stop's read still lists its process), then, a few seconds later, a
    whole read that lists it stopped: the keys drawn after each step."""
    await rig.table.call("hide", {"session": MID}, PAGE_CALLER)              # marked, stopped, read
    after_hide = drawn(rig)                                                  # the stop's read: still its pid
    await rig.clock.advance(5)                                               # the wall clock moves on
    rig.cli.entries = [e if e.get("id") != MID else entry(MID, pid=None) for e in rig.cli.entries]  # stopped
    await rig.sessions.poll_once()                                           # a whole read after the hide
    return [after_hide, drawn(rig)]                                          # hidden both times


def resumed(rig, **fields) -> None:
    """MID listed running again (resumed from Claude Code's agent view), with a new process."""
    rig.cli.entries = [e if e.get("id") != MID else entry(MID, pid=RESUMED, **(fields or WORKING))
                       for e in rig.cli.entries]                             # the rest as they were


def test_a_hidden_session_listed_stopped_then_running_again_is_drawn_at_its_place(tmp_path):
    # Catches: a session the person hid, then resumed from Claude Code's agent view, drawn nowhere but in the history
    # (kept hidden for as long as Claude Code lists it, running or not).
    async def body():
        rig = await owned(tmp_path)                                          # three own rows, MID selected
        steps = await hidden_then_stopped(rig)                               # hidden, then listed stopped
        await rig.clock.advance(5)                                           # later
        resumed(rig)                                                         # running again
        await rig.sessions.poll_once()                                       # the read that sees it
        e = record(rig).entries[sid(MID)]                                    # its entry
        return steps, drawn(rig), (e.state, e.held, e.hidden_at)             # drawn, and open
    steps, back, state = asyncio.run(body())
    assert steps == [[TOP, LOW], [TOP, LOW]]                                 # hidden while stopped
    assert back == [TOP, MID, LOW] and state == (OPEN, False, None)          # back at its place, open


def test_the_hides_own_path_never_draws_the_row_and_a_resume_then_draws_it_with_its_label(tmp_path):
    # Catches: a hide that brings its own row back (the stop's read, and a later one, still list the old process),
    # or a session that comes back without the app's label for it.
    async def body():
        rig = await owned(tmp_path)                                          # three own rows, MID selected
        await rig.table.call("rename", {"session": MID, "label": "made-up label"}, PAGE_CALLER)  # the app's name
        await rig.table.call("hide", {"session": MID}, PAGE_CALLER)          # marked, stopped; its pid still listed
        seen = [drawn(rig)]                                                  # after the stop's read
        await rig.clock.advance(3)                                           # the stop not done yet
        await rig.sessions.poll_once()                                       # a whole read: the old process
        seen.append(drawn(rig))                                              # still hidden
        await rig.clock.advance(3)                                           # the stop done
        rig.cli.entries = [entry(TOP), entry(MID, pid=None), entry(LOW)]     # listed stopped
        await rig.sessions.poll_once()                                       # a whole read with no process
        seen.append(drawn(rig))                                              # still hidden
        await rig.clock.advance(3)                                           # later
        resumed(rig)                                                         # running again
        await rig.sessions.poll_once()                                       # the read that sees it
        row = next(r for r in rig.hub.state()["rows"] if r["key"] == MID)    # as pushed
        return seen, drawn(rig), record(rig).entries[sid(MID)].label, row["name"]
    seen, back, label, name = asyncio.run(body())
    assert seen == [[TOP, LOW], [TOP, LOW], [TOP, LOW]] and back == [TOP, MID, LOW]  # hidden, then at its place
    assert (label, name) == ("made-up label", "made-up label")               # its label kept, and drawn


def test_a_process_listed_by_a_partial_read_before_the_hide_does_not_bring_the_row_back(tmp_path):
    # Catches: a hide that brings its own row back when the last whole read before it listed the session stopped
    # and a read that dropped a misshapen entry (it changes nothing in the record) listed it running.
    async def body():
        rig = await owned(tmp_path, pid=None)                                # MID own, listed stopped
        await rig.clock.advance(5)                                           # later
        broken = {"kind": "background", "cwd": "/home/user/project-1"}       # no id, no start: misshapen
        rig.cli.entries = [entry(TOP), entry(MID, pid=5000, **WORKING), entry(LOW), broken]  # running, not whole
        await rig.sessions.poll_once()                                       # drawn, the record unchanged
        rig.cli.entries = [entry(TOP), entry(MID, pid=5000, **WORKING), entry(LOW)]  # whole again
        await rig.table.call("hide", {"session": MID}, PAGE_CALLER)          # stopped; its read lists 5000
        seen = [drawn(rig)]                                                  # after the stop's read
        await rig.clock.advance(3)                                           # later
        await rig.sessions.poll_once()                                       # 5000 still listed
        seen.append(drawn(rig))                                              # still hidden
        e = record(rig).entries[sid(MID)]                                    # its entry
        return stops_of(rig), seen, (e.state, e.held)
    assert asyncio.run(body()) == ([MID], [[TOP, LOW], [TOP, LOW]], (HIDDEN, True))


def test_a_held_interactive_row_stays_hidden_whatever_its_process(tmp_path):
    # Catches: the rule for a resumed background session applied to a session of another terminal (it is always
    # listed with a process: it would come back at once).
    async def body():
        rig = await owned(tmp_path, interactive(pid=5151))                   # an own interactive row too
        key = next(r.key for r in rig.sessions.rows() if r.kind == "interactive")  # `sid:<sessionId>`
        await rig.table.call("hide", {"session": key}, PAGE_CALLER)          # held: no stop
        seen = []                                                            # drawn after each read
        for pid in (5151, 5252):                                             # the same process, then another
            await rig.clock.advance(5)                                       # later
            rig.cli.entries = [entry(TOP), entry(MID, **WORKING), entry(LOW), interactive(pid=pid)]
            await rig.sessions.poll_once()                                   # a whole read
            seen.append(key in drawn(rig))                                   # drawn?
        return stops_of(rig), seen
    assert asyncio.run(body()) == ([], [False, False])                       # never stopped, never back


def test_the_row_that_comes_back_needing_the_person_raises_no_notification(tmp_path):
    # Catches: «<name> needs you» notified for a session the person resumed from the agent view, at the read that
    # shows it again (its state there is what the person just saw in the view).
    async def body():
        rig = await owned(tmp_path)                                          # three own rows, MID selected
        await hidden_then_stopped(rig)                                       # hidden, then listed stopped
        await rig.clock.advance(5)                                           # later
        resumed(rig, **WAITS)                                                # running again, needs the person
        await rig.sessions.poll_once()                                       # the read that shows it
        orange = rig.hub.state()["need_you"]                                 # counted
        await rig.clock.advance(2)                                           # one more read, still orange
        await rig.sessions.poll_once()                                       # nothing new
        return MID in drawn(rig), orange, events(rig)
    assert asyncio.run(body()) == (True, 1, [])                              # drawn, orange, no event
