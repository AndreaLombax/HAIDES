"""A served backend for the API tests: the real application over the fakes, on a free loopback port, in process."""
from __future__ import annotations

from contextlib import asynccontextmanager                                   # start and stop around a test's body
from pathlib import Path                                                     # the test's folder

from aiohttp.test_utils import TestClient, TestServer                        # aiohttp's own in-process server

from ade import launcher                                                     # the real composition
from ade.api.server import add_account_check, build_app                      # the routes, over another page folder
from tests.fakes.app import fake_adapters                                    # the fakes


@asynccontextmanager
async def served(root: Path, adapters: "launcher.Adapters | None" = None, web_dir: "Path | None" = None):
    """Yield (backend, client): the client's requests carry `Host: 127.0.0.1:<port>` and no `Origin`. `adapters`
    replaces the fakes of `fake_adapters(root)` (a test that keeps the ptys it made); `web_dir` serves the page's
    files from another folder (a test of the fixed list of assets)."""
    backend = launcher.build(adapters or fake_adapters(root))                # the real wiring
    if web_dir is not None:                                                  # another page folder
        backend.app = build_app(backend.access, backend.table, backend.hub, backend.terminal,
                                backend.adapters.clock, web_dir)             # the same routes over it
        add_account_check(backend.app, backend.adapters.peer, backend.adapters.log)  # and its account check
    server = TestServer(backend.app, host="127.0.0.1")                       # binds a free port
    client = TestClient(server)                                              # a client for that port
    await client.start_server()                                              # serving from here
    backend.access.port = server.port                                        # as `launcher.run` does after the bind
    try:
        yield backend, client                                                # the test's body
    finally:
        await client.close()                                                 # the client and the server end
