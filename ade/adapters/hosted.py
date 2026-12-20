"""The one place where the host chooses a half (guard: the only importer of `adapters/host`): the app's folders and
the process environment (`env`), the owner of a connection (`peer`) and the end of the backend (`backend_end`), each
built for the host this process runs on, or for the one a check forces with the last argument.

On the first host each answer is today's class, built with today's arguments. A class is read by its name in this
module at each call (never kept in a default argument), so that a check may put its own in its place.
"""
from __future__ import annotations

from typing import Mapping                                                   # an environment

from ade.adapters import host as hosts                                       # the host's name, read here only
from ade.adapters.backend_end import BackendEnd                              # the first host's halves
from ade.adapters.clock import Clock
from ade.adapters.env import Env
from ade.adapters.macos.backend_end import MacBackendEnd                     # the second host's halves
from ade.adapters.macos.env import MacEnv
from ade.adapters.macos.peer import MacPeerReader
from ade.adapters.peer import PeerReader


def _second(host: str | None) -> bool:
    """True on the second host: the one forced, or with None the one this process runs on."""
    return (hosts.host() if host is None else host) == hosts.MACOS           # every other name is the first host


def env(environ: Mapping[str, str] | None = None, host: str | None = None) -> Env:
    """The environment reader over `environ` (None: the process's own), handed on unchanged."""
    return MacEnv(environ) if _second(host) else Env(environ)                # the folders differ, nothing else


def peer(host: str | None = None) -> PeerReader:
    """The reader of who owns a connection's client end."""
    return MacPeerReader() if _second(host) else PeerReader()                # the kernel's tables, or a refusal


def backend_end(clock: Clock, host: str | None = None) -> BackendEnd:
    """The end of the running backend (`--stop`), bounded on `clock`."""
    return MacBackendEnd(clock) if _second(host) else BackendEnd(clock)      # its proofs and signal, or a refusal
