"""The Shell tab's socket (`api/shell_socket`, route `shell-tab`): behind the secret, it joins the Shell tab's shells,
its bytes reach the tab's shell only once its tail is acknowledged, and any `slot=` in its address is refused before
the handshake. The real server over the fakes; the fake pty records every byte.
"""
import asyncio                                                               # the in-process server
import json                                                                  # text frames

from aiohttp import WSServerHandshakeError                                   # a refused handshake

from ade.model.view import select                                            # the selection
from ade.usecases.commands.table import PAGE_CALLER                          # a page's click
from tests.api.served import served                                          # the served backend
from tests.api.test_shell_socket import ROW, joined, next_of, recording, until  # the drawer's helpers


async def tab_joined(client, backend):
    """A page's socket of the Shell tab and the frames it was sent first (owner, size, reset, the tail's end)."""
    ws = await client.ws_connect(f"/{backend.access.secret}/shell-tab")      # as `js/api.openShellTab` does
    first = [await asyncio.wait_for(ws.receive_json(), 5) for _ in range(4)]  # owner, size, reset, tail
    return ws, first                                                         # open


def test_the_tab_socket_joins_the_tab_shells_and_types_into_the_tab_shell_only(tmp_path):
    # Catches: the tab's socket joined to the drawer (its bytes typed into the drawer's shell), a tab socket that
    # types before its tail is acknowledged, or one served outside the secret's path.
    async def body():
        adapters, ptys = recording(tmp_path)                                 # the fakes
        async with served(tmp_path, adapters) as (backend, client):
            outside = []                                                     # each refusal's status
            for path in ("/shell-tab", "/made-up-secret/shell-tab"):         # no secret, a wrong one
                try:
                    await client.ws_connect(path)                            # the handshake
                except WSServerHandshakeError as error:                      # refused before any frame
                    outside.append(error.status)                             # its status
            drawer, _ = await joined(client, backend)                        # the drawer's socket
            tab, first = await tab_joined(client, backend)                   # the tab's
            await backend.sessions.poll_once()                               # listed
            backend.hub.apply(lambda view: select(view, ROW))                # selected
            assert (await backend.table.call("tab", {"tab": "shell"}, PAGE_CALLER))["ok"]  # «Shell» clicked
            await backend.adapters.clock.advance(0)                          # the pages follow
            reset = await next_of(tab, "reset")                              # the tab's shell shown
            await next_of(tab, "tail")                                       # its tail ends here
            await tab.send_str(json.dumps({"type": "input", "value": True}))  # a key in the tab: the owner
            await next_of(tab, "owner")                                      # told
            await tab.send_bytes(b"made-up before the ack")                  # dropped
            await asyncio.sleep(0.2)                                         # the server's turn
            await tab.send_str(json.dumps({"type": "ack", "n": reset["n"]}))  # the widget wrote the tail
            await tab.send_bytes(b"made-up tab keys")                        # typed
            shells = [p for p in ptys if p.opened is not None and p.opened.argv[1:] == ("-l",)]  # login shells
            await until(lambda: shells and shells[0].fed)                    # reached
            await drawer.close()                                             # the drawer's page leaves
            return outside, first, len(shells), shells[0].fed, backend.tab_shells is not None
    outside, first, count, fed, built = asyncio.run(body())                  # one run
    assert outside == [404, 404]                                             # as the drawer's
    assert first == [{"type": "owner", "owner": False}, {"type": "size", "cols": 120, "rows": 36},
                     {"type": "reset", "n": 0}, {"type": "tail"}]            # its own first frames
    assert built and count == 1 and fed == [b"made-up tab keys"]             # the tab's one shell, after the ack


def test_any_slot_in_the_tab_sockets_address_is_refused_before_any_frame(tmp_path):
    # Catches: `?slot=` read on the tab's socket (a place of the drawer joined through the tab's route, or a second
    # widget of the tab).
    async def body():
        adapters, _ = recording(tmp_path)                                    # the fakes
        async with served(tmp_path, adapters) as (backend, client):
            refused = []                                                     # each refusal's status
            for query in ("slot=0", "slot=1", "slot=x", "slot="):            # any place named, even the first
                try:
                    ws = await client.ws_connect(f"/{backend.access.secret}/shell-tab?{query}")  # the handshake
                    refused.append((await ws.receive()).type)                # opened: what came first
                except WSServerHandshakeError as error:                      # refused before any frame
                    refused.append(error.status)                             # its status
            return refused
    assert asyncio.run(body()) == [400, 400, 400, 400]                       # refused, as a bad request
