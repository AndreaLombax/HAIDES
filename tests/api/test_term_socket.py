"""The terminal socket (`api/term_socket`): a text frame never reaches the pty, and only the page
that owns the size writes to it. The real server over the fakes; the fake pty records every byte.
"""
import asyncio                                                               # the in-process server
import json                                                                  # text frames

from aiohttp import WSMsgType                                                # frame kinds

from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from ade.api import term_socket                                              # its page socket
from tests.api.served import served                                          # the served backend
from tests.fakes.app import fake_adapters                                    # the fakes
from tests.fakes.pty_bridge import FakePty                                   # records what it is fed


def recording(root):
    """The fakes, with every pty kept in `ptys`."""
    adapters, ptys = fake_adapters(root), []                                 # one fake per adapter
    adapters.new_pty = lambda: ptys.append(FakePty()) or ptys[-1]            # kept as made
    return adapters, ptys                                                    # for the test


async def open_term(client, backend):
    """A page's terminal socket, and the frames it was sent on joining (owner, size, reset), its reset
    acknowledged as `js/terminal` does."""
    ws = await client.ws_connect(f"/{backend.access.secret}/term")           # as `js/api.openTerminal` does
    joined = [await asyncio.wait_for(ws.receive_json(), 5) for _ in range(3)]  # owner, size, reset
    await ws.send_str(json.dumps({"type": "ack", "n": joined[2]["n"]}))      # the widget is clear
    return ws, joined                                                        # open


async def ack_reset(ws) -> int:
    """Read the next `reset` frame and acknowledge it; its number."""
    frame = await asyncio.wait_for(ws.receive_json(), 5)                     # a new pty
    assert frame["type"] == "reset", frame                                   # numbered
    await ws.send_str(json.dumps({"type": "ack", "n": frame["n"]}))          # the widget is clear
    return frame["n"]                                                        # its number


async def attached(backend):
    """The fixture's first session selected and attached at once (the page's ↵)."""
    await backend.sessions.poll_once()                                       # listed
    answer = await backend.table.call("select", {"session": "00000001", "open": True}, PAGE_CALLER)  # as the page
    assert answer["ok"], answer                                              # attached


async def until(predicate, timeout=5.0):
    """Wait until `predicate()` holds (the server handles a frame on its own task)."""
    end = asyncio.get_running_loop().time() + timeout                        # bounded
    while not predicate():                                                   # not yet
        assert asyncio.get_running_loop().time() < end, "timed out"          # a failure, not a hang
        await asyncio.sleep(0.01)                                            # a turn


def test_text_frames_never_reach_the_pty(tmp_path):
    # Catches: a text frame (a report, a resize, a frame of another shape, text that is not JSON) written to the
    # session's pty as if it were typed.
    async def body():
        adapters, ptys = recording(tmp_path)                                 # the fakes, ptys kept
        async with served(tmp_path, adapters) as (backend, client):
            ws, joined = await open_term(client, backend)                    # one page
            assert joined[:2] == [{"type": "owner", "owner": False}, {"type": "size", "cols": 120, "rows": 36}]
            await attached(backend)                                          # pty 1
            await ack_reset(ws)                                              # its reset, acknowledged
            for text in ['{"type": "input", "value": true}', '{"type": "visible", "value": true}',
                         '{"type": "on_screen", "value": false}', '{"type": "resize", "cols": 90, "rows": 20}',
                         '{"type": "input", "value": "yes"}', '{"type": "bytes", "data": "rm -rf ~\\r"}',
                         '"made-up text"', 'made-up text\r', '{"type": "resize", "cols": "90"}', '[1, 2]']:
                await ws.send_str(text)                                      # every kind of text frame
            await ws.send_bytes(b"made-up keys")                             # then one binary frame
            await until(lambda: ptys[0].fed)                                 # it arrived
            assert ptys[0].fed == [b"made-up keys"]                          # only the binary frame's bytes
            assert ptys[0].sizes == [(90, 20)]                               # the resize was a size, not bytes
            await ws.close()                                                 # the page leaves
            await until(lambda: ptys[0].closed)                              # the last page: the pty closes
    asyncio.run(body())


def test_only_the_owner_page_writes(tmp_path):
    # Catches: a second page's widget answering the terminal's queries or typing into the session while
    # another page owns it, and an owner that does not change hands when the person presses in the other page.
    async def body():
        adapters, ptys = recording(tmp_path)                                 # the fakes, ptys kept
        async with served(tmp_path, adapters) as (backend, client):
            one, _ = await open_term(client, backend)                        # page 1
            two, _ = await open_term(client, backend)                        # page 2
            await attached(backend)                                          # pty 1
            assert await ack_reset(one) == await ack_reset(two)              # the same pty, acknowledged by both
            await one.send_bytes(b"\x1b[?1;2c")                              # page 1's reply: no owner yet
            await two.send_bytes(b"\x1b[I")                                  # page 2's: no owner yet
            await one.send_str(json.dumps({"type": "input", "value": True}))  # the person presses in page 1
            assert await one.receive_json() == {"type": "owner", "owner": True}  # it owns the size now
            await one.send_bytes(b"one")                                     # page 1 types
            await two.send_bytes(b"\x1b[O")                                  # page 2's widget replies
            await until(lambda: ptys[0].fed == [b"one"])                     # page 1's bytes only
            await two.send_str(json.dumps({"type": "input", "value": True}))  # the person presses in page 2
            assert await two.receive_json() == {"type": "owner", "owner": True}
            assert await one.receive_json() == {"type": "owner", "owner": False}  # page 1 is told
            await one.send_bytes(b"late")                                    # page 1 no longer writes
            await two.send_bytes(b"two")                                     # page 2 does
            await until(lambda: len(ptys[0].fed) == 2)                       # its bytes arrived
            assert ptys[0].fed == [b"one", b"two"]                           # nothing of a page that did not own it
            pty_out = ptys[0]                                                # the session draws
            pty_out.emit(b"screen")                                          # one chunk of output
            first = await asyncio.wait_for(one.receive(), 5)                 # both pages draw it
            second = await asyncio.wait_for(two.receive(), 5)
            assert (first.type, first.data) == (second.type, second.data) == (WSMsgType.BINARY, b"screen")
            await one.close()                                                # one page leaves: the pty stays
            await asyncio.sleep(0.05)                                        # handled
            assert not ptys[0].closed                                        # another page still shows it
            await two.close()                                                # the last page leaves
            await until(lambda: ptys[0].closed)                              # the pty closes with it
    asyncio.run(body())


class StuckSocket:
    """A page's socket that takes no frame any more (a frozen tab): every send waits for ever."""

    def __init__(self):
        """Open."""
        self.closed, self.code = False, None                                 # not closed yet

    async def send_bytes(self, data):
        """Never returns."""
        await asyncio.Event().wait()                                         # stuck

    async def send_str(self, data):
        """Never returns."""
        await asyncio.Event().wait()                                         # stuck

    async def close(self, code=1000, message=b""):
        """Recorded."""
        self.closed, self.code = True, code                                  # how it was closed


class BlockedSocket(StuckSocket):
    """As `StuckSocket`, and its close never returns either: the close frame waits for a drain that never comes."""

    async def close(self, code=1000, message=b""):
        """Recorded, then stuck."""
        self.closed, self.code = True, code                                  # how it was closed
        await asyncio.Event().wait()                                         # stuck


class Connection:
    """A page's connection: records whether it was dropped."""

    def __init__(self):
        """Not dropped."""
        self.aborted = False                                                 # not yet

    def abort(self):
        """Dropped."""
        self.aborted = True                                                  # recorded


def test_a_page_that_stops_reading_is_closed_not_queued_for_ever():
    # Catches: the queue of a page's socket growing with the session's output while the page takes
    # nothing (a frozen tab), until the backend runs out of memory.
    async def body():
        ws = StuckSocket()                                                   # a page that reads nothing
        sink = term_socket.PageSocket(ws, Connection())                      # its sink
        sender = asyncio.create_task(sink.send())                            # stuck on the first frame
        sink.output(b"x" * (term_socket.MAX_QUEUED // 2))                    # half the bound
        await asyncio.sleep(0)                                               # sent? no: stuck
        assert not ws.closed                                                 # within the bound
        sink.output(b"y" * (term_socket.MAX_QUEUED // 2 + 1))                # past it
        await asyncio.sleep(0)                                               # the close runs
        assert ws.closed and ws.code == 1013                                 # closed: «try again later»
        sink.output(b"z" * 10)                                               # more output
        sender.cancel()                                                      # done
    asyncio.run(body())


def test_a_page_that_does_not_take_its_close_has_its_connection_dropped(monkeypatch):
    # Catches (the 1013 close): a page whose connection is write-blocked never takes the
    # close frame, so the close waited for ever and the page's handler with it, until the page read again.
    monkeypatch.setattr(term_socket, "CLOSE_TIMEOUT_S", 0.05)                # the bound, short for the test
    async def body():
        ws, connection = BlockedSocket(), Connection()                       # a page that takes nothing at all
        sink = term_socket.PageSocket(ws, connection)                        # its sink
        sender = asyncio.create_task(sink.send())                            # stuck on the first frame
        sink.output(b"x" * (term_socket.MAX_QUEUED + 1))                     # past the bound: the close starts
        await asyncio.sleep(0)                                               # the close runs, and waits
        assert ws.code == 1013 and not connection.aborted                    # sent, within its bound
        await asyncio.sleep(0.3)                                             # past the bound
        assert connection.aborted                                            # dropped
        sender.cancel()                                                      # done
    asyncio.run(body())


def test_the_backends_end_closes_every_socket_at_once_and_drops_those_that_do_not_take_it(monkeypatch):
    # Catches: the sockets closed one after the other, each close unbounded, so one page that
    # reads nothing held the backend's end for ever.
    monkeypatch.setattr(term_socket, "CLOSE_TIMEOUT_S", 0.2)                 # the bound, short for the test
    async def body():
        blocked = [(BlockedSocket(), Connection()) for _ in range(3)]        # three pages that take nothing
        reading = (StuckSocket(), Connection())                              # one whose close returns
        app = {term_socket.SOCKETS: dict(blocked + [reading])}               # the registry, as `build_app` keeps it
        started = asyncio.get_running_loop().time()                          # the end begins
        await asyncio.wait_for(term_socket.close_all(app), 5)                # bounded: a failure, not a hang
        took = asyncio.get_running_loop().time() - started                   # how long
        assert all(ws.code == 1001 for ws, _ in blocked + [reading])         # every page told «going away»
        assert all(c.aborted for _, c in blocked) and not reading[1].aborted  # only those that did not take it dropped
        assert took < 0.5, took                                              # at once: one bound, not three
    asyncio.run(body())
