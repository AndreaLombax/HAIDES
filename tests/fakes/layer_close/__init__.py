"""A test-only optional layer: on `SIGNAL` it closes every socket of the pages (state, terminal, shells) from the
server's side, with `CODE`, which is not 1001 (the backend's own end), while the backend runs on; so that a check
sees the page open them all again by itself. Nothing of it is shipped; the fake app installs it only when told,
`python -m tests.fakes.app --layer tests.fakes.layer_close`.

A whole layer for the launcher's seam (`usecases/layer_seam`): its `state()` answers None for every row, it has no
module and no page files. Its signal is registered inside `install`, which the launcher calls inside its coroutine.
"""
from __future__ import annotations

import asyncio                                                               # the running loop, the closes
import signal                                                                # the check's way to ask
from typing import Mapping                                                   # an answer

from ade.api.term_socket import SOCKETS                                      # every open socket of the pages

SIGNAL = signal.SIGUSR1                                                      # sent by the check to the fake app
CODE = 4000                                                                  # a close the page did not ask for
RUNNING: set = set()                                                         # the closes under way, kept to their end


class Closer:
    """The one object `install` returns: what the seam reads of a layer, all of it empty."""
    web, modules = None, ()                                                  # no page files, no module

    async def state(self, session_id: str | None, cwd: str) -> Mapping[str, object] | None:
        """Nothing for any row."""
        return None                                                          # the row unchanged


async def close_all(app) -> None:
    """Close every page socket of `app` with `CODE`, at once; a socket closing already is left to end."""
    await asyncio.gather(*(ws.close(code=CODE) for ws in list(app[SOCKETS])), return_exceptions=True)  # all at once


def closing(loop: asyncio.AbstractEventLoop, app) -> None:
    """Start `close_all` on `loop`, the task kept until it ends."""
    task = loop.create_task(close_all(app))                                  # the closes, now
    RUNNING.add(task)                                                        # kept
    task.add_done_callback(RUNNING.discard)                                  # let go at its end


def install(backend) -> Closer:
    """The seam's one call: `SIGNAL` closes the pages' sockets from now on."""
    loop = asyncio.get_running_loop()                                        # the launcher's
    loop.add_signal_handler(SIGNAL, lambda: closing(loop, backend.app))      # each time it is sent
    return Closer()                                                          # installed
