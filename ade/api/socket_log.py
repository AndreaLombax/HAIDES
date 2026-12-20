"""Each close of a page's socket, said in the log: `page_socket.closed` with the route's `name` (`state`, `term`,
`shell` or `shell-tab`, never the address: the secret is the segment before it) and the socket's close `code` (the
page's, the backend's own at its end, or none when the connection dropped without one).

One helper for the three handlers (`api.server`'s state socket, `api.term_socket`, `api.shell_socket`). The log
reaches it as the account check gets its own: `add_socket_log` stores it on the app after `build_app`, called by the
launcher; an app built another way (a check's rig) has none, and `closed` then says nothing.
"""
from __future__ import annotations

from aiohttp import web                                                      # the app, the request, the socket

from ade.adapters.log import Log                                             # events, never bytes

LOG: "web.AppKey[Log]" = web.AppKey("socket_log", Log)                       # stored by `add_socket_log`


def add_socket_log(app: web.Application, log: Log) -> None:
    """Store the log on the app: from then on every page socket's close is said. An added function, called by the
    launcher after `build_app`, so that `build_app`'s frozen signature stays."""
    app[LOG] = log                                                           # read at each close


def closed(request: web.Request, ws: web.WebSocketResponse) -> None:
    """Say that the page socket `ws` of `request` closed, with its route and its close code; nothing without a log."""
    log = request.app.get(LOG)                                               # the launcher's, or none
    if log is None:                                                          # an app built another way
        return                                                               # nothing said
    log.event("page_socket.closed", name=request.path.rsplit("/", 1)[-1], code=ws.close_code)  # the route, the code
