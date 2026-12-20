"""Who may act now: the quiet period, the keys switch, the target of `keys`. Pure.

Split from `model/view`: a second job, tested alone. Every instant is a number the caller reads
from `adapters.clock`: `now` is monotonic seconds; `wall` is the wall clock, kept only to show when the switch ends.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # the state and its transitions
from enum import Enum                                                        # the pty's kind, the refusals

from ade.model.view import Tab                                               # `keys` needs the Session tab


class PtyKind(str, Enum):
    """What the pane's pty runs."""
    ATTACH = "attach"                                                        # `claude attach <id>`: takes outside keys
    LAUNCH = "launch"                                                        # a person's start: never takes them
    AGENTS = "agents"                                                        # Claude Code's agent view: never takes them
    LOGIN = "login"                                                          # Claude Code's own login: never takes them


VIEWS = frozenset({PtyKind.AGENTS, PtyKind.LOGIN})                           # the kinds that run a view over the selection


def is_view(kind: "PtyKind | None") -> bool:
    """Whether a pty of `kind` runs one of Claude Code's own screens over the selection (the agent view, the login)
    rather than a session: the list draws no row selected, the poll leaves it open over its row, its end gives the
    pane back (`usecases/terminal_view`). None is no pty."""
    return kind in VIEWS                                                     # one of the two


class Refusal(str, Enum):
    """Why `keys` is refused; the value is the reason the caller reads."""
    SWITCH_OFF = "the keys switch is off"                                    # off at every start
    QUIET = "the person is typing: inside the quiet period"                  # the person comes first
    NOT_SELECTED = "that session is not the selected one"                    # the command names its session
    NOT_ATTACHED = "the terminal is not attached to that session"            # between a selection and its attach
    LAUNCH = "the pane shows a launch, not a session"                        # a launch pty takes no outside keys
    DIFF_TAB = "the Diff tab is shown"                                       # not the Session tab
    SHELL_TAB = "the Shell tab is shown"                                     # a shell in the terminal's place
    SUBAGENT = "a subagent is shown"                                         # not `main`
    OFF_SCREEN = "no open page shows the terminal"                           # a panel over it, hidden, or no page


@dataclass(frozen=True)
class Outside:
    """The last outside command, shown with its caller until the person's next input."""
    command: str                                                             # the command's name
    caller: str                                                              # a row's name, or «a script»
    at: float                                                                # wall-clock seconds, for the notice


@dataclass(frozen=True)
class Driving:
    """The default is a fresh start: nobody pressed anything, the switch is off, nothing came from outside."""
    last_input: float | None = None                                          # monotonic instant of the person's last press
    keys_until: float | None = None                                          # monotonic instant the switch ends; None: off
    keys_until_wall: float | None = None                                     # the same end on the wall clock, to show
    outside: Outside | None = None                                           # the notice
    input_since_attach: bool = False                                         # the pty took input since its attach


@dataclass(frozen=True)
class KeysFacts:
    """What `keys_allowed` weighs besides `Driving`; gathered by `usecases.terminal.Terminal.agent_keys`."""
    target: str                                                              # the row key the command names
    selected: str | None                                                     # the view's selected row
    attached: str | None                                                     # the row the pty was attached to
    pty: PtyKind | None                                                      # None: no pty yet
    tab: Tab                                                                 # the centre's tab
    subagent: str | None                                                     # None is `main`
    on_screen: bool                                                          # a visible page reports its terminal on screen


def touch(driving: Driving, now: float, in_terminal: bool) -> Driving:
    """The person pressed a key or a pointer button: the quiet period restarts, the outside notice goes,
    and with the focus in the terminal the pty counts as having taken input. A press outside the terminal leaves
    that flag as it was."""
    return replace(driving, last_input=now, outside=None,                    # the person comes first
                   input_since_attach=driving.input_since_attach or in_terminal)  # set, never cleared, here


def in_quiet_period(driving: Driving, now: float, quiet_s: float) -> bool:
    """True while the person's last press is less than `quiet_s` seconds old: at exactly `quiet_s` it is over.
    Nobody has pressed anything since the start: never quiet."""
    return driving.last_input is not None and now - driving.last_input < quiet_s  # strictly less


def switch_keys(driving: Driving, on: bool, now: float, wall: float, duration_s: float) -> Driving:
    """Switch outside keys on until `now + duration_s`, or off. Called for a person's command, when the time is
    up, and when the last page closes; the switch is never stored. On for no time at all is off."""
    if not on or duration_s <= 0:                                            # off, or a switch that ends at once
        return replace(driving, keys_until=None, keys_until_wall=None)       # off
    return replace(driving, keys_until=now + duration_s, keys_until_wall=wall + duration_s)  # both clocks


def keys_on(driving: Driving, now: float) -> bool:
    """True while the switch is on and its end has not passed: at exactly its end it is off."""
    return driving.keys_until is not None and now < driving.keys_until      # ends at that time


def keys_allowed(driving: Driving, facts: KeysFacts, now: float, quiet_s: float) -> Refusal | None:
    """The whole rule for `keys`: None when the keys may be written, else the first refusal that
    applies, in the order of `Refusal`.

    One reason per failing fact, checked in this fixed order: `SWITCH_OFF` (the switch is off or its time is up);
    `QUIET` (the person pressed something less than `quiet_s` ago); `NOT_SELECTED` (the named row is not the
    selected one); `NOT_ATTACHED` (no pty yet, or an attach to another row); `LAUNCH` (the pty is a launch,
    whatever row it names); `DIFF_TAB` and `SHELL_TAB` (that tab shown, not the Session tab); `SUBAGENT` (a subagent
    shown, not `main`); `OFF_SCREEN` (no visible page reports its terminal on screen: hidden, covered by a panel, or
    no page)."""
    checks = (                                                               # (refused when true, the reason)
        (not keys_on(driving, now), Refusal.SWITCH_OFF),                     # off until a person switches it on
        (in_quiet_period(driving, now, quiet_s), Refusal.QUIET),             # the person comes first
        (facts.target != facts.selected, Refusal.NOT_SELECTED),              # meant for another session
        (facts.pty is None or (facts.pty == PtyKind.ATTACH and facts.attached != facts.target),
         Refusal.NOT_ATTACHED),                                              # no pty, or one on another row
        (facts.pty is not None and facts.pty != PtyKind.ATTACH, Refusal.LAUNCH),  # a launch takes no outside keys
        (facts.tab == Tab.DIFF, Refusal.DIFF_TAB),                           # the terminal is not the tab shown:
        (facts.tab == Tab.SHELL, Refusal.SHELL_TAB),                         # the diff, or a shell, in its place
        (facts.subagent is not None, Refusal.SUBAGENT),                      # a transcript over the terminal
        (not facts.on_screen, Refusal.OFF_SCREEN),                           # nobody would see what is typed
    )
    return next((reason for refused, reason in checks if refused), None)     # the first that applies, else None


def needs_reattach(driving: Driving) -> bool:
    """True when the pty took any input since its attach: the pane may show something else, so the attach is
    redone before outside keys."""
    return driving.input_since_attach                                        # a person's or a caller's


def record_outside(driving: Driving, command: str, caller: str, wall: float) -> Driving:
    """Keep the last outside command and its caller for the window's notice."""
    return replace(driving, outside=Outside(command, caller, wall))          # shown until the person's next press


def attached(driving: Driving) -> Driving:
    """A fresh attach: the pty has taken no input yet."""
    return replace(driving, input_since_attach=False)                        # clean


def typed(driving: Driving) -> Driving:
    """A caller's keys reached the pty: it has taken input, exactly as after a person's."""
    return replace(driving, input_since_attach=True)                         # the next `keys` attaches again
