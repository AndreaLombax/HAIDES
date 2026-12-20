"""Each close of a page's socket in the log (`api.socket_log`): `page_socket.closed` with the route and the close code,
never the address; nothing (and no failure) in an app built without the log.
"""
import asyncio                                                               # the in-process server

from ade.api.server import WEB_DIR                                           # the page's own folder
from tests.api.served import served                                          # the served backend

ROUTES = ("state", "term", "shell", "shell-tab")                             # the page's four routes
CODE = 4000                                                                  # a code a page may send


def closes(backend) -> "list[dict]":
    """The fields of every `page_socket.closed` line, in order."""
    return [fields for kind, fields in backend.adapters.log.events if kind == "page_socket.closed"]


async def until_logged(backend, n: int) -> "list[dict]":
    """The first `n` close lines, once written (the handler's end runs after the client's close)."""
    for _ in range(100):                                                     # 5 s at most
        if len(closes(backend)) >= n:                                        # written
            return closes(backend)                                           # them all
        await asyncio.sleep(0.05)                                            # a pause
    return closes(backend)                                                   # what there is, for the assertion


def test_each_route_says_its_close_with_the_code(tmp_path):
    # Catches: a route whose close is not said, a line that carries the address (the secret), or a code other than
    # the one the page sent.
    async def body():
        async with served(tmp_path) as (backend, client):
            for route in ROUTES:                                             # one socket each, in turn
                socket = await client.ws_connect(f"/{backend.access.secret}/{route}")  # as `js/api` does
                await socket.close(code=CODE)                                # the page's own close
            lines = await until_logged(backend, len(ROUTES))                 # all four said
            assert sorted(lines, key=lambda f: f["name"]) == [{"name": r, "code": CODE} for r in sorted(ROUTES)], lines
            assert backend.access.secret not in repr(lines)                  # never the address
    asyncio.run(body())


def test_an_app_built_without_the_log_says_nothing(tmp_path):
    # Catches: a helper that fails (or logs elsewhere) when the launcher did not hand it the log: `served` with a page
    # folder builds the app again with its account check only, as a check's rig does.
    async def body():
        async with served(tmp_path, web_dir=WEB_DIR) as (backend, client):
            socket = await client.ws_connect(f"/{backend.access.secret}/state")  # as `js/api` does
            await asyncio.wait_for(socket.receive_json(), 5)                 # served: the tree at once
            await socket.close(code=CODE)                                    # closed
            await asyncio.sleep(0.3)                                         # the handler's end, run
            assert closes(backend) == []                                     # nothing said
    asyncio.run(body())
