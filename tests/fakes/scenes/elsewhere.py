"""The scene `elsewhere` (`--scene elsewhere`): the default fixture's three rows are the app's
own; three listed sessions run outside it (the fakes' claim policy names them strangers, `tests/fakes/own.all_but`),
as the new-session panel's last section draws them: `shop` and `review the invoices` open in plain terminals, `nightly
numbers` started outside the app in the background (done: «your turn», the list's words). Every name, folder and id
is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.own import all_but                                          # the fakes' claim policy

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
SHOP, INVOICES, NIGHTLY = "sid:00000000-0000-4000-8000-0000000000e1", "sid:00000000-0000-4000-8000-0000000000e2", \
    "000000e3"                                                               # the strangers' keys
STRANGERS = [
    {"cwd": f"{HOME}/shop", "kind": "interactive", "pid": 7301, "startedAt": 1794508600000,
     "sessionId": "00000000-0000-4000-8000-0000000000e1"},                   # no name: its folder's
    {"cwd": f"{HOME}/books", "kind": "interactive", "pid": 7302, "startedAt": 1794508590000,
     "sessionId": "00000000-0000-4000-8000-0000000000e2", "name": "review the invoices"},
    {"id": NIGHTLY, "cwd": f"{HOME}/books", "kind": "background", "startedAt": 1794508580000, "state": "done",
     "sessionId": "00000000-0000-4000-8000-0000000000e3", "name": "nightly numbers"},  # not running
]


def prepare(adapters, root: Path) -> None:
    """The fixture's rows, then the three strangers listed; the policy names them strangers."""
    for entry in STRANGERS:                                                  # each one's folder exists
        adapters.fs.add_dir(entry["cwd"])                                    # on the fake disk
    adapters.cli.entries = [*adapters.cli.entries, *STRANGERS]               # listed beside the own rows
    adapters.claim = all_but([SHOP, INVOICES, NIGHTLY])                      # not the app's own
