"""Who else attaches to a session: the process list read once, bounded
(one second, 64 KB), and handed to the rule (`model.clients`). A `ps` that fails, or cannot start, is logged once and
reads as «none». Nothing of a command line is ever logged or handed on: only pids leave this module.
"""
from __future__ import annotations

from ade.adapters import _process                                            # bounded runs, always reaped
from ade.adapters.claude_cli import EXECUTABLE                               # `claude`, named in its one home (guard)
from ade.adapters.log import Log                                             # one line when `ps` fails
from ade.model.clients import attach_clients                                 # the rule

PS = ("ps", "-eo", "pid=,args=")                                             # every process: its pid, its command line
TIMEOUT_S, MAX_BYTES = 1.0, 64 * 1024                                        # the bounds of one read


class AttachClients:
    """The other `claude attach` clients of a session, read from the process list."""

    def __init__(self, log: Log):
        """Nothing is read until asked; `ps`'s failure is said once."""
        self._log, self._said = log, False                                   # the log; whether it was said

    async def others(self, session_id: str, name: str | None, own_pid: int | None) -> list[int]:
        """The pids of the processes that run `claude attach <session_id>` or `claude attach <name>` (the whole
        name, whatever the case), other than `own_pid`; empty when there is none or `ps` failed. A listing cut at the
        bound is read up to its last whole line."""
        try:
            ran = await _process.run(PS, None, None, TIMEOUT_S, MAX_BYTES)   # inherited folder and environment
        except OSError as error:                                             # `ps` is not there, or cannot run
            return self._failed(type(error).__name__)                        # «none», said once
        if ran.code != 0:                                                    # failed, or killed at the deadline
            return self._failed(f"exit code {ran.code}")                     # «none», said once
        text = ran.stdout.decode("utf-8", "replace")                         # pids and command lines
        if ran.cut:                                                          # the bound cut the last line
            text = text.rpartition("\n")[0]                                  # whole lines only
        return attach_clients(text, EXECUTABLE, own_pid, session_id, name)   # pids only

    def _failed(self, why: str) -> list[int]:
        """Say once that the process list could not be read; «none»."""
        if not self._said:                                                   # the first time only
            self._said = True                                                # never again
            self._log.event("clients.unread", error=why)                     # never a command line
        return []                                                            # none seen
