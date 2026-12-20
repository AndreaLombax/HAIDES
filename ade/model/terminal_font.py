"""The terminal's own font (in the person's words: «the default font should be the one claude code uses»,
answered «The terminal's own»): the family and the size of GNOME Terminal's default profile, read from the one
`dconf dump` of its profiles that `adapters.terminal_profiles` already runs. Pure.

GNOME's own defaults bind (its schema, `org.gnome.Terminal.gschema.xml`): an absent `default` is the profile
`b1dcc9dd-5262-4d8d-a863-c897e6d979b9`, an absent `use-system-font` is true. A profile that uses the system's font
names none here (the system's font is not in this dump), and neither does a default profile the dump does not hold:
the caller keeps the page's own default then. A Pango font description is `<family> [<style words>] <size>`, the size
in points (`px` after it: in pixels); points become the page's pixels by 96/72, rounded, inside the size's range.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # the answer

from ade.model.palette_import import _gvariant, _sections, _stored           # the dump's sections, GNOME's defaults
from ade.model.settings import FONT_SIZE_MAX, FONT_SIZE_MIN                  # the size's range

GNOME_DEFAULT_PROFILE = "b1dcc9dd-5262-4d8d-a863-c897e6d979b9"               # the schema's override of `default`
PX_PER_PT = 96 / 72                                                          # a point in CSS pixels
_STYLE_WORDS = frozenset(w.casefold() for w in (                             # Pango's words between family and size
    "Normal", "Roman", "Oblique", "Italic", "Small-Caps", "Thin", "Ultra-Light", "Extra-Light", "Light", "Semi-Light",
    "Demi-Light", "Book", "Regular", "Medium", "Semi-Bold", "Demi-Bold", "Bold", "Ultra-Bold", "Extra-Bold", "Heavy",
    "Black", "Ultra-Black", "Extra-Black", "Ultra-Condensed", "Extra-Condensed", "Condensed", "Semi-Condensed",
    "Semi-Expanded", "Expanded", "Extra-Expanded", "Ultra-Expanded"))


@dataclass(frozen=True)
class TerminalFont:
    """The default profile's family and its size in the page's pixels, inside `FONT_SIZE_MIN`..`FONT_SIZE_MAX`."""
    family: str                                                              # as GNOME names it: `Monospace`, `Hack …`
    px: int                                                                  # whole pixels


class NoTerminalFont(LookupError):
    """Why the terminal's own font does not apply; its message is said once in the log."""


def terminal_font(dump: str) -> TerminalFont:
    """The family and size of the default profile of a `dconf dump` of GNOME Terminal's profiles. Raises
    `NoTerminalFont` when the default profile uses the system's font (GNOME's default), when the dump holds no such
    profile, or when its font does not read as `<family> <size>`."""
    sections = _sections(dump)                                               # every section of the dump
    pid = _stored(sections.get("/", {}), "default", GNOME_DEFAULT_PROFILE)   # the default profile, by GNOME's rule
    if not isinstance(pid, str) or not pid:                                  # a value of another shape
        raise NoTerminalFont(f"the profiles' default does not read as an id: {sections['/'].get('default')!r}")
    keys = sections.get(f":{pid}")                                           # its stored keys
    if keys is None:                                                         # every key at GNOME's default, or none
        raise NoTerminalFont(f"the default profile {pid} is not in the dump: it keeps the system's font")
    if _stored(keys, "use-system-font", True) is not False:                  # GNOME's default is true
        raise NoTerminalFont(f"the default profile {pid} uses the system's font")
    return parse_font(_stored(keys, "font", "Monospace 12"))                 # GNOME's default description


def parse_font(description: object) -> TerminalFont:
    """A Pango font description (`Hack Nerd Font Mono Bold 11`, `Source Code Pro 10.5`, `Monospace 16px`) as a family
    and the page's pixels. Raises `NoTerminalFont` when it holds no size or no family."""
    words = description.split() if isinstance(description, str) else []     # the description's words
    size = words.pop() if words else ""                                      # the last word: the size
    pixels = size.endswith("px")                                             # in pixels, not points
    try:
        number = float(size[:-2] if pixels else size)                        # the size's value
    except ValueError as error:                                              # no size at the end
        raise NoTerminalFont(f"the terminal's font {description!r} names no size") from error
    while words and words[-1].casefold() in _STYLE_WORDS:                    # the style words before the size
        words.pop()                                                          # dropped: the family remains
    family = " ".join(words).rstrip(",").strip()                             # a list's first family kept whole
    if not family or number <= 0:                                            # nothing left, or no size at all
        raise NoTerminalFont(f"the terminal's font {description!r} names no family")
    px = round(number if pixels else number * PX_PER_PT)                     # the page's pixels
    return TerminalFont(family, max(FONT_SIZE_MIN, min(FONT_SIZE_MAX, px)))  # inside the size's range
