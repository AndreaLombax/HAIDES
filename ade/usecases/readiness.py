"""Whether the Claude Code this app runs can serve it, said where a person looks first (the first-run
words). Without it a missing `claude` reads as the list's raw failure, an old one as whatever
its commands printed, and one not logged in as nothing clear; here each is one verdict of `model.supported`, with the one
thing to do.

When: one read at the backend's start, in a task of its own, after the pane was given its first card (the first state
is never held back by it); while a verdict stands, one read every `READ_EVERY_S` by the app's clock, whatever the list
did, until it is fine; while it is fine, a read of the list that failed asks for one read, at most once every
`READ_EVERY_S` (the start's read counted). A read under way ends with the backend.

Where, in two places that exist and no new part of the state: the bar, through `Sessions`' seam (`pushed_problem`:
while a verdict stands, what is pushed as `rows_problem` is a problem of the executable's kind with the verdict's line,
in place of the list's own; `Sessions.problem()` keeps the list's own, so nothing a person can do is refused because
of a verdict); and the pane's card while nothing is selected, through `Terminal`'s seam (`card`). A selected row keeps
its own card. When a verdict comes or goes, both are said at once; a poll and a page leaving keep them. Nothing is said
anywhere else: no notification, no dialog. What `claude` printed stays in the adapter.
"""
from __future__ import annotations

import asyncio                                                               # a read in a task of its own

from ade.adapters.claude_cli import EXECUTABLE, ClaudeCli, CliError          # the two checks; the problem's kind
from ade.adapters.clock import Clock, Timer                                  # the 30 s rule
from ade.adapters.env import Env                                             # the folder the checks run in
from ade.adapters.log import Log                                             # one line per change, no output
from ade.model import pane                                                   # the cards of no row
from ade.model.driving import PtyKind                                        # the login's view
from ade.model.state import CardState, Problem                               # what the page receives
from ade.model.supported import (ABSENT, NOT_LOGGED_IN, READ_EVERY_S, TOO_OLD, Verdict, Version,  # the rule
                                 beyond_tested, parse_version, shown, verdict)
from ade.usecases.sessions import Sessions                                   # the list's own problem
from ade.usecases.terminal import Terminal                                   # the pane: its pty, its card
from ade.usecases.view import ViewHub                                        # the selection, the pushed tree

ABSENT_CODES = (126, 127)                                                    # a `claude` that cannot start (as a shell
                                                                             # says it): not installed, or not on the PATH
_NOTHING = (pane.NONE, ABSENT, TOO_OLD, NOT_LOGGED_IN)                       # the cards of a pane with nothing selected


class Readiness:
    """Reads Claude Code's version and sign-in (`ClaudeCli.version`, `ClaudeCli.login`), judges them
    (`model.supported.verdict`) and says a verdict in the bar and, while nothing is selected, in the pane's card."""

    def __init__(self, cli: ClaudeCli, env: Env, clock: Clock, hub: ViewHub, sessions: Sessions, terminal: Terminal,
                 log: Log):
        """No read yet, no verdict. The launcher gives `pushed_problem` to `Sessions`, `card` to `Terminal`, `polled` to
        `Sessions.on_selected`, and calls `start` and `stop`."""
        self._cli, self._env, self._clock, self._log = cli, env, clock, log  # the outside world
        self._hub, self._sessions, self._terminal = hub, sessions, terminal  # fellow use cases
        self._verdict: Verdict | None = None                                 # what the window says now
        self._began: float | None = None                                     # when the last read began; None: never
        self._task: asyncio.Task | None = None                               # the read under way, or the last one
        self._timer: Timer | None = None                                     # the next read while a verdict stands
        self._version_said, self._stopped = False, False                     # the start's log line; the backend ended

    def start(self) -> None:
        """At the backend's start, after the pane was given its first card: one read in a task of its own, unless a
        failed first read of the list already asked for one (that read counts for the 30 s rule)."""
        if self._due():                                                      # never read, or long enough ago
            self._read_soon()                                                # never awaited here

    def stop(self) -> None:
        """At the backend's stop: the read under way is cancelled and none comes after it."""
        self._stopped = True                                                 # no read from now on
        for pending in (self._timer, self._task):                            # the next read; the one under way
            if pending is not None:                                          # there is one
                pending.cancel()                                             # ended with the backend

    async def polled(self, row) -> None:
        """`Sessions.on_selected`'s listener, after every poll: while no verdict stands, a read of the list that failed
        asks for one read, at most once every `READ_EVERY_S`. It only schedules: nothing is awaited here, so that no
        poll (nor a start or a delete awaiting one) waits for `claude`."""
        if self._verdict is None and self._sessions.problem() is not None and self._due():  # failed, while fine
            self._read_soon()                                                # in a task of its own

    def view_ended(self, kind: PtyKind) -> None:
        """`Terminal.on_view_ended`'s listener: when Claude Code's login ended in the pane, one read at once, whatever the
        30 s rule says, so that a sign-in just made clears the verdict now; any other view, nothing."""
        if kind is not PtyKind.LOGIN or self._stopped:                       # another view, or the backend ended
            return                                                           # nothing to read
        if self._timer is not None:                                          # the next read of the 30 s rule
            self._timer.cancel()                                             # replaced by this one
        self._read_soon()                                                    # now, in a task of its own

    def pushed_problem(self, problem: Problem | None) -> Problem | None:
        """What `Sessions` pushes as `rows_problem` (its seam): while a verdict stands, a problem of the executable's
        kind whose message is the verdict's line and whose raw is None, in place of the list's own problem; else the
        list's own problem, unchanged."""
        if self._verdict is None:                                            # Claude Code is fine, or not known
            return problem                                                   # today's problem, as it was
        return Problem(kind=EXECUTABLE, message=self._verdict.line, raw=None)  # the verdict, said in the bar

    def card(self, kind: str, key: str | None = None) -> CardState:
        """What the pane is given in place of `model.pane.card` for its two cards of no row (`Terminal`'s seam): with
        nothing selected (`none`), the verdict's card while one stands; a selection the last read did not list while a
        verdict stands over a list read whole is `not_listed`, not `not_read` (the verdict, not the list, is why a
        problem stands in the bar); anything else as `pane.card` gives it."""
        if self._verdict is not None and kind == pane.NONE:                  # nothing selected, a verdict stands
            return pane.verdict_card(self._verdict)                          # its title and lines
        if self._verdict is not None and kind == pane.NOT_READ and self._sessions.problem() is None:  # read whole
            return pane.card(pane.NOT_LISTED, key=key)                       # gone, not unread
        return pane.card(kind, key=key)                                      # today's card

    def _due(self) -> bool:
        """Whether a read may begin now: never read, or the last began `READ_EVERY_S` ago; never after the stop."""
        return not self._stopped and (self._began is None or self._clock.monotonic() - self._began >= READ_EVERY_S)

    def _read_soon(self) -> asyncio.Task | None:
        """One read in a task of its own, unless one runs or the backend stopped. The task is returned, so that the
        clock's timer awaits it on a test's fake clock (the real clock runs it as the task it is)."""
        if self._stopped:                                                    # the backend ended
            return None                                                      # nothing begins
        if self._task is None or self._task.done():                          # no read under way
            self._began = self._clock.monotonic()                            # the 30 s rule counts from here
            self._task = asyncio.get_running_loop().create_task(self._read())  # beside whatever asked
        return self._task                                                    # the one under way

    async def _read(self) -> None:
        """One read: the version; then, unless the version alone says too old, the sign-in; judged, and said when it
        changed. A `claude` that cannot start (126, 127) is absent; any other failure of `--version` is unknown: no
        verdict, rather than words that may be false."""
        cwd = str(self._env.app_dirs().home)                                 # where the list is read from
        try:
            line = await self._cli.version(cwd)                              # bounded, no pty
        except CliError as error:                                            # it did not answer a version
            return self._judged(verdict(False, None, None) if error.result.code in ABSENT_CODES else None)
        version = parse_version(line)                                        # None for a line of another shape
        self._say_version(version)                                           # once, at the first read
        alone = verdict(True, version, None)                                 # what the version alone says
        self._judged(alone if alone is not None else verdict(True, version, await self._cli.login(cwd)))

    def _say_version(self, version: Version | None) -> None:
        """At the first read that printed a line: one log line when it could not be read, or names a version newer than
        «tested up to»; nothing in the window. Never the line itself."""
        if self._version_said:                                               # said at the start already
            return                                                           # once
        self._version_said = True                                            # from now on
        if version is None:                                                  # a line of another shape
            self._log.event("claude.version", outcome="unreadable")          # no value of it
        elif beyond_tested(version):                                         # newer than this app was checked on
            self._log.event("claude.version", version=shown(version), outcome="untested")

    def _judged(self, said: Verdict | None) -> None:
        """Keep `said`; when it changed, say it at once in the bar and, when the pane shows nothing selected, in the card;
        while it stands, the next read in `READ_EVERY_S`."""
        changed, self._verdict = said != self._verdict, said                 # the new verdict, or none
        if changed:                                                          # the window must follow
            self._log.event("claude.verdict", state=said.kind if said is not None else "none")  # the kind only
            self._hub.put("rows_problem", self.pushed_problem(self._sessions.problem()))  # what a poll would push
            self._put_card()                                                 # the pane, when it shows nothing selected
        if said is not None and not self._stopped:                           # it stands
            self._timer = self._clock.call_later(READ_EVERY_S, self._read_soon)  # read again, whatever the list does

    def _put_card(self) -> None:
        """The card of nothing selected, put at once only when the pane shows it now: nothing selected, no pty, and the
        card shown is that of nothing selected or a verdict's (a launch that could not start keeps its words)."""
        shown_card = self._hub.state()["terminal"]["card"]                   # what the pane says now
        if self._hub.view.selected is None and self._terminal.kind is None and shown_card is not None \
                and shown_card["kind"] in _NOTHING:                          # the pane of nothing selected
            self._terminal.put_card(self.card(pane.NONE))                    # the verdict's, or `none` again
