"""The endpoint for outside callers: `POST /control`, `Authorization: Bearer <token>`, body
`{command, args, caller}`, answer `{ok, result}` or `{ok: false, error}`. Token check, then the table.
"""
from __future__ import annotations

from typing import Awaitable, Callable                                       # a request handler

from aiohttp import web                                                      # the request and its answer

from ade.api.access import Access, check_control_request                     # the token
from ade.model.command import refused                                        # a refusal's answer
from ade.usecases.commands.table import Caller, Table, Via                   # the same table the page uses
from ade.usecases.sessions import Sessions                                   # naming the caller by its row

ROUTE = "/control"                                                           # outside `/<secret>/`: it has its own check
SCRIPT = "a script"                                                          # a caller that passed no session id
_MALFORMED = "a command is {command, args, caller} as JSON"                  # what a malformed request is told
_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}   # as every answer of the page


def handler(access: Access, table: Table, sessions: Sessions) -> Callable[[web.Request], Awaitable[web.Response]]:
    """The route's handler: `api.access.check_control_request`, then `table.call(command, args, caller)` with
    `Caller(Via.CONTROL, session_id, label)`, the label being the calling session's row name when `caller` is a
    session id of `sessions.rows()`, else `SCRIPT`. The answer is the table's, unchanged."""
    async def control(request: web.Request) -> web.Response:
        """One outside command: refused before the table, malformed, or the table's answer as it is."""
        refusal = check_control_request(access, request.host, request.headers.get("Origin"),
                                        request.headers.get("Authorization"))  # host, origin, token
        if refusal is not None:                                              # not a caller this endpoint answers
            asked = {"WWW-Authenticate": "Bearer"} if refusal.status == 401 else {}  # the scheme it takes
            return web.json_response(refused(refusal.reason), status=refusal.status, headers={**_HEADERS, **asked})
        body = await _body(request)                                          # `{command, args, caller}`, checked
        if body is None:                                                     # another shape, or not JSON
            return web.json_response(refused(_MALFORMED), status=400, headers=_HEADERS)  # said plainly
        command, args, caller = body                                         # the three parts
        answer = await table.call(command, args, _caller(sessions, caller))  # the one table, as the page's
        return web.json_response(answer, headers=_HEADERS)                   # unchanged
    return control                                                           # the route's handler


async def _body(request: web.Request) -> tuple[str, dict, str | None] | None:
    """The request's `(command, args, caller)`: JSON only, `command` a string, `args` an object (left out: none),
    `caller` a string or null; None for anything else."""
    if request.content_type != "application/json":                           # a form, text, nothing
        return None                                                          # malformed
    try:
        body = await request.json()                                          # parsed
    except ValueError:                                                       # not JSON after all
        return None                                                          # malformed
    if not isinstance(body, dict):                                           # a list, a number
        return None                                                          # malformed
    command, args, caller = body.get("command"), body.get("args"), body.get("caller")  # the three keys
    args = {} if args is None else args                                      # no arguments
    if not isinstance(command, str) or not isinstance(args, dict) or not (caller is None or isinstance(caller, str)):
        return None                                                          # a part of another type
    return command, args, caller                                             # for the table


def _caller(sessions: Sessions, session_id: str | None) -> Caller:
    """The caller record: named by its row when `session_id` is a listed session's (the row's name, or its key when
    it has none), else «a script»."""
    row = next((r for r in sessions.rows() if r.session_id == session_id), None) if session_id else None  # listed?
    label = (row.name or row.key) if row is not None else SCRIPT             # what the window's notice says
    return Caller(Via.CONTROL, session_id, label)                            # always the control endpoint
