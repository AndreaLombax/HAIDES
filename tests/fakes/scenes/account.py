"""The scene `account` (`--scene account`): Claude Code's `auth status`, as the fake answers the window's account (the
person icon of the top bar and its menu): the same account at every read, signed in through `claude.ai` with a made-up
address, however many times the page reads it (once after its first frame, at each opening of the menu, after each
login). No `claude` is run; every value is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

MADE_UP = "made-up@example.org"                                              # an address of no one
ANSWER = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty", "email": MADE_UP}  # every read


def prepare(adapters, root: Path) -> None:
    """The fake `claude`'s one answer to `auth status`, the same at every read."""
    adapters.cli.outcomes["auth_status"] = dict(ANSWER)                      # an object, not a list: it stays
