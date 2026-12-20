"""The pane's row read again from the list, with the card the pane shows when it cannot be attached: what the attach
rule asks after a rest, before `keys` redoes an attach, and before a click wakes a row. Moved out of
`usecases/terminal`, which was near its budget; both functions use only the list (`usecases/listing`) and the cards
(`model/pane`), never the terminal's own state.
"""
from __future__ import annotations

from ade.adapters.claude_cli import ClaudeCli                                # the list
from ade.adapters.env import Env                                             # the folder the list is read from
from ade.model import pane                                                   # the cards where no pty is shown
from ade.model.session import Row                                            # a session
from ade.model.state import CardState                                        # a card
from ade.usecases.listing import fresh_row, listed_row                       # a row read again from the list


async def fresh_or_card(cli: ClaudeCli, env: Env, row: Row) -> tuple[Row | None, CardState | None]:
    """The row as the list shows it now, when its process lives; else None and the pane's card."""
    fresh, readable = await fresh_row(cli, env, row)                         # `usecases/listing`
    return fresh, (None if fresh else pane.card(pane.ASLEEP if readable else pane.UNREAD))  # never on a guess


async def listed_or_card(cli: ClaudeCli, env: Env, row: Row) -> tuple[Row | None, CardState | None]:
    """The row as the list shows it now, running or not (a click wakes it); else None and the pane's card."""
    listed, readable = await listed_row(cli, env, row)                       # `usecases/listing`
    return listed, (None if listed else pane.card(pane.NOT_LISTED if readable else pane.UNREAD, key=row.key))
