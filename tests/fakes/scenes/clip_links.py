"""The scene `clip_links` (`--scene clip_links`): copy on select and paste on a right press where the program in the
shell's drawer asked for mouse reports, and links on the screen of a session that keeps drawing.

- The listed rows' folders are on the fake disk, so that the person's shell can start in them (as the scene `shell`
  does). The shell's stand-in asks for the mouse before it echoes, as vim, htop or tmux do: it prints VT200 mouse
  tracking (`?1000h`) and the SGR encoding (`?1006h`), then runs `cat -v` in raw mode, so that a mouse report the
  widget sends comes back as text (`^[[<2;…M` for a right press) and a paste comes back as the bytes the pty received.
- The session's attach stand-in draws as Claude Code does while it works (the recorded sessions write to the screen
  six to ten times a second then): it rewrites a counter on the first row ten times a second, the cursor put back
  each time, and echoes what it receives with `cat -v` from the third row on. No mouse asked there.

    .venv/bin/python -m tests.fakes.app --scene clip_links
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.app import CatPty                                           # `cat -v`, and the launch that ends

MODES = "\\033[?1000h\\033[?1006h"                                           # mouse tracking, SGR reports (printf)
MOUSE_CAT = ("sh", "-c", f"stty raw -echo && printf '{MODES}' && exec cat -v")  # the two modes, then as received
TICK = "printf '\\033[s\\033[1;1Hworking %s\\033[u' \"$i\""                  # the counter on row 1, the cursor kept
BUSY_CAT = ("sh", "-c", "stty raw -echo; printf '\\033[0m\\r\\n\\r\\n'; "    # raw, two rows down
            f"(i=0; while :; do {TICK}; i=$((i+1)); sleep 0.1; done) & exec cat -v")  # ten writes a second, echoed


class ClipPty(CatPty):
    """The fake composition's pty: a launch prints and ends; an attach draws ten times a second and echoes; the shell
    (any other line) asks for the mouse, then echoes."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Open the stand-in for `argv`, in the fake app's own folder, with the given size and environment."""
        if "--bg" in argv:                                                   # a launch: as the fake app's
            await super().open(argv, cwd, env, cols, rows)                   # unchanged
            return                                                           # done
        line = BUSY_CAT if "attach" in argv else MOUSE_CAT                   # the session's, or the shell's
        await super(CatPty, self).open(line, str(self._root), env, cols, rows)  # the real pty, on the stand-in


def prepare(adapters, root: Path) -> None:
    """Every listed row's folder made on the fake disk; every pty the one above."""
    for entry in adapters.cli.entries:                                       # the rows as listed now
        if isinstance(entry.get("cwd"), str):                                # a folder named
            adapters.fs.add_dir(entry["cwd"])                                # there, for the shell's start
    adapters.new_pty = lambda: ClipPty(root)                                 # the session draws, the shell asks
