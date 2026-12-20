"""The one module of the backend that names the system it runs on (guard: `tests/guard/rules_outside.py`): the
interpreter's own word, given as one of two names. Only `adapters/hosted` asks it, and gives every other module the
half it needs; a check forces the name there instead of reading it.

Any system that is not the second host is the first: today's behaviour, on every system, stays the first host's.
"""
from __future__ import annotations

import sys                                                                   # the interpreter's word for the system

LINUX = "linux"                                                              # the first host, and every one not named
MACOS = "macos"                                                              # the second host


def named(platform: str) -> str:
    """The host's name for the interpreter's word `platform`: `MACOS` for `darwin`, `LINUX` for every other text."""
    return MACOS if platform == "darwin" else LINUX                          # one word is the second host's


def host() -> str:
    """The host this process runs on, read at each call."""
    return named(sys.platform)                                               # read here and nowhere else
