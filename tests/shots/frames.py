"""The pictures of the README and of `docs/guide.md`, as a table: one row per file of `docs/images/`. Pure: no I/O.

Each row names the fake app's scenes, the palette, the window's size, the session row pressed, and the steps that
bring the window to its picture, in order. A step is a pair `(what, value)`:

- `("type", line)`: the line typed into the session's terminal (the fake's `cat -v` pty), padded with spaces to the
  terminal's width so that the next line starts at its left edge;
- `("key", key)`: one key of the list's key map pressed while the list has the keys;
- `("back", "")`: Ctrl+Q, the keys given back to the list;
- `("command", json)`: one command of the table, as the page posts it (`name` and `args`, written out as JSON);
- `("panel", name)`: the panel `name` opened, as a press on its control opens it;
- `("click", selector)`: a press in the middle of the first shown element that matches;
- `("wait", expression)`: a page condition that must hold before the next step.

Every session, folder, branch and line is the fake's own, made up. The terminal shows plain lines that start with
`>`: never Claude Code's launch header, banner, mascot or spinner, and nothing of Anthropic's.
"""
from __future__ import annotations

from typing import NamedTuple                                                # one row of the table

SIZE = (1280, 800)                                                           # a window's picture: the README shows it at 640
LARGEST = (1440, 900)                                                        # no picture is bigger than this window
ROW = "0000000d"                                                             # the scene's third row, «write the api guide»
PALETTES = ("haides", "haides-light", "dark", "light")                       # the four built in, in the panel's order
LINES = ("> made-up prompt: write the api guide from the notes in docs/",
         "> made-up reply: the guide has four sections; two files changed",
         "> made-up prompt: add a page on the links and run the tests")       # what the terminal shows
TERMINAL = tuple(("type", line) for line in LINES)                           # the three lines, typed
DRAWN_TREE = ("wait", "!!document.querySelector('#files .tree-line')")       # the Files tree drawn


class Frame(NamedTuple):
    """One picture: its file name, the fake app's scenes, the palette, the window's size, the row, the steps."""
    name: str                                                                # the file under docs/images
    scenes: tuple[str, ...]                                                  # `--scene` names, in order
    palette: str                                                             # a built-in palette's name
    size: tuple[int, int]                                                    # the window's width and height
    row: str                                                                 # the session row pressed first
    steps: tuple[tuple[str, str], ...]                                       # what brings the window there


def command(name: str, args: str) -> tuple[str, str]:
    """The step that posts the command `name` with `args` (a JSON object, written out)."""
    return ("command", '{"name": "%s", "args": %s}' % (name, args))          # as the page posts it


def window(name: str, palette: str, *steps: tuple[str, str]) -> Frame:
    """A picture of the scene `whole` at the README's size, its third row pressed, then `steps`."""
    return Frame(name, ("whole",), palette, SIZE, ROW, (DRAWN_TREE, *steps))  # the same start for each


FRAMES: tuple[Frame, ...] = (
    window("window.png", "haides", *TERMINAL),                               # the README's one picture
    *(window(f"palette-{name}.png", name, *TERMINAL) for name in PALETTES),  # the same window, four palettes
    window("import.png", "haides", ("click", ".menu-settings"),
           ("wait", "document.querySelectorAll('.settings-themes .settings-name').length === 4"),
           ("click", ".settings-box-more-row .settings-fold"),             # «More» opened: the import is in it
           ("wait", "(document.querySelector('.settings-import').scrollIntoView({block: 'center'}), true)"),
           ("click", ".settings-import"),
           ("wait", "!!(document.querySelector('.settings-imports') || {}).offsetParent")),  # Settings, Import open
    window("new-session.png", "haides", ("key", "n"),
           ("wait", "!!document.querySelector('.panel-new')")),               # the new-session panel
    window("session-alone.png", "haides", *TERMINAL, ("back", ""), ("key", "f"),
           ("wait", "document.getElementById('bar').hidden")),               # the session takes the window
    window("diff.png", "haides", command("tab", '{"tab": "diff"}'),
           ("wait", "!!document.querySelector('#diff-tab .diff-file')")),  # the Diff tab
    window("files.png", "haides", command("open-file", '{"path": "guide/build.py"}'),
           ("wait", "!!document.querySelector('#filepane .file-lines')"), *TERMINAL),  # a file open beside
    window("about.png", "haides", ("panel", "about"),
           ("wait", "!!document.querySelector('.panel-about')")),             # About, its placeholders as they are
)


def names() -> tuple[str, ...]:
    """The file names of the table, in its order."""
    return tuple(frame.name for frame in FRAMES)                             # the contract with the documents


def typed(frames: tuple[Frame, ...] = FRAMES) -> tuple[str, ...]:
    """Every text the table types or posts: the terminal's lines, the keys, the commands' JSON."""
    return tuple(value for frame in frames for what, value in frame.steps if what in ("type", "key", "command"))
