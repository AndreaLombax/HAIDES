"""Two foreign formats → a palette. Pure. Split from `model/palette` to keep them out of the
derivation rules. The files are read by `adapters.settings_store.read_import_file` and the terminal's profiles by
`adapters.terminal_profiles.dump_raw`; here their text is parsed.
"""
from __future__ import annotations

import json                                                                  # a VS Code theme, once cleaned
import re                                                                    # a comma before a close
from dataclasses import dataclass                                            # a terminal profile
from typing import Mapping                                                   # a theme's `colors`

from ade.model.palette import ANSI_NAMES, Palette, PaletteError, from_file   # what both formats become


@dataclass(frozen=True)
class Profile:
    """One colour profile of GNOME Terminal, as `dconf dump` shows it."""
    id: str                                                                  # its key in the `list`
    name: str                                                                # its visible name
    importable: bool                                                         # False: it stores no colours of its own
    reason: str | None                                                       # why not: follows the system theme, keeps the defaults
    ground: str | None = None                                                # `#rrggbb`, from `#RRRRGGGGBBBB`
    text: str | None = None                                                  # idem
    ansi: tuple[str, ...] = ()                                               # the 16, when stored


_VSCODE_ANSI = {n: "terminal.ansi" + "".join(p.capitalize() for p in n.split("_")) for n in ANSI_NAMES}  # black → …Black
_VSCODE_KINDS = {"dark": "dark", "hc": "dark", "hcDark": "dark", "light": "light", "hcLight": "light"}  # `type` → kind
_HEXDIGITS = frozenset("0123456789abcdefABCDEF")                             # the digits of a colour
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", "'": "'", '"': '"'}  # GVariant's string escapes
_CLOSE_AHEAD = re.compile(r"\s*[}\]]")                                       # spaces, then a close


def _strip_comments(text: str) -> str:
    """JSON with `//` and `/* */` comments (VS Code's own theme files have them) as plain JSON text; a comment
    inside a string stays text. An unclosed `/*` raises `PaletteError`."""
    out, i, in_string = [], 0, False                                         # the kept text, where, inside "…"
    while i < len(text):                                                     # one character, or one comment
        c = text[i]                                                          # this character
        if in_string:                                                        # inside a string: nothing is a comment
            out.append(text[i:i + 2] if c == "\\" else c)                    # an escape and what it escapes
            in_string, i = c != '"' or c == "\\", i + (2 if c == "\\" else 1)  # a bare quote ends the string
        elif text.startswith("//", i):                                       # a line comment
            end = text.find("\n", i)                                         # to the end of the line
            i = len(text) if end < 0 else end                                # the line end is kept
        elif text.startswith("/*", i):                                       # a block comment
            end = text.find("*/", i + 2)                                     # its close
            if end < 0:                                                      # never closed
                raise PaletteError("theme", "a /* comment is never closed")  # said
            out.append(" ")                                                  # a comment separates like a space
            i = end + 2                                                      # after it
        else:                                                                # ordinary JSON
            out.append(c)                                                    # kept
            in_string, i = c == '"', i + 1                                   # a quote opens a string
    return "".join(out)                                                      # comments gone


def _strip_trailing_commas(text: str) -> str:
    """JSON text without the commas that close a list or an object (`[1, 2,]`), which VS Code accepts."""
    out, in_string, escaped = [], False, False                               # the kept text, the string state
    for i, c in enumerate(text):                                             # one character at a time
        if in_string:                                                        # inside a string: kept as it is
            in_string, escaped = (escaped or c != '"'), (c == "\\" and not escaped)  # an unescaped quote ends it
        elif c == '"':                                                       # a string opens
            in_string = True                                                 # until its close
        elif c == "," and _CLOSE_AHEAD.match(text, i + 1):                   # a comma before a close
            continue                                                         # dropped
        out.append(c)                                                        # kept
    return "".join(out)                                                      # plain JSON


def _load(text: str) -> dict:
    """A VS Code theme file's object: comments and trailing commas accepted; anything else raises `PaletteError`."""
    try:                                                                     # JSON once cleaned
        value = json.loads(_strip_trailing_commas(_strip_comments(text)))    # the theme
    except ValueError as error:                                              # not JSON, even so
        raise PaletteError("theme", f"not a colour-theme file: {error}") from error  # said
    if not isinstance(value, dict):                                          # a list, a string
        raise PaletteError("theme", "not a colour-theme file: not an object")  # said
    return value                                                             # the theme's keys


def vscode_include(text: str) -> str | None:
    """The file a VS Code colour theme includes, as written in its `include` key, or None. It is followed once,
    within the same folder, by the caller."""
    include = _load(text).get("include")                                     # e.g. `./dark_vs.json`
    return include if isinstance(include, str) and include else None         # as written


def _vscode_colour(key: str, vscode_key: str, value: object, over: str | None) -> str:
    """A VS Code colour (`#rgb`, `#rgba`, `#rrggbb`, `#rrggbbaa`) as `#rrggbb`: a colour with alpha is laid over
    `over` (the ground), or loses its alpha when there is none. Missing or malformed: `PaletteError` naming `key`."""
    if value is None:                                                        # the theme does not set it
        raise PaletteError(key, f"missing: the theme sets no {vscode_key}")  # ours and theirs named
    digits = value[1:] if isinstance(value, str) and value.startswith("#") else ""  # after the `#`
    if len(digits) not in (3, 4, 6, 8) or not set(digits) <= _HEXDIGITS:     # not one of the four forms
        raise PaletteError(key, f"{vscode_key} is not a colour: {value!r}")   # named
    if len(digits) in (3, 4):                                                # short forms: each digit doubled
        digits = "".join(d * 2 for d in digits)                              # `#abc` → `#aabbcc`
    rgb = [int(digits[k:k + 2], 16) for k in (0, 2, 4)]                      # red, green, blue
    alpha = int(digits[6:8], 16) / 255 if len(digits) == 8 else 1.0          # opaque unless stated
    if over is not None and alpha < 1.0:                                     # see-through: laid over the ground
        under = [int(over[k:k + 2], 16) for k in (1, 3, 5)]                  # the ground's channels
        rgb = [int(c * alpha + u * (1 - alpha) + 0.5) for c, u in zip(rgb, under)]  # blended, rounded half up
    return "#" + "".join(f"{c:02x}" for c in rgb)                            # lower case


def from_vscode_theme(text: str, name: str, included: str | None = None) -> Palette:
    """A palette from a VS Code colour-theme file (comments accepted; `included` is the text of its include, whose
    keys the theme overrides). Raises `PaletteError` when it defines no terminal colours.

    Ground: `terminal.background`, else `editor.background`; text: `terminal.foreground`, else
    `editor.foreground`; cursor: `terminalCursor.foreground`, else `editorCursor.foreground`, else the text; the
    16: `terminal.ansi*`, each required once any is set; kind: the theme's `type` (its include's when it has none),
    else the ground's lightness."""
    theme, base = _load(text), _load(included) if included is not None else {}  # the theme and what it includes
    colours = {**_colors(base), **_colors(theme)}                            # the theme overrides its include
    if not any(key in colours for key in _VSCODE_ANSI.values()):             # no `terminal.ansi*` at all
        raise PaletteError("terminal", "the theme defines no terminal colours")  # refused, said

    def pick(*keys: str) -> object:                                          # the first of `keys` the theme sets
        return next((colours[k] for k in keys if colours.get(k) is not None), None)  # or None

    ground = _vscode_colour("ground", "terminal.background", pick("terminal.background", "editor.background"), None)
    text_colour = pick("terminal.foreground", "editor.foreground")           # the text, as the theme writes it
    data = {"name": name, "ground": ground,                                  # a palette file, for `from_file`
            "text": _vscode_colour("text", "terminal.foreground", text_colour, ground)}  # laid over the ground
    for ours, theirs in _VSCODE_ANSI.items():                                # the 16, each required
        data[ours] = _vscode_colour(ours, theirs, colours.get(theirs), ground)  # named when missing
    cursor = pick("terminalCursor.foreground", "editorCursor.foreground")    # the cursor, when set
    if cursor is not None:                                                   # else `from_file` takes the text
        data["cursor"] = _vscode_colour("cursor", "terminalCursor.foreground", cursor, ground)
    kind_of = theme.get("type") if isinstance(theme.get("type"), str) else base.get("type")  # its own, else the base's
    if isinstance(kind_of, str) and kind_of in _VSCODE_KINDS:                # dark, light, high contrast
        data["kind"] = _VSCODE_KINDS[kind_of]                                # stated; else read from the ground
    return from_file(data)                                                   # checked like any palette file


def _colors(theme: Mapping[str, object]) -> dict[str, object]:
    """A theme's `colors` object, or nothing when it has none (or something else in its place)."""
    colors = theme.get("colors")                                             # VS Code's key, American spelling
    return dict(colors) if isinstance(colors, Mapping) else {}               # an object, or nothing


def _gvariant_string(text: str, i: int) -> tuple[str, int]:
    """The string literal that starts at `text[i]` (`'…'` or `"…"`, backslash escapes) and where it ends."""
    quote, out, i = text[i], [], i + 1                                       # the opening quote
    while i < len(text):                                                     # to the closing quote
        c = text[i]                                                          # this character
        if c == "\\" and i + 1 < len(text):                                  # an escape
            nxt = text[i + 1]                                                # what it escapes
            if nxt == "u" and len(text) >= i + 6:                            # `\uXXXX`
                out.append(chr(int(text[i + 2:i + 6], 16)))                  # the character
                i += 6                                                       # after it
                continue                                                     # the next one
            out.append(_ESCAPES.get(nxt, nxt))                               # `\n`, `\'`, …
            i += 2                                                           # after it
        elif c == quote:                                                     # the close
            return "".join(out), i + 1                                       # the string, and after it
        else:                                                                # an ordinary character
            out.append(c)                                                    # kept
            i += 1                                                           # the next one
    raise ValueError(f"an unclosed string in {text!r}")                      # never closed


def _gvariant(text: str, i: int = 0) -> tuple[object, int]:
    """One GVariant value as `dconf dump` writes it, from `text[i]`: a string, a list (`[…]`), `true`/`false`,
    a whole number as an int, or any other token as its text; a type mark (`@as []`) is skipped. Returns the value
    and where it ends."""
    while i < len(text) and text[i] == " ":                                  # spaces before it
        i += 1                                                               # skipped
    if text.startswith("@", i):                                              # a type mark, `@as`
        i = text.index(" ", i) + 1 if " " in text[i:] else len(text)         # skipped with its space
    if i >= len(text):                                                       # nothing left
        raise ValueError(f"a value is missing in {text!r}")                  # said
    if text[i] in "'\"":                                                     # a string
        return _gvariant_string(text, i)                                     # with its escapes
    if text[i] == "[":                                                       # a list
        return _gvariant_list(text, i + 1)                                   # its items
    end = i                                                                  # a bare token
    while end < len(text) and text[end] not in ",]":                         # up to a separator
        end += 1                                                             # one more character
    token = text[i:end].strip()                                              # `true`, `88`, …
    if token.lstrip("-").isdigit():                                          # a whole number
        return int(token), end                                               # never mistaken for a string
    return {"true": True, "false": False}.get(token, token), end             # booleans, else the text


def _gvariant_list(text: str, i: int) -> tuple[list, int]:
    """The items of a list whose `[` stood just before `text[i]`, and where its `]` ends."""
    items = []                                                               # the items
    while True:                                                              # until the close
        while i < len(text) and text[i] in " ,":                             # separators
            i += 1                                                           # skipped
        if i >= len(text):                                                   # never closed
            raise ValueError(f"an unclosed list in {text!r}")                # said
        if text[i] == "]":                                                   # the close
            return items, i + 1                                              # the list, and after it
        value, i = _gvariant(text, i)                                        # one item
        items.append(value)                                                  # kept


def _sections(dump: str) -> dict[str, dict[str, str]]:
    """The `[section]` blocks of a `dconf dump`, each `key=value` kept as its raw text."""
    sections: dict[str, dict[str, str]] = {}                                 # section → key → raw value
    current = None                                                           # no section yet
    for line in dump.splitlines():                                           # one line each
        line = line.strip()                                                  # no surrounding spaces
        if line.startswith("[") and line.endswith("]"):                      # a section's header
            current = sections.setdefault(line[1:-1], {})                    # `/` or `:<id>`
        elif current is not None and "=" in line:                            # a key of that section
            key, _, value = line.partition("=")                              # `key=value`
            current[key] = value                                             # raw, parsed when read
    return sections                                                          # every section


def _profile_colour(value: object) -> str:
    """A GNOME Terminal colour as `#rrggbb`: `#RRRRGGGGBBBB` (the first two digits of each channel), `#RRGGBB`,
    or `rgb(r,g,b)`/`rgba(r,g,b,a)`. Anything else raises `ValueError`."""
    text = value if isinstance(value, str) else ""                           # a string value
    if text.startswith("#") and set(text[1:]) <= _HEXDIGITS and len(text) in (13, 7):  # twelve or six digits
        step = 4 if len(text) == 13 else 2                                   # digits per channel
        return "#" + "".join(text[1 + k * step:3 + k * step] for k in range(3)).lower()  # two per channel
    if text.startswith(("rgb(", "rgba(")) and text.endswith(")"):            # the CSS form
        channels = [int(float(c)) for c in text[text.index("(") + 1:-1].split(",")[:3]]  # red, green, blue
        if len(channels) == 3 and all(0 <= c <= 255 for c in channels):      # three in range
            return "#" + "".join(f"{c:02x}" for c in channels)               # lower case
    raise ValueError(f"not a colour: {value!r}")                             # named


def _stored(keys: dict[str, str], key: str, default: object) -> object:
    """A stored key's value, parsed; `default` when it is not stored, None when it does not parse."""
    if key not in keys:                                                      # not stored: GNOME's default
        return default                                                       # as given
    try:                                                                     # GVariant text
        return _gvariant(keys[key])[0]                                       # its value
    except ValueError:                                                       # another shape
        return None                                                          # neither the default nor a value


def _profile(pid: str, section: dict[str, str] | None) -> Profile:
    """One listed profile from its section (None: not in the dump at all, every key at its default)."""
    keys = section or {}                                                     # its stored keys
    name = _stored(keys, "visible-name", pid)                                # the name, else the id
    name = name if isinstance(name, str) and name else pid                   # a broken name: the id
    if section is None:                                                      # nothing stored
        return Profile(pid, name, False, "keeps every default: no colours of its own")
    if _stored(keys, "use-theme-colors", True) is not False:                 # GNOME's default is true
        return Profile(pid, name, False, "follows the system theme: no colours of its own")
    missing = [k for k in ("background-color", "foreground-color", "palette") if k not in keys]  # unstored colours
    if missing:                                                              # a default kept
        return Profile(pid, name, False, f"keeps the default colours: {', '.join(missing)} not stored")
    try:                                                                     # the stored colours
        ansi = tuple(_profile_colour(c) for c in _gvariant(keys["palette"])[0])  # the 16
        ground = _profile_colour(_gvariant(keys["background-color"])[0])     # the ground
        text = _profile_colour(_gvariant(keys["foreground-color"])[0])       # the text
    except (ValueError, TypeError) as error:                                 # a value of another shape
        return Profile(pid, name, False, f"an unreadable colour: {error}")   # listed, with the reason
    if len(ansi) != len(ANSI_NAMES):                                         # not sixteen
        return Profile(pid, name, False, f"its palette holds {len(ansi)} colours, not {len(ANSI_NAMES)}")
    return Profile(pid, name, True, None, ground, text, ansi)                # importable


def parse_profiles(dump: str) -> tuple[Profile, ...]:
    """The profiles named by the `list` key of a `dconf dump` of GNOME Terminal's profiles; a colour is `#` and
    twelve hexadecimal digits of which the first two per channel are used; a profile with no stored colours is
    listed as not importable, with the reason.

    Not importable: no section at all (every default kept); `use-theme-colors` true or not stored (GNOME's
    default, the system theme's colours); a ground, text or palette not stored; an unreadable colour; a palette
    of another length. No `list` key: no profile. A `list` that does not parse raises `PaletteError`."""
    sections = _sections(dump)                                               # every section of the dump
    raw = sections.get("/", {}).get("list")                                  # the profiles' ids
    if raw is None:                                                          # nothing listed
        return ()                                                            # no profile
    try:                                                                     # `['id', 'id']`
        ids = _gvariant(raw)[0]                                              # parsed
    except ValueError as error:                                              # another shape
        raise PaletteError("list", f"the profile list does not parse: {error}") from error
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):  # not a list of strings
        raise PaletteError("list", f"not a list of profile ids: {raw!r}")    # said
    return tuple(_profile(pid, sections.get(f":{pid}")) for pid in ids)      # in the list's order


def from_terminal_profile(profile: Profile) -> Palette:
    """A palette from an importable profile. Raises `PaletteError` for one that is not. A profile stores no
    cursor of its own here: the cursor takes the text colour."""
    if not profile.importable:                                               # no colours of its own
        raise PaletteError("profile", profile.reason or "not importable")    # with its reason
    data = {"name": profile.name, "ground": profile.ground, "text": profile.text,  # a palette file
            **dict(zip(ANSI_NAMES, profile.ansi))}                           # the 16 by name
    return from_file(data)                                                   # checked like any palette file
