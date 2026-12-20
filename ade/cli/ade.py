"""`ade <command> [arguments]`: find the running backend, send the command, print the answer as JSON.

With no backend running it starts nothing and says so. With no command at all, `ade/__main__.py` runs
the launcher instead. This module is the one stated exception to «no network import»: it posts one request to
the loopback (`tests/guard/exceptions.py`).

The client holds no list of commands: before a command with arguments it asks the backend's table (`commands`) and
converts its strings by that command's argument types, because the table is strict (`"14"` is not an integer). A
value it cannot convert is sent as written, and the table refuses it in its own words. Requests go through no proxy
and follow no redirect: the token goes to the loopback address of the control file and nowhere else.
"""
from __future__ import annotations

import json                                                                  # the request and the answer
import os                                                                    # whether the backend's process lives
import re                                                                    # an integer; a list of key names
import sys                                                                   # standard error
import urllib.error                                                          # the error of the one request
import urllib.request                                                        # the one request, to the loopback
from typing import Mapping, Sequence                                         # arguments

from ade.adapters.control_file import ControlFile, ControlInfo               # where the backend is
from ade.adapters import hosted                                              # the environment's reader, the host's
from ade.adapters.env import Env                                             # the caller's session id
from ade.model.command import Answer, refused                                # what comes back

EXIT_OK, EXIT_REFUSED, EXIT_NO_BACKEND = 0, 1, 2                             # the tool's exit codes
_ROUTE = "/control"                                                          # `api.control.ROUTE` (no import across api and cli)
_SEND_TIMEOUT_S, _PROBE_TIMEOUT_S = 120.0, 2.0                               # a command may start a session; a probe is quick
_TRUE, _FALSE = frozenset({"true", "yes", "on"}), frozenset({"false", "no", "off"})  # a boolean as typed
_INTEGER, _NAMES = re.compile(r"[+-]?[0-9]+"), re.compile(r"[\s,]+")         # an integer; the separators of key names


class NoBackend(RuntimeError):
    """No control file: no backend runs. Nothing is started."""


class StaleBackend(RuntimeError):
    """A control file whose backend is gone: reported, not followed."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer, never followed: the token would go with it."""

    def redirect_request(self, *_args, **_kwargs):
        """Follow nothing."""
        return None                                                          # urllib then raises the 3xx as an error


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())  # no proxy, no redirect


def main(argv: Sequence[str], env: Env | None = None, control: ControlFile | None = None) -> int:
    """Run one command line: `argv[0]` is the command's name and the rest are its arguments, positional in the
    order of the command's `Spec` or as `--name value`. `find_backend`, `send` with `env.caller_session_id()`,
    `print_answer`; `NoBackend` and `StaleBackend` are said on stderr and return `EXIT_NO_BACKEND`. `env` and
    `control` default to the real ones."""
    env = hosted.env() if env is None else env                               # the process's own environment
    control = ControlFile(env) if control is None else control               # the runtime folder's file
    if not argv:                                                             # `ade` alone is `__main__`'s
        print("haides: give a command; `haides commands` lists them", file=sys.stderr)  # said
        return EXIT_REFUSED                                                  # nothing sent
    name, rest, caller = argv[0], list(argv[1:]), env.caller_session_id()    # the command; its strings; who asks
    try:
        info = find_backend(control)                                         # a backend that runs and answers
        args = _arguments(info, name, rest, caller) if rest else {}          # converted by the table's own spec
        return print_answer(send(info, name, args, caller))                  # the table's answer, printed
    except ValueError as problem:                                            # a command line the client cannot place
        return print_answer(refused(str(problem)))                           # answered as the table would, nothing sent
    except (NoBackend, StaleBackend) as error:                               # no backend to send to
        print(f"haides: {error}; nothing was started", file=sys.stderr)      # said, never the token
        return EXIT_NO_BACKEND                                               # 2


def find_backend(control: ControlFile) -> ControlInfo:
    """`control.read()`, checked: raises `NoBackend` when there is no file and `StaleBackend` when the file's
    process is gone or its address does not answer."""
    info = control.read()                                                    # None: no file, or one that does not parse
    if info is None:                                                         # nothing to follow
        raise NoBackend("no backend runs: there is no control file")         # `ade` alone starts one
    if not _alive(info.pid):                                                 # the backend ended without removing it
        raise StaleBackend(f"the control file names a backend whose process {info.pid} is gone: it is not followed")
    if not _answers(info.address):                                           # its process lives, its port is silent
        raise StaleBackend(f"the backend of the control file does not answer at {info.address}: it is not followed")
    return info                                                              # a backend that runs


def send(info: ControlInfo, command: str, args: Mapping[str, object], caller: str | None) -> Answer:
    """`POST <address>/control` with `Authorization: Bearer <token>` and `{command, args, caller}`; the table's
    answer comes back unchanged."""
    body = json.dumps({"command": command, "args": dict(args), "caller": caller}).encode("utf-8")  # the request
    request = urllib.request.Request(info.address + _ROUTE, data=body, method="POST", headers={
        "Authorization": f"Bearer {info.token}", "Content-Type": "application/json"})  # the token, in its header only
    try:
        with _open(request, _SEND_TIMEOUT_S) as response:                    # the one request
            return _answer(response.status, response.read(), info.token)    # 200: the table's answer
    except urllib.error.HTTPError as error:                                  # refused before the table, or not ade
        return _answer(error.code, error.read(), info.token)                 # its JSON, or what it said
    except (urllib.error.URLError, OSError) as error:                        # nothing answered
        reason = getattr(error, "reason", error)                             # the socket's own words
        raise StaleBackend(f"the backend at {info.address} does not answer: {reason}") from None


def print_answer(answer: Answer) -> int:
    """Print the answer as JSON on stdout and return `EXIT_OK` for `ok`, else `EXIT_REFUSED`."""
    print(json.dumps(answer, ensure_ascii=False, indent=2), flush=True)      # what a calling session reads
    return EXIT_OK if answer.get("ok") is True else EXIT_REFUSED             # 0 or 1


def _open(target: "urllib.request.Request | str", timeout_s: float):
    """One request through this client's own opener (no proxy, no redirect), for this call alone: nothing is
    installed for the rest of the process (the guard pins this one call by name)."""
    return _OPENER.open(target, timeout=timeout_s)                           # the response, to be closed by the caller


def _alive(pid: int) -> bool:
    """True while a process of this account has the number `pid`."""
    try:
        os.kill(pid, 0)                                                      # signal 0: asks, sends nothing
    except ProcessLookupError:                                               # no such process
        return False                                                         # the backend is gone
    except PermissionError:                                                  # another account's process has it now
        return False                                                         # not this account's backend
    return True                                                              # it runs


def _answers(address: str) -> bool:
    """True when something answers HTTP at `address` (any status: the page's guard answers 404 there). The token
    is not sent."""
    try:
        with _open(address + "/", _PROBE_TIMEOUT_S):                         # a plain GET of the root
            return True                                                      # an answer
    except urllib.error.HTTPError:                                           # an answer with a status
        return True                                                          # something serves there
    except Exception:                                                        # noqa: BLE001 — refused, timed out, not HTTP
        return False                                                         # nothing answers


def _answer(status: int, data: bytes, token: str) -> Answer:
    """The backend's JSON answer as it is; anything else becomes a refusal saying what came back (the token cut out,
    should a server ever say it back)."""
    try:
        value = json.loads(data.decode("utf-8"))                             # the table's answer, or a refusal's
    except ValueError:                                                       # not JSON (a page's 404 text)
        value = None                                                         # said below
    if isinstance(value, dict) and isinstance(value.get("ok"), bool):        # `{ok, result}` or `{ok: false, error}`
        return value                                                         # unchanged
    text = data[:200].decode("utf-8", "replace").replace(token, "…").strip()  # bounded, never the token
    return refused(f"the backend answered HTTP {status}, not a command's answer: {text}")  # said as it came


def _arguments(info: ControlInfo, name: str, rest: list[str], caller: str | None) -> dict[str, object]:
    """The command's arguments from its strings, by the argument types the backend's table lists for it; an
    unknown command gets none (the table then says it is unknown). Raises `ValueError` for a line it cannot place."""
    listing = send(info, "commands", {}, caller)                             # the table, as the backend has it
    if listing.get("ok") is not True or not isinstance(listing.get("result"), list):  # not listed
        raise ValueError(f"{name}: the table could not be listed: {listing.get('error')}")  # said
    spec = next((s for s in listing["result"] if isinstance(s, dict) and s.get("name") == name), None)  # this one
    return {} if spec is None else _converted(name, spec.get("args", []), rest)  # by its own types


def _converted(name: str, specs: list[dict], rest: list[str]) -> dict[str, object]:
    """`rest` placed on the spec's arguments: `--name value` or `--name=value` by name, the others in the spec's
    order; more positional values than arguments join a last argument of type `names`, else are refused."""
    given: dict[str, list[str]] = {}                                         # texts by argument name, in order
    positional, tokens = [], iter(rest)                                      # values without a name; the line
    for token in tokens:                                                     # left to right
        if token.startswith("--") and len(token) > 2:                        # a named value
            key, equals, value = token[2:].partition("=")                    # `--name=value`
            value = value if equals else next(tokens, None)                  # or `--name value`
            if value is None:                                                # the line ended
                raise ValueError(f"{name}: --{key} needs a value")           # said
            given.setdefault(key, []).append(value)                          # kept
        else:                                                                # a positional value
            positional.append(token)                                         # placed below
    free = [a["name"] for a in specs if a["name"] not in given]              # the arguments still open, in order
    last = specs[-1] if specs else None                                      # a list of key names takes the rest
    for value in positional:                                                 # in order
        if free:                                                             # the next open argument
            given[free.pop(0)] = [value]                                     # takes it
        elif last is not None and last["type"] == "names" and last["name"] in given:  # the rest are key names
            given[last["name"]].append(value)                                # joined
        else:                                                                # no place for it
            raise ValueError(f"{name}: too many arguments: {value!r}")       # refused, nothing sent
    types = {a["name"]: a["type"] for a in specs}                            # each argument's type
    return {key: _typed(types.get(key), values) for key, values in given.items()}  # converted


def _typed(kind: str | None, values: list[str]) -> object:
    """The value the table takes for an argument of `kind` (the last text given, or all of them for `names`); a
    text that is not of that type is left as written, for the table to refuse by name."""
    if kind == "names":                                                      # key names, split at commas and blanks
        return [piece for value in values for piece in _NAMES.split(value) if piece]  # a list
    text = values[-1]                                                        # a name given twice: the last
    if kind == "int" and _INTEGER.fullmatch(text):                           # a whole number
        return int(text)                                                     # an integer
    if kind == "bool" and text.lower() in _TRUE | _FALSE:                    # true or false, as typed
        return text.lower() in _TRUE                                         # a boolean
    return text                                                              # a string, or a value the table refuses
