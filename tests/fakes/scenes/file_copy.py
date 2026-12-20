"""The scene `file_copy` (`--scene files --scene file_copy`): what the file pane's copy control copies, over the scene
`files`' checkout (its changed files: `billing/config/loader.py` modified, `billing/config/parser.py` untracked,
`billing/config/legacy.py` deleted and on no disk). Under `copy/`, each file a case of the copy:

- `ENDS` ends in one newline, `NO_END` ends in none, `TABBED` holds a tab, `CRLF` ends its lines with `\\r\\n`;
- `EMPTY` holds nothing; `BINARY` is not text (a NUL in it);
- `LONG` is longer than the backend's cap (`model/settings.FILE_MAX_BYTES`): its read is cut, mid-line.

Every value here is made up.

    .venv/bin/python -m tests.fakes.app --scene files --scene file_copy
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.settings import FILE_MAX_BYTES                                # the backend's cap

ENDS = "copy/ends.txt"                                                       # one final newline
NO_END = "copy/no-end.txt"                                                   # no final newline
TABBED = "copy/tabbed.py"                                                    # a tab inside a line
CRLF = "copy/crlf.txt"                                                       # lines ended with `\r\n`
EMPTY = "copy/empty.txt"                                                     # nothing in it
BINARY = "copy/image.bin"                                                    # not text
LONG = "copy/long.txt"                                                       # longer than the cap
TEXTS = {ENDS: "made-up first line\nmade-up second line\n",                  # what each text file holds
         NO_END: "made-up first line\nmade-up second line",
         TABBED: "def made_up():\n\treturn 1\n",
         CRLF: "made-up one\r\nmade-up two\r\n",
         EMPTY: "",
         LONG: ("made-up long line " + "x" * 81 + "\n") * (FILE_MAX_BYTES // 100 + 500)}  # 100 bytes a line, past it


def prepare(adapters, root: Path) -> None:
    """The copy's files on the scene `files`' disk (that scene first)."""
    fs = adapters.fs                                                         # the scene `files`' checkout
    for path, text in TEXTS.items():                                         # each text file
        fs.add_file(path, text)                                              # as on disk
    fs.add_file(BINARY, b"\x89made-up\x00image")                             # a NUL: not text
