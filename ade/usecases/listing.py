"""One row read again from the list, now: what the attach rule asks before it attaches by passing over a row,
before `keys` redoes an attach, and before a click wakes a row. Split from
`usecases/terminal`, which was at its budget.
"""
from __future__ import annotations

from ade.adapters.claude_cli import ClaudeCli, CliError                      # the list
from ade.adapters.env import Env                                             # the folder the list is read from
from ade.model.session import EntryShapeError, Row, row_from_entry           # a session


async def listed_row(cli: ClaudeCli, env: Env, row: Row) -> tuple[Row | None, bool]:
    """`row` as `claude agents --json --all` lists it now, whether its process runs or not (its `cwd` as listed now),
    else None when it is gone from the list; and whether the list could be read at all. A click's wake needs the
    listed row even when it does not run (attaching restarts it: the person asked)."""
    try:
        entries = await cli.list_raw(str(env.app_dirs().home))               # every session, now
    except CliError:                                                         # failed or misshapen
        return None, False                                                   # not attached on a guess
    for entry in entries:                                                    # each entry
        try:
            now = row_from_entry(entry)                                      # parsed
        except EntryShapeError:                                              # not this one's business
            continue                                                         # the next
        if now.key == row.key:                                               # the row asked about
            return now, True                                                 # as listed, running or not
    return None, True                                                        # gone from the list


async def fresh_row(cli: ClaudeCli, env: Env, row: Row) -> tuple[Row | None, bool]:
    """`row` as `claude agents --json --all` lists it now when its process lives (its `cwd` as listed now), else
    None; and whether the list could be read at all. A row gone from the list, or listed with no process, is None:
    attaching to it would restart it."""
    now, readable = await listed_row(cli, env, row)                          # as listed, running or not
    return (now if now is not None and now.kind == "background" and now.pid is not None else None), readable
