"""`launcher.stop` ends the Diff tab's watcher: on the real list of 20 Nov the watcher's helper lived
until the backend's process ended, because `stop` stopped the poll and the pty and left the watcher's task running.
The backend here runs over the fakes, except the watcher: the real one, whose helper is a process of this test.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                     # the composition, `start` and `stop`
from ade.adapters.fs_watch import FsWatch                                    # the real watcher: a helper process
from ade.model.view import select                                            # the shared selection
from tests.contract.test_watch_helper import BOUND_S, helpers, none_left     # this process's helpers
from tests.fakes.app import fake_adapters                                    # a fake for every other adapter
from tests.usecases.rig import entry                                         # a made-up entry

KEY = "0000000a"                                                             # the selected row


async def a_helper() -> list[int]:
    """This process's helpers once one runs (the watcher starts in a kept task beside the first read); [] at the
    bound."""
    for _ in range(int(BOUND_S / 0.02)):                                     # bounded
        if helpers():                                                        # started
            return helpers()
        await asyncio.sleep(0.02)                                            # the task runs
    return []                                                                # never started


def test_stop_ends_the_watchers_helper(tmp_path):
    # Catches: a backend told to stop whose watcher's helper lives on until the process ends (seen on 20 Nov).
    folder = tmp_path / "checkout"                                           # the row's folder, on the real disk
    folder.mkdir()
    adapters = fake_adapters(tmp_path)                                       # nothing real but the watcher
    adapters.watch = FsWatch()                                               # the real one
    adapters.cli.entries = [entry(KEY, cwd=str(folder))]                     # one running row there
    backend = launcher.build(adapters)                                       # the real wiring

    async def body():
        await launcher.start(backend)                                        # settings, the first read
        backend.hub.apply(lambda view: select(view, KEY))                    # selected
        await backend.sessions.poll_once()                                   # the follow rule: the watcher starts
        started = await a_helper()                                           # its helper runs
        await launcher.stop(backend)                                         # the backend is told to end
        return started, await none_left()                                    # what is left of it
    started, left = asyncio.run(body())
    assert len(started) == 1 and left == []                                  # one helper, ended by `stop`
