"""A fork of an own session that arrives while the app runs is the app's own, named `<original> - Fork`
(`model.fork`, applied by `Recorder.merge`), in the real wiring over the fakes with the real claim policy
(`model.own.claimed`), under which every listed row is a stranger until the app makes it its own. The parent is made
own as a launch marks it; the fork's job file is the fake source's. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # parametrised cases

from ade.model import own                                                    # the real claim policy
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record               # what is kept
from ade.model.view import select                                            # a selection moved with no attach
from tests.fakes.fork_source import FakeForkSource                           # the forks' job files
from tests.fakes.record_store import FakeRecordStore                         # one `record.json` for two starts
from tests.usecases.rig import Rig, entry                                    # the real wiring; a background entry

P, F, G, S, X = "0000000a", "0000000f", "0000001f", "0000000b", "0000000c"   # parent, fork, another, stranger, gone
FORKED = "General ⑂"                                                    # Claude Code's name for P's fork
WAITS = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # orange: needs the person


def sid(key: str) -> str:
    """A key's made-up conversation id (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # as `rig.entry` writes it


def parent(**fields) -> dict:
    """P's entry: `General`."""
    return entry(P, name="General", **fields)                                # an own session, once marked


def forked(key: str = F, name: str = FORKED, **fields) -> dict:
    """A fork's entry, as Claude Code lists it: background, the parent's name and `⑂`, its folder, a later start."""
    return entry(key, name=name, **fields)                                   # started after P (a larger id)


def label(rig, key: str):
    """The label of `key`'s conversation, or `-` when it has no entry."""
    found = rig.sessions.record.entry(sid(key))                              # its entry, if any
    return "-" if found is None else found.label                             # its label


def names(rig) -> list:
    """The drawn rows' keys and the names they are drawn under."""
    return [(r["key"], r["name"]) for r in rig.hub.state()["rows"]]          # what the person sees


async def arrives(rig, *entries) -> list:
    """The list now holds `entries`; one read; the keys drawn after it."""
    rig.cli.entries = list(entries)                                          # what Claude Code lists now
    await rig.sessions.poll_once()                                           # one read
    return [r["key"] for r in rig.hub.state()["rows"]]                       # drawn


async def owned(tmp_path, forks: "FakeForkSource | None", first=(), **kwargs) -> Rig:
    """The run's first whole read lists P (and `first`), then P is made own as a launch marks it, and read again; a
    `record` given is loaded first, as a start does."""
    rig = Rig(tmp_path, [parent(), *first], claim=own.claimed, forks=forks, **kwargs)  # nobody's session is own
    if "record" in kwargs:                                                   # a file to start from
        await rig.sessions.load_record()                                     # read before the first read
    await rig.sessions.poll_once()                                           # the run's first whole read
    await rig.sessions.record.mark([rig.row(P)])                             # P made own
    await rig.sessions.poll_once()                                           # drawn
    return rig                                                               # for the case


def test_a_fork_that_arrives_is_own_on_top_under_its_label_nothing_moves_nothing_notifies(tmp_path):
    # Catches: a `/fork` of an own session listed only under «elsewhere», drawn under `General ⑂` first, the selection
    # moved onto it, or «needs you» notified for it at the read that takes it in.
    async def body():
        forks = FakeForkSource()                                             # no job file yet
        rig = await owned(tmp_path, forks)                                   # P own
        rig.hub.apply(lambda v: select(v, P))                                # P selected
        forks.parents[F] = sid(P)                                            # `/fork` typed in P
        await arrives(rig, parent(), forked(**WAITS))                        # the fork shows, waiting
        found = rig.sessions.record.entry(sid(F))                            # its entry
        return names(rig), found.state, rig.sessions.record.revealed(), rig.hub.view.selected, rig.hub.state()["events"]
    assert asyncio.run(body()) == ([(F, "General - Fork"), (P, "General")], OPEN, {F}, P, [])


def test_a_fork_listed_by_the_runs_first_whole_read_never_joins(tmp_path):
    # Catches: old forks (or one made while the app was closed) swept into the list at a start (C3).
    async def body():
        rec = Record(None, {sid(P): Entry(sid(P), P, 4242, "background", "General", None, "/home/user/project-1",
                                          1, 1.0, OPEN, None)})              # P own from the last run
        rig = Rig(tmp_path, [parent(), forked()], claim=own.claimed, record=FakeRecordStore(rec),
                  forks=FakeForkSource({F: sid(P)}))                         # the fork's file names P
        await rig.sessions.load_record()                                     # the start
        first = await arrives(rig, parent(), forked())                       # the run's first whole read
        await rig.clock.advance(5)                                           # a moment later
        return first, await arrives(rig, parent(), forked()), label(rig, F)
    assert asyncio.run(body()) == ([P], [P], "-")                            # elsewhere, at every read


def test_a_restart_over_the_same_rows_claims_nothing(tmp_path):
    # Catches: a fork made while the app was closed taken in at the next start (a new recorder, the same rows).
    async def body():
        store = FakeRecordStore()                                            # one `record.json`
        rig = await owned(tmp_path / "one", FakeForkSource(), record=store)  # P own, written
        again = Rig(tmp_path / "two", [parent(), forked()], claim=own.claimed, record=store,
                    forks=FakeForkSource({F: sid(P)}))                       # the next start: the fork exists
        await again.sessions.load_record()                                   # P's entry read back
        return await arrives(again, parent(), forked()), await arrives(again, parent(), forked()), label(again, F)
    assert asyncio.run(body()) == ([P], [P], "-")                            # never claimed


@pytest.mark.parametrize("seconds, drawn", [(59, [F, P]), (61, [P])], ids=["59 s", "61 s"])
def test_a_fork_is_a_candidate_for_sixty_seconds_after_it_arrives(tmp_path, seconds, drawn):
    # Catches: a fork claimed an hour later when its parent is adopted, or one whose parent's entry comes a read late
    # left out.
    async def body():
        rig = Rig(tmp_path, [parent()], claim=own.claimed, forks=FakeForkSource({F: sid(P)}))  # P a stranger
        await rig.sessions.poll_once()                                       # the run's first whole read
        await arrives(rig, parent(), forked())                               # F arrives; P not own: nothing
        await rig.clock.advance(seconds)                                     # time passes
        await rig.sessions.record.mark([rig.row(P)])                         # P adopted now
        return await arrives(rig, parent(), forked())                        # the next whole read
    assert asyncio.run(body()) == drawn


def test_a_read_that_is_not_whole_neither_claims_nor_counts_as_an_arrival(tmp_path):
    # Catches: a fork claimed on a read that proves nothing, or its 60 s started by one.
    async def body():
        rig = await owned(tmp_path, FakeForkSource({F: sid(P)}))             # P own; F's file names P
        await arrives(rig, parent(), forked(), entry("0000000d", startedAt="soon"))  # a misshapen entry: not whole
        missed = label(rig, F), rig.sessions.record.revealed()               # nothing claimed
        await rig.clock.advance(120)                                         # two minutes
        await arrives(rig, parent(), forked())                               # the first whole read that lists F
        return missed, label(rig, F)
    assert asyncio.run(body()) == (("-", frozenset()), "General - Fork")     # claimed by the whole read


def test_the_persons_rename_wins_and_a_cleared_label_stays_cleared(tmp_path):
    # Catches: the fork's label set again at a later read over the person's own name, or over a cleared one.
    async def body():
        rig = await owned(tmp_path, FakeForkSource({F: sid(P)}))             # P own; F's file names P
        await arrives(rig, parent(), forked())                               # claimed, labelled
        await rig.sessions.record.label(sid(F), "Mine")                      # the person's rename
        await arrives(rig, parent(), forked())                               # two more reads
        renamed = names(rig)[0]                                              # drawn so
        await rig.sessions.record.label(sid(F), None)                        # cleared
        await arrives(rig, parent(), forked())                               # read again
        return renamed, names(rig)[0]
    assert asyncio.run(body()) == ((F, "Mine"), (F, FORKED))                 # Claude Code's name, as cleared


def test_a_hidden_fork_is_never_claimed_again(tmp_path):
    # Catches: a fork the person removed coming back at the next read.
    async def body():
        rig = await owned(tmp_path, FakeForkSource({F: sid(P)}))             # P own; F's file names P
        await arrives(rig, parent(), forked())                               # claimed
        await rig.sessions.record.hide_now(sid(F), listed=True)              # the person hides it
        keys = await arrives(rig, parent(), forked())                        # still listed
        found = rig.sessions.record.entry(sid(F))                            # its entry
        return keys, found.state, found.label
    assert asyncio.run(body()) == ([P], HIDDEN, "General - Fork")            # out of the list for good


def test_with_no_source_the_record_behaves_as_without_the_rule(tmp_path):
    # Catches: a fork claimed (by its name, which fits) when the composition gives no source. A guard: green on BASE.
    async def body():
        rig = await owned(tmp_path, None)                                    # P own; the composition gives no source
        return await arrives(rig, parent(), forked()), label(rig, F)         # `General ⑂` arrives
    assert asyncio.run(body()) == ([P], "-")                                 # elsewhere


def test_a_lost_entrys_label_counts_and_two_forks_in_one_read_follow_each_other(tmp_path):
    # Catches: two rows drawn under one name, one of them asleep (C5), or two forks of one read both `General - Fork`.
    async def body():
        asleep = Entry(sid(X), X, None, "background", "made-up", "General - Fork", "/home/user/project-1", 1, 1.0,
                       OPEN, None)                                           # open when the app stopped: lost now
        rig = await owned(tmp_path, FakeForkSource({F: sid(P), G: sid(P)}), record=FakeRecordStore(Record(None, {
            sid(X): asleep})))                                               # its label held by a drawn row
        await arrives(rig, parent(), forked(), forked(G))                    # two forks of P at once
        return rig.sessions.record.entry(sid(X)).state, label(rig, F), label(rig, G)
    assert asyncio.run(body()) == (LOST, "General - Fork 2", "General - Fork 3")  # the lost one's taken, then each


def test_the_parent_leaving_in_the_same_read_still_takes_its_fork(tmp_path):
    # Catches: a fork left out because its parent ended (an `/exit`) in the read where the fork shows.
    async def body():
        rig = await owned(tmp_path, FakeForkSource({F: sid(P)}))             # P own; F's file names P
        keys = await arrives(rig, forked())                                  # P gone, F shows
        return keys, label(rig, F), rig.sessions.record.entry(sid(P)).state
    assert asyncio.run(body()) == ([F], "General - Fork", HIDDEN)            # the record before the merge held P open


def test_a_parent_cleared_in_the_same_read_takes_its_fork_one_read_later(tmp_path):
    # Catches: a fork of a `/clear`ed parent left out for good, or claimed by the name while the file names another.
    async def body():
        new = "00000000-0000-4000-8000-0000000000a2"                         # P's new conversation
        rig = await owned(tmp_path, FakeForkSource({F: new}))                # the fork's file names it
        one = await arrives(rig, parent(sessionId=new), forked())            # the `/clear` and the fork at once
        return one, await arrives(rig, parent(sessionId=new), forked()), label(rig, F)
    assert asyncio.run(body()) == ([P], [F, P], "General - Fork")


def test_a_fork_of_a_fork_listed_with_it_joins_one_read_later(tmp_path):
    # Catches: a fork of a fork left out for good, or labelled before its parent fork has a label.
    async def body():
        rig = await owned(tmp_path, FakeForkSource({F: sid(P), G: sid(F)}))  # G forked from F
        one = await arrives(rig, parent(), forked(), forked(G, name=f"{FORKED} ⑂"))  # both at once
        two = await arrives(rig, parent(), forked(), forked(G, name=f"{FORKED} ⑂"))  # the next read
        return one, two, label(rig, G)
    assert asyncio.run(body()) == ([F, P], [G, F, P], "General - Fork - Fork")


def test_the_reads_are_bounded(tmp_path):
    # Catches: a job file read at every poll for ever, a row there at the start read at all, or the memory growing.
    async def body():
        forks = FakeForkSource({G: None})                                    # G's file names no parent
        rig = await owned(tmp_path, forks, first=[entry(S)])                 # S there at the start
        await arrives(rig, parent(), entry(S), forked(name="other"), forked(G, name="other"))  # F and G arrive
        await rig.clock.advance(30)                                          # within the 60 s
        await arrives(rig, parent(), entry(S), forked(name="other"), forked(G, name="other"))  # F's file still missing
        await rig.clock.advance(31)                                          # past them
        await arrives(rig, parent(), entry(S), forked(name="other"), forked(G, name="other"))  # F no candidate now
        await arrives(rig, parent(), entry(S))                               # G leaves: forgotten
        await arrives(rig, parent(), entry(S), forked(G, name="other"))      # and comes back: a new arrival
        return forks.asked
    assert asyncio.run(body()) == [F, G, F, G]                               # never S; F twice; G read whole, then anew
