"""What the use-case tests of the new-session panel's past conversations share: a rig whose home is reached through a
link of the fake disk (as `/home` is on this machine), a folder of past conversations of every kind the rule must
tell apart, the commands as the panel sends them, and the resume lines read back. Nothing here runs `claude`; nothing
is read outside the fakes.
"""
from __future__ import annotations

import json                                                                  # transcript lines
from pathlib import Path                                                     # the test's folder

from ade.model.record import HIDDEN, Entry, Record                           # a conversation the app hides
from ade.usecases.commands.table import PAGE_CALLER                          # the panel's caller
from tests.fakes.record_store import FakeRecordStore                         # `record.json` in memory
from tests.usecases.rig import Rig, entry                                    # the real wiring; made-up entries

OTHER = "/home/user/project-1"                                               # another folder (the rig's disk has it)
WALL = 1_800_000_000.0                                                       # the fake clock's wall time


def sid(tag: str) -> str:
    """A made-up conversation id whose first eight characters are `tag` (an unnamed row's name)."""
    return f"{tag:0>8}-0000-4000-8000-000000000000"                          # unique per tag


RUN, HID, SUB, UNREAD, TWICE, LINKED, NOPROMPT, NEW, OLD, ELSE = (sid(t) for t in (
    "00000a01", "00000a02", "agent-x1", "00000a04", "00000a05", "00000a06", "00000a07", "00000a08", "00000a09",
    "00000a0a"))                                                             # every case of the rule, by name


class Unreadable:
    """A transcript the system refuses to read: the fake reader's `read_start` raises as `open` would."""

    def __len__(self) -> int:
        """Its size, as `stat` would say."""
        return 1                                                             # one byte, never given

    def __getitem__(self, cut: slice) -> bytes:
        """Any read is refused."""
        raise PermissionError(13, "Permission denied")                       # as the real `open` raises it


def line(cwd: str, text: "str | None") -> bytes:
    """One transcript line: a person's prompt `text` run in `cwd`, or an assistant line with no text (None)."""
    data = ({"type": "user", "cwd": cwd, "message": {"role": "user", "content": text}} if text is not None else
            {"type": "assistant", "cwd": cwd, "message": {"role": "assistant", "content": []}})  # no prompt
    return json.dumps(data).encode() + b"\n"                                 # ended


def hidden_record(folder: str) -> FakeRecordStore:
    """`record.json` as the last run wrote it: `HID` hidden an hour ago, labelled."""
    kept = Entry(session_id=HID, id="00000a02", pid=None, kind="background", name="made-up name", label="made-up label",
                 cwd=folder, first_started_at=1794508000000, last_listed=WALL - 3600, state=HIDDEN,
                 hidden_at=WALL - 3600)                                      # hidden, no longer listed
    return FakeRecordStore(Record(None, {HID: kept}))                       # the file


async def folder_rig(tmp_path: Path, claim=None) -> tuple[Rig, str]:
    """The rig and the chosen folder `<tmp>/var/home/garden` (the home `<tmp>/home` is a link to `<tmp>/var/home`):
    `RUN` listed in it (running), a row in `OTHER`, and the transcripts, oldest first: `OLD`, `ELSE` (another folder),
    `RUN`'s (held), `HID`'s (hidden), an old-layout subagent's file, `UNREAD` (refused), `TWICE` in two project folders,
    `LINKED` (started in the link's spelling), `NOPROMPT`, `NEW`; `NEW` last written two hours ago. `claim`: the
    record's claim policy (None: the fakes', every listed row own; `model.own.claimed`: the real rule)."""
    folder = str(tmp_path / "var" / "home" / "garden")                       # as the list writes it
    linked = str(tmp_path / "home" / "garden")                               # the same, through the link
    rows = [entry("00000a01", cwd=folder, sessionId=RUN), entry("00000001", cwd=OTHER)]  # one running here
    rig = Rig(tmp_path, rows, claim=claim, record=hidden_record(folder))     # the backend over the fakes
    rig.fs.add_dir(folder)                                                   # the folder exists, resolved
    rig.fs.add_link(str(tmp_path / "home"), str(tmp_path / "var" / "home"))  # the home is a link
    reader, project = rig.transcripts_reader, "-var-home-garden"             # the transcripts; their folder
    for session, cwd, text, where in ((OLD, folder, "made-up oldest question", project),
                                      (ELSE, OTHER, "made-up question elsewhere", "-home-user-project-1"),
                                      (RUN, folder, "made-up running question", project),
                                      (HID, folder, "made-up hidden question", project),
                                      (SUB, folder, "made-up subagent task", project),
                                      (UNREAD, folder, "never read", project),
                                      (TWICE, folder, "made-up question asked twice", project),
                                      (TWICE, folder, "made-up question asked twice", "-var-home-garden-sub"),
                                      (LINKED, linked, "made-up question through the link", "-home-garden"),
                                      (NOPROMPT, folder, None, project),
                                      (NEW, folder, "made-up newest question", project)):
        path = reader.write(session, line(cwd, text), project=where)         # written in this order
    reader.written_at[path] = WALL - 7200                                    # `NEW`, two hours ago
    unread = next(p for p in reader.files if p.name == f"{UNREAD}.jsonl")    # the refused one
    reader.files[unread] = Unreadable()                                      # its read fails
    await rig.sessions.load_record()                                         # what the last run kept
    await rig.sessions.poll_once()                                           # the list read
    return rig, folder                                                       # for the case


async def listing(rig: Rig, folder: str, caller=PAGE_CALLER) -> dict:
    """`resumable folder`, as the panel sends it once a folder is chosen; the table's answer."""
    return await rig.table.call("resumable", {"folder": folder}, caller)     # the answer


def resumed(rig: Rig) -> list:
    """The resume lines run, as (argv, cwd)."""
    return [(list(l.argv), l.cwd) for l in rig.cli.lines if l.argv[1:2] == ("--resume",)]  # every one
