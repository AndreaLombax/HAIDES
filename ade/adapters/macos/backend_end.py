"""The second host's end of the running backend (`haides --stop`): no way that fits the code is known there yet, so it
reads nothing, sends no signal and removes nothing, and refuses with `Refused` before anything; `__main__._stop` says it
in one line on the error stream, exit code 1."""
from __future__ import annotations

from typing import Callable                                                  # the proof

from ade.adapters.backend_end import BackendEnd                              # the first host's end
from ade.adapters.control_file import ControlFile                            # its file
from ade.adapters.macos.refusal import Refused, refused                      # the one sentence, and its error


class MacBackendEnd(BackendEnd):
    """`BackendEnd` whose `end` refuses: the same construction, the same signature."""

    async def end(self, pid: int, proof: Callable[[], bool], control: ControlFile) -> bool:
        """Raises `Refused` before any proof, read or signal."""
        raise Refused(refused("stopping the backend"))                       # nothing asked, read or sent
