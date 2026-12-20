"""A served backend with the control endpoint beside the page, for the tests of the control route, in process.

The real application carries the control route: `build_app` takes `sessions`
and the page's guard hands exactly `POST /control` to `api.control.handler`. This helper is a thin name for
`tests.api.served.served`: nothing is put in front of the guard, every request meets the real application.
"""
from __future__ import annotations

from contextlib import asynccontextmanager                                   # start and stop around a test's body
from pathlib import Path                                                     # the test's folder

from ade import launcher                                                     # the real composition
from tests.api.served import served                                          # the real application, on a free port


@asynccontextmanager
async def served_with_control(root: Path, adapters: "launcher.Adapters | None" = None):
    """Yield (backend, client): the client's requests carry `Host: 127.0.0.1:<port>` and no `Origin`; the page is
    under `/<secret>/` as always, and `POST /control` reaches the real control route. `adapters` replaces the fakes."""
    async with served(root, adapters) as (backend, client):                  # the real application
        yield backend, client                                                # the test's body
