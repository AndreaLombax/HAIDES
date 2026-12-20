"""The scene `account_log` (`--scene account_log`, after the scene that scripts the answer): every `auth status` the
fake `claude` answers for the window's account is also printed as one line, `CHECKED auth_status`, on standard output,
so that a check outside the fake app's process counts the reads the page made. The start's own check of the sign-in
(`login`, the first-run words) is another call of the fake and is not printed. Nothing else changes; no `claude` is
run.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

TOLD = "CHECKED auth_status"                                                 # one line per read, nothing of the answer


def prepare(adapters, root: Path) -> None:
    """The fake's `auth_status` wrapped: the line printed, then the answer as scripted."""
    answer = adapters.cli.auth_status                                        # the fake's own, scripted

    async def told(cwd: str):
        """One read: said on standard output at once, then answered as before."""
        print(TOLD, flush=True)                                              # read by tests/e2e
        return await answer(cwd)                                             # the scripted object
    adapters.cli.auth_status = told                                          # every read from now on
