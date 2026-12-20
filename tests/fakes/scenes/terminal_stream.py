"""The scene `terminal_stream` (`--scene terminal_stream`): the terminal's stream as Claude Code writes it, made up, so
that a check can see what the page draws and what a pty receives back at a start.

- One background row with a process, `ROW`, in `FOLDER`, which is on the fake disk (a start's folder is resolved
  there). The list is read every second.
- Every pty writes the start-up bytes of a new Claude Code screen (`START`): the screen cleared, the modes (focus
  reports and bracketed paste on), the banner drawn in block and quadrant glyphs, the prompt between two rules, a status
  line, then in one chunk the terminal queries Claude Code 2.1.333 sends, the device attributes query (DA1) last. The
  glyphs, the escape sequences and their order are those of a recording of a fresh session; every word is made up.
- A person's launch (`claude --bg …`) writes them, then reads what reaches it for half a second in the terminal's
  default mode (echo on: what arrives is echoed on its screen as typed text would be), records it in
  `launch-<n>.bin` of the app's folder, and ends with code 0. From the first read after that file exists, the list
  holds one new background session per launch, with a process: the start then selects and attaches it, as the real
  app does once Claude Code lists a new session.
- An attach (`claude attach <id>`) puts its terminal in raw mode with no echo, as Claude Code does before it asks
  anything, writes the same bytes, then records every byte it reads in `attach-<n>.bin` (n counts the attaches) and
  draws nothing more.
- A second row, `AGENTS`, shows a screen that works as Claude Code's does at a resize: its attach (a stand-in in
  Python, raw, no echo) draws a full screen, and at every SIGWINCH records the size it was told in `winch-<n>.txt`
  and draws the whole screen again in one write, as Claude Code 2.1.333 does (home, every line erased, home, every
  line drawn). Every resize the app asks of any pty is recorded in `resize-<n>.txt` (n counts the ptys).
- A third row, `GO`, is the trigger of `AGENTS`'s subagents: a `restart` of `GO` gives `AGENTS` one subagent that
  runs (its file written beside the conversation's), the next takes it away again, and so on; the strip under the
  terminal follows at the next read of the list.

The app's folder is made by `tempfile` under `TMPDIR`: a check that starts the fake app with its own `TMPDIR` reads the
recordings there. Every name, id and word is made up.
"""
from __future__ import annotations

import itertools                                                             # the opens, numbered
import json                                                                  # transcript lines
import sys                                                                   # the interpreter of a stand-in
from pathlib import Path                                                     # the app's folder

from ade.adapters.pty_bridge import Pty                                      # the real pty adapter
from tests.fakes.app import CatPty                                           # the app's own stand-ins
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/stream"                                                    # the row's folder, and a start's
ROW, AGENTS, GO = "00000031", "00000032", "00000039"                         # the listed rows
PROJECT = "-home-user-stream"                                                # their conversations' folder
SUBAGENT = "a00000000000000a1"                                               # the subagent a `restart` of `GO` gives
ORANGE, GREY, RULE = "\x1b[38;2;215;119;87m", "\x1b[38;2;153;153;153m", "\x1b[38;2;136;136;136m"  # as recorded
BLACK, PLAIN = "\x1b[48;2;0;0;0m", "\x1b[39m\x1b[49m"                        # the banner's ground; the defaults back
CLEAR = "\x1b[2J\x1b[3J\x1b[H\x1b[1;1H"                                      # the screen cleared, the cursor home
MODES = "\x1b[?25l\x1b[?2004h\x1b[?2031h\x1b[?1004h"                         # cursor hidden, paste, 2031, focus reports
TITLE = "\x1b]0;made-up title\x07"                                           # the window's title (drawn nowhere)
BANNER = (f"{ORANGE} ▐{BLACK}▛███▛█\x1b[12G{PLAIN}\x1b[1mMade-up\x1b[22m\r\r\n"
          f"{ORANGE}▝▜{BLACK}█████\x1b[49m█▀\x1b[12G{GREY}made-up model"
          f"\x1b[39m\r\r\n{ORANGE} ▝▝\x1b[7G▝▝\x1b[12G{GREY}~/stream\x1b[39m\r\r\n\r\r\n")
PROMPT = (f"{RULE}{chr(0x2500) * 40}\x1b[39m\r\r\n❯ \x1b[2mmade-up hint\x1b[22m\r\r\n"
          f"{RULE}{chr(0x2500) * 40}\x1b[39m\r\r\n")                         # the prompt between two rules
STATUS = (f"\x1b[3G\x1b[38;2;255;193;7m⏵⏵\x1b[6Gmade-up mode\x1b[24G{GREY}◐\x1b[26Gmade-up effort"
          "\x1b[39m\r\r\n")                                                  # the status line under it
QUERIES = "\x1b[>0q\x1b[?u\x1b]7501;?\x07\x1b[c"                             # one chunk, DA1 last
START = CLEAR + MODES + TITLE + BANNER + PROMPT + STATUS + QUERIES           # what each pty writes first
# the rows of the banner as the widget's buffer must hold them (blanks to the banner's last column), with each cell's
# ground: `b` the banner's black, `.` the palette's
BANNER_ROWS = (" ▐▛███▛█", "▝▜██████▀",
               " ▝▝   ▝▝")
BANNER_GROUND = ("..bbbbbb", "..bbbbb..", "........")
FOCUS_ON = "\x1b[?1004h"                                                     # the mode that makes the widget report focus
# a launch: the bytes, half a second of the default mode (echo on), what arrived made readable and recorded, its end
LAUNCH_LINE = 'printf "%s" "$1"; sleep 0.5; stty -icanon min 0 time 0; cat > "$2.part"; mv "$2.part" "$2"'
ATTACH_LINE = 'stty raw -echo; printf "%s" "$1"; exec cat > "$2"'           # raw, no echo; every byte read, recorded
# `AGENTS`'s attach: a full screen, drawn again whole at every SIGWINCH, each size it was told recorded (argv[1])
AGENTS_SCREEN = r"""
import fcntl, os, signal, struct, sys, termios, tty
tty.setraw(0)
def size():
    rows, cols = struct.unpack("hhhh", fcntl.ioctl(0, termios.TIOCGWINSZ, bytes(8)))[:2]
    return cols, rows
def screen(cols, rows):
    body = [f"made-up line {i} of a session at work, drawn whole at every resize" for i in range(1, rows - 3)]
    lines = [line[:cols] for line in body + ["\u2500" * cols, "\u276f made-up prompt", "\u2500" * cols]]
    return "\x1b[?25l\x1b[H" + "\x1b[2K\x1b[1B" * rows + "\x1b[H" + "\r\n".join(lines) + "\x1b[?25h"
def winch(*_):
    cols, rows = size()
    with open(sys.argv[1], "a") as told:
        told.write(f"{cols} {rows}\n")
    os.write(1, screen(cols, rows).encode())
signal.signal(signal.SIGWINCH, winch)
os.write(1, ("\x1b[2J\x1b[3J\x1b[H" + screen(*size())).encode())
while True:
    os.read(0, 1024)
"""


def started(n: int) -> dict:
    """The background entry the n-th launch gives, in the recorded shape, with a process."""
    return {"pid": 7300 + n, "id": f"{0xe0 + n:08x}", "cwd": FOLDER, "kind": "background",  # a live session
            "startedAt": 1794800000000 + n, "sessionId": f"00000000-0000-4000-8000-{0xe000 + n:012x}",
            "name": f"made-up started session {n}", "status": "idle", "state": "done"}  # waiting for its first prompt


def sid(key: str) -> str:
    """A row's made-up conversation id."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # unique per row


def listed(key: str, name: str) -> dict:
    """A row of the scene as `claude agents --json --all` lists it, with a process."""
    return {"pid": 7300 + int(key, 16), "id": key, "cwd": FOLDER, "kind": "background",  # a live session
            "startedAt": 1794790000000 + int(key, 16), "sessionId": sid(key), "name": name, "status": "idle",
            "state": "done"}                                                 # the fixture's field order


def prompt_line(text: str) -> bytes:
    """One transcript line: a person's prompt."""
    return json.dumps({"type": "user", "message": {"role": "user", "content": text}}).encode() + b"\n"


class Subagents:
    """`AGENTS`'s subagent, given and taken away by turns on the fake transcript reader."""

    def __init__(self, reader):
        """`AGENTS`'s conversation written, with no subagent."""
        self.reader = reader                                                 # the app's transcripts
        self.conversation = reader.write(sid(AGENTS), prompt_line("made-up prompt of a session"), PROJECT)
        self.path = None                                                     # the subagent's file, while given

    def toggle(self) -> None:
        """Give the subagent (its file written now, no `finished` flag: it runs), or take it away."""
        if self.path is None:                                                # none: one appears
            self.path = self.reader.add_subagent(self.conversation, SUBAGENT, prompt_line("made-up subtask"),
                                                 {"agentType": "Explore", "description": "made-up subtask"})
            return                                                           # the strip shows it at the next read
        for table in (self.reader.files, self.reader.metas, self.reader.written_at):  # its file and its meta
            table.pop(self.path, None)                                       # gone
        self.path = None                                                     # none again


class StreamCli(FakeClaudeCli):
    """The scene's `claude`: the three rows, then one new session per launch that has ended (its recording exists);
    a `restart` of `GO` gives or takes `AGENTS`'s subagent."""

    def __init__(self, root: Path, subagents: Subagents):
        """Nothing launched yet; `root` is the app's folder, where a launch records."""
        super().__init__(entries=[])                                         # replaced at every read
        self.root, self.subagents = root, subagents                          # the recordings' folder; the trigger's

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands now: a launch's session from the first read after it ended."""
        ended = len(list(self.root.glob("launch-*.bin")))                    # launches whose recording is complete
        rows = [listed(ROW, "made-up stream row"), listed(AGENTS, "made-up session with subagents"),
                listed(GO, "made-up trigger of the subagents")]              # the scene's rows
        self.entries = [*rows, *(started(n) for n in range(1, ended + 1))]   # the newest last
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def respawn(self, session: str, cwd: str):
        """`GO` gives or takes the subagent; recorded either way."""
        if session == GO:                                                    # the trigger
            self.subagents.toggle()                                          # one appears, or it goes
        return await super().respawn(session, cwd)                           # recorded with its line


class StreamPty(CatPty):
    """The pane's pty: a launch or an attach that writes `START` and records what reaches it; `AGENTS`'s screen;
    every resize asked of it recorded."""
    opens = itertools.count(1)                                               # every attach of this scene, numbered
    launches = itertools.count(1)                                            # every launch, numbered
    ptys = itertools.count(1)                                                # every pty, numbered

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Run the launch's or the attach's stand-in in the app's folder, its recording named by its number."""
        self.resizes = self._root / f"resize-{next(self.ptys)}.txt"          # where its resizes are recorded
        if "--bg" not in argv and argv[2] == AGENTS:                         # the session with subagents
            told = self._root / f"winch-{next(self.opens)}.txt"              # the sizes its program is told
            line = (sys.executable, "-I", "-c", AGENTS_SCREEN, str(told))    # Claude Code's redraw, in Python
            return await Pty.open(self, line, str(self._root), env, cols, rows)
        launch = "--bg" in argv                                              # a person's start
        name = f"launch-{next(self.launches)}.bin" if launch else f"attach-{next(self.opens)}.bin"  # its recording
        line = LAUNCH_LINE if launch else ATTACH_LINE                        # what it does
        await Pty.open(self, ("sh", "-c", line, "sh", START, str(self._root / name)), str(self._root), env, cols, rows)

    def resize(self, cols: int, rows: int) -> None:
        """Record the size asked, then tell the pty as the real adapter does."""
        if getattr(self, "resizes", None) is not None:                       # opened: its file is named
            with open(self.resizes, "a", encoding="utf-8") as asked:         # one line per resize asked
                asked.write(f"{cols} {rows}\n")                             # the size, changed or not
        super().resize(cols, rows)                                           # the ioctl; SIGWINCH on a change


def prepare(adapters, root: Path) -> None:
    """The scene's `claude` and pty, the folder on the fake disk, `AGENTS`'s conversation, a read every second."""
    adapters.cli = StreamCli(root, Subagents(adapters.transcripts))          # the rows, the launches, the trigger
    adapters.new_pty = lambda: StreamPty(root)                               # the stand-ins above
    adapters.fs.add_dir(FOLDER)                                              # a start's folder is resolved there
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a read every second
