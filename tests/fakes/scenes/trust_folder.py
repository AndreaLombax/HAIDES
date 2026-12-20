"""The scene `trust_folder` (`--scene agents_row --scene trust_folder`): a folder Claude Code does not trust. Every
name, id, line and folder is made up.

Over `agents_row` (`GARDEN` has two past conversations; the list read every second): Claude Code does not trust
`GARDEN`. A resume there with no pty (the panel's pick) answers Claude Code's refusal, «Workspace not trusted…»
(`FakeClaudeCli.untrusted`). The same line in the pane's pty runs a stand-in of Claude Code's trust dialog: it draws
`QUESTION` and reads one byte: ↵ is «yes» (the folder is trusted from then on, the conversation is listed as a
background session, `RESUMED`, and the line ends with code 0); any other byte is «no» (`REFUSED_WORDS`, code 1). The
bytes reach the stand-in through the real adapter's one write; the scene only watches them on their way.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.adapters.pty_bridge import Pty                                      # the real pty adapter
from tests.fakes.scenes.agents_row import GARDEN, T, AgentsPty               # the scene under this one

QUESTION = "made-up: Do you trust the files in this folder? 1. Yes, proceed  2. No, exit"  # the dialog's stand-in
REFUSED_WORDS = "made-up: the folder was not trusted"                        # a «no» prints this, then ends
RESUMED = "0000a0e1"                                                         # the resumed session's short id
DIALOG = ("sh", "-c", "stty raw -echo && printf '\\033[0m%s\\r\\n' \"$0\" && c=$(dd bs=1 count=1 2>/dev/null) && "
          "[ \"$c\" = \"$(printf '\\r')\" ] || { printf '%s\\r\\n' \"$1\"; exit 1; }", QUESTION, REFUSED_WORDS)


class TrustPty(AgentsPty):
    """`agents_row`'s stand-in, whose resume line in a folder the fake `claude` does not trust is the dialog's."""

    def __init__(self, root: Path, cli):
        """`cli` is the fake `claude`, whose folders and list a «yes» changes."""
        super().__init__(root)                                               # `agents_row`'s
        self._cli, self._asking = cli, None                                  # the list; the dialog's line, or None

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """A resume in an untrusted folder runs the dialog's stand-in; any other line, `agents_row`'s."""
        if "--resume" not in argv or cwd not in self._cli.untrusted:         # not the dialog
            return await super().open(argv, cwd, env, cols, rows)            # as `agents_row` opens it
        self._asking = (list(argv), cwd)                                     # the conversation and its folder
        await Pty.open(self, DIALOG, str(self._root), env, cols, rows)       # the real adapter runs the stand-in

    def feed_pty(self, data: bytes) -> None:
        """The person's bytes, written as the real adapter writes them; the first one answers the dialog."""
        if self._asking is not None and data[:1] == b"\r":                   # «yes»
            argv, cwd = self._asking                                         # what was resumed, and where
            self._cli.untrusted.discard(cwd)                                 # trusted from now on
            self._cli.entries = [*self._cli.entries, resumed(argv[argv.index("--resume") + 1], cwd)]  # listed
        self._asking = None                                                  # answered once
        super().feed_pty(data)                                               # the one write, unchanged


def resumed(session_id: str, cwd: str) -> dict:
    """The background entry a resume lists: the conversation's own id, in its folder, started now."""
    return {"pid": 7611, "id": RESUMED, "cwd": cwd, "kind": "background", "startedAt": T + 60000,
            "sessionId": session_id, "name": "made-up resumed", "status": "idle", "state": "done"}  # as listed


def prepare(adapters, root: Path) -> None:
    """`GARDEN` not trusted; every pty the dialog's stand-in beside `agents_row`'s (given before this scene)."""
    adapters.cli.untrusted.add(GARDEN)                                       # Claude Code refuses it without a pty
    adapters.new_pty = lambda: TrustPty(root, adapters.cli)                  # the dialog in the pane
