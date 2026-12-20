"""The scene `crowd`: the list at the scale of a person's real use, which the other scenes do not
reach. Eleven rows, a conversation of 64 MiB beside 207 subagents, a folder of 5,000 directories, the
home as a session's folder, a file of about 1 MB to colour; the fake watcher takes its time to start, and fails or
refuses a folder over the bound when told. Every value is written out here, never taken from the scene's code.
"""
import asyncio                                                               # the fakes' coroutines

import pytest                                                                # an expected refusal

from ade.adapters.fs_watch import WatchUnavailable                           # the watcher's refusal
from ade.model.tree import ADDED, FsEvent                                    # one change
from tests.fakes.app import FIXTURE_HOME, fake_adapters                      # the fake app's adapters
from tests.fakes.fs_watch import FakeFsWatch                                 # under test: its start
from tests.fakes.scenes import crowd                                         # under test
from tests.fakes.transcript_reader import FakeTranscriptReader               # under test: a repeated file

MIB = 1024 * 1024                                                            # a mebibyte


def prepared(tmp_path):
    """The fake app's adapters with the scene prepared, as `--scene crowd` does."""
    adapters = fake_adapters(tmp_path, home=FIXTURE_HOME)                    # the defaults
    crowd.prepare(adapters, tmp_path)                                        # the scene
    return adapters                                                          # for the test


def test_the_crowd_lists_eleven_rows_of_the_real_mix(tmp_path):
    # Catches: a scene smaller than the list of 20 Nov (five interactive rows, six background of which one runs, one
    # on the home folder, one on a folder of 5,000 directories), so that the defects of that list pass again.
    adapters = prepared(tmp_path)
    entries = adapters.cli.entries                                           # what the next read of the list says
    kinds = [e["kind"] for e in entries]                                     # interactive or background
    assert len(entries) == 11 and kinds.count("interactive") == 5 and kinds.count("background") == 6
    background = [e for e in entries if e["kind"] == "background"]           # the six
    assert [e.get("pid") is not None for e in background].count(True) == 1  # one has a process
    folders = [e["cwd"] for e in background]                                 # where each runs
    assert "/home/user" in folders                                           # one on the fake home
    many = "/home/user/many"                                                 # the folder of 5,000 directories
    assert many in folders
    under = [d for d in adapters.fs.dirs if d.startswith(many + "/")]        # every directory below it
    assert len(under) == 5000                                                # exactly
    assert len({e["sessionId"] for e in entries}) == 11                      # eleven conversations


def test_the_crowd_holds_207_and_31_subagents_and_a_conversation_of_64_mib(tmp_path):
    # Catches: a large session made of a few lines, where the real one held 292 MB beside 207 subagent files.
    adapters = prepared(tmp_path)
    reader = adapters.transcripts                                            # the fake reader

    async def body():
        counts = {}                                                          # session id → its subagents
        for entry in adapters.cli.entries:                                   # every row
            path = await reader.find_transcript(entry["sessionId"])          # its conversation
            counts[entry["sessionId"]] = len(await reader.subagent_files(path))
        big = await reader.find_transcript(crowd.ATLAS_SID)                  # the large one
        return counts, big
    counts, big = asyncio.run(body())
    assert sorted(counts.values(), reverse=True)[:3] == [207, 31, 0]         # one with 207, one with 31
    assert counts[crowd.ATLAS_SID] == 207                                    # the large conversation's own
    assert 64 * MIB - 10_000 < len(reader.files[big]) <= 64 * MIB            # 64 MiB in whole blocks (each < 10 kB)


def test_a_repeated_file_is_served_by_offset_without_being_held(tmp_path):
    # Catches: a fake that builds 64 MiB in memory to serve it (the scene would cost what it measures), or that
    # serves the wrong bytes at a cut inside a line.
    reader = FakeTranscriptReader()
    block = b"0123456789\n"                                                  # 11 bytes, repeated
    path = reader.write_repeated("00000000-0000-4000-8000-0000000000ff", block, 1100)  # 100 lines
    held = reader.files[path]                                                # what the fake keeps for it

    async def body():
        return await reader.read_from(path, 1094), await reader.read_from(path, 1100)
    (tail, end), (nothing, same) = asyncio.run(body())
    assert len(held) == 1100 and not isinstance(held, (bytes, bytearray))    # its size, never its bytes
    assert (tail, end) == (b"56789\n", 1100)                                 # 1094 = 99 lines + 5 bytes in
    assert (nothing, same) == (b"", 1100)                                    # nothing added


def test_the_crowd_has_a_file_of_about_one_megabyte_to_colour(tmp_path):
    # Catches: a file pane checked on a few lines, where a shown file may be 1 MB (1,590 ms to colour on the loop).
    adapters = prepared(tmp_path)
    text, cut = asyncio.run(adapters.fs.read_text(crowd.BIG_FILE, 1024 * 1024))  # the cap of a file shown
    assert crowd.BIG_FILE.endswith(".py") and 1_000_000 <= len(text) <= 1024 * 1024 and not cut  # whole, about 1 MB
    assert type(adapters.highlighter).__name__ == "Highlighter"              # the real one colours it


def test_the_crowds_watcher_takes_its_time_and_refuses_the_home(tmp_path):
    # Catches: a scene whose watcher starts at once (the defect hid there) or watches the home folder.
    adapters = prepared(tmp_path)
    watch = adapters.watch                                                   # the fake watcher
    assert (watch.start_s, watch.start_s_for, watch.over_bound) == (1.5, {"/home/user": 3.0}, {"/home/user"})


def test_the_fake_watchers_start_takes_its_time_counts_and_closes():
    # Catches: a fake whose start cannot be slow, held, or left behind, so that no test can see a selection
    # waiting for the watcher, or a helper outliving a closed stream.
    async def body():
        fake = FakeFsWatch()                                                 # 0 s by default
        loop = asyncio.get_running_loop()                                    # its clock
        stream = await fake.start(["/made-up"], ())                          # at once
        fake.push(FsEvent(ADDED, "/made-up/a"))                              # one change
        first = await anext(stream)                                          # delivered
        await stream.aclose()                                                # the consumer stops
        assert first == (FsEvent(ADDED, "/made-up/a"),) and (fake.starts, fake.closes, fake.live) == (1, 1, 0)
        fake.start_s = 0.05                                                  # a slow start
        began = loop.time()
        slow = await fake.start(["/made-up"], ())                            # takes its time
        took = loop.time() - began
        await slow.aclose()                                                  # closed before any batch: ended too
        assert (fake.starts, fake.closes, fake.live) == (2, 2, 0)            # never left behind
        fake.held = asyncio.Event()                                          # every start held
        pending = asyncio.ensure_future(fake.start(["/made-up"], ()))        # waits
        await asyncio.sleep(0.01)
        assert not pending.done() and fake.live == 1                         # starting: a helper alive
        pending.cancel()                                                     # given up while starting
        with pytest.raises(asyncio.CancelledError):
            await pending
        return took, fake
    took, fake = asyncio.run(body())
    assert took >= 0.05 and (fake.starts, fake.live) == (3, 0)               # nothing left behind
    assert fake.watched == [(("/made-up",), ())] * 3                         # each start recorded


def test_the_fake_watcher_fails_or_refuses_over_the_bound_when_told():
    # Catches: no way for a test to give the slow poll's note its three causes (over the bound, over the time, a
    # helper that dies).
    async def body():
        fake = FakeFsWatch()
        fake.over_bound = {"/home/user"}                                     # the home: too many folders
        with pytest.raises(WatchUnavailable, match="folders"):
            await fake.start(["/home/user"], ())
        fake.fail = "made-up: the helper ended before it was ready"          # any other failure
        with pytest.raises(WatchUnavailable, match="made-up: the helper ended"):
            await fake.start(["/made-up"], ())
        return fake.live
    assert asyncio.run(body()) == 0                                          # neither left a helper
