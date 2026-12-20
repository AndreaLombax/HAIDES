"""The two adapters that run the app's own programs, when the app is packaged, with «packaged» put
in `adapters.self_exec`: the watcher's helper is started by the app itself (`--helper watch`), and the system's folder
dialog, whose helper needs the base interpreter a packaged app has not, is «none» with nothing run."""
import asyncio                                                               # the adapters are async
import sys                                                                   # this interpreter

import pytest                                                                # an expected refusal

from ade.adapters import fs_watch, self_exec                                 # under test; where «packaged» is put
from ade.adapters.folder_dialog import FolderDialog                          # under test
from ade.adapters.fs_watch import FsWatch, WatchUnavailable                  # under test
from tests.fakes.log import FakeLog                                          # what was logged


def started_with(monkeypatch, tmp_path, packaged: bool) -> list:
    """The command line `FsWatch.start` runs its helper with (the start stood in for: it cannot start)."""
    lines = []                                                               # what would have run
    monkeypatch.setattr(self_exec, "is_packaged", lambda: packaged)          # the answer, where it is read

    async def no_start(argv, cwd, env):
        """Record the line; the program cannot start."""
        lines.append(list(argv))                                             # kept
        raise FileNotFoundError(2, "No such file or directory", argv[0])     # as a missing program

    monkeypatch.setattr(fs_watch, "stream", no_start)                        # nothing is started
    with pytest.raises(WatchUnavailable, match="cannot start"):              # said, the slow poll takes over
        asyncio.run(FsWatch(max_dirs=10).start([str(tmp_path)], ()))
    return lines                                                             # one line


def test_packaged_the_watchers_helper_is_the_app_with_the_helper_flag(monkeypatch, tmp_path):
    # Catches: a packaged app that gives `-m` to a program with no interpreter: no watcher, ever.
    assert started_with(monkeypatch, tmp_path, True) == [[sys.executable, "--helper", "watch", "--max-dirs", "10",
                                                          str(tmp_path)]]


def test_from_source_the_watchers_helper_is_run_as_before(monkeypatch, tmp_path):
    # Catches: the run from source changed by the packaged form.
    assert started_with(monkeypatch, tmp_path, False) == [[sys.executable, "-m", "ade.adapters._watch_helper",
                                                           "--max-dirs", "10", str(tmp_path)]]


def test_packaged_the_folder_dialog_is_none_with_nothing_run(monkeypatch, tmp_path):
    # Catches: the packaged app running the base interpreter (it has none) at every start, or drawing a browse
    # control that can never open.
    monkeypatch.setattr(self_exec, "is_packaged", lambda: True)              # the answer, where it is read
    mark, log = tmp_path / "ran", FakeLog()                                  # the proof a helper ran; what is said
    dialog = FolderDialog(log, helper=("/bin/sh", "-c", f": > {mark}", "standin"))  # would touch the mark
    assert asyncio.run(dialog.available()) is False and asyncio.run(dialog.available()) is False  # none, twice
    assert not mark.exists()                                                 # nothing was run
    assert log.events == [("folder_dialog.none", {"reason": "not in the packaged app"})]  # said once
