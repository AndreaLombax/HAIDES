"""A folder's past conversations, as the new-session panel lists them to be resumed (the person's request: «The
"resume" (claude --resume) functionality … i guess it can go into the plus icon»). Pure: which transcripts are listed,
in what order, with what words.

A conversation is the folder's when the first `cwd` its transcript's start records (where it started) is the chosen
folder: compared as written, and against both spellings of the home (`model.session.shown_path`; on this machine
`/home` is a link) and of the folder itself (as given, and resolved). One row per conversation: the newest file when
two project folders hold it. Not listed: a conversation a row of the list holds now (listed by Claude Code, or drawn
asleep: its row opens it), a subagent's transcript, a start that holds no prompt. A conversation the app hides is
listed with the word `hidden`. What was not read is said in words, never left out in silence: the files the bound left
unsearched, the files that could not be read.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # what a transcript's start says
from pathlib import PurePosixPath                                            # a folder's name; a last slash
from typing import Collection, Mapping, Sequence, TypedDict                  # read-only inputs; the pushed shapes

from ade.model.history_state import since_words                              # «2h ago», as the history says it
from ade.model.record import HIDDEN, Entry                                   # a hidden entry; the app's own entries
from ade.model.session import shown_path                                     # a folder against the home's spellings
from ade.model.transcript import (TranscriptShapeError, first_prompt, has_prompt, parse_line,  # one line's rules
                                  split_complete_lines)                      # the complete lines of a read

RESUMABLE_SHOWN = 50                                                         # rows listed at most, the newest
RESUMABLE_READ_MAX = 500                                                     # transcript files read at most per opening
SUBAGENT_PREFIX = "agent-"                                                   # a subagent's file name, in older layouts
HIDDEN_WORD = "hidden"                                                       # the dim word of a conversation the app hides
ID_SHOWN = 8                                                                 # an unnamed conversation's id characters shown


@dataclass(frozen=True)
class Opening:
    """What a transcript's start says: where its conversation started, and its first prompt's opening words."""
    session_id: str                                                          # the file's name without `.jsonl`
    cwd: str | None                                                          # the first `cwd` a line records; None: none
    prompt: str | None                                                       # `model.transcript.first_prompt`; None: none
    written_at: float | None                                                 # the file's last write, wall-clock seconds


class ResumableState(TypedDict):
    """A past conversation as the panel draws it, in the history's row: `name · folder · since`, the prompt under it."""
    session_id: str                                                          # what `resume` takes
    name: str                                                                # the app's label or name for it, else its id's start
    folder: str                                                              # the folder's name, as the history names it
    since: str                                                               # how long ago its file was last written
    prompt: str                                                              # its first prompt's opening words
    mark: str                                                                # `hidden` for one the app hides, else ""


class ResumeListState(TypedDict):
    """The answer of `resumable`: the rows, newest first, and the dim line that says what was not read."""
    rows: list[ResumableState]                                               # fifty at most
    note: str                                                                # «n older files not searched · n could not be read», or ""


def to_read(session_ids: Sequence[str]) -> list[int]:
    """The places in `session_ids` (the files' conversations, the newest file first) worth reading: each conversation's
    first, newest file, once; never a subagent's file (`agent-…`)."""
    seen: set[str] = set()                                                   # conversations met already
    places = []                                                              # in the files' order
    for place, session_id in enumerate(session_ids):                         # newest first
        if session_id in seen or session_id.startswith(SUBAGENT_PREFIX):     # an older copy, or a subagent's
            continue                                                         # never read
        seen.add(session_id)                                                 # its newest file is this one
        places.append(place)                                                 # read
    return places                                                            # in order


def opening(session_id: str, start: bytes, written_at: float | None) -> Opening:
    """What the start of a transcript says (at most `model.transcript.START_READ_BYTES` of it; its cut last line
    dropped): the first `cwd` a line records and the first prompt's opening words, read until both are known. A line
    that does not parse gives nothing. Shares nothing: a worker thread may run it."""
    cwd, prompt = None, None                                                 # nothing seen yet
    for raw in split_complete_lines(start)[0]:                               # each complete line, from the start
        try:
            line = parse_line(raw)                                           # one JSON object
        except TranscriptShapeError:                                         # cut or damaged
            continue                                                         # gives nothing
        found = line.get("cwd")                                              # where the line ran
        cwd = cwd or (found if isinstance(found, str) and found else None)   # the first one wins
        prompt = prompt or (first_prompt([raw]) if has_prompt([line]) else None)  # the first prompt wins
        if cwd and prompt:                                                   # both known
            break                                                            # the rest is never parsed
    return Opening(session_id, cwd, prompt, written_at)                      # as read


def _key(path: str, homes: Sequence[str]) -> str:
    """A folder as compared: `~/rest` under either spelling of the home, else as written; a last slash dropped."""
    return str(PurePosixPath(shown_path(path, homes)))                       # `/a/b/` and `/a/b` are one folder


def same_folder(cwd: str, spellings: Sequence[str], homes: Sequence[str]) -> bool:
    """True when `cwd` (as a transcript wrote it) is the chosen folder: one of its `spellings` (as given, and resolved
    on disk), or the same once each is read against both spellings of the home (`homes`)."""
    key = _key(cwd, homes)                                                   # the transcript's folder
    return any(cwd == s or key == _key(s, homes) for s in spellings)         # as written, or through the home


def listed(found: Opening, spellings: Sequence[str], homes: Sequence[str], held: Collection[str]) -> bool:
    """Whether a conversation's start makes it a row: a prompt, a first `cwd` that is the chosen folder, and no row of
    the list holding it now (`held`: listed, or drawn asleep)."""
    return (found.prompt is not None and found.cwd is not None and found.session_id not in held
            and same_folder(found.cwd, spellings, homes))                    # every condition


def note_words(unsearched: int, unreadable: int) -> str:
    """The dim line under the rows: how many older files the bound left unsearched, how many could not be read; ""
    when every file was read."""
    parts = []                                                               # in this order
    if unsearched:                                                           # the bound stopped the search
        parts.append(f"{unsearched} older file{'' if unsearched == 1 else 's'} not searched")
    if unreadable:                                                           # some failed
        parts.append(f"{unreadable} could not be read")                      # counted, never hidden
    return " · ".join(parts)                                                 # one line


def resumable_row(found: Opening, entry: Entry | None, now: float) -> ResumableState:
    """One row: the app's label or name for the conversation when it keeps an entry, else its id's first characters;
    the folder's name; how long ago its file was last written (nothing when not known); `hidden` for one it hides."""
    folder = PurePosixPath(found.cwd or "").name or (found.cwd or "")        # as the history names a folder
    name = (entry.label or entry.name) if entry is not None else None        # the app's words for it, if any
    since = since_words(now - found.written_at) if found.written_at is not None else ""  # «2h ago»
    mark = HIDDEN_WORD if entry is not None and entry.state == HIDDEN else ""  # the history holds it
    return ResumableState(session_id=found.session_id, name=name or found.session_id[:ID_SHOWN], folder=folder,
                          since=since, prompt=found.prompt or "", mark=mark)  # drawn as it is


def resume_list(rows: Sequence[Opening], entries: Mapping[str, Entry], now: float, unsearched: int,
                unreadable: int) -> ResumeListState:
    """The answer: the listed starts in their order (newest first), at most `RESUMABLE_SHOWN`, each drawn with the
    app's entry for its conversation, and the dim line (`note_words`)."""
    shown = [resumable_row(r, entries.get(r.session_id), now) for r in rows[:RESUMABLE_SHOWN]]  # the newest fifty
    return ResumeListState(rows=shown, note=note_words(unsearched, unreadable))  # with what was not read
