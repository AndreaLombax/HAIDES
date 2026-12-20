"""The person's login shell, run once at the start of the shell's mode, so that a backend started
from the desktop's launcher gets the environment a terminal would give: `claude` and its config folder are set there
on this machine, by an interactive shell only (`adapters/autostart`'s note).

The shell is run as an INTERACTIVE login shell (`-l -i -c`), not as a plain `$SHELL -l -c env`: on some machines
`~/.local/bin` comes from the interactive start files only. It runs through
`_process.run`: standard input closed, a session of its own, bounded in time and in bytes, on the running loop (the
backend's: a descendant that keeps its output open is drained for the backend's whole life). The script prints the
environment with `env -0` between the markers of `model/login_env` (the program `env` is named inside the shell's
script, never run by the app itself).

Whatever goes wrong (the shell cannot start, it does not answer within the bound, its output passes the bound, it
prints no block) is one log event, with names and counts only, never a value; the process's own environment is then
used as it is.
"""
from __future__ import annotations

from typing import Mapping                                                   # an environment

from ade.adapters import _process                                            # the one bounded run
from ade.adapters.log import Log                                             # what happened, once
from ade.model.login_env import BEGIN, END, merged, parsed                   # the markers; the read and the merge

LOGIN_ENV_S = 5.0                                                            # a slow start file, at most
LOGIN_ENV_MAX_BYTES = 256 * 1024                                             # a banner and an environment, at most
SCRIPT = f"printf '%s\\n' {BEGIN}; env -0; printf '\\n%s\\n' {END}"          # the block, between the markers


async def login_environment(shell: str, own: Mapping[str, str], log: Log, timeout_s: float = LOGIN_ENV_S,
                            max_bytes: int = LOGIN_ENV_MAX_BYTES) -> dict[str, str]:
    """`own` (the process's environment) merged with what `shell`, run as an interactive login shell with `own`,
    prints; `own` as it is when the shell gives nothing readable. One log event either way: `start.login_environment`
    with `state` `read` and the `count` of names read, or `unread` and the `reason`."""
    try:
        ran = await _process.run([shell, "-l", "-i", "-c", SCRIPT], None, own, timeout_s, max_bytes)  # bounded
    except OSError as error:                                                 # missing, not executable
        return _unread(own, log, f"the shell could not start ({type(error).__name__})")  # never its path
    login = None if ran.code is None or ran.cut else parsed(ran.stdout)      # a block, when it came whole
    if ran.code is None:                                                     # killed at the bound
        return _unread(own, log, f"the shell gave no answer within {timeout_s:g} s")
    if login is None:                                                        # no block, or a cut one
        why = f"its output passed {max_bytes} bytes" if ran.cut else "it printed no environment block"
        return _unread(own, log, f"{why} (exit code {ran.code})")            # the code says what the shell said
    log.event("start.login_environment", state="read", count=len(login))     # names counted, never shown
    return merged(own, login)                                                # the person's environment


def _unread(own: Mapping[str, str], log: Log, reason: str) -> dict[str, str]:
    """The process's own environment, as it is, after one event that says why the shell's was not read."""
    log.event("start.login_environment", state="unread", reason=reason)      # words of the app's, no value
    return dict(own)                                                         # a copy
