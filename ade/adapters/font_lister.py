"""The only module that runs `fc-list` (guard): the installed monospace families.

`fc-list` prints one line per font file, each the file's family names separated by commas, with `\\`, `-`, `:` and
`,` inside a name escaped by a backslash (fontconfig's unparse). A missing `fc-list` is None (the panel offers a
free-text field); one that fails, hangs or prints something unreadable is a `FontListError` with its raw output.
"""
from __future__ import annotations

from typing import Iterable                                                  # names to sort

from ade.adapters import _process                                            # bounded runs, always reaped

EXECUTABLE = "fc-list"                                                       # found on the PATH, or absent
ARGS = (":spacing=mono", "family")                                           # monospace families only
_TIMEOUT_S, _MAX_BYTES = 10.0, 4 * 1024 * 1024                               # a font cache rebuild can take seconds


class FontListError(RuntimeError):
    """`fc-list` ran and did not give a readable list; `raw` is what it printed, shown as written."""

    def __init__(self, message: str, raw: str):
        """`message` says what failed; `raw` is the output."""
        super().__init__(message)                                            # the message
        self.raw = raw                                                       # never hidden


def _names(line: str) -> list[str]:
    """The family names of one line: split at commas that are not escaped, then unescaped."""
    names, current, escaped = [], [], False                                  # what is found, the name being read
    for char in line:                                                        # one character at a time
        if escaped:                                                          # the character after a backslash
            current.append(char)                                             # taken as it is
            escaped = False                                                  # back to normal
        elif char == "\\":                                                   # an escape
            escaped = True                                                   # the next character is literal
        elif char == ",":                                                    # the end of one name
            names.append("".join(current))                                   # kept
            current = []                                                     # the next name
        else:                                                                # an ordinary character
            current.append(char)                                             # part of the name
    names.append("".join(current))                                           # the last name
    return [name.strip() for name in names if name.strip()]                  # empty ones dropped


def _sorted_unique(names: Iterable[str]) -> list[str]:
    """Each name once, sorted as a person reads a list (case aside, then exactly); the fake uses it too."""
    return sorted(set(names), key=lambda name: (name.casefold(), name))      # stable and readable


class FontLister:
    """Lists fonts; installs and reads none."""

    async def monospace_families(self) -> list[str] | None:
        """The family names, each once, sorted; None when `fc-list` is missing (the panel then offers a free-text
        field). Raises `FontListError` when it fails, hangs or prints something that is not UTF-8."""
        try:
            text = await _process.output_text((EXECUTABLE, *ARGS), _TIMEOUT_S, _MAX_BYTES)  # read-only
        except _process.Failed as failed:                                    # ran, and gave no readable list
            raise FontListError(str(failed), failed.raw) from failed         # typed, with the raw output
        if text is None:                                                     # no fc-list on this machine
            return None                                                      # the free-text field
        return _sorted_unique(name for line in text.splitlines() for name in _names(line))  # [] only when none
