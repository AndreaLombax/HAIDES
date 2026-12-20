"""`usecases/record` bringing over a record of version 1 (no own rule), in the real wiring
over the fakes with the real claim policy: the old file read, brought over, written as version 2 before the first
read of the list, its first whole read claiming every background row, and a second start a no-op. The log says how
many stayed and how many went, never a name. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                     # the composition, the policy's default
from ade.model import own                                                    # the real policy
from ade.model.record import LOST, OPEN, Entry, Record                       # what is kept
from tests.fakes.own import FakeClaim                                        # the fakes' policy
from tests.fakes.record_store import FakeRecordStore                         # `record.json` in memory
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes

A, B, C = "0000000a", "0000000b", "0000000c"                                 # background rows
NOW = 1_800_000_000.0                                                        # the fake wall clock's first instant
FOLDER = "/made-up-config"                                                   # the config folder of the old record


def sid(key: str) -> str:
    """A key's made-up conversation id (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # as `rig.entry` writes it


def old() -> Record:
    """What a version 1 file held: a background session open, one asleep, two of plain terminals (one hidden)."""
    def kept(n: str, kind: str, state: str, short: "str | None") -> Entry:
        return Entry(n, short, None, kind, "made-up", None, "/home/user/project-1", 1794508000000, NOW - 99, state,
                     NOW - 50 if state == "hidden" else None)
    return Record(FOLDER, {sid(A): kept(sid(A), "background", OPEN, A), sid(C): kept(sid(C), "background", LOST, C),
                           "i-1": kept("i-1", "interactive", OPEN, None), "i-2": kept("i-2", "interactive", "hidden", None)})


def test_the_composition_gives_the_real_policy_and_the_fakes_give_all_but(tmp_path):
    # Catches: the real app built with a policy that claims every row (the old rule back), or the fakes built with
    # the real one (every scene's list emptied).
    assert launcher.Adapters.__dataclass_fields__["claim"].default is own.claimed
    assert isinstance(Rig(tmp_path).adapters.claim, FakeClaim)


def test_a_version_one_record_is_brought_over_and_written_before_the_first_read(tmp_path):
    # Catches: the person's list emptied at the first start after the change, sessions of plain terminals kept,
    # a crash between the load and the first read bringing over twice, or a name in the log.
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(B), interactive()], claim=own.claimed)  # the real rule
        rig.adapters.record.record, rig.adapters.record.v1 = old(), True     # a file of before
        await rig.sessions.load_record()                                     # the start
        written = list(rig.adapters.record.writes)                           # before any read of the list
        await rig.sessions.poll_once()                                       # the first whole read
        return rig, written
    rig, written = asyncio.run(body())
    store = rig.adapters.record                                              # the fake file
    assert len(written) == 1 and sorted(written[0].entries) == [sid(A), sid(C)] and written[0].bring_over is True
    assert store.copies != [] and len(store.copies) == 1                     # copied once
    events = [(k, f) for k, f in rig.log.events if k == "record.brought_over"]
    assert events == [("record.brought_over", {"reason": "2 stayed, 2 went", "path": f"record.json.v1-{store.copies[0]}"})]
    assert sorted(store.record.entries) == [sid(A), sid(B), sid(C)] and store.record.bring_over is False
    assert [r["key"] for r in rig.hub.state()["rows"]] == [B, A, C]          # B started while the app was off: own


def test_a_second_start_over_the_written_file_brings_nothing_over(tmp_path):
    # Catches: the bring-over run at every start (a session of another terminal claimed at each start), or the old
    # file copied again.
    async def body():
        store = FakeRecordStore(old(), v1=True)                              # a file of before
        first = Rig(tmp_path / "1", [entry(A)], claim=own.claimed, record=store)
        await first.sessions.load_record()
        await first.sessions.poll_once()                                     # finished
        second = Rig(tmp_path / "2", [entry(A), entry(B)], claim=own.claimed, record=store)  # B: outside the app
        await second.sessions.load_record()                                  # the next start, the same file
        await second.sessions.poll_once()
        return store, second
    store, second = asyncio.run(body())
    assert len(store.copies) == 1 and [r["key"] for r in second.hub.state()["rows"]] == [A, C]  # C asleep; B not
    assert not any(k == "record.brought_over" for k, _ in second.log.events)
