"""The `keys` command («Keys»): text or named keys written to the pane's terminal, under the keys switch.

This file holds the one call site of `Terminal.agent_keys` (guard). The command names the session it is meant
for; everything that can refuse it is `model.driving.keys_allowed`, asked by `agent_keys`.
"""
from __future__ import annotations

from typing import Mapping, Sequence                                         # who builds what; the named keys

from ade.model.command import Arg, Kind, Spec                                # an entry
from ade.usecases.commands.table import Caller, Deps, Handler, Table, named_row  # the table and its collaborators
from ade.usecases.own import refuse_outside                                  # a session outside the app

FAMILY = "keys"                                                              # this file's name in a stub's message
NAMED_KEYS: Mapping[str, bytes] = {                                          # a named key → the bytes a terminal sends for it
    "enter": b"\r", "newline": b"\n", "esc": b"\x1b", "tab": b"\t", "shift-tab": b"\x1b[Z", "backspace": b"\x7f",
    "up": b"\x1b[A", "down": b"\x1b[B", "right": b"\x1b[C", "left": b"\x1b[D", "pgup": b"\x1b[5~", "pgdn": b"\x1b[6~",
    "ctrl-c": b"\x03", "ctrl-o": b"\x0f", "ctrl-b": b"\x02", "ctrl-r": b"\x12",
}
SPECS: tuple[Spec, ...] = (
    Spec("keys", Kind.KEYS, (Arg("session", "session", help="the session the keys are meant for: it must be the "
         "selected and attached one"), Arg("text", "str", False, help="typed as it is, with no Enter added"),
         Arg("keys", "names", False, help="named keys, sent after the text: " + ", ".join(NAMED_KEYS))),
         "type into the pane's terminal; refused unless the keys switch is on"),
)
STAGE: Mapping[str, str] = {spec.name: "4F" for spec in SPECS}               # one build label for the family


def register(table: Table, deps: Deps) -> None:
    """Enter the command. Its handler resolves the session (`model.session.find_row`), encodes the text as
    UTF-8 followed by the `NAMED_KEYS` bytes, and calls `deps.terminal.agent_keys(row.key, data)` once; a
    `KeysRefused` is answered with its reason and nothing is written."""
    for spec in SPECS:                                                       # the one command of the family
        table.register(spec, _keys(deps))                                    # bound to its collaborators


def _encoded(text: str | None, keys: Sequence[str] | None) -> bytes:
    """The bytes of a `keys` call: the text as UTF-8, as it is (no Enter added), then each named key's bytes in the
    order given. An unknown name, or nothing to type at all, is a `ValueError` that says so; nothing is written."""
    unknown = next((name for name in keys or () if name not in NAMED_KEYS), None)  # the first name the map lacks
    if unknown is not None:                                                  # refused before anything is written
        raise ValueError(f"keys: unknown key {unknown!r}; the named keys are {', '.join(NAMED_KEYS)}")
    data = (text or "").encode("utf-8") + b"".join(NAMED_KEYS[name] for name in keys or ())  # text first
    if not data:                                                             # an empty text and no key
        raise ValueError("keys: nothing to type: give a text, keys, or both")  # nothing for the rule to weigh
    return data                                                              # one write


def _keys(deps: Deps) -> Handler:
    """`keys session [text] [keys]`: the row it names, the bytes, one call of `Terminal.agent_keys`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Written when every rule allows it, else `KeysRefused` with the rule's words (the table answers it)."""
        data = _encoded(args.get("text"), args.get("keys"))                  # the bytes, checked first
        refuse_outside(deps.sessions, str(args["session"]))                  # own rows only
        row = named_row(deps.sessions.rows(), str(args["session"]))          # id, prefix, name or key
        await deps.terminal.agent_keys(row.key, data)                        # WRITE PATH 2: every rule, then one write
        return {"session": row.key, "bytes": len(data)}                      # written, to that row
    return handler                                                           # registered
