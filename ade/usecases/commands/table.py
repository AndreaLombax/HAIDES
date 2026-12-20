"""The command table: name → handler, kind, caller record.

Every action that changes the shared view, a setting, a file of the app or a session is a named command here.
The page and the control endpoint both end in `Table.call`, so the two cannot drift; what differs
between them is decided here, from the caller record and the command's kind.
"""
from __future__ import annotations

from dataclasses import dataclass, field                                     # the caller, the handlers' collaborators
from enum import Enum                                                        # the two ways in
from typing import Awaitable, Callable, Mapping, Sequence                    # a handler; the rows a command names

from ade.adapters.browser import Browser                                     # an artifact's or an address's window
from ade.adapters.claude_cli import ClaudeCli                                # `logs`
from ade.adapters.default_app import DefaultApp                             # a file opened by the desktop
from ade.adapters.file_manager import FileManager                           # a path shown in its folder
from ade.adapters.clock import Clock                                         # the quiet period
from ade.adapters.log import Log                                             # each outside command
from ade.adapters.product_files import ProductFiles                         # `about`: the product's own files
from ade.model.command import (Answer, ArgError, Kind, Spec, SpecInfo, check_args, ok, refused,  # the entry
                               spec_info)                                    # and the answer
from ade.model.driving import Refusal, in_quiet_period, record_outside       # the quiet period; the notice
from ade.model.session import Row, SessionNameError, actions_for, find_row   # the row a command names
from ade.model.trust import NotTrusted                                       # a refusal that carries an offer
from ade.usecases.account import Account                                     # the account's menu in the top bar
from ade.usecases.changes import Changes                                     # diff
from ade.usecases.folders import FolderPicker                                # the system's folder dialog
from ade.usecases.lifecycle import Lifecycle                                 # start, stop, restart, delete
from ade.usecases.sessions import Sessions                                   # the rows a command names
from ade.usecases.shell import Shells                                        # the person's own shells
from ade.usecases.shell_tab import TabShells                                 # the Shell tab's shells
from ade.usecases.settings import SettingsService                            # settings and palettes
from ade.usecases.terminal import Terminal                                   # attach, keys
from ade.usecases.transcripts import Transcripts                             # artifacts, subagents
from ade.usecases.tree import Tree                                           # listings, a file's text
from ade.usecases.view import ViewHub                                        # the view, who is driving
from ade.usecases.wake import Wake                                           # a session of another terminal, here
from ade.usecases.worktree import Worktrees                                  # the worktree switch


class Via(str, Enum):
    """The two ways in."""
    PAGE = "page"                                                            # a person in the window
    CONTROL = "control"                                                      # an outside caller, through the control endpoint


@dataclass(frozen=True)
class Caller:
    """Who calls: recorded with every outside command and shown in the window."""
    via: Via                                                                 # which way in
    session_id: str | None = None                                            # the calling session, when the tool passed it
    label: str = "the person"                                                # a row's name, or «a script»


PAGE_CALLER = Caller(Via.PAGE)                                               # the caller of every command a page sends
Handler = Callable[[Mapping[str, object], Caller], Awaitable[object]]        # checked arguments, the caller → the result


@dataclass
class Deps:
    """What the six families' handlers work with; built once by the launcher."""
    hub: ViewHub                                                             # the view and who is driving
    sessions: Sessions                                                       # the rows
    lifecycle: Lifecycle                                                     # acting on sessions
    terminal: Terminal                                                       # the pane
    transcripts: Transcripts                                                 # artifacts, subagents
    changes: Changes                                                         # diff
    tree: Tree                                                               # files
    settings: SettingsService                                                # settings
    cli: ClaudeCli                                                           # recent output
    browser: Browser                                                         # links
    file_manager: FileManager                                                # a link shown in its folder
    clock: Clock                                                             # instants
    log: Log                                                                 # events
    open_window: Callable[[], None]                                          # mint a one-time code and open a window (the launcher's)
    dialog: FolderPicker | None = None                                       # the folder dialog; None: none here
    wake: Wake | None = None                                                 # a bring here; None: none here
    worktrees: Worktrees | None = None                                       # the worktree switch; None: none
    shells: Shells | None = None                                             # the shell's drawer; None: none
    tab_shells: TabShells | None = None                                      # the Shell tab's; None: none
    account: Account | None = None                                           # the account row; None: none
    product: ProductFiles = field(default_factory=ProductFiles)              # the product's files, read at each `about`
    default_app: DefaultApp | None = None                                    # a file's default program; None: none


def unbuilt(family: str, name: str, stage: str) -> Handler:
    """The handler of a command not built yet: it raises `NotImplementedError` naming its build label, which
    `Table.call` answers as `not built`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Not built yet."""
        raise NotImplementedError(f"stage {stage}: usecases.commands.{family}.{name}")  # the owner says when
    return handler                                                           # registered in the table as it is


class Table:
    """Name → (spec, handler). A name is entered once and never changed."""

    def __init__(self, hub: ViewHub, settings: SettingsService, clock: Clock, log: Log):
        """An empty table; the five families register themselves (`usecases.commands.register_all`)."""
        self._hub, self._settings, self._clock, self._log = hub, settings, clock, log  # for the checks by kind
        self._entries: dict[str, tuple[Spec, Handler]] = {}                  # the table itself

    def register(self, spec: Spec, handler: Handler) -> None:
        """Enter one command. A name entered twice is a mistake of the build, not of a caller."""
        if spec.name in self._entries:                                       # names are unique
            raise ValueError(f"command {spec.name!r} is registered twice")   # found at start, not at a call
        self._entries[spec.name] = (spec, handler)                           # entered

    def names(self) -> frozenset[str]:
        """Every command's name: what the key map is checked against (`model.keymap.validate`)."""
        return frozenset(self._entries)                                      # the names alone

    def listing(self) -> list[SpecInfo]:
        """Every command as JSON, by name: what `ade` prints and a managing session reads to learn the table."""
        return [spec_info(spec) for _name, (spec, _handler) in sorted(self._entries.items())]  # sorted by name

    async def call(self, name: str, args: Mapping[str, object], caller: Caller) -> Answer:
        """Run one command for one caller and answer `{ok, result}` or `{ok: false, error}`.

        The name is looked up and its handler run; before the handler, in this order:
        `model.command.check_args`; a `person` command refused to `Via.CONTROL`; for `Via.CONTROL`, a command that
        changes the view (`spec.changes_view`, or its `view_if` argument true) and any `keys` command refused
        while `model.driving.in_quiet_period`; and after it, for `Via.CONTROL`,
        `hub.drive(model.driving.record_outside)` and one log line (name, caller, kind, outcome). An exception of
        a handler becomes `{ok: false, error}` with its own text."""
        entry = self._entries.get(name)                                      # the command, if it exists
        if entry is None:                                                    # no such name
            if caller.via is Via.CONTROL:                                    # an outside call is logged all the same
                self._log.event("command", command=name[:64], caller=caller.label, command_kind="unknown",
                                outcome="refused")                           # the name, bounded; never the arguments
            return refused(f"unknown command: {name}")                       # said, with the name
        spec, handler = entry                                                # the command
        refusal = self._refusal(spec, args, caller)                          # the checks, in their order
        if isinstance(refusal, str):                                         # refused before the handler
            return self._after(spec, caller, refused(refusal), ran=False)    # nothing ran
        try:
            answer = ok(await handler(refusal, caller))                      # the checked arguments → the result
        except NotImplementedError as error:                                 # a use case not built yet
            answer = refused(f"not built: {name} ({str(error).split(':')[0]})")  # `not built: <name> (<label>)`
        except Exception as error:                                           # noqa: BLE001 — every failure is an answer
            answer = refused(str(error) or type(error).__name__)             # its own text
            if isinstance(error, NotTrusted):                                # a resume refused for its folder
                answer["trust"] = error.offer                                # the offer, apart from the words
            if not _domain(error):                                           # a bug, not a refusal
                self._log.event("command.error", command=name, caller=caller.label,
                                error=f"{type(error).__name__}: {error}")    # a trace, never the arguments
        return self._after(spec, caller, answer, ran=True)                   # recorded for an outside caller

    def _refusal(self, spec: Spec, args: Mapping[str, object], caller: Caller) -> dict[str, object] | str:
        """The checked arguments, or the reason the call is refused before its handler, in the order of
        the checks: the arguments; a person's command at the control endpoint; for an outside caller,
        a view-changing command or `keys` inside the quiet period."""
        try:
            checked = check_args(spec, args)                                 # names, types, choices
        except ArgError as error:                                            # missing, unknown, of the wrong type
            return str(error)                                                # named
        outside = caller.via is Via.CONTROL                                  # the control endpoint
        if outside and spec.kind is Kind.PERSON:                             # the switch, the bounding settings
            return f"{spec.name}: a person's command, refused at the control endpoint"  # a person's only
        changes_view = spec.changes_view or (spec.view_if is not None and checked.get(spec.view_if) is True)
        if outside and (changes_view or spec.kind is Kind.KEYS):             # could move what the person types into
            quiet = self._settings.get().quiet_seconds                       # a person's setting
            if in_quiet_period(self._hub.driving, self._clock.monotonic(), quiet):  # the person pressed something
                return Refusal.QUIET.value                                   # the person comes first
        return checked                                                       # the handler may run

    def _after(self, spec: Spec, caller: Caller, answer: Answer, ran: bool) -> Answer:
        """For an outside caller: the window's notice of a command that ran (`record_outside`), and one log line
        of every call with its name, caller, kind and outcome, never its arguments. The answer, unchanged."""
        if caller.via is not Via.CONTROL:                                    # the page's own commands
            return answer                                                    # nothing recorded
        if ran:                                                              # it reached its handler
            label, wall = caller.label, self._clock.now()                    # who, and when (shown)
            self._hub.drive(lambda d: record_outside(d, spec.name, label, wall))  # until the person's next press
        self._log.event("command", command=spec.name, caller=caller.label, command_kind=spec.kind.value,
                        outcome="ok" if answer.get("ok") else "refused")     # never the arguments
        return answer                                                        # as it was


def _domain(error: Exception) -> bool:
    """True for the errors a use case raises to refuse (a value, a refusal, a failed command, a missing file, a name
    that names nothing); anything else (`AttributeError`, `TypeError`, `KeyError`…) is a bug and is logged."""
    return isinstance(error, (ValueError, RuntimeError, OSError)) or type(error) is LookupError  # refusals


def named_row(rows: Sequence[Row], name: str) -> Row:
    """The row a command names (`model.session.find_row`), or a `LookupError` that lists the candidates."""
    try:
        return find_row(rows, name)                                          # id, unique prefix, exact name or key
    except SessionNameError as error:                                        # none, or several
        listed = f": candidates {', '.join(error.candidates)}" if error.candidates else ""  # an ambiguous name
        raise LookupError(f"{error}{listed}") from error                     # the message names them


def actionable(row: Row, action: str) -> Row:
    """`row`, when `action` applies to it (`model.session.actions_for`); else a `ValueError` that says why: an
    interactive session is read-only here, and a session whose process is not running cannot be stopped."""
    if action in actions_for(row):                                           # the actions that apply
        return row                                                           # go on
    why = "an interactive session is read-only here" if row.kind == "interactive" else "its process is not running"
    raise ValueError(f"{action} does not apply to {row.name or row.key}: {why}")  # refused, said why
