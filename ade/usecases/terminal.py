"""The live attach of the selected session and the launch shown in the pane.

One pty at a time, shared by every open page (`usecases/pages`). `send_input` and `agent_keys` are the two callers
of `Pty.feed_pty`, and the only ones (guard). The app never answers a prompt: nothing here writes a byte of
its own. Which session a keystroke reaches: every close and every open bumps a generation (older output, exits, rests
and reads are dropped), a close that ended a pty sends every page a numbered `reset` and the next open another, and a
page writes only once it acknowledged the current pty's number; a pty exists only while a page is open, a reload
included; a rest attaches only if a fresh read, made outside the lock, shows the process and the selection is
still that row; `keys` redoes the attach from a fresh read, again after any input during its settle; a
launch's pty is hung up, never signalled (the session must outlive it). Where the pane shows no pty it
says why in a card (`model/pane`) and every page's widget was cleared; a poll that lists the selected row
the pane was never given runs the attach rule for it.
"""
from __future__ import annotations

import asyncio                                                               # the lock, the launch's end, waits
from typing import Callable                                                  # the pty's maker

from ade.adapters.claude_cli import ClaudeCli, CommandLine                   # the attach line; a launch line
from ade.adapters.clock import Clock, Timer                                  # the rest before an attach
from ade.adapters.env import Env                                             # the pty's environment
from ade.adapters.log import Log                                             # events, never bytes
from ade.adapters.pty_bridge import Pty, PtyClosed                           # the pty
from ade.model import pane                                                   # the cards where no pty is shown
from ade.model.driving import (KeysFacts, PtyKind, Refusal, attached, is_view, keys_allowed,  # who may type
                               needs_reattach, switch_keys, typed)
from ade.model.session import Row                                            # a session
from ade.model.settings import REST_BEFORE_ATTACH_MS                         # the rest before an attach
from ade.model.state import (REPORT_INPUT, REPORT_ON_SCREEN, REPORT_VISIBLE, CardState,  # the reports; a card
                             TerminalState)                                  # the part
from ade.usecases.pages import Pages                                         # the pages that show the pane
from ade.usecases.pane_size import PaneSize                                  # the size on its way to the pty; its lines
from ade.usecases.settings import SettingsService                            # the quiet period, the switch's duration
from ade.usecases.terminal_listed import fresh_or_card, listed_or_card       # a row read again, or the pane's card
from ade.usecases.terminal_types import (DEFAULT_COLS, DEFAULT_ROWS, REATTACH_MAX, REATTACH_SETTLE_S,  # sizes, bounds
                                         RETELL_GAP_S, NOTE_CLICKS, NOTE_ENDED,  # a retell's gap; the note; its click
                                         KeysRefused, PageSink)              # the refusal of `keys`; a page's sink
from ade.usecases.terminal_view import GivenBack, ViewEnds, follows          # a view's rules (`terminal_view`)
from ade.usecases.view import ViewHub                                        # the view, who is driving, the pushed tree


class Terminal:
    """The pane's pty and the pages that show it."""

    def __init__(self, cli: ClaudeCli, new_pty: Callable[[], Pty], env: Env, clock: Clock, hub: ViewHub,
                 settings: SettingsService, log: Log, on_visible: Callable[[bool], None] | None = None,
                 on_input: Callable[[bool], None] | None = None):
        """No pty and no page. `new_pty` makes one unopened pty per attach or launch; `on_visible` is told
        whether any page's window is visible (the launcher gives `Sessions.set_visible`); `on_input` is told of each
        press a page reports, and whether it was in the terminal (the launcher gives `Clients.returned`)."""
        self._cli, self._new_pty, self._env, self._clock = cli, new_pty, env, clock  # the outside world
        self._hub, self._settings, self._log, self._on_visible = hub, settings, log, on_visible  # fellow use cases
        self._on_input = on_input                                            # a person's return to the pane
        self._pages = Pages((DEFAULT_COLS, DEFAULT_ROWS))                    # the pages that show the pane
        self._size = PaneSize(self._pages, log, clock)                       # their size on its way to the pty
        self._ends = ViewEnds(hub, clock, self.attach)                       # what a view's end gives the pane back to
        self._pty: Pty | None = None                                         # the one pty, open or ended
        self._kind: PtyKind | None = None                                    # what it runs
        self._row: Row | None = None                                         # the row an attach pty is attached to
        self._alive, self._code = False, None                                # its child runs; how it ended
        self._session: str | None = None                                     # the row the pane speaks of
        self._note: str | None = None                                        # what the pane says beside the widget
        self._card: CardState | None = None                                  # what it says where it shows no pty
        self._cards: Callable[..., CardState] = pane.card                    # the two cards of no row (a verdict's seam)
        self._gen = 0                                                        # bumped at every close and every open
        self._rest: Timer | None = None                                      # the pending attach after a rest
        self._wanted: Row | None = None                                      # to attach once a page is open
        self._pane_row: Row | None = None                                    # the row the pane was last given
        self._launched: asyncio.Future | None = None                         # the running launch's end
        self._seen: tuple[str, int | None] | None = None                     # the selected row's process, last poll
        self._listed: Row | None = None                                      # the selected row as the last poll listed it
        self._lock = asyncio.Lock()                                          # one close-and-open at a time
        self._looks: list[Callable[[], None]] = []                           # told when what a look reads may change
        self._view_ends: list[Callable[[PtyKind], None]] = []                # told which view ended by itself

    @property
    def owner(self) -> int | None:
        """The page that last took the person's input: it alone tells the pty its size and writes to it."""
        return self._pages.owner                                             # None until someone pressed something

    @property
    def attach_pid(self) -> int | None:
        """The pid of the pane's live attach client (`Pty.pid`), what tells it from another client of the same
        session; None with no live attach, or a stand-in pty that has no child process."""
        live = self._pty is not None and self._alive and self._kind is PtyKind.ATTACH  # an attach, running
        return getattr(self._pty, "pid", None) if live else None             # a stand-in has none

    @property
    def kind(self) -> PtyKind | None:
        """What the pane's pty runs: an attach, a launch, or None when there is no pty."""
        return self._kind if self._pty is not None else None                 # an ended child's pty still shows its output

    @property
    def on_screen(self) -> bool:
        """True when a visible page reports its terminal on screen (`Pages.on_screen`): what «seen» asks. Read-only."""
        return self._pages.on_screen()                                       # some page shows it

    def join(self, sink: PageSink) -> int:
        """A page opened its terminal socket: it receives the output from now on. Returns its number. The first
        page opens the attach that waited for one (by the attach rule's rest: no restart)."""
        page = self._pages.add(sink, self._gen)                              # owner, size, the current pty's number
        wanted, self._wanted = self._wanted, None                            # an attach that waited for a page
        self._size.joined(page, wanted is not None and self._pty is None, lambda: self.attach(wanted, explicit=False))  # said; opened
        self._tell_visible()                                                 # the poll's speed
        return page                                                          # to leave with

    async def leave(self, page: int) -> None:
        """A page closed its terminal socket: its reports end with it. When it was the last page the keys switch ends
        at once, the attached row is kept for the next page, and the pty is closed (the session is untouched),
        as the attach rule says. The close runs to its end even when the socket's task is cancelled."""
        self._pages.remove(page)                                             # its socket and its reports
        if not self._pages.count:                                            # the last page closed
            # before any await; after a launch, the selection as last listed, so that the next page
            # attaches it by the rule
            listed = self._listed if self._listed and self._listed.key == self._hub.view.selected else None
            self._wanted = self._pane_row or self._wanted or listed          # the row the next page attaches
            now, wall = self._clock.monotonic(), self._clock.now()           # the instant
            self._hub.drive(lambda d: switch_keys(d, False, now, wall, 0))   # outside keys end with the last page
            self._size.cancel()                                              # a wait for its size withdrawn
            await asyncio.shield(asyncio.ensure_future(self._close_for_no_page()))  # not cut short by a cancel
        self._tell_visible()                                                 # the poll's speed

    async def attach(self, row: Row | None, explicit: bool = False) -> None:
        """The selection moved to `row` (the same row included): close the pty at once; attach (`cli.attach_argv`
        in a new pty) at once when `explicit` (↵, a click on the note), else after `REST_BEFORE_ATTACH_MS` and a
        fresh read of the list (outside the lock) that still shows its process while the selection is still that
        row. A row with no process is attached only when `explicit` (attaching restarts it); an interactive one
        never. With no page open, the first page that opens attaches it by the same rule."""
        async with self._lock:                                               # one close-and-open at a time
            gen = await self._take(row, explicit)                            # closed; the rule's first checks
            if gen is None:                                                  # noted, or waiting for a page
                return                                                       # nothing to open now
            if explicit:                                                     # ↵ or a click on the note
                return await self._open_attach(row)                          # at once
            self._rest = self._clock.call_later(REST_BEFORE_ATTACH_MS / 1000,  # then, if awaited, a page's size
                                                lambda: self._size.after_told(lambda: self._after_rest(row, gen)))

    async def attach_now(self, row: Row) -> None:
        """A click on a row (the explicit open of a background row): the pty
        closes at once, the list is read again outside the lock, and `claude attach <id>` opens in the row's
        folder as listed now, a session that is not running included (it is woken), when, the lock taken again, the
        generation is the same, no pty is open and the selection is still that row. A row gone from the list, or a
        list that cannot be read, gives its card; an interactive row is never attached."""
        async with self._lock:                                               # one close-and-open at a time
            gen = await self._take(row, explicit=True)                       # closed; interactive: its card
        if gen is not None:                                                  # a page shows it
            await self._after_rest(row, gen, wake=True)                      # the fresh read, then the attach

    async def launch(self, line: CommandLine) -> int | None:
        """A person's start: close the pty, run `line` in a new pty so that its output, a trust dialog or
        an error appear as Claude Code wrote them and a person answers, and return its exit code when it ends.
        A launch pty takes no outside keys. Closed before it ended (the person selected another row, or the last
        page closed), it returns the code the hangup gave."""
        async with self._lock:                                               # one close-and-open at a time
            await self._close()                                              # whatever ran there
            self._wanted, self._pane_row = None, None                        # the launch takes the pane
            done = self._launched = asyncio.get_running_loop().create_future()  # resolved by its end or a close
            await self._open(line, PtyKind.LAUNCH, None)                     # raises when it cannot start
            self._show(None, f"starting a session in {line.cwd}")            # above the launch's own output
        return await done                                                    # outside the lock: a selection may close it

    async def open_view(self, line: CommandLine, kind: PtyKind, note: str, row: Row | None) -> bool:
        """Open `line` in the pane as the view `kind` over `row`, the selection as listed (`usecases/terminal_view`):
        False, nothing touched, while a live launch holds the pane; else True once its pty is open, `note` beside it.
        Raises as the pty's open does (`OSError`: its folder cannot be opened); nothing is then left open."""
        async with self._lock:                                               # one close-and-open at a time
            if self._kind is PtyKind.LAUNCH and self._alive:                 # a person's start holds the pane
                return False                                                 # the caller says why
            await self._close()                                              # whatever ran there
            self._wanted, self._pane_row = None, None                        # it takes the pane, as a launch does
            await self._open(line, kind, row)                                # raises when it cannot start
            self._show(None, note)                                           # beside its own screen
        return True                                                          # open: the person drives it

    def end_view_with(self, given: GivenBack) -> None:
        """At the end of the view open now, `given(over)` gives the pane back instead of the attach rule (`ViewEnds`)."""
        self._ends.use(self._gen, given)                                     # this pty's alone

    async def detach(self) -> None:
        """Close the pty, if any, and cancel a pending attach. The session keeps running."""
        async with self._lock:                                               # one close-and-open at a time
            await self._close()                                              # the attach client gets its hangup
            self._wanted, self._pane_row = None, None                        # nothing waits for a page
            self._show(None, None)                                           # an empty pane

    def send_input(self, page: int, data: bytes) -> None:
        """WRITE PATH 1 — the person's bytes from a page's widget (keys, paste, mouse, the widget's replies).
        Dropped unless `page` is the owner, has acknowledged the current pty, and that pty's child runs; otherwise
        handed to `Pty.feed_pty` unchanged."""
        if not self._pages.may_write(page, self._gen) or self._pty is None or not self._alive:  # not this page's turn
            return                                                           # dropped
        try:
            self._pty.feed_pty(data)                                         # the person's bytes, unchanged
        except PtyClosed:                                                    # the child ended a moment ago
            return                                                           # nothing was written

    async def agent_keys(self, target: str, data: bytes) -> None:
        """WRITE PATH 2 — a caller's keys for the row `target`. Raises `KeysRefused` unless
        `model.driving.keys_allowed` (with `KeysFacts` gathered here, `clock.monotonic()` and the settings' quiet
        period) allows them. When `model.driving.needs_reattach`, the attach is redone first; then the bytes go
        to `Pty.feed_pty` and `hub.drive(model.driving.typed)`. The attach is redone from a fresh read (never a
        restart; the listed folder), `REATTACH_SETTLE_S` lets it repaint, every rule is asked again, and input during
        that wait means one more attach (at most `REATTACH_MAX`)."""
        self._refuse_keys(target)                                            # every rule, now
        redone = 0                                                           # attaches redone for this call
        while needs_reattach(self._hub.driving):                             # the pane may show something else
            if redone == REATTACH_MAX:                                       # the person keeps typing in it
                raise KeysRefused(Refusal.NOT_ATTACHED)                      # nothing written
            redone += 1                                                      # one more
            await self._reattach_for_keys(target)                            # fresh read, then the attach
            await self._sleep(REATTACH_SETTLE_S)                             # it repaints
            self._refuse_keys(target)                                        # every rule, again
        try:
            self._pty.feed_pty(data)                                         # the caller's keys, under the switch
        except PtyClosed as error:                                           # the attach ended meanwhile
            raise KeysRefused(Refusal.NOT_ATTACHED) from error               # never answered «typed»
        self._hub.drive(typed)                                               # the next `keys` attaches again

    def resize(self, page: int, cols: int, rows: int) -> None:
        """The size from a page's `resize` frame (`PaneSize.resize`): taken from the owner alone (from any page while
        none owns), told to a running child's pty and kept for the next one, every page then sent a `size` frame;
        refused otherwise (a zero-size container among them). Each frame is said in the log."""
        if self._size.resize(page, cols, rows, self._pty if self._pty is not None and self._alive else None):  # taken
            self._push()                                                     # the state says it too

    def report(self, page: int, kind: str, value: bool) -> None:
        """One of the three reports a page sends, by its `model.state.REPORT_*` name: `input` (the person pressed a
        key or a pointer button; `value` is whether the focus was in the terminal): the page becomes the owner
        and `hub.touch(value)`; `visible`: `on_visible` is told whether any page is; `on_screen`: kept for
        `KeysFacts.on_screen`. After a `visible` or an `on_screen` report the `on_look` listeners are told. A report
        changes nothing else and never reaches the pty."""
        if not self._pages.has(page):                                        # a socket already gone
            return                                                           # nothing to change
        if kind == REPORT_INPUT:                                             # the person pressed something here
            self._pages.take_owner(page)                                     # this page now owns the size
            self._hub.touch(bool(value))                                     # the quiet period restarts
            if self._on_input is not None:                                   # wired by the launcher
                self._on_input(bool(value))                                  # a return to the pane, maybe
        elif kind == REPORT_VISIBLE:                                         # its window shown or hidden
            self._pages.set_visible(page, bool(value))                       # kept
            self._tell_visible()                                             # the poll's speed
            self._tell_look()                                                # a look may begin or end
        elif kind == REPORT_ON_SCREEN:                                       # its terminal laid out in sight
            self._pages.set_on_screen(page, bool(value))                     # for `keys`
            self._tell_look()                                                # a look may begin or end

    def acknowledge(self, page: int, n: int) -> None:
        """A page cleared its widget for the pty numbered `n` (its `{type: ack, n}` frame): from now on its bytes
        are for that pty. An old number changes nothing that matters: the page writes only when its
        number is the current one."""
        self._pages.acknowledge(page, n)                                     # kept for `send_input`

    async def selected_row(self, row: Row | None) -> None:
        """Called after every poll with the selected row as listed, or None (none selected, not listed, or the list
        could not be read); the launcher wires `Sessions.on_selected`. The attach rule runs again, rest and fresh
        read included, when `terminal_view.follows` says so (the row's process changed, or nothing was seen of it
        yet; never over a launch, its live attach or a live view over it). A selection the poll did not list, while
        the pane was given no row, is said in the pane's card: the list unread, or the row gone (`not_read`,
        `not_listed`)."""
        seen, self._seen = self._seen, None if row is None else (row.key, row.pid)  # this poll's
        self._listed = row                                                   # for the next page, after a launch
        if row is None:                                                      # nothing listed for the selection
            return self._unlisted()                                          # said, when the pane has no row
        if follows(self._kind, self._alive, self._row, self._pane_row, seen, row):  # changed, or never given
            await self.attach(row, explicit=False)                           # the rule again: never a restart

    def note(self, text: str | None) -> None:
        """Say something in the pane beside what the pty shows (`not started`, `several new sessions`)."""
        self._note = text                                                    # replaced whole
        self._push()                                                         # drawn by every page

    def retell(self) -> bool:
        """Tell the live attach its size again (a session attached in another terminal too is drawn for whichever
        client told its size last): the pty resized to one row fewer, then, `RETELL_GAP_S` later and only if it is
        still the same pty, to the size the pages hold then. Nothing is typed. False with no live attach."""
        pty = self._pty                                                      # the pty told now
        if pty is None or not self._alive or self._kind is not PtyKind.ATTACH:  # no live attach
            return False                                                     # nothing to tell
        cols, rows = self._pages.size                                        # the size the pages hold
        self._size.tell(pty, cols, rows - 1 if rows > 1 else rows + 1)       # a size it did not have
        self._clock.call_later(RETELL_GAP_S, lambda: self._pty is pty and self._alive and self._size.tell(pty, *self._pages.size))
        return True                                                          # told

    def put_card(self, card: CardState) -> None:
        """Show `card` (`model.pane.card`) where the pane shows no pty and speaks of no row (a launch not started)."""
        self._show(None, card=card)                                          # the card replaces any note

    def use_cards(self, given: Callable[..., CardState]) -> None:
        """Ask `given` (as `pane.card`) for the cards of nothing selected and of a selection not listed."""
        self._cards = given                                                  # from the next card on

    def on_look(self, listener: Callable[[], None]) -> None:
        """Be told, with no argument, after each `visible` or `on_screen` report of a page and after each push of the
        pane: what a look reads (the pane as pushed, `on_screen`) may have changed (the launcher's «ready» marks)."""
        self._looks.append(listener)                                         # called in order

    def on_view_ended(self, listener: Callable[[PtyKind], None]) -> None:
        """Be told the kind of a view whose program ended by itself (the login: `Readiness.view_ended`)."""
        self._view_ends.append(listener)                                     # called in order
    # ---- inside ---------------------------------------------------------------------------------------------------
    def _refuse_keys(self, target: str) -> None:
        """Raise `KeysRefused` with the first rule of `model.driving.keys_allowed` that refuses `target` now."""
        view = self._hub.view                                                # what the pane shows
        facts = KeysFacts(target=target, selected=view.selected, attached=self._row.key if self._row else None,
                          pty=self._kind if self._pty is not None and self._alive else None,  # a live child only
                          tab=view.tab, subagent=view.subagent,              # the tab and the strip shown
                          on_screen=self._pages.on_screen())                 # gathered here
        quiet = self._settings.get().quiet_seconds                           # the person comes first
        refusal = keys_allowed(self._hub.driving, facts, self._clock.monotonic(), quiet)  # the whole rule
        if refusal is not None:                                              # refused
            raise KeysRefused(refusal)                                       # nothing written

    async def _reattach_for_keys(self, target: str) -> None:
        """Redo the attach for `keys`: the list read now (outside the lock); a session that does not run, or a pane
        that moved meanwhile, refuses; otherwise the listed row is attached."""
        fresh, _note = await fresh_or_card(self._cli, self._env, self._row)  # its process and folder, now
        if fresh is None:                                                    # not running now, or unknown
            raise KeysRefused(Refusal.NOT_ATTACHED)                          # never restarted by a caller
        async with self._lock:                                               # one close-and-open at a time
            if self._row is None or self._row.key != target or self._hub.view.selected != target:  # moved meanwhile
                raise KeysRefused(Refusal.NOT_ATTACHED)                      # not this pane any more
            await self._close()                                              # the old attach client
            await self._open_attach(fresh)                                   # the same session, as listed

    async def _take(self, row: Row | None, explicit: bool) -> int | None:
        """The pane is given `row` (under the lock): the pty closes, and the rule's first checks run. The generation
        to attach in, or None when the pane only speaks (nothing selected, interactive, not running and not
        explicit) or waits for a page."""
        await self._close()                                                  # at once, whatever comes next
        self._wanted, self._pane_row = None, row                             # this selection replaces any
        self._seen = None if row is None else (row.key, row.pid)             # the process it was given with
        if row is None:                                                      # nothing selected
            return self._show(None, card=self._cards(pane.NONE))             # said: a verdict's words, or `none`
        if row.recorded:                                                     # drawn from the record
            return self._show(row.key, card=pane.card(pane.ASLEEP))          # never attached: the wake resumes it
        if row.kind != "background" or not row.id:                           # interactive: read-only
            return self._show(row.key, card=pane.elsewhere(row.session_id))  # never attached; its control, if any
        if row.pid is None and not explicit:                                 # not running: passing over it
            return self._show(row.key, card=pane.card(pane.ASLEEP))          # never attached (it would restart)
        self._show(row.key, card=pane.card(pane.ATTACHING))                  # said until it is attached
        if not self._pages.count:                                            # no page shows a pty
            self._wanted = row                                               # the first page attaches it
            return None                                                      # nothing opened yet
        return self._gen                                                     # this selection's generation

    async def _after_rest(self, row: Row, gen: int, wake: bool = False) -> None:
        """The selection rested (or, with `wake`, a click asked): read the list again, outside the lock,
        and attach only if it still shows the row's process (with `wake`, only if it still lists the row) and
        nothing moved meanwhile."""
        if gen != self._gen:                                                 # moved on already
            return                                                           # nothing
        fresh, card = await (listed_or_card if wake else fresh_or_card)(self._cli, self._env, row)  # the list, now
        async with self._lock:                                               # one close-and-open at a time
            if gen != self._gen or self._pty is not None or self._hub.view.selected != row.key:  # moved meanwhile
                return                                                       # the newer selection decides
            self._rest = None                                                # nothing pending now
            if fresh is None:                                                # not running now, or unknown
                return self._show(row.key, card=card)                        # never attached on a guess
            await self._open_attach(fresh)                                   # its cwd as listed now

    async def _open_attach(self, row: Row) -> None:
        """Open `claude attach <id>` in the row's folder; the pty has taken no input yet. «Attaching…» stays over it
        until its first bytes, or `pane.LOADER_MAX_S` on the clock (`_loaded`)."""
        try:
            await self._open(self._cli.attach_argv(row.id, row.cwd), PtyKind.ATTACH, row)  # in its own folder
        except (OSError, ValueError):                                        # the folder is gone, no `claude`
            return self._show(row.key, card=pane.card(pane.FAILED))          # in the app's words
        self._hub.drive(attached)                                            # clean: no input since this attach
        self._session, self._card = row.key, pane.card(pane.ATTACHING)       # attached, the loader over it; a note stays
        self._push()                                                         # drawn by every page
        gen = self._gen                                                      # this attach's pty
        self._clock.call_later(pane.LOADER_MAX_S, lambda: self._loaded(gen, False, pane.LOADER_MAX_S))  # silent so long

    async def _open(self, line: CommandLine, kind: PtyKind, row: Row | None) -> None:
        """Make, wire and open one pty for `line`; every page is told to clear its widget and acknowledge it, with a
        number no reset carried before (the generation moves at an open too: a page that acknowledged the close's
        reset may not write to this pty)."""
        self._gen += 1                                                       # this open's own number
        pty, gen = self._new_pty(), self._gen                                # this pty's generation
        pty.on_output(lambda data: self._output(gen, data))                  # its bytes, while it is current
        pty.on_exit(lambda code: self._exited(gen, code))                    # its end, while it is current
        self._pages.reset(gen)                                               # numbered: clears the old screen
        self._pty, self._kind, self._row, self._alive, self._code = pty, kind, row, True, None  # current now
        try:
            await pty.open(line.argv, line.cwd, self._env.pty_environment(), *self._pages.size)  # no shell
        except BaseException:                                                # it did not start
            self._pty, self._kind, self._row, self._alive = None, None, None, False  # nothing runs
            raise                                                            # the caller says why
        cols, rows = self._size.opened()                                     # what it was given, kept as its size
        self._log.event("pty.open", argv=list(line.redacted()), cwd=line.cwd, cols=cols, rows=rows)

    async def _close(self) -> None:
        """Close the pty and cancel a pending rest; older output, exits, rests and reads are dropped from now on.
        A closed pty's screen is cleared from every page at once (a numbered `reset`).
        A launch's pty is hung up only (never signalled); an attach's is hung up, then signalled while it lives."""
        self._gen += 1                                                       # everything older is stale
        if self._rest is not None:                                           # an attach waiting for its rest
            self._rest.cancel()                                              # withdrawn
            self._rest = None                                                # nothing pending
        pty, kind = self._pty, self._kind                                    # what runs
        self._pty, self._kind, self._row, self._alive = None, None, None, False  # nothing runs
        if pty is None:                                                      # nothing was open
            return                                                           # done
        self._pages.reset(self._gen)                                         # its screen goes: no pty takes this number
        code = await (pty.hang_up() if kind is PtyKind.LAUNCH else pty.close())  # a launch is never signalled
        self._log.event("pty.close", code=code)                              # how it ended
        if self._launched is not None and not self._launched.done():         # a launch closed before its end
            self._launched.set_result(code)                                  # its start reads it

    async def _close_for_no_page(self) -> None:
        """The last page closed: close the pty, unless a page joined meanwhile (it asked for the attach itself). The
        pane keeps words: the rule's for the row the next page attaches, or why the selection has none."""
        async with self._lock:                                               # one close-and-open at a time
            if self._pages.count:                                            # a page is back (a reload)
                return                                                       # its attach closes the pty
            await self._close()                                              # the session keeps running
            if self._wanted is not None or self._hub.view.selected is None:  # a row for the next page, or none selected
                await self._take(self._wanted, explicit=False)               # the rule's words; kept for the next page
            else:                                                            # selected, and not in the last list read
                self._unlisted()                                             # said

    def _unlisted(self) -> None:
        """The selection is not in the last list read, and the pane was given no row and shows no pty (a start whose
        first read failed or whose row is gone, a launch closed with the last page): the pane says which."""
        key = self._hub.view.selected                                        # the row selected
        if key is None or self._pane_row is not None or self._pty is not None:  # none, or the pane shows its own
            return                                                           # nothing to add
        unread = self._hub.state().get("rows_problem") is not None           # the last read failed or misshaped
        self._show(key, card=self._cards(pane.NOT_READ if unread else pane.NOT_LISTED, key=key))  # never «not listed» unread

    def _output(self, gen: int, data: bytes) -> None:
        """Bytes of the pty of generation `gen`: to every page, unless a newer pty replaced it."""
        if gen == self._gen:                                                 # the current pty
            self._pages.output(data)                                         # every page draws them
            self._loaded(gen, True)                                          # its first bytes end the loader

    def _loaded(self, gen: int, given: bool, waited_s: float = 0.0) -> None:
        """The loader's one hook: for the current pty, the card `model.pane.after_attach` keeps, pushed
        only when it changed; nothing else changes (a note put meanwhile stays). An older pty's call changes nothing."""
        card = pane.after_attach(self._card, given, waited_s) if gen == self._gen else self._card  # the rule
        if card is not self._card:                                           # the loader went
            self._card = card                                                # the widget is shown
            self._push()                                                     # drawn by every page

    def _exited(self, gen: int, code: int | None) -> None:
        """The child of generation `gen` ended: said in the pane, or handed to the launch waiting for it; a view's end
        gives the pane back (`ViewEnds.ended`)."""
        if gen != self._gen:                                                 # an older pty
            return                                                           # nothing to say
        self._alive, self._code = False, code                                # ended
        self._log.event("pty.exit", code=code)                               # how
        if self._kind == PtyKind.LAUNCH:                                     # a person's start
            if self._launched is not None and not self._launched.done():     # someone waits for it
                self._launched.set_result(code)                              # the start goes on
            return self._push()                                              # the output stays on screen
        if is_view(self._kind):                                              # the person left a view
            self._ends.ended(gen, self._row, lambda: self._gen)              # given back at the next turn
            for told in list(self._view_ends):                               # in order
                told(self._kind)                                             # which view it was
            return self._push()                                              # ended
        self._show(self._session, NOTE_ENDED)                                # the attach ended

    def _tell_visible(self) -> None:
        """Tell the poll whether any page's window is visible."""
        if self._on_visible is not None:                                     # wired by the launcher
            self._on_visible(self._pages.any_visible())                      # no page: hidden

    def _show(self, session: str | None, note: str | None = None, card: CardState | None = None) -> None:
        """The pane speaks of `session`, saying `note` beside a pty, or `card` where it shows none; pushed."""
        self._session, self._note, self._card = session, note, card          # what the pane says
        self._push()                                                         # drawn by every page

    def _tell_look(self) -> None:
        """Tell every `on_look` listener that what a look reads may have changed."""
        for told in list(self._looks):                                       # in order
            told()                                                           # it reads what it needs

    def _push(self) -> None:
        """Put the `terminal` part of the tree; then the `on_look` listeners are told."""
        kind = self._kind.value if self._kind is not None and self._pty is not None else None  # what runs
        cols, rows = self._pages.size                                        # the pty's size
        self._hub.put("terminal", TerminalState(kind=kind, session=self._session, alive=self._alive,
                                                exit_code=self._code, cols=cols, rows=rows, note=self._note,
                                                card=self._card, note_click=NOTE_CLICKS.get(self._note)))
        self._tell_look()                                                    # the pane may be a live attach now

    async def _sleep(self, seconds: float) -> None:
        """Wait on the clock (a test advances it)."""
        done = asyncio.get_running_loop().create_future()                    # resolved by the timer
        self._clock.call_later(seconds, lambda: done.done() or done.set_result(None))  # once
        await done                                                           # until then
