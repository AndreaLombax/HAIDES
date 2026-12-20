"""Artifacts, subagents, touched paths and permission mode of a session, re-read as its files grow.

Each transcript is read from the last offset when its size changes (`reader.read_from`), piece by piece, at most
`TRANSCRIPT_PIECE_BYTES` at once (one real conversation was 292 MB); each piece is split and digested
(`model.transcript.digest`) in a worker thread, and merged into the file's facts on the loop. A row is given whole:
its `session_id` is taken again at every call (the follow rule).

What a file said so far is kept as the facts the rules need (a prompt was seen, the paths edited, the lines that
publish a page, the last permission mode, the folders it ran in), never as the lines themselves: a transcript can
be large. The one exception is the cover: a selected row with no process shows its conversation's last
lines (`model.transcript.last_text`, read from the file's end, at most `END_READ_BYTES`), put as `panels.cover` by
`follow`, emptied by `let_go` and once the row runs; never logged. A line that does not parse is kept as the file's
`Problem`, never skipped in silence. One read at a time per file, never one for the backend: the selected row's
small file never waits behind another row's large one.
"""
from __future__ import annotations

import asyncio                                                               # one reader at a time per file; threads
from dataclasses import dataclass, field                                     # what one file said
from pathlib import Path                                                     # a transcript's place
from typing import Mapping, Sequence                                         # parsed lines; rows

from ade.adapters.clock import Clock                                         # the wall clock of a subagent's mark
from ade.adapters.log import Log                                             # events
from ade.adapters.transcript_reader import TranscriptReader                  # the files
from ade.model.session import Row                                            # a session
from ade.model.settings import TRANSCRIPT_PIECE_BYTES                        # a read's bound: a shorter read is the end
from ade.model.state import ArtifactState, Problem, StripState               # what the page receives
from ade.model.subagent import (Item, StripEntry, items, strip_entry, strip_order,  # the strip and a subagent's view
                                works_elsewhere)
from ade.model.transcript import (Artifact, Digest, TranscriptShapeError, artifacts, digest,  # the rules
                                  last_text, parse_line, split_complete_lines)
from ade.model.worked_paths import settle                                    # calls paired with their results
from ade.usecases.view import ViewHub                                        # where the panels are pushed

RAW_MAX_CHARS = 2000                                                         # what a problem shows of a line it could not read


@dataclass
class _File:
    """What one transcript said up to `offset`; `tail` is a cut last line, kept for the next read."""
    offset: int = 0                                                          # bytes read
    tail: bytes = b""                                                        # an incomplete last line
    prompt: bool = False                                                     # a prompt was seen
    edited: dict[str, None] = field(default_factory=dict)                    # paths edited, in order of first edit
    links: list[Mapping[str, object]] = field(default_factory=list)          # frame lines; connector halves, cut
    mode: str | None = None                                                  # the last permission mode
    cwds: dict[str, None] = field(default_factory=dict)                      # the folders its lines ran in
    problem: Problem | None = None                                           # the first line that did not parse
    turns: int = 0                                                           # its `user` and `assistant` lines
    pending: dict[str, str] = field(default_factory=dict)                    # file tools' calls with no result yet
    worked: tuple[str, ...] = ()                                             # paths worked on, in order of first success


def _digested(tail: bytes, data: bytes) -> tuple[Digest, bytes]:
    """In a worker thread: the complete lines of `tail + data` digested, and the cut last line for the next piece."""
    lines, rest = split_complete_lines(tail + data)                          # a line cut between pieces stays whole
    return digest(lines), rest                                               # what they say; what waits


def _parsed(tail: bytes, data: bytes, name: str) -> tuple[list[Mapping[str, object]], bytes]:
    """In a worker thread: the complete lines of `tail + data` parsed (a subagent's view), and the cut last line; a
    line that does not parse raises `ValueError` naming the file (never skipped in silence)."""
    lines, rest = split_complete_lines(tail + data)                          # complete lines only
    out = []                                                                 # the lines that read
    for raw in lines:                                                        # each line
        try:
            out.append(parse_line(raw))                                      # a JSON object
        except TranscriptShapeError as error:                                # not one: said in the view
            raise ValueError(f"{name}: {error.reason}") from error           # named
    return out, rest                                                         # parsed; what waits


def _cover_text(data: bytes, start: int) -> list[str]:
    """In a worker thread: the cover of a file's end read from `start` (its first line dropped when the read did not
    begin at 0: it is cut)."""
    lines, _rest = split_complete_lines(data)                                # complete lines; a line being written waits
    return last_text(lines[1:] if start else lines)                          # the conversation's last words


def _merge(facts: _File, found: Digest, name: str) -> None:
    """Add what one piece said to what the file said so far, each fact as its rule keeps it (on the loop)."""
    facts.prompt = facts.prompt or found.prompt                              # once seen, a prompt stays seen
    facts.edited.update(dict.fromkeys(found.edited))                         # first edit keeps its place
    facts.links.extend(found.links)                                          # kept whole: titles merge by the rule
    facts.mode = found.mode or facts.mode                                    # the last one wins
    facts.cwds.update(dict.fromkeys(found.cwds))                             # each folder once, first seen first
    facts.turns += found.turns                                               # the conversation's turns so far
    facts.pending, facts.worked = settle(facts.pending, facts.worked, found.work_calls, found.work_results)  # paired
    if facts.problem is None and found.problem is not None:                  # the first line that did not parse
        facts.problem = Problem(kind="transcript", message=f"{name}: {found.problem.reason}",
                                raw=found.problem.raw.decode("utf-8", "replace")[:RAW_MAX_CHARS])  # kept, raw


class Transcripts:
    """What the transcripts of a row say. Keeps, per file, the offset read and what was found so far."""

    def __init__(self, reader: TranscriptReader, hub: ViewHub, log: Log, clock: Clock | None = None):
        """Nothing is read until a row is asked about. `clock` gives `now` to a subagent's mark (`clock.now()`:
        the launcher gives it); with None the mark does not ask when the file was written."""
        self._reader, self._hub, self._log = reader, hub, log                # the files; the tree; events
        self._clock = clock                                                  # the wall clock, or None
        self._files: dict[Path, _File] = {}                                  # what each file said so far
        self._carried: dict[str, list[str]] = {}                             # row key → the conversations it carried
        self._paths: dict[str, Path] = {}                                    # conversation → its transcript, last found
        self._locks: dict[Path, asyncio.Lock] = {}                           # one read at a time per file: offsets true
        self._epoch = 0                                                      # moved by `let_go` and `follow`: late reads drop
        self._covered = False                                                # `panels.cover` holds lines

    def carry(self, rows: Sequence[Row]) -> None:
        """Remember each row's conversation (its `session_id` changes on `/clear` and `/branch`): `touched_paths`
        is the union over every conversation a row carried since the backend first saw it. Called at
        every poll; reads nothing."""
        for row in rows:                                                     # every listed session
            ids = self._carried.setdefault(row.key, [])                      # what it carried so far
            if row.session_id and row.session_id not in ids:                 # a new conversation
                ids.append(row.session_id)                                   # kept, in order

    async def has_prompt(self, row: Row) -> bool | None:
        """`model.transcript.has_prompt` over the row's transcript; False when it has none yet; None when it
        cannot be read (the row then reads «needs you», never calm by mistake). A row with no `session_id` cannot
        be looked up: None."""
        try:
            path = await self._path(row)                                     # its transcript, if any
            if path is None:                                                 # a session with no prompt has none
                return False if row.session_id else None                     # no id: nothing could be looked at
            facts = await self._read(path)                                   # what it said so far
        except (OSError, ValueError) as error:                               # unreadable, or a wrong config dir
            self._log.event("transcript.unreadable", session=row.key, error=f"{type(error).__name__}: {error}")
            return None                                                      # never calm by mistake
        return True if facts.prompt else (None if facts.problem else False)  # a bad line: not known

    async def turns(self, row: Row) -> int | None:
        """The number of `user` and `assistant` lines of the row's conversation (`model.transcript.digest`), the mark
        of «seen»: the same read `has_prompt` makes. None when the row names no conversation, has none
        yet, or its file cannot be read (logged): a row is never marked against a guess."""
        try:
            path = await self._path(row)                                     # its transcript, if any
            if path is None:                                                 # no conversation named, or none yet
                return None                                                  # nothing to mark
            return (await self._read(path)).turns                            # what it said so far
        except (OSError, ValueError) as error:                               # unreadable, or a wrong config dir
            self._log.event("transcript.unreadable", session=row.key, error=f"{type(error).__name__}: {error}")
            return None                                                      # never a guess

    async def touched_paths(self, row: Row, checkout: str) -> frozenset[str]:
        """The touched paths: `model.transcript.edited_paths` over every conversation the row has carried since
        the backend first saw it (its `session_id` changes on `/clear` and `/branch`), and over its subagents'
        transcripts (`reader.subagent_files`) except one that `model.subagent.works_elsewhere` than `checkout`."""
        found: dict[str, None] = {}                                          # every path, once
        for facts, sub in await self._carried_files(row):                    # each conversation, then its subagents
            if not sub or not works_elsewhere([{"cwd": c} for c in facts.cwds], checkout):  # this checkout's edits
                found.update(dict.fromkeys(facts.edited))                    # joined
        return frozenset(found)                                              # the union

    async def worked(self, row: Row) -> tuple[str, ...]:
        """The paths the row worked on (`model.worked_paths`: a file read, written or edited whose result came back
        without an error), over every conversation it carried, each followed by its subagents' (wherever they ran:
        lying outside is the point), each path once, in order of first success."""
        found: dict[str, None] = {}                                          # every path, once
        for facts, _sub in await self._carried_files(row):                   # each conversation, then its subagents
            found.update(dict.fromkeys(facts.worked))                        # first success keeps its place
        return tuple(found)                                                  # in order

    async def _carried_files(self, row: Row) -> list[tuple[_File, bool]]:
        """What each transcript the row carried said, oldest first, each followed by its subagents' (by agent id;
        True for a subagent's)."""
        self.carry([row])                                                    # the conversation it carries now
        out: list[tuple[_File, bool]] = []                                   # in order
        for session_id in self._carried.get(row.key, []):                    # each conversation, oldest first
            path = await self._reader.find_transcript(session_id)            # wherever its folder put it
            if path is None:                                                 # none written yet
                continue                                                     # nothing there
            self._paths[session_id] = path                                   # for `problem`
            out.append((await self._read(path), False))                      # the session's own
            for sub in await self._reader.subagent_files(path):              # its subagents
                out.append((await self._read(sub.transcript), True))         # what each did
        return out                                                           # the facts, in order

    async def artifacts(self, row: Row) -> tuple[Artifact, ...]:
        """`model.transcript.artifacts` over the row's transcript (a subagent's pages are not listed)."""
        path = await self._path(row)                                         # its transcript, if any
        return () if path is None else artifacts((await self._read(path)).links)  # the rule over the kept lines

    async def subagents(self, row: Row) -> tuple[StripEntry, ...]:
        """One `model.subagent.strip_entry` per meta file of the row's session, `session_alive` being the row's
        `pid`, `written_at` its file's time and `now` the clock's, and `elsewhere` from
        `works_elsewhere` (judged against the row's own folder: the checkout is `usecases.changes`', which reads this
        module, so the folder stands in for it here); in `model.subagent.strip_order`."""
        path = await self._path(row)                                         # its transcript, if any
        if path is None:                                                     # no conversation yet
            return ()                                                        # no subagent
        now = self._clock.now() if self._clock is not None else None         # the wall clock, once for all
        out = []                                                             # (entry, its file's time)
        for sub in await self._reader.subagent_files(path):                  # sorted by agent id
            facts = await self._read(sub.transcript)                         # where it ran
            entry = strip_entry(sub.agent, sub.meta or {}, row.pid is not None, sub.written_at, now)  # its mark
            elsewhere = works_elsewhere([{"cwd": c} for c in facts.cwds], row.cwd)  # a worktree of its own
            out.append((StripEntry(entry.agent, entry.type, entry.description, entry.mark, elsewhere), sub.written_at))
        return strip_order(out)                                              # running by id, then newest first

    async def subagent_items(self, row: Row, agent: str) -> tuple[Item, ...]:
        """`model.subagent.items` over one subagent's transcript, for its read-only view. An agent the session
        does not have raises `LookupError` naming it."""
        path = await self._path(row)                                         # the session's transcript
        subs = [] if path is None else await self._reader.subagent_files(path)  # its subagents
        sub = next((s for s in subs if s.agent == agent), None)              # the one asked for
        if sub is None:                                                      # not one of them
            raise LookupError(f"{row.key} has no subagent {agent!r}")        # named
        parsed, tail, offset = [], b"", 0                                    # the whole file, for its view
        while True:                                                          # one piece per turn
            data, end = await self._reader.read_from(sub.transcript, offset)  # at most one piece
            if end - len(data) != offset:                                    # it shrank: read from its start
                parsed, tail = [], b""                                       # nothing read so far holds
            if data:                                                         # something to parse
                more, tail = await asyncio.to_thread(_parsed, tail, data, sub.transcript.name)  # off the loop
                parsed += more                                               # in order
            offset = end                                                     # read up to here
            if len(data) < TRANSCRIPT_PIECE_BYTES:                           # the end seen at that read
                return await asyncio.to_thread(items, parsed)                # the readable pieces, off the loop

    async def permission_mode(self, row: Row) -> str | None:
        """`model.transcript.permission_mode` over the row's transcript."""
        path = await self._path(row)                                         # its transcript, if any
        return None if path is None else (await self._read(path)).mode       # the last mode seen

    def problem(self, row: Row) -> Problem | None:
        """The first line of the row's transcripts read so far that did not parse, as a `Problem` of kind
        `transcript` (for a panel's notes); None when every line read did. Reads nothing."""
        ids = [*self._carried.get(row.key, []), row.session_id]              # every conversation it carried, and now
        mains = [self._paths[s] for s in ids if s in self._paths]            # their transcripts, as last found
        for path, facts in self._files.items():                              # every file read so far
            ours = any(path == main or main.with_suffix("") in path.parents for main in mains)  # its own, or a subagent's
            if ours and facts.problem is not None:                           # one of this row's files, with a bad line
                return facts.problem                                         # the first one kept
        return None                                                          # nothing wrong seen

    def let_go(self) -> None:
        """The selection is moving: push both panels empty at once, as `follow(None)` does.
        Synchronous, no read: a `refresh` or a `follow` still under way for the old row pushes nothing afterwards
        (the epoch moved). What the files said so far is kept: it is every row's, read by offset."""
        self._epoch += 1                                                     # every call begun before is overtaken
        self._hub.put("panels.artifacts", [])                                # no page of the old row
        self._hub.put("panels.strip", [])                                    # no subagent of it
        self._put_cover([])                                                  # no cover of it

    async def follow(self, row: Row | None) -> None:
        """The selected row changed, or its `name`, `cwd` or `session_id` did: re-root the readers on
        its transcript and `hub.put` the artifacts and the strip (`panels.artifacts`, `panels.strip`); with None,
        empty both. A `refresh` begun before it, for the old row, pushes nothing afterwards. A row with no process
        gets its cover (`panels.cover`), any other none."""
        self._epoch += 1                                                     # earlier refreshes are overtaken
        if row is not None:                                                  # a session is selected
            self.carry([row])                                                # its conversation, remembered
        await self._cover(row)                                               # its last lines, when it sleeps
        await self.refresh(row)                                              # read and push

    async def refresh(self, row: Row | None) -> None:
        """Read what the selected row's files added since the last read and push the two panels (called at every
        poll, so the strip and the artifacts follow a running session). A file that cannot be read is logged and
        leaves both panels as they were. Overtaken during its read by a `let_go` or a `follow`,
        it pushes and logs nothing: the panels belong to another row by then."""
        epoch = self._epoch                                                  # checked after the read
        if row is None or (row.pid is not None and self._covered):           # nothing selected, or it runs now
            self._put_cover([])                                              # no cover
        if row is None:                                                      # nothing selected
            self._hub.put("panels.artifacts", [])                            # no page
            self._hub.put("panels.strip", [])                                # no subagent
            return                                                           # done
        try:
            pages, subs = await self.artifacts(row), await self.subagents(row)  # both, from the files
        except (OSError, ValueError) as error:                               # unreadable: said in the log
            if epoch == self._epoch:                                         # still the selected row's read
                self._log.event("transcript.unreadable", session=row.key, error=f"{type(error).__name__}: {error}")
            return                                                           # the panels stay as they were
        if epoch != self._epoch:                                             # overtaken during the read
            return                                                           # nothing of the old row is pushed
        self._hub.put("panels.artifacts", [ArtifactState(title=a.title, url=a.url) for a in pages])
        self._hub.put("panels.strip", [StripState(agent=s.agent, type=s.type, description=s.description,
                                                  mark=s.mark.value, elsewhere=s.elsewhere) for s in subs])

    async def _cover(self, row: Row | None) -> None:
        """The cover of a selected row with no process (a listed one that is not running, or one drawn from the app's
        record): its conversation's last lines, read from its file's end and parsed in a worker thread; none for a
        running row, a row with no conversation or no file yet, or a file that cannot be read (logged, without a word
        of it). Overtaken by a `let_go` or another `follow` during its read, it puts nothing."""
        epoch, text = self._epoch, []                                        # checked after the read; none yet
        if row is not None and row.pid is None:                              # it sleeps
            try:
                path = await self._path(row)                                 # its transcript, if any
                if path is not None:                                         # there is one
                    data, start = await self._reader.read_end(path)          # its end, bounded
                    text = await asyncio.to_thread(_cover_text, data, start)  # off the loop
            except (OSError, ValueError) as error:                           # unreadable, or a wrong config dir
                self._log.event("transcript.unreadable", session=row.key, error=type(error).__name__)  # no words of it
        if epoch == self._epoch:                                             # still the selected row's
            self._put_cover(text)                                            # drawn above its card

    def _put_cover(self, text: list[str]) -> None:
        """Put `panels.cover`: a sleeping session's last lines."""
        self._covered = bool(text)                                           # whether it holds lines
        self._hub.put("panels.cover", text)                                  # as `js/card` draws it

    async def _path(self, row: Row) -> Path | None:
        """The row's current transcript (its `session_id` read now), or None when it has none yet."""
        if not row.session_id:                                               # no conversation named
            return None                                                      # nothing to look for
        path = await self._reader.find_transcript(row.session_id)            # wherever its folder put it
        if path is not None:                                                 # found
            self._paths[row.session_id] = path                               # for `problem`
        return path                                                          # or None: none yet

    async def _read(self, path: Path) -> _File:
        """Read what `path` added since the last read, piece by piece until a piece comes short (the end seen at its
        open), each piece split and digested in a worker thread and merged here; a file that shrank, even between two
        pieces, is read again from its start. The facts merged so far stay the file's whoever asked, so a caller
        overtaken meanwhile (its epoch moved) loses nothing it would have to read again."""
        async with self._locks.setdefault(path, asyncio.Lock()):             # one read at a time for this file
            facts = self._files.setdefault(path, _File())                    # what it said so far
            while True:                                                      # one piece per turn
                data, offset = await self._reader.read_from(path, facts.offset)  # at most one piece
                if offset - len(data) != facts.offset:                       # the reader started again from 0
                    facts = self._files[path] = _File()                      # what was learnt no longer holds
                if data:                                                     # something was added
                    found, tail = await asyncio.to_thread(_digested, facts.tail, data)  # off the loop
                    _merge(facts, found, path.name)                          # on the loop
                    facts.tail = tail                                        # a cut last line waits for its end
                facts.offset = offset                                        # read up to here
                if len(data) < TRANSCRIPT_PIECE_BYTES:                       # the end seen at that read
                    return facts                                             # what it said so far
