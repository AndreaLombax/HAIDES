"""The second place's shell socket (`api/shell_socket`): the same route with `?slot=1` joins the second place, its
frames are that place's own (reset, tail, acknowledgement), and its bytes reach the second shell only; an address
naming a place that does not exist is refused before any frame. The real server over the fakes.
"""
import asyncio                                                               # the in-process server
import json                                                                  # text frames

from aiohttp import WSServerHandshakeError                                   # a refused handshake

from tests.api.served import served                                          # the served backend
from tests.api.test_shell_socket import joined, next_of, recording, show, until  # the first place's helpers


async def second(client, backend):
    """A page's socket for the second place, and the frames it was sent first."""
    ws = await client.ws_connect(f"/{backend.access.secret}/shell?slot=1")   # as the page's added export opens it
    first = [await asyncio.wait_for(ws.receive_json(), 5) for _ in range(4)]  # owner, size, reset, tail
    return ws, first                                                         # open


async def written(ws) -> None:
    """Read up to this place's next reset and the end of its tail, acknowledge it, and own it."""
    reset = await next_of(ws, "reset")                                       # the place shows a new shell
    await next_of(ws, "tail")                                                # its tail ends here
    await ws.send_str(json.dumps({"type": "ack", "n": reset["n"]}))          # the widget wrote it
    await ws.send_str(json.dumps({"type": "input", "value": True}))          # a key there: the owner
    await next_of(ws, "owner")                                               # told


def test_the_second_places_socket_types_into_the_second_shell_only(tmp_path):
    # Catches: a socket of the second place joined to the first (its bytes typed into the other shell), or a second
    # place that skips the reset and its acknowledgement (the widget's answers to a tail typed into the shell).
    async def body():
        adapters, ptys = recording(tmp_path)                                 # the fakes
        async with served(tmp_path, adapters) as (backend, client):
            left, _ = await joined(client, backend)                          # the first place's socket
            right, first = await second(client, backend)                     # the second place's
            await show(backend)                                              # the first shell
            await backend.shells.open_beside()                               # the «+»: the second
            await backend.adapters.clock.advance(0)                          # the places follow
            await written(left)                                              # both written and owned
            await written(right)                                             # each its own reset
            await left.send_bytes(b"made-up left")                           # typed in the first widget
            await right.send_bytes(b"made-up right")                         # typed in the second
            shells = [p for p in ptys if p.opened.argv[1:] == ("-l",)]       # the two shells' ptys
            await until(lambda: all(p.fed for p in shells))                  # both reached
            return first, [p.fed for p in shells]
    first, fed = asyncio.run(body())                                         # one run
    assert first == [{"type": "owner", "owner": False}, {"type": "size", "cols": 120, "rows": 36},
                     {"type": "reset", "n": 0}, {"type": "tail"}]            # its own first frames
    assert fed == [[b"made-up left"], [b"made-up right"]]                    # each socket its own shell


def test_a_place_that_does_not_exist_is_refused_before_any_frame(tmp_path):
    # Catches: `?slot=2` or a word taken as a place (a third widget, or a fall back onto the first shell).
    async def body():
        adapters, _ = recording(tmp_path)                                    # the fakes
        async with served(tmp_path, adapters) as (backend, client):
            refused = []                                                     # each refusal's status
            for query in ("slot=2", "slot=x", "slot=-1", "slot=1&slot=0"):   # none names one place of the two
                try:
                    ws = await client.ws_connect(f"/{backend.access.secret}/shell?{query}")  # the handshake
                    refused.append((await ws.receive()).type)                # opened: what came first
                except WSServerHandshakeError as error:                      # refused before any frame
                    refused.append(error.status)                             # its status
            return refused
    assert asyncio.run(body()) == [400, 400, 400, 400]                       # refused, as a bad request
