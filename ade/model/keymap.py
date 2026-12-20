"""The key map: chord → what it does. Pure. The file is a seam; its command names are checked
against the table before the page is given the map.

A chord is lower case: an optional `ctrl+`, `alt+`, `shift+` and one key (`up`, `down`, `enter`, `tab`, `esc`, or
the character). A value is a command's name, or a `page:` action that stays local to the page (which panel
is open, the cursor and focus are no commands).
"""
from __future__ import annotations

from typing import Collection, Mapping                                       # the stored map, the table's names

RESERVED_COMMAND = "unfold"                                                  # the reserved chord's command
WINDOW_COMMANDS = frozenset({RESERVED_COMMAND, "zoom-in", "zoom-out", "zoom-reset", "shell",
                             "page:switch"})                                 # act wherever the focus is (the
                                                                             # switch: the page's box, not a command)
LOCAL_ACTIONS = frozenset({"page:up", "page:down", "page:type", "page:open", "page:new", "page:settings",
                           "page:help", "page:back", "page:waiting", "page:edit", "page:filter",
                           "page:history", "page:switch"})          # move, type,
                                                                             # open the highlighted file, the three
                                                                             # panels, back, the next session that waits,
                                                                             # the list's edit mode, the filter's line,
                                                                             # the history's panel, the box that
                                                                             # chooses a session
DEFAULT_KEYS: Mapping[str, str] = {                                          # focus in the bar
    "up": "page:up", "down": "page:down",                                    # move over the rows
    "enter": "page:type",                                                    # type in the session, or open it
    "esc": "page:back",                                                      # close a panel, or unfold
    "tab": "tab",                                                            # Session, Diff, Shell, in turn
    "o": "page:open",                                                        # open the highlighted file
    "e": "centre",                                                           # the open file alone, or not
    "f": "fold",                                                             # fold or unfold everything
    "n": "page:new", "+": "page:new",                                        # the new-session panel
    "w": "page:waiting",                                                     # the next session that needs you
    "m": "page:edit",                                                        # the list's edit mode
    "h": "page:history",                                                     # the history's panel
    "/": "page:filter",                                                      # the filter's line
    "s": "stop", "r": "restart", "d": "hide",                                # the selected row's actions (`d`: C)
    "p": "pin",                                                              # the selected row on top, or back
    ",": "page:settings", "?": "page:help",                                  # the two other panels
    "ctrl+q": RESERVED_COMMAND,                                              # kept from the session: the list
    "ctrl++": "zoom-in", "ctrl+=": "zoom-in",                                # kept too: zoom; `=` is `+` unshifted
    "ctrl+-": "zoom-out", "ctrl+0": "zoom-reset",                            # smaller; back to 100 %
    "ctrl+`": "shell", "ctrl+shift+s": "shell",                              # the shell's drawer: the editors'
                                                                             # chord, and one every layout types directly
    "ctrl+tab": "page:switch",                                               # kept too: the box to choose a session
}


class KeymapError(ValueError):
    """A key map that names an unknown command or action, or lacks the reserved chord; the message names it."""


_NAMED_KEYS = frozenset({"up", "down", "enter", "tab", "esc"})                # the keys a chord names by a word
_MODIFIERS = ("ctrl+", "alt+", "shift+")                                     # in this order, each at most once


def _split(chord: str) -> tuple[tuple[str, ...], str]:
    """(modifiers, key) of a chord: the prefixes of `_MODIFIERS` taken in their order, then what is left."""
    mods, rest = [], chord                                                   # nothing taken yet
    for prefix in _MODIFIERS:                                                # ctrl, then alt, then shift
        if rest.startswith(prefix) and len(rest) > len(prefix):              # `ctrl++` keeps its `+` as the key
            mods.append(prefix[:-1])                                         # the modifier's name
            rest = rest[len(prefix):]                                        # the rest of the chord
    return tuple(mods), rest                                                 # the key is what remains


def _well_formed(chord: object) -> bool:
    """True for a lower-case chord: optional `ctrl+`, `alt+`, `shift+` in that order, then a named key or one
    printable character that is not a space."""
    if not isinstance(chord, str) or chord != chord.lower():                 # text, lower case
        return False                                                         # `Ctrl+Q` is refused, not guessed
    _mods, key = _split(chord)                                               # the key after the modifiers
    return key in _NAMED_KEYS or (len(key) == 1 and key.isprintable() and not key.isspace())  # a word or a character


def _bound_to_reserved(keys: Mapping[str, object]) -> list[str]:
    """The chords bound to `RESERVED_COMMAND`."""
    return [chord for chord, value in keys.items() if value == RESERVED_COMMAND]  # in the map's order


def validate(keys: Mapping[str, object], command_names: Collection[str]) -> dict[str, str]:
    """The key map a stored mapping gives: every value is a name of `command_names` or one of `LOCAL_ACTIONS`,
    every chord is well formed, and exactly one chord is bound to `RESERVED_COMMAND`. Raises `KeymapError`.

    The reserved chord also carries `ctrl+` or `alt+`, and so does every chord of the other `WINDOW_COMMANDS`
    (zoom): the page keeps them from the terminal, so a bare character or a named key there would be lost to the
    session."""
    if not isinstance(keys, Mapping):                                        # the file must hold an object
        raise KeymapError(f"the key map is not an object: {type(keys).__name__}")  # refused as a whole
    for chord, value in keys.items():                                        # each binding
        if not _well_formed(chord):                                          # a chord that cannot be pressed
            raise KeymapError(f"chord {chord!r} is not well formed")         # named
        if not isinstance(value, str) or (value not in command_names and value not in LOCAL_ACTIONS):
            raise KeymapError(f"chord {chord!r}: {value!r} is neither a command nor a page action")  # named
    bound = _bound_to_reserved(keys)                                         # the chords that unfold
    if len(bound) != 1:                                                      # none, or several
        raise KeymapError(f"exactly one chord must be bound to {RESERVED_COMMAND!r}, found {bound}")
    if not _held(bound[0]):                                                  # it would be lost to the session
        raise KeymapError(f"the reserved chord {bound[0]!r} must carry ctrl+ or alt+")  # named
    for chord in window_chords(keys):                                        # the zoom chords too
        if not _held(chord):                                                 # a bare key, kept from the session
            raise KeymapError(f"the chord {chord!r} of {keys[chord]!r} must carry ctrl+ or alt+")  # named
    return {str(chord): str(value) for chord, value in keys.items()}         # checked, as plain strings


def _held(chord: str) -> bool:
    """True when a chord carries `ctrl+` or `alt+`."""
    mods, _key = _split(chord)                                               # its modifiers
    return "ctrl" in mods or "alt" in mods                                   # one of the two


def window_chords(keys: Mapping[str, object]) -> list[str]:
    """The chords bound to one of `WINDOW_COMMANDS`, sorted: the keys the page keeps from the session and acts on
    wherever the focus is (pushed as `window_keys`, beside the map)."""
    return sorted(chord for chord, value in keys.items() if value in WINDOW_COMMANDS)  # e.g. `ctrl++`, `ctrl+q`


def reserved_chord(keys: Mapping[str, str]) -> str:
    """The chord bound to `RESERVED_COMMAND`: the one key the terminal widget does not send to the session.
    Raises `KeymapError` when none or several are."""
    bound = _bound_to_reserved(keys)                                         # the chords that unfold
    if len(bound) != 1:                                                      # a map that was not validated
        raise KeymapError(f"exactly one chord must be bound to {RESERVED_COMMAND!r}, found {bound}")
    return bound[0]                                                          # the one chord
