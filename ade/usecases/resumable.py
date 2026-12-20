"""A folder's past conversations, read for the new-session panel (`resumable`): the newest transcript files across the
config folder's projects, at most `model.resumable.RESUMABLE_READ_MAX` of them per opening, each read from its start
within `model.transcript.START_READ_BYTES` and parsed in a worker thread; the rules (which, in what order, what words)
are `model/resumable`'s. Reached through `Recorder.resumable`, which holds the reader, so that neither the launcher
nor the table's `Deps` changes. Reads only: nothing is written, kept or logged of a conversation's content.
"""
from __future__ import annotations

import asyncio                                                               # the parse off the loop
from typing import Collection, Mapping, Sequence                             # read-only inputs

from ade.adapters.transcript_reader import TranscriptReader                  # the files and their starts
from ade.model.record import Entry                                           # the app's own entries
from ade.model.resumable import (RESUMABLE_READ_MAX, RESUMABLE_SHOWN, Opening, ResumeListState,  # the rules
                                 listed, opening, resume_list, to_read)       # and the shapes


async def listing(reader: TranscriptReader, spellings: Sequence[str], homes: Sequence[str],
                  entries: Mapping[str, Entry], held: Collection[str], now: float) -> ResumeListState:
    """The chosen folder's past conversations (`spellings`: the folder as given and resolved; `homes`: the home as
    given and resolved), newest first, fifty at most: the newest files listed (`TranscriptReader.newest_transcripts`,
    the bound), each conversation's newest file read from its start (`read_start`) until fifty rows are found, a
    file the system refuses counted as unreadable; what the bound or the fifty left unread counted as not searched. A
    missing config folder raises `FileNotFoundError` in the reader's words (never «none»)."""
    found = await reader.newest_transcripts(RESUMABLE_READ_MAX)              # the newest files, bounded
    places = to_read([f.session_id for f in found.files])                    # each conversation once, never a subagent's
    rows: list[Opening] = []                                                 # the listed starts, newest first
    unreadable, done = found.unreadable, 0                                   # refused so far; files read
    for place in places:                                                     # newest first
        if len(rows) >= RESUMABLE_SHOWN:                                     # the list is full
            break                                                            # the rest are not searched
        done += 1                                                            # one more looked at
        file = found.files[place]                                            # its path, its time
        try:
            start = await reader.read_start(file.path)                       # in a worker thread, bounded
        except OSError:                                                      # gone meanwhile, or refused
            unreadable += 1                                                  # said in the dim line
            continue                                                         # the next one
        said = await asyncio.to_thread(opening, file.session_id, start, file.written_at)  # parsed off the loop
        if listed(said, spellings, homes, held):                             # the folder's, not held, a prompt
            rows.append(said)                                                # a row
    unsearched = found.older + len(places) - done                            # past the bound, or past the fifty
    return resume_list(rows, entries, now, unsearched, unreadable)           # the rows and the dim line
