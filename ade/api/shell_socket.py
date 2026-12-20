"""The shell socket: one per open page. Its own file so that the guard can pin the ONE
call site of `Shells.type_in`. Registered under the secret's path (`api.server.add_shell_socket`), behind the same
guard as the terminal's; closed with the others at the backend's end (`term_socket.close_all`: it is in `SOCKETS`).

Frames. Page → backend, binary: the drawer's widget's bytes, handed to `Shells.type_in(page, data)` and nowhere else.
Page → backend, text (JSON, never a shell): `{type: resize, cols, rows}` → `Shells.resize`; `{type: input, value}` →
`Shells.report`; `{type: ack, n}` (the widget wrote the tail of the reset numbered n) → `Shells.acknowledge`; anything
else is dropped. Backend → page, binary: the shown shell's output (its tail first). Backend → page, text: `reset`
(numbered), `owner`, `size`, and `tail` (the tail ends here: the page acknowledges once its widget wrote it).

A page that falls `MAX_QUEUED` bytes behind is never closed for it: its queue is emptied, nothing more is
queued, and once what was being sent has gone it is sent the reset, the tail and its end again (`Shells.resync`).

A page opens one socket per place of the drawer (`model.shell_pair`): the address names the place in its query,
`?slot=1` for the second; without one it is the first place's. An address that names no place of the two (another
number, a word, the name twice) is refused before the handshake, with 400.

The Shell tab has a socket of its own (`TAB_ROUTE`, `tab_handler`), joined to `usecases.shell_tab.TabShells`: the same
frames both ways, one place, and any `slot=` in its address refused before the handshake, with 400. Both routes run
one loop, so `type_in` keeps its one call site here.
"""
from __future__ import annotations

import asyncio                                                               # one sender per socket
import json                                                                  # text frames
from typing import Awaitable, Callable, Mapping                              # a request handler; a frame

from aiohttp import WSMsgType, web                                           # the socket

from ade.api import socket_log                                               # each close, said
from ade.api.term_socket import CLOSE_TIMEOUT_S, MAX_MESSAGE, MAX_QUEUED, SOCKETS  # the terminal socket's bounds
from ade.model.shell_pair import NOT_A_SLOT, SLOTS                           # the drawer's places
from ade.model.state import REPORT_ACK, REPORT_INPUT, REPORT_RESIZE          # the page's text frames
from ade.usecases.shell import Shells                                        # the shells
from ade.usecases.shell_tab import TabShells                                 # the Shell tab's shells

ROUTE = "shell"                                                              # under `/<secret>/`
TAB_ROUTE = "shell-tab"                                                      # the Shell tab's, under `/<secret>/`
SLOT_QUERY = "slot"                                                          # `?slot=1`: the second place's socket
NO_SLOT = "shell: the Shell tab's socket names no place"                     # a `slot=` on the tab's address
_DRAINED = None                                                              # the queue's marker: resync once sent to


class ShellSocket:
    """One page's shell socket as the shells see it (`usecases.terminal_types.PageSink`): every frame queued in order
    and sent by one task. Past `MAX_QUEUED` bytes waiting, the queue is emptied and `drained` is called once the frame
    that was being sent has gone, never a close."""

    def __init__(self, ws: web.WebSocketResponse, drained: Callable[[], None]):
        """Nothing queued; `drained` asks the shells for the reset and the tail again."""
        self._ws, self._drained, self._queue = ws, drained, asyncio.Queue()  # the socket; the resync; frames
        self._queued, self._behind = 0, False                               # bytes waiting; emptied, not resynced

    def output(self, data: bytes) -> None:
        """Bytes the shown shell wrote (or its tail): one binary frame."""
        self._put(True, bytes(data))                                         # in order with the text frames

    def frame(self, message: Mapping[str, object]) -> None:
        """One text frame of the backend."""
        self._put(False, json.dumps(dict(message)))                          # `reset`, `owner`, `size`, `tail`

    async def send(self) -> None:
        """Send each queued frame as it comes, until the socket closes or this task is cancelled; at the marker the
        page has drained, and is resynced."""
        while not self._ws.closed:                                           # a closed socket takes nothing
            item = await self._queue.get()                                   # the next frame, or the marker
            if item is _DRAINED:                                             # everything before it has gone
                self._behind = False                                         # frames are queued again
                self._drained()                                              # the reset, the tail, its end
                continue                                                     # sent in order from here
            binary, payload = item                                           # a frame
            try:
                await (self._ws.send_bytes(payload) if binary else self._ws.send_str(payload))  # as it came
            except ConnectionError:                                          # the page went away mid-send
                return                                                       # the reader's end closes the rest
            self._queued -= len(payload)                                     # sent

    def _put(self, binary: bool, payload: "bytes | str") -> None:
        """Queue one frame; past the bound, empty the queue and wait for the page to drain."""
        if self._behind:                                                     # emptied, not resynced yet
            return                                                           # the tail will carry what it needs
        if self._queued + len(payload) > MAX_QUEUED:                         # a page that takes too little
            self._behind = True                                              # once, until it drains
            while not self._queue.empty():                                   # what waits is dropped
                self._queued -= len(self._queue.get_nowait()[1])             # each frame's bytes
            self._queue.put_nowait(_DRAINED)                                 # reached once the frame in flight went
            return                                                           # this frame is dropped too
        self._queued += len(payload)                                         # what waits now
        self._queue.put_nowait((binary, payload))                            # in order


def _text_frame(shells: "Shells | TabShells", page: int, text: str) -> None:
    """A page's text frame: a resize, an input report or an acknowledgement; anything else is dropped. Never a shell."""
    try:
        frame = json.loads(text)                                             # JSON, or nothing
    except ValueError:                                                       # not JSON: typed text has no place here
        return                                                               # dropped
    if not isinstance(frame, dict):                                          # a list, a string, a number
        return                                                               # dropped
    kind, number = frame.get("type"), frame.get("n")                         # what it says it is; an ack's number
    if kind == REPORT_RESIZE and isinstance(frame.get("cols"), int) and isinstance(frame.get("rows"), int):
        shells.resize(page, frame["cols"], frame["rows"])                    # the owner's is taken
    elif kind == REPORT_INPUT and isinstance(frame.get("value"), bool):      # a key or a press in the drawer
        shells.report(page, kind, frame["value"])                            # the page owns it
    elif kind == REPORT_ACK and isinstance(number, int) and not isinstance(number, bool):  # a number
        shells.acknowledge(page, number)                                     # its bytes may reach the shell now


def _slot(request: web.Request) -> int:
    """The place the socket's address names: `?slot=<n>` once, n one of the places; none named, the first. Anything
    else is refused here, before the handshake (`web.HTTPBadRequest`)."""
    named = request.query.getall(SLOT_QUERY, [])                             # every `slot=` of the address
    if not named:                                                            # the frozen `openShell`'s address
        return 0                                                             # the first place
    if len(named) != 1 or named[0] not in {str(slot) for slot in SLOTS}:     # twice, a word, another number
        raise web.HTTPBadRequest(text=NOT_A_SLOT)                            # refused, said
    return int(named[0])                                                     # 0 or 1


def handler(shells: Shells) -> Callable[[web.Request], Awaitable[web.WebSocketResponse]]:
    """The route's handler: on connect `shells.join(sink)` (`shells.join_slot(sink, slot)` for the place the address
    names); a binary frame → `shells.type_in(page, data)` (the one call site, `_serve`); a text frame →
    `_text_frame`; on close `shells.leave(page)`, which ends no shell."""
    async def shell(request: web.Request) -> web.WebSocketResponse:
        """One page's shell socket for one place, from its handshake to its close."""
        slot = _slot(request)                                                # refused before the handshake if wrong
        join = shells.join if slot == 0 else (lambda sink: shells.join_slot(sink, slot))  # the place it names
        return await _serve(request, shells, join)                           # the one loop
    return shell                                                             # registered by `api.server.add_shell_socket`


def tab_handler(tabs: TabShells) -> Callable[[web.Request], Awaitable[web.WebSocketResponse]]:
    """The Shell tab's route handler: any `slot=` in the address refused first (`web.HTTPBadRequest`), then the drawer's
    loop over `tabs` (`tabs.join`, `tabs.type_in` through the same call site, `tabs.leave` at the close)."""
    async def shell_tab(request: web.Request) -> web.WebSocketResponse:
        """One page's socket of the Shell tab, from its handshake to its close."""
        if SLOT_QUERY in request.query:                                      # a place named: the tab has one
            raise web.HTTPBadRequest(text=NO_SLOT)                           # refused, said
        return await _serve(request, tabs, tabs.join)                        # the one loop
    return shell_tab                                                         # registered by `api.server.add_shell_tab_socket`


async def _serve(request: web.Request, shells: "Shells | TabShells",
                 join: Callable[[ShellSocket], int]) -> web.WebSocketResponse:
    """One page's socket from its handshake to its close: joined with `join`, its binary frames handed to
    `shells.type_in` (THE call site of both routes), its text frames to `_text_frame`, `shells.leave` at the end."""
    ws = web.WebSocketResponse(max_msg_size=MAX_MESSAGE, timeout=CLOSE_TIMEOUT_S)  # bounded frames and close
    await ws.prepare(request)                                                # the handshake, after the guard
    joined: list[int] = []                                                   # its page number, once joined
    sink = ShellSocket(ws, lambda: shells.resync(joined[0]) if joined else None)  # the shells write to it
    request.app[SOCKETS][ws] = request.transport                             # closed by the backend's end
    sender = asyncio.get_running_loop().create_task(sink.send())             # one sender per page
    joined.append(join(sink))                                                # the tail first, then live
    try:
        async for message in ws:                                             # until the page closes it
            if message.type == WSMsgType.BINARY:                             # the widget's bytes
                shells.type_in(joined[0], message.data)                      # THE call site: dropped unless allowed
            elif message.type == WSMsgType.TEXT:                             # a resize, a report, an acknowledgement
                _text_frame(shells, joined[0], message.data)                 # never a shell
    finally:
        sender.cancel()                                                      # nothing more is sent
        request.app[SOCKETS].pop(ws, None)                                   # closed
        socket_log.closed(request, ws)                                       # said, with its code
        shells.leave(joined[0])                                              # no shell ends with it
    return ws                                                                # closed
