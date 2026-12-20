"""Which Claude Code this app was built for, and what the window says when the one it finds is not that (the
first-run words). Pure: `usecases/readiness` reads the facts through `adapters/claude_cli`
(`version`, `login`), this module judges them, and every word a person reads of them lives here and nowhere else.

Three verdicts, in this order: Claude Code absent (not installed, or not on the PATH this app sees), too old (older
than `FLOOR`), not logged in (`claude auth status` says so beyond doubt). What cannot be judged is no verdict: the
window says nothing rather than something false. A version line of another shape and a version newer than
`TESTED_UP_TO` are no verdict either; the use case says each once in the log at start. Each verdict has one line for
the bar and a card (a title, lines whose last is the command to run), each with the one thing to do, quoted from
Claude Code's own documentation (the probe of 2026-11-29).
"""
from __future__ import annotations

import re                                                                    # the version line's shape
from dataclasses import dataclass                                            # a verdict

Version = tuple[int, int, int]                                               # major, minor, patch
FLOOR: Version = (2, 1, 317)                                                 # the oldest supported (probed): every
# command the app runs, as it uses it. The session commands alone need 2.1.257 (changelog: «Changed `claude --resume
# <session-id> --bg` to continue that session under its own ID»; `--all` with `id` and `state` 2.1.169, `fable` 2.1.170);
# 2.1.317 because the app now runs `claude auth status` at each start (changelog 2.1.317: «Fixed `claude auth status`
# exiting before a slow token refresh was saved, which could sign you out on the next run»)
TESTED_UP_TO: Version = (2, 1, 332)                                          # the version this app was built and checked on
READ_EVERY_S = 30.0                                                          # at most one read in this span; while a
                                                                             # verdict stands, one read each span
ABSENT, TOO_OLD, NOT_LOGGED_IN = "claude-absent", "claude-too-old", "claude-not-logged-in"  # the three kinds
INSTALL = "curl -fsSL https://claude.ai/install.sh | bash"                   # https://code.claude.com/docs/en/setup,
                                                                             # «Native Install (Recommended)», Linux
UPDATE = "claude update"                                                     # cli-reference: «Update to latest version»
LOG_IN = "claude auth login"                                                 # `claude auth --help`: «Sign in to your
                                                                             # Anthropic account»
RUN = "run this in a terminal:"                                              # what comes before a command
_SHAPE = re.compile(r"(\d+)\.(\d+)\.(\d+)(?=\s|$)")                          # `2.1.332 (Claude Code)`, at the start


@dataclass(frozen=True)
class Verdict:
    """What the window says of the Claude Code it found: `kind` (one of the three), `line` (one line, for the bar),
    `title` and `lines` (the pane's card while no session is shown; the last line is the command)."""
    kind: str                                                                # `claude-absent`, `-too-old`, `-not-logged-in`
    line: str                                                                # the bar's line, the command included
    title: str                                                               # the card's title
    lines: tuple[str, ...]                                                   # the card's lines, the command last


def parse_version(text: str) -> Version | None:
    """The version `claude --version` printed (`2.1.332 (Claude Code)` → (2, 1, 332)); None for a line of another
    shape: no version is guessed from it."""
    found = _SHAPE.match(text)                                               # three numbers at the line's start
    return None if found is None else (int(found[1]), int(found[2]), int(found[3]))  # as a tuple


def shown(version: Version) -> str:
    """A version as Claude Code writes it: `2.1.332`."""
    return ".".join(str(part) for part in version)                           # dotted


def beyond_tested(version: Version | None) -> bool:
    """True for a version newer than `TESTED_UP_TO`: one log line at start, nothing in the window."""
    return version is not None and version > TESTED_UP_TO                    # an unreadable line is not «newer»


def verdict(found: bool, version: Version | None, logged_in: bool | None) -> Verdict | None:
    """The verdict on what was read, or None. Not `found` → absent, whatever else; found and older than `FLOOR` → too
    old, whatever `logged_in`; found, its version fine, newer or unreadable, and `logged_in` False → not logged in;
    `logged_in` None (unknown) or True → None."""
    if not found:                                                            # no `claude` this app can run
        return _absent()                                                     # the first thing to do
    if version is not None and version < FLOOR:                              # too old for the app's commands
        return _too_old(version)                                             # whatever the sign-in says
    if logged_in is False:                                                   # signed out, beyond doubt
        return _not_logged_in()                                              # the one command that logs in
    return None                                                              # fine, or not known: nothing said


def _absent() -> Verdict:
    """Claude Code was not found: not installed, or not on the PATH this app sees (127 or 126)."""
    return Verdict(kind=ABSENT,
                   line=f"Claude Code is not installed, or not on the PATH this app sees · to install it: {INSTALL}",
                   title="Claude Code was not found",
                   lines=("It is not installed, or it is not on the PATH this app sees.", f"To install it, {RUN}",
                          INSTALL))


def _too_old(version: Version) -> Verdict:
    """Claude Code `version` is older than `FLOOR`: both versions, and both ways to update (`claude --help`:
    «package-manager installs update through the package manager»)."""
    found, floor = shown(version), shown(FLOOR)                              # as Claude Code writes them
    said = f"Claude Code {found} is older than {floor}, the oldest this app supports"  # the bar's line, then the way
    return Verdict(kind=TOO_OLD, line=f"{said} · to update it: {UPDATE}", title="Claude Code is too old",
                   lines=(f"Claude Code {found} was found; this app needs {floor} or newer.",
                          f"Installed with a package manager? Update it there. Otherwise {RUN}", UPDATE))


def _not_logged_in() -> Verdict:
    """No account is logged in to the Claude Code this app runs."""
    return Verdict(kind=NOT_LOGGED_IN,
                   line=f"Claude Code is not logged in · to log in: Sign in… in the account's menu, or {LOG_IN}",
                   title="Claude Code is not logged in",
                   lines=("No account is logged in to Claude Code here.",
                          f"To log in, press Sign in… in the account's menu (the person icon, top right), or {RUN}", LOG_IN))
