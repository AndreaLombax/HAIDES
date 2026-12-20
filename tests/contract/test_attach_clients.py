"""The adapter that reads who else attaches (`adapters/attach_clients`). The real `ps` is never run
here (a real `claude attach` runs on this machine): `_process.run` is stood in for with made-up listings."""
import asyncio                                                               # the adapter is async

from ade.adapters import attach_clients as module                            # under test
from ade.adapters._process import Ran                                        # what a run returns
from tests.fakes.log import FakeLog                                          # in memory

LISTING = b"  700 claude attach 0000000a\n  701 claude attach 0000000a\n  702 claude attach made-up name\n"


def stood_in(monkeypatch, answer) -> list:
    """`_process.run` replaced: each call recorded; `answer` is a `Ran` to return or an error to raise."""
    calls = []                                                               # (argv, cwd, env, timeout, bytes)

    async def run(argv, cwd, env, timeout_s, max_bytes):
        """The stand-in: recorded, then answered."""
        calls.append((tuple(argv), cwd, env, timeout_s, max_bytes))          # what was asked
        if isinstance(answer, BaseException):                                # a `ps` that cannot start
            raise answer                                                     # as `_process.run` raises it
        return answer                                                        # as `_process.run` returns it
    monkeypatch.setattr(module._process, "run", run)                         # what the adapter calls
    return calls                                                             # read by the test


def test_one_bounded_ps_and_only_the_pids_of_the_other_clients(monkeypatch):
    # Catches: an unbounded read (a hung `ps` blocking the pane's note for good), another listing command, or the
    # pane's own client counted.
    calls = stood_in(monkeypatch, Ran(0, LISTING, b"", False))               # a made-up listing
    log = FakeLog()                                                          # nothing said yet
    pids = asyncio.run(module.AttachClients(log).others("0000000a", "Made-Up Name", 700))
    assert pids == [701, 702] and log.events == []                           # pids only, nothing logged
    assert calls == [(("ps", "-eo", "pid=,args="), None, None, 1.0, 64 * 1024)]  # one read, one second, 64 KB


def test_a_listing_cut_at_the_bound_is_read_to_its_last_whole_line(monkeypatch):
    # Catches: half a line read as a whole one (`claude attach 0000000` matching nothing, or something else).
    stood_in(monkeypatch, Ran(0, LISTING + b"  703 claude attach 0000000", b"", True))  # cut mid-line
    assert asyncio.run(module.AttachClients(FakeLog()).others("0000000a", None, None)) == [700, 701]


def test_a_ps_that_fails_or_cannot_start_is_none_and_said_once_without_a_command_line(monkeypatch):
    # Catches: a failing `ps` read as a client, said at every ask (ten seconds apart, for ever), or its output logged.
    log = FakeLog()                                                          # one log for both
    stood_in(monkeypatch, Ran(1, b"  9 claude attach 0000000a\n", b"made-up failure", False))
    adapter = module.AttachClients(log)                                      # one adapter
    assert asyncio.run(adapter.others("0000000a", None, None)) == []         # none
    stood_in(monkeypatch, FileNotFoundError(2, "No such file or directory", "ps"))
    assert asyncio.run(adapter.others("0000000a", None, None)) == []         # none
    assert log.events == [("clients.unread", {"error": "exit code 1"})]      # once, no command line in it
