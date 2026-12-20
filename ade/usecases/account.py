"""The account's menu in the top bar: which account Claude Code is signed in with, and the switch to another.

`read` runs `claude auth status` (through `adapters.claude_cli`, the one module that names it) in the person's home and
reduces what it printed to the menu's facts and words (`model.account`); the address goes back to the page and nowhere
else (nothing is logged here, the command table logs no page's call). `switch` opens the documented `claude auth login`
in the pane, in the person's home, as a pty of its own kind (`PtyKind.LOGIN`, `Terminal.open_view`, as the agent view
opens): the person types into it, the app writes no byte of its own, and the Session tab is shown. It opens over the
selected row as listed, or over none: nothing needs to be selected. While it runs the list draws no row selected; a
press on any row, or a key move, ends it and opens that row; its own end gives the pane back as a view's does
(`usecases/terminal_view`). A live launch in the pane refuses it (`agent_view.HELD`'s words), and a home the pty cannot
open in is said in words, the pane given back by the attach rule. HAIDES never reads, copies or stores Claude Code's
login file: both commands run with the environment every `claude` run has, so they act on the config folder
(`CLAUDE_CONFIG_DIR`) the sessions use. Neither method raises: a refusal is words.
"""
from __future__ import annotations

from dataclasses import asdict                                               # the row's facts, as JSON

from ade.adapters.claude_cli import ClaudeCli                                # the two commands
from ade.adapters.env import Env                                             # the person's home
from ade.model.account import account_view, shown                            # the row's facts and words
from ade.model.driving import PtyKind                                        # the login's own kind
from ade.model.view import Tab, set_tab                                      # the Session tab shown
from ade.usecases.agent_view import HELD                                     # a live launch holds the pane
from ade.usecases.sessions import Sessions                                   # the selected row as listed
from ade.usecases.terminal import Terminal                                   # the pane
from ade.usecases.view import ViewHub                                        # the selection, the view

NOTE = "Claude Code login"                                                   # the pane's note beside it


class Account:
    """The account row's two acts: its read and its switch."""

    def __init__(self, cli: ClaudeCli, terminal: Terminal, sessions: Sessions, env: Env, hub: ViewHub):
        """Nothing is run until asked."""
        self._cli, self._terminal, self._sessions = cli, terminal, sessions  # the commands; the pane; the list
        self._env, self._hub = env, hub                                      # the home; the selection, the view

    async def read(self) -> dict:
        """The row as the page draws it: `state`, `who`, `method`, `expires` (`model.account.AccountView`) and `shown`,
        its words; `claude auth status` run once, in the person's home, bounded (an absent or silent `claude` reads as
        `unknown`)."""
        view = account_view(await self._cli.auth_status(self._home()))       # one bounded run, reduced
        return {**asdict(view), "shown": shown(view)}                        # the facts and the words

    async def switch(self) -> str | None:
        """`claude auth login` opened in the pane as `PtyKind.LOGIN` over the selected row as listed (or none), and the
        Session tab shown; None when open, else the refusal's words: a live launch holds the pane, a home that names no
        folder, a pty that cannot open there (the pane then given back by the attach rule)."""
        try:
            line = self._cli.login_argv(self._home())                        # the line, in the person's home
        except ValueError as error:                                          # a home that names no folder
            return str(error)                                                # said, nothing opened
        key = self._hub.view.selected                                        # the selection, which the login never moves
        row = next((r for r in self._sessions.rows() if r.key == key), None) if key else None  # as listed
        try:
            opened = await self._terminal.open_view(line, PtyKind.LOGIN, NOTE, row)  # in the pane, over it
        except OSError as error:                                             # the home cannot be opened
            await self._terminal.attach(row, explicit=False)                 # given back by the attach rule
            return f"the login could not open in {line.cwd}: {error.strerror or error}; nothing was opened"
        if not opened:                                                       # a person's start holds the pane
            return HELD                                                      # said; the launch untouched
        self._hub.apply(lambda view: set_tab(view, Tab.SESSION))             # shown where the pane is
        return None                                                          # open: the person answers it

    def _home(self) -> str:
        """The person's home, where both commands run."""
        return str(self._env.app_dirs().home)                                # as the environment names it
