"""The scene `loader` (`--scene loader`): two
attaches that hold their first bytes back, made up, so that the card «Attaching…» is seen over an open pty.

- `SLOW`, «your turn»: its attach writes nothing for `SLOW_HOLD_S`, then its first screen and a prompt.
- `ASKS`, a question at the end of its turn (blocked, idle, nothing in `waitingFor`, a prompt and an answer in its
  conversation: «needs you»): its attach writes nothing for `ASKS_HOLD_S`, longer than the loader's bound, so that the
  widget is shown blank after it and the question is looked at only then.

The pty and the terminal socket are real (`sh`, `cat -v`), as in the app. The list is read every second. Every name
and path is made up; the line shapes are those recorded in `tests/fixtures/transcript-tools.json`.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.adapters.pty_bridge import Pty                                      # the real pty, opened on a line
from tests.fakes.app import CatPty                                           # `cat -v` for every other line
from tests.fakes.scenes.agent_view import answer, line, prompt, sid          # recorded line shapes, re-aimed

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/loader"                                                    # both rows' folder
SLOW, ASKS = "00000061", "00000062"                                          # the rows' keys
SLOW_HOLD_S, ASKS_HOLD_S = 1.5, 8                                            # how long each attach says nothing
FIRST_SCREEN = "made-up first screen of a slow attach"                       # `SLOW`'s first bytes
LINES = {SLOW: f"stty raw -echo; sleep {SLOW_HOLD_S}; printf '{FIRST_SCREEN}\\r\\n> '; exec cat -v",
         ASKS: f"stty raw -echo; sleep {ASKS_HOLD_S}; exec cat -v"}          # each attach's own line


def entries() -> list[dict]:
    """The two rows as `claude agents --json --all` lists them, each with a process."""
    def row(key: str, name: str, state: str) -> dict:                        # one background entry
        return {"pid": 6000 + int(key, 16), "id": key, "cwd": FOLDER, "kind": "background",
                "startedAt": 1794900000000 + int(key, 16), "sessionId": sid(key), "name": name, "status": "idle",
                "state": state}                                              # the fixture's field order
    return [row(SLOW, "made-up slow attach", "done"), row(ASKS, "made-up asks under the loader", "blocked")]


class LoaderPty(CatPty):
    """The scene's pty: the two attaches above on their own lines; `cat -v` (and the app's launch line) otherwise."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Open the stand-in for `argv`."""
        held = None if "--bg" in argv else LINES.get(argv[2])                # an attach of one of the two rows
        if held is None:                                                     # the app's own stand-ins
            return await super().open(argv, cwd, env, cols, rows)            # `cat -v`, or the launch that ends
        await Pty.open(self, ("sh", "-c", held), str(self._root), env, cols, rows)  # the scene's line


def prepare(adapters, root: Path) -> None:
    """The two rows, `ASKS`' conversation (a prompt, then a question), their pty, a read of the list every second."""
    adapters.cli.entries = entries()                                         # what every read of the list says
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.transcripts.write(sid(ASKS), line(prompt("made-up prompt that gets a question back"))
                               + line(answer("made-up question: which of the two should I keep?")), "-home-user-loader")
    adapters.new_pty = lambda: LoaderPty(root)                               # the lines above
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
