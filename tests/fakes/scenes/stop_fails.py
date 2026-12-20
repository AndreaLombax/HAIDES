"""The scene `stop_fails` (`--scene stop_fails`): the launcher's `stop` raises, so that
a test sees the control file removed all the same. Use it with `--scene control` (which says where the file is)."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade import launcher                                                     # the composition the app runs


async def _failing_stop(backend) -> None:
    """A stop that fails, as a bug in it would."""
    raise RuntimeError("made-up failure of the stop")                        # after the signal


def prepare(adapters, root: Path) -> None:
    """`launcher.stop` replaced in this process; nothing else changes."""
    launcher.stop = _failing_stop                                            # what `serve` calls at the end
