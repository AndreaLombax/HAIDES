"""The scene `osc_links` (`--scene osc_links`): a terminal's own links (OSC 8, the escape a program writes to make a
word a link) on the session's screen and in the shell's drawer. Every pty of the app but a launch prints two links
first, then runs the fake composition's `cat -v` in raw mode: one whose visible text is its address, one whose visible
text is a word. The listed rows' folders are on the fake disk, so that the shell can start in them (as the scene
`shell` does). Every address and word is made up.

    .venv/bin/python -m tests.fakes.app --scene osc_links
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.app import CatPty                                           # `cat -v`, and the launch that ends

SHOWN = "https://made-up.invalid/osc-shown"                                  # a link that shows its address
HIDDEN = "https://made-up.invalid/osc-word"                                  # a link behind a word
WORD = "made-up-word"                                                        # the word it shows
LINK = "\\033]8;;{uri}\\007{text}\\033]8;;\\007"                             # OSC 8 for printf, ended by BEL
LINKS = " ".join((LINK.format(uri=SHOWN, text=SHOWN), LINK.format(uri=HIDDEN, text=WORD)))  # both, on one row


class LinksPty(CatPty):
    """The fake composition's pty, whose attach and shell print the two links, then echo with `cat -v`."""
    CAT = ("sh", "-c", f"stty raw -echo && printf '\\033[0m{LINKS}\\r\\n' && exec cat -v")  # the links, then as received


def prepare(adapters, root: Path) -> None:
    """Every listed row's folder made on the fake disk; every pty the one above."""
    for entry in adapters.cli.entries:                                       # the rows as listed now
        if isinstance(entry.get("cwd"), str):                                # a folder named
            adapters.fs.add_dir(entry["cwd"])                                # there, for the shell's start
    adapters.new_pty = lambda: LinksPty(root)                                # the session and the shell print them
