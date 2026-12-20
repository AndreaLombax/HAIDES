"""The command table and its six families. `FAMILIES` is the table's registration list; a command's name, once
entered in a family's `SPECS`, is never changed.
"""
from __future__ import annotations

from ade.usecases.commands import account, arrange, keys, person, run, see  # the six families
from ade.usecases.commands.table import Deps, Table                         # the table and its collaborators

FAMILIES = (see, arrange, run, keys, person, account)                        # reads first, a person's last


def register_all(table: Table, deps: Deps) -> None:
    """Enter every family's commands into the table."""
    for family in FAMILIES:                                                  # each of the six
        family.register(table, deps)                                         # its `register(table, deps)`
