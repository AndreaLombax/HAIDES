"""`usecases/record` in the real wiring over the fakes: the record loaded at start, merged at every read,
written only when due, set aside when it cannot be read, pruned at start and once an hour, and an accepted delete's
entry hidden. The fake clock gives every instant; every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                     # the start, as the app runs it
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record               # what is kept
from tests.fakes.app import fake_adapters                                    # a start of the app over the fakes
from tests.fakes.record_store import FakeRecordStore                         # `record.json` in memory
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

A, B, C = "0000000a", "0000000b", "0000000c"                                 # three background rows
WALL = 1_800_000_000.0                                                       # the fake wall clock's first instant


def sid(key: str) -> str:
    """A key's made-up conversation id (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # as `rig.entry` writes it


def states(record: Record) -> dict:
    """Each conversation's state, by the row key it was listed under."""
    return {e.id: e.state for e in record.entries.values()}                  # read back


def test_a_poll_writes_the_record_only_when_it_is_due(tmp_path):
    # Catches: the record written at every poll (the disk woken every second), or a new session left unwritten.
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(B)])                            # two sessions
        store = rig.adapters.record                                          # the fake file
        await rig.sessions.load_record()                                     # a first start: no file
        await rig.sessions.poll_once()                                       # both recorded: written
        await rig.sessions.poll_once()                                       # nothing changed
        await rig.clock.advance(300)                                         # five minutes
        await rig.sessions.poll_once()                                       # «last listed» alone: not yet
        after_five = len(store.writes)
        await rig.clock.advance(300)                                         # ten minutes since the write
        await rig.sessions.poll_once()                                       # «last listed» alone: now
        rig.cli.entries = [entry(A)]                                         # B ends while the app runs
        await rig.sessions.poll_once()                                       # hidden: at once
        return store.writes, after_five
    writes, after_five = asyncio.run(body())
    assert after_five == 1 and len(writes) == 3                              # added; ten minutes; hidden
    assert states(writes[0]) == {A: OPEN, B: OPEN} and states(writes[2]) == {A: OPEN, B: HIDDEN}
    assert writes[1].entries[sid(A)].last_listed == WALL + 600               # the instant of that read


def test_a_disk_that_refuses_is_logged_and_the_list_goes_on(tmp_path):
    # Catches: a full disk that stops the list (the record's write failing the poll) or that fails in silence.
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(B)])                            # two sessions
        rig.adapters.record.unwritable = "No space left on device"           # the disk refuses
        await rig.sessions.load_record()                                     # a first start
        await rig.sessions.poll_once()                                       # due, refused
        return [r["key"] for r in rig.hub.state()["rows"]], rig.hub.state()["rows_problem"], rig.log.events
    keys, problem, events = asyncio.run(body())
    assert keys == [B, A] and problem is None                                # the list, as always
    assert [k for k, _ in events if k.startswith("record.")] == ["record.unwritten"]
    assert "No space left on device" in dict(events)["record.unwritten"]["error"]  # the system's words


def test_the_record_is_loaded_at_start_before_the_first_read(tmp_path):
    # Catches: a record loaded after the first read (an open entry of the last run taken for one that just ended,
    # hidden instead of lost), or the launcher not loading it at all.
    kept = Record(None, {sid(C): Entry(sid(C), C, 4242, "background", None, None, "/home/user/project-1", 1, WALL - 9,
                                       OPEN, None)})
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # C is no longer listed
        rig.adapters.record.record = kept                                    # what the last run wrote
        rig.settings.load = lambda: None                                     # the start's other steps, as they are
        await launcher.start(rig.backend)                                    # the app's own start
        rig.backend.sessions.stop()                                          # no timer left
        return rig.adapters.record.record
    record = asyncio.run(body())
    assert states(record) == {A: OPEN, C: LOST}                              # lost, not hidden


def test_an_unreadable_record_is_set_aside_under_the_clocks_stamp_and_said_once(tmp_path):
    # Catches: a damaged record overwritten by the first write, or set aside under an instant read from another
    # clock than the app's.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one session
        rig.adapters.record.unreadable = "made-up damage"                    # the file is damaged
        await rig.sessions.load_record()                                     # set aside
        await rig.sessions.poll_once()                                       # a new record, written
        return rig.adapters.record, rig.log.events
    store, events = asyncio.run(body())
    assert store.aside == ["20270115T080000Z"]                               # the fake wall clock's instant
    assert [k for k, _ in events if k.startswith("record.")] == ["record.unreadable"]
    assert states(store.writes[0]) == {A: OPEN}                              # a new record from here


def test_an_accepted_delete_hides_its_entry_even_at_the_first_whole_read(tmp_path):
    # Catches: a session deleted in the app taken for one that was open when the app stopped (lost, drawn asleep):
    # the delete's own read is the first whole one when the reads before it dropped a misshapen entry.
    kept = Record(None, {sid(k): Entry(sid(k), k, 4242, "background", None, None, "/home/user/project-1", 1, WALL - 9,
                                       OPEN, None) for k in (A, B)})         # both open when the last run ended
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(B), {"kind": "remote"}])        # a misshapen entry: not whole
        rig.adapters.record.record = kept                                    # what the last run wrote
        await rig.sessions.load_record()                                     # the start
        await rig.sessions.poll_once()                                       # A and B listed; nothing changes
        rig.cli.outcomes["remove"] = (0, "made-up: removed\n", "")           # accepted
        rig.cli.entries = [entry(B)]                                         # A gone; a whole read
        done = await rig.lifecycle.delete(rig.row(A))                        # the delete
        return done.deleted, rig.adapters.record.record
    deleted, record = asyncio.run(body())
    assert deleted is True and states(record) == {A: HIDDEN, B: OPEN}         # hidden, not lost
    assert record.entries[sid(A)].hidden_at == WALL                          # at the delete


def test_a_gone_conversation_is_pruned_at_start_and_once_an_hour_never_at_every_poll(tmp_path):
    # Catches: a record that keeps entries whose conversation is gone (asleep rows that cannot be woken), or a check
    # of the disk at every poll.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # A listed
        folder = str(rig.adapters.env.config_dir())                          # the folder the check reads
        lost = {sid(k): Entry(sid(k), k, None, "background", None, None, "/home/user/p", 1, WALL - 9, LOST, None)
                for k in (B, C)}                                             # two entries open when the app stopped
        rig.adapters.record.record = Record(folder, lost)                    # as the last run wrote it
        rig.transcripts_reader.write(sid(A), b"{}\n")                        # A's file: the check can see
        rig.transcripts_reader.write(sid(C), b"{}\n")                        # C's file is there; B's is gone
        await rig.sessions.load_record()                                     # the start
        await rig.sessions.poll_once()                                       # the first whole read: pruned
        first = sorted(e.id for e in rig.adapters.record.record.entries.values())
        rig.transcripts_reader.files.pop(next(p for p in rig.transcripts_reader.files if sid(C) in p.name))
        await rig.clock.advance(60)                                          # a minute later: C's file gone
        await rig.sessions.poll_once()                                       # not checked again yet
        minute = sorted(e.id for e in rig.adapters.record.record.entries.values())
        await rig.clock.advance(3600)                                        # an hour later
        await rig.sessions.poll_once()                                       # checked again
        hour = sorted(e.id for e in rig.adapters.record.record.entries.values())
        return first, minute, hour
    assert asyncio.run(body()) == ([A, C], [A, C], [A])


def backend(root, entries: list, store: FakeRecordStore):
    """One start of the app over the fakes, its record in `store` (shared by the starts of one test)."""
    adapters = fake_adapters(root)                                           # a fake for every adapter
    adapters.cli.entries, adapters.record = entries, store                   # its list; the shared file
    return launcher.build(adapters)                                          # the real wiring


def test_two_starts_over_one_store_share_the_record(tmp_path):
    # Catches: a record that lives only as long as the backend (what was open forgotten at a restart; played
    # in-process, since the fake app makes a new folder at every run).
    async def body():
        store = FakeRecordStore()                                            # one file for both starts
        first = backend(tmp_path / "1", [entry(A), entry(B)], store)         # the first start
        await first.sessions.load_record()
        await first.sessions.poll_once()                                     # both open, written
        again = backend(tmp_path / "2", [entry(A)], store)                   # the app started again; B is gone
        await again.sessions.load_record()
        await again.sessions.poll_once()                                     # the first whole read of this start
        return states(store.record)
    assert asyncio.run(body()) == {A: OPEN, B: LOST}


def test_a_check_that_cannot_vouch_for_its_folder_prunes_nothing(tmp_path):
    # Catches: every entry dropped for good by a backend that reads another config folder, or one whose config
    # folder is missing (a wrong `CLAUDE_CONFIG_DIR`); the missing folder said in the log.
    async def case(folder_of_record: "str | None", missing: bool) -> tuple:
        rig = Rig(tmp_path / str(len(folder_of_record or "") + missing), [entry(A)])  # A listed
        folder = folder_of_record or str(rig.adapters.env.config_dir())      # the record's own, or another
        lost = {sid(B): Entry(sid(B), B, None, "background", None, None, "/home/user/p", 1, WALL - 9, LOST, None)}
        rig.adapters.record.record = Record(folder, lost)                    # B's file is gone
        rig.transcripts_reader.write(sid(A), b"{}\n")                        # A's file is there
        if missing:                                                          # the config folder is not there
            async def gone(session_id):                                      # as the real reader raises it
                raise FileNotFoundError(2, "Claude Code's config directory is missing", "/made-up-config")
            rig.transcripts_reader.find_transcript = gone                    # this rig's reader only
        await rig.sessions.load_record()
        await rig.sessions.poll_once()                                       # the first whole read: the prune
        kept = sorted(e.id for e in rig.adapters.record.record.entries.values())
        return kept, [k for k, _ in rig.log.events if k.startswith("record.")]
    async def body():
        return await case("/another-config", False), await case(None, True)
    another, missing = asyncio.run(body())
    assert another == ([A, B], [])                                           # another folder: nothing pruned by file
    assert missing == ([A, B], ["record.unchecked"])                         # a missing folder: said, nothing pruned
