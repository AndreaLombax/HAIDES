"""Ctrl+C or SIGTERM ends the backend within seconds while pages are open (their sockets are closed by the backend),
not after aiohttp's default 60 s per waiting handler, and not never while one page reads nothing. The fake app, in
its own process; the pages are plain WebSocket clients."""
import asyncio                                                               # the client and the process
import base64                                                                # a handshake's key
import fcntl                                                                 # bytes waiting in a socket
import json                                                                  # text frames
import os                                                                    # a handshake's key
import signal                                                                # the end
import socket                                                                # the page that reads nothing
import struct                                                                # FIONREAD's answer
import sys                                                                   # this interpreter
import termios                                                               # FIONREAD
import time                                                                  # how long it took
from pathlib import Path                                                     # the repository

import aiohttp                                                               # a page's sockets

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SESSION = "00000001"                                                         # a running session of the fake app
TYPED = 2 << 20                                                              # bytes typed into `cat -v`: far past any buffer
CHUNK = 32 << 10                                                             # bytes per frame typed


async def run_app(check):
    """The fake app in its own process, `check(app, url)` run against it; the app never outlives the test."""
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", cwd=str(REPO),
                                               stdout=asyncio.subprocess.PIPE)  # the real server over the fakes
    try:
        url = (await asyncio.wait_for(app.stdout.readline(), 20)).decode().split(" ", 1)[1].strip()  # its address
        return await check(app, url)                                         # the check
    finally:
        if app.returncode is None:                                           # it did not end: never left behind
            app.kill()                                                       # killed
            await app.wait()                                                 # reaped


async def signal_and_time(app, bound_s):
    """SIGTERM, then the exit code and the seconds it took; (None, inf) when it has not ended within `bound_s`."""
    started = time.monotonic()                                               # the signal
    app.send_signal(signal.SIGTERM)                                          # Ctrl+C's twin
    try:
        code = await asyncio.wait_for(app.wait(), bound_s)                   # bounded: a failure, not a hang
    except asyncio.TimeoutError:                                             # still running
        return None, float("inf")                                            # the failure below
    return code, time.monotonic() - started                                  # how long


async def read_all(ws, got: dict) -> None:
    """A page that reads: every frame taken (so a close is answered at once, as a browser does); the bytes counted
    in `got`, every `reset` acknowledged as `js/terminal` does."""
    async for message in ws:                                                 # until the socket closes
        if message.type == aiohttp.WSMsgType.BINARY:                         # the pty's output
            got["bytes"] += len(message.data)                                # counted
        elif message.type == aiohttp.WSMsgType.TEXT and json.loads(message.data).get("type") == "reset":
            await ws.send_str(json.dumps({"type": "ack", "n": json.loads(message.data)["n"]}))  # the widget is clear


def test_sigterm_with_open_pages_ends_within_seconds():
    # Catches: the backend taking about 121 s to end on SIGTERM while a page is open, the page showing
    # stale rows as live meanwhile.
    # Which half this proves: the backend closing every page's sockets itself (`term_socket.close_all`, on
    # shutdown). The pages read, so the close is answered at once and the end takes well under a second; without
    # that hook the end waits for `launcher.SHUTDOWN_S` (3 s) at least, past this bound. The other half,
    # `shutdown_timeout`, is the backstop for a request that is not a socket, and no test here pins it. A page that
    # reads nothing is `test_sigterm_with_a_page_that_reads_nothing_ends_within_seconds`.
    async def check(app, url):
        """Open both sockets of one page, reading, select a row, send SIGTERM."""
        async with aiohttp.ClientSession() as http:                          # one client
            first = await http.get(url, allow_redirects=False)               # the code, traded for the secret
            root = url.rsplit("/", 1)[0] + first.headers["Location"]         # `/<secret>/`
            state = await http.ws_connect(root.replace("http", "ws") + "state")  # a page's state socket
            term = await http.ws_connect(root.replace("http", "ws") + "term")    # and its terminal socket
            readers = [asyncio.create_task(read_all(ws, {"bytes": 0})) for ws in (state, term)]  # it reads both
            await http.post(root + "command", json={"name": "select", "args": {"session": SESSION, "open": True}})
            result = await signal_and_time(app, 30)                          # the end
            for reader in readers:                                           # the client's side
                reader.cancel()
        return result                                                        # checked below
    code, took = asyncio.run(run_app(check))                                 # one run
    assert code == 0 and took < 1.5, (code, took)                            # cleanly, at once


def stuck_socket(port: int, secret: str) -> socket.socket:
    """A page's terminal socket that never reads after its handshake: a small receive window, never emptied, so the
    backend's writes to it block once the window and the backend's buffers are full."""
    sock = socket.socket()                                                   # plain TCP
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)               # a small window, set before connecting
    sock.connect(("127.0.0.1", port))                                        # the backend
    key = base64.b64encode(os.urandom(16)).decode()                          # the handshake's key
    sock.sendall((f"GET /{secret}/term HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\n"
                  f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    head = b""                                                               # the answer's head
    while b"\r\n\r\n" not in head:                                           # byte by byte: nothing after it is read
        head += sock.recv(1)                                                 # the 101 answer
    assert b" 101 " in head.split(b"\r\n")[0], head                          # upgraded
    return sock                                                              # never read again


def waiting_bytes(sock: socket.socket) -> int:
    """Bytes the backend sent that wait unread in this socket's receive buffer."""
    return struct.unpack("i", fcntl.ioctl(sock.fileno(), termios.FIONREAD, b"\0\0\0\0"))[0]  # FIONREAD


def test_sigterm_with_a_page_that_reads_nothing_ends_within_seconds():
    # Catches: the backend never ending on SIGTERM while one page's terminal socket is
    # write-blocked (a frozen tab while a session draws): its close waits for a drain that never comes, and the
    # sockets were closed one after the other. One page types 2 MiB into `cat -v` and reads the echo; a second page,
    # on the same pty, reads nothing.
    async def check(app, url):
        """Fill the stuck page's connection with the echo, then SIGTERM."""
        base = url.rsplit("/", 1)[0]                                         # `http://127.0.0.1:<port>`
        async with aiohttp.ClientSession() as http:                          # the page that reads
            secret = (await http.get(url, allow_redirects=False)).headers["Location"].strip("/")  # traded once
            term = await http.ws_connect(f"{base}/{secret}/term", max_msg_size=0)  # its terminal socket
            got = {"bytes": 0}                                               # what it has read
            reader = asyncio.create_task(read_all(term, got))                # it reads everything
            stuck = await asyncio.to_thread(stuck_socket, int(base.rsplit(":", 1)[1]), secret)  # the one that does not
            try:
                answer = await http.post(f"{base}/{secret}/command",
                                         json={"name": "select", "args": {"session": SESSION, "open": True}})
                assert (await answer.json())["ok"]                           # attached: both pages get the output
                await asyncio.sleep(0.5)                                     # the reset, acknowledged
                await term.send_str(json.dumps({"type": "input", "value": True}))  # the reading page types
                for _ in range(TYPED // CHUNK):                              # 2 MiB of `x`
                    await term.send_bytes(b"x" * CHUNK)                      # echoed by `cat -v` as it is
                for _ in range(200):                                         # until the echo is back, at most 20 s
                    if got["bytes"] >= TYPED * 0.95:
                        break                                                # the output exists
                    await asyncio.sleep(0.1)
                assert got["bytes"] >= TYPED * 0.95, got                     # the echo reached the reading page
                assert waiting_bytes(stuck) > 0                              # and reached the stuck one, unread
                result = await signal_and_time(app, 20)                      # the end
            finally:
                reader.cancel()                                              # the client's side
                stuck.close()                                                # only now does it go away
        return result                                                        # checked below
    code, took = asyncio.run(run_app(check))                                 # one run
    assert code == 0 and took < 8.0, (code, took)                            # cleanly, within seconds
