"""The only module that names the `claude` executable (guard): the list, the launch line, stop, delete,
restart, recent output, and the two lines it hands out for the pane: the attach line and the agent view's.

Every method returns or runs a command line WITH its working directory (`attach` and `respawn` from another
folder answer «not trusted»). A launch has no `--session-id` (`--bg` ignores it). A launch says the model
and the effort it was given (`--model`, `--effort`, each one of a closed list of `model.settings`), each only when
named: with none, Claude Code runs its own default (a session started with both runs with both,
measured on 2026-11-24). A resume writes neither: it continues a conversation as it was. No method here answers a
dialog or types anything.

Two bounded checks feed the first-run words, run with no pty in the folder given: `version` (`--version`'s
first line, as written) and `login` (`auth status --json`, reduced here to True, False or None: what it printed, an
account's address or an organisation's name among it, never leaves the method).

The account's menu takes two more: `auth_status` (the same `auth status --json`, one run shared with `login`,
its object returned whole to the caller and nowhere else: never logged, never kept here) and `login_argv` (the line
`claude auth login`, built for the pane's pty: the person answers its prompts; nothing is typed by the app). The
login file of Claude Code's config folder is never read here: both run with the environment every run has.

One read runs nothing: `installed_program`, the `claude` a run would start, found on the PATH every run gets, its
links followed (the session list compares it with the program each session's process runs).
"""
from __future__ import annotations

import asyncio                                                               # the installed program, read off the loop
import json                                                                  # the list; the inline settings
import os                                                                    # the PATH's folders, walked by hand
from dataclasses import dataclass                                            # a line, a result
from typing import Mapping                                                   # the inline settings

from ade.adapters import _process                                            # bounded runs, always reaped
from ade.adapters.env import Env                                             # the environment of every `claude` run
from ade.model.settings import EFFORTS, MODELS                               # a launch's two closed lists

EXECUTABLE = "claude"                                                        # found on the PATH, as a person would
LIST_ARGS = ("agents", "--json", "--all")                                    # every session, whoever started it
LIST_TIMEOUT_S, RUN_TIMEOUT_S = 30.0, 120.0                                  # bounds: a hang is an error, not a wait
VERSION_ARGS, LOGIN_ARGS = ("--version",), ("auth", "status", "--json")     # the two first-run checks
SWITCH_ARGS = ("auth", "login")                                              # the documented login, in a pty
CHECK_TIMEOUT_S = 10.0                                                       # each check's bound
SIGNED_OUT = {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"}  # `auth status`'s one signed-out
                                                                             # answer (exit 1; the probe of 2026-11-29)
PROMPT_MARK = "<prompt>"                                                     # what a logged line shows for the prompt
_OUTPUT_MAX_BYTES = 16 * 1024 * 1024                                          # what one run may print (`logs` is the big one)


@dataclass(frozen=True)
class CommandLine:
    """A command line and the folder it runs in: the two are never apart."""
    argv: tuple[str, ...]                                                    # the executable first; no shell
    cwd: str                                                                 # the working directory

    def redacted(self) -> tuple[str, ...]:
        """The line for the log: everything after a bare `--` (the first prompt) replaced by `PROMPT_MARK`."""
        if "--" not in self.argv:                                            # no prompt on this line
            return self.argv                                                 # as it is
        return self.argv[:self.argv.index("--") + 1] + (PROMPT_MARK,)        # up to the `--`, then the mark


@dataclass(frozen=True)
class CliResult:
    """How a `claude` command ended, as written."""
    line: CommandLine                                                        # what was run, and where
    code: int | None                                                         # its exit code; None when it timed out
    stdout: str                                                              # as printed
    stderr: str                                                              # as printed: shown as written, never rephrased


class CliError(RuntimeError):
    """A `claude` command that failed where an answer was needed; `result` holds what it printed."""

    def __init__(self, message: str, result: CliResult):
        """`message` is the error's own text; `result` the whole outcome."""
        super().__init__(message)                                            # the message
        self.result = result                                                 # the raw output, for the state's `rows_problem`


class ListShapeError(CliError):
    """The list did not print a JSON array: the raw output is shown, never a silent empty list."""


def _line(cwd: str, *args: str) -> CommandLine:
    """`claude <args…>` in `cwd`; a line with no folder is refused (never apart)."""
    if not cwd:                                                              # «the current folder» is no folder
        raise ValueError("a claude command line needs its working directory")  # refused: the message says why
    return CommandLine((EXECUTABLE, *args), cwd)                             # the executable first, no shell


def _session(session: str) -> str:
    """A session's id as one argument; an empty one, or one `claude` would read as a flag, is refused."""
    if not session or session.startswith("-") or "\0" in session:            # not an id
        raise ValueError(f"not a session id: {session!r}")                   # refused before anything runs
    return session                                                           # as given


def _named(label: str) -> str:
    """A label as one argument of `--name`; an empty one, one `claude` would read as a flag, or one with a
    NUL or a line break is refused (the model's bounds are stricter: `model.record.checked_label`)."""
    if not label or label.startswith("-") or any(c in label for c in "\0\n\r"):  # not a name
        raise ValueError(f"not a session name: {label!r}")                   # refused before anything runs
    return label                                                             # as given


def _chosen(name: str, value: object, values: tuple[str, ...]) -> str:
    """A launch's model or effort, one of `values`; anything else is refused naming it, before a line exists (a
    made-up value never reaches Claude Code from here)."""
    if value not in values:                                                  # not one of the closed list
        raise ValueError(f"the {name} must be one of {list(values)}, not {value!r}")  # named
    return value                                                             # as given


def _installed(environment: Mapping[str, str]) -> str | None:
    """The walk of `installed_program`, in a worker thread: the PATH of `environment` (`os.defpath` with none, as a
    run's own lookup), each absolute folder in order, the first `claude` there that is a file and may be executed,
    its links followed; None when none is."""
    for folder in environment.get("PATH", os.defpath).split(os.pathsep):     # in the order a run looks
        candidate = os.path.join(folder, EXECUTABLE)                         # `<folder>/claude`
        if os.path.isabs(folder) and os.path.isfile(candidate) and os.access(candidate, os.X_OK):  # what would run
            return os.path.realpath(candidate)                               # its links followed
    return None                                                              # none on the PATH


def _shown(line: CommandLine) -> str:
    """A line as a message names it: the words without the folder, the prompt redacted."""
    return "`" + " ".join(line.redacted()) + "`"                             # e.g. `claude agents --json --all`


def _failure(result: CliResult, timeout_s: float) -> str:
    """The message of a failed run: what ran, how it ended, and the first line of what it said."""
    if result.code is None:                                                  # killed at the deadline
        return f"{_shown(result.line)} did not answer within {timeout_s:g} s"  # a hang, stated
    said = (result.stderr.strip() or result.stdout.strip()).splitlines()[:1]  # its own words, first line
    return f"{_shown(result.line)} failed with exit code {result.code}" + (f": {said[0]}" if said else "")


class ClaudeCli:
    """Runs `claude`, with no pty; the `*_argv` methods only build a line for the pane's pty."""

    def __init__(self, env: Env):
        """Every run takes `env.pty_environment()`, so a session does not inherit the launcher's session variables."""
        self._env = env                                                      # read at each run

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """`claude agents --json --all`, run in `cwd`: the entries as Claude Code wrote them. Raises `CliError`
        when the command fails or times out and `ListShapeError` when its output is not a JSON array of objects."""
        result, raw = await self._execute(_line(cwd, *LIST_ARGS), LIST_TIMEOUT_S)  # bounded
        if result.code != 0:                                                 # failed or timed out: never an empty list
            raise CliError(_failure(result, LIST_TIMEOUT_S), result)         # the raw output travels with it
        try:
            entries = json.loads(raw.decode("utf-8"))                        # strict: no character is guessed
        except (UnicodeDecodeError, json.JSONDecodeError) as error:          # unreadable output
            raise ListShapeError(f"{_shown(result.line)} printed no JSON: {error}", result) from error
        if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):  # another shape
            raise ListShapeError(f"{_shown(result.line)} printed JSON that is not an array of objects", result)
        return entries                                                       # `[]` only when Claude Code printed `[]`

    def launch_argv(self, cwd: str, settings: Mapping[str, object], model: str | None, effort: str | None,
                    prompt: str | None = None) -> CommandLine:
        """`claude --bg [--model <m>] [--effort <e>] --settings <inline json> [-- <prompt>]` in `cwd`: each flag
        written only for a named value (one of `model.settings.MODELS` and `EFFORTS`, checked before a line is built:
        `ValueError` naming which), as `agents_argv` writes them; None is Claude Code's own default, no flag. `settings`
        is one of `model.settings.LAUNCH_SETTINGS`, written as compact JSON."""
        flags = () if model is None else ("--model", _chosen("model", model, MODELS))  # one of the four aliases
        flags += () if effort is None else ("--effort", _chosen("effort", effort, EFFORTS))  # one of the five levels
        inline = json.dumps(settings, separators=(",", ":"), default=dict)   # one argument, in the mapping's order
        prompt_part = ("--", prompt) if prompt else ()                       # after a bare `--`: never read as a flag
        return _line(cwd, "--bg", *flags, "--settings", inline, *prompt_part)  # no id

    def attach_argv(self, session: str, cwd: str) -> CommandLine:
        """`claude attach <id>` in the session's `cwd`."""
        return _line(cwd, "attach", _session(session))                       # run in the pane's pty

    def agents_argv(self, cwd: str, settings: Mapping[str, object], model: str | None = None,
                    effort: str | None = None) -> CommandLine:
        """`claude agents --settings <inline json> [--model <m>] [--effort <e>]` in `cwd`: Claude Code's agent view,
        the list of every background session it draws itself, run in the pane's pty. `settings` is one of
        `model.settings.LAUNCH_SETTINGS`, as a launch passes it; the model and the effort are the defaults of the
        sessions it dispatches, each written only when given and checked as a launch's (`ValueError` naming which).
        No prompt, no `--cwd` (it would show only the sessions started under one folder), no `--json`."""
        flags = () if model is None else ("--model", _chosen("model", model, MODELS))  # one of the four aliases
        flags += () if effort is None else ("--effort", _chosen("effort", effort, EFFORTS))  # one of the five levels
        inline = json.dumps(settings, separators=(",", ":"), default=dict)   # one argument, as a launch writes it
        return _line(cwd, "agents", "--settings", inline, *flags)            # run in the pane's pty

    async def run_launch(self, line: CommandLine) -> CliResult:
        """Run a line of `launch_argv` without a pty: an outside caller's start. The error text, «Workspace
        not trusted» included, comes back as written in the result."""
        if line.argv[:2] != (EXECUTABLE, "--bg"):                            # only a launch line runs here
            raise ValueError(f"not a launch line: {line.redacted()}")        # the prompt stays out of the message
        return (await self._execute(line, RUN_TIMEOUT_S))[0]                 # the line exactly as built

    async def resume(self, session_id: str, cwd: str, settings: Mapping[str, object],
                     name: str | None = None) -> CliResult:
        """`claude --resume <session-id> --bg [--name <label>] --settings <inline json>` in `cwd`, without a pty, bounded
        as `run_launch` (a session ended in another terminal continues here in the background under the
        same id); `settings` is one of `model.settings.LAUNCH_SETTINGS`. No model, no effort, no prompt: a bring
        continues a conversation as it was. `name`: the app's label of the conversation («`--name` on a
        resume names the entry that resume starts»), checked as an id is; None: no `--name`, today's line. Claude
        Code's words come back as written in the result."""
        line = self.resume_argv(session_id, cwd, settings, name)             # checked as built
        return (await self._execute(line, RUN_TIMEOUT_S))[0]                 # the line exactly as built

    def resume_argv(self, session_id: str, cwd: str, settings: Mapping[str, object],
                    name: str | None = None) -> CommandLine:
        """The line of `resume`, built and checked (the id, then the label); run by `resume` without a pty, or in the
        pane's pty as a person's start (the trust act: Claude Code's own trust dialog shows there)."""
        inline = json.dumps(settings, separators=(",", ":"), default=dict)   # one argument, as a launch writes it
        named = () if name is None else ("--name", _named(name))             # the label, checked first
        return _line(cwd, "--resume", _session(session_id), "--bg", *named, "--settings", inline)  # the id checked first

    async def stop(self, session: str, cwd: str) -> CliResult:
        """`claude stop <id>`, in the session's `cwd`."""
        return (await self._execute(_line(cwd, "stop", _session(session)), RUN_TIMEOUT_S))[0]

    async def remove(self, session: str, cwd: str) -> CliResult:
        """`claude rm <id>`, in the session's `cwd`. A refusal is a result, not an error: the caller reads the list
        again and shows the message as written. The override it may print is never run."""
        return (await self._execute(_line(cwd, "rm", _session(session)), RUN_TIMEOUT_S))[0]

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """`claude respawn <id>`, in the session's `cwd`."""
        return (await self._execute(_line(cwd, "respawn", _session(session)), RUN_TIMEOUT_S))[0]

    async def logs(self, session: str, cwd: str) -> CliResult:
        """`claude logs <id>`, in the session's `cwd`: its recent terminal output, for an outside caller."""
        return (await self._execute(_line(cwd, "logs", _session(session)), RUN_TIMEOUT_S))[0]

    async def version(self, cwd: str) -> str:
        """`claude --version` in `cwd`, no pty, bounded by `CHECK_TIMEOUT_S`: the first line it printed, as
        written (`2.1.332 (Claude Code)`). A `claude` that cannot start raises `CliError` with 127 (none on the PATH)
        or 126 (it cannot be executed), as every run here does; a run that ends non-zero or times out raises
        `CliError` with its own code (None for a timeout). The caller reads 127 and 126 as «absent»."""
        result, _raw = await self._execute(_line(cwd, *VERSION_ARGS), CHECK_TIMEOUT_S)  # bounded
        if result.code != 0:                                                 # failed or timed out: never a line
            raise CliError(_failure(result, CHECK_TIMEOUT_S), result)        # with what it printed
        return (result.stdout.splitlines() or [""])[0]                       # the first line, as written

    async def login(self, cwd: str) -> bool | None:
        """`claude auth status --json` in `cwd`, no pty, bounded by `CHECK_TIMEOUT_S`, reduced to whether an
        account is signed in: True for exit 0 with `loggedIn` true; False for exit 1 with exactly `SIGNED_OUT`'s fields
        and no `apiKeySource` (nothing names another way to sign in: an API key, a key helper, a cloud provider);
        None for anything else (another code, a timeout, a `claude` that cannot start, output that is not that JSON).
        Exit 1 is the normal signed-out answer, never an error here. Nothing it printed leaves this method: not in
        the result, not in an error, not in a log. `auth status` may write Claude Code's own config file."""
        code, said = await self._status(cwd)                                 # one run, bounded
        if said is None or not isinstance(said.get("loggedIn"), bool):       # another shape, or nothing read
            return None                                                      # unknown
        if code == 0 and said["loggedIn"]:                                   # signed in, whichever way
            return True                                                      # fine
        out = code == 1 and "apiKeySource" not in said and all(said.get(k) == v for k, v in SIGNED_OUT.items())
        return False if out else None                                        # signed out beyond doubt, or unknown

    async def auth_status(self, cwd: str) -> dict | None:
        """`claude auth status --json` in `cwd`, no pty, bounded by `CHECK_TIMEOUT_S`: the object it printed, whole,
        for exit 0 (signed in) and exit 1 (signed out), the two codes it documents; None for another code, a timeout,
        a `claude` that cannot start, or output that is not a JSON object. Never raises. What it printed goes to the
        caller only: nothing of it is logged, kept or put in an error here."""
        return (await self._status(cwd))[1]                                  # the object, or None

    def login_argv(self, cwd: str) -> CommandLine:
        """`claude auth login` in `cwd`: the line for a pty in which the person answers its prompts (as `attach_argv`
        builds the pane's); a line with no folder is refused (`ValueError`)."""
        return _line(cwd, *SWITCH_ARGS)                                      # run in the pane's pty

    async def installed_program(self) -> str | None:
        """The program a `claude` run would start now: the first `claude` that is a file and may be executed in the
        folders of the PATH every run gets (`env.pty_environment()`, in order, a folder that is not absolute skipped),
        its links followed; None when there is none. Read off the loop; nothing is run, nothing is logged."""
        return await asyncio.to_thread(_installed, self._env.pty_environment())  # the runs' own PATH

    async def _status(self, cwd: str) -> tuple[int | None, dict | None]:
        """The one run of `auth status --json` (`login` and `auth_status` share it): its exit code, and the object it
        printed when that code is 0 or 1 and the output is a JSON object, else None. Nothing of it leaves but these."""
        try:
            result, raw = await self._execute(_line(cwd, *LOGIN_ARGS), CHECK_TIMEOUT_S)  # bounded
            said = json.loads(raw.decode("utf-8")) if result.code in (0, 1) else None  # the two codes it documents
        except (CliError, UnicodeDecodeError, json.JSONDecodeError):         # nothing ran, or not JSON
            return None, None                                                # unknown; the error stays here
        return result.code, said if isinstance(said, dict) else None         # an object only

    async def _execute(self, line: CommandLine, timeout_s: float) -> tuple[CliResult, bytes]:
        """Run `line` with the pty environment; the result as written, and stdout's raw bytes. A program that
        cannot start (no `claude`, no such folder) raises `CliError` with the shell's code, 127 or 126."""
        try:
            ran = await _process.run(line.argv, line.cwd, self._env.pty_environment(), timeout_s, _OUTPUT_MAX_BYTES)
        except OSError as error:                                             # nothing ran
            code = 126 if isinstance(error, PermissionError) else 127        # as a shell reports it
            result = CliResult(line, code, "", f"{line.argv[0]} could not start in {line.cwd}: {error}")
            raise CliError(result.stderr, result) from error                 # never a silent empty answer
        stderr = ran.stderr.decode("utf-8", "replace")                       # shown as written
        if ran.cut:                                                          # a bounded read: say so
            stderr += f"\n[haides: the output was cut at {_OUTPUT_MAX_BYTES} bytes]"
        return CliResult(line, ran.code, ran.stdout.decode("utf-8", "replace"), stderr), ran.stdout
