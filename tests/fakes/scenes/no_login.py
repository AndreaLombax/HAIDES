"""The scene `no_login` (the first-run words): a recent Claude Code on which no account is logged in. The bar
says the verdict beside the rows the list gave, and the pane's card says it while nothing is selected; the window's
account (the top bar's person icon) reads the same `auth status` signed out. Every value here is made up."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

OUT = {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"}  # `auth status`, signed out


def prepare(adapters, root: Path) -> None:
    """`claude auth status` says no account is signed in: to the start's check (the adapter reduced it to False) and to
    the account's read (the object as printed), at every read."""
    adapters.cli.outcomes["login"] = False                                   # signed out, beyond doubt
    adapters.cli.outcomes["auth_status"] = dict(OUT)                         # the same words for the icon
