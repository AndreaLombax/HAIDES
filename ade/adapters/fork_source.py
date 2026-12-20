"""A background session's job file, read for one field: `forkParentSessionId`, the parent's `sessionId` of a fork
(`/fork`). The ONE module that names `<config dir>/jobs/<short id>/state.json`.

The file is Claude Code's own and documented nowhere (read on 2.1.346, a JSON object; the field's name is in the
installed binaries 2.1.341, 2.1.345 and 2.1.346, NOT verified below 2.1.341): it is read leniently, and its absence is
never an error. One file is read and nothing else: no folder listed, nothing written, nothing logged (no name, no
path, no id). Every case but an object read whole gives None, never an exception:

- the id is used as ONE path component only when it is 4 to 32 lower-case hexadecimal digits (a short id's shape:
  nothing else can leave `jobs/`); any other id opens nothing;
- `jobs/<id>` or its `state.json` a symbolic link, a file that is not regular, or one over `JOB_BYTES`: not read;
- content that is not a JSON object: None. An object names a parent only by a non-empty string field.

`parent` is a plain function: the caller takes it off the event loop (`usecases.record`, one hop per read).
"""
from __future__ import annotations

import json                                                                  # the file's content
import re                                                                    # a short id's shape
import stat as modes                                                         # a regular file
from pathlib import Path                                                     # the job's folder

from ade.adapters.env import Env                                             # the config folder, read at each call
from ade.model.fork import JobFile                                           # what a file read whole says

SHORT_ID = re.compile(r"[0-9a-f]{4,32}")                                     # one path component, nothing else
JOB_BYTES = 256 * 1024                                                       # the most a job file is read
FIELD = "forkParentSessionId"                                                # the parent's whole `sessionId`


class ForkSource:
    """Claude Code's job files, under `env.config_dir()` read at each call."""

    def __init__(self, env: Env):
        """Nothing is read until `parent`."""
        self._env = env                                                      # never the default `~/.claude` assumed

    def parent(self, short_id: str) -> JobFile | None:
        """What the job file of `short_id` says, read whole (`JobFile`: the parent it names, or none); None when no
        file was read whole: an id of another shape, no file, a link, not a regular file, over `JOB_BYTES`, not a
        JSON object, a disk that refuses."""
        if not isinstance(short_id, str) or SHORT_ID.fullmatch(short_id) is None:  # never a path of its own
            return None                                                      # nothing opened
        try:
            data = _read(self._env.config_dir() / "jobs" / short_id)         # the one file, or nothing
        except (OSError, ValueError):                                        # gone, refused, a name the system refuses
            return None                                                      # nothing said
        return None if data is None else _said(data)                         # what it names


def _read(folder: Path) -> bytes | None:
    """`folder/state.json`'s bytes; None when the folder or the file is a link, the file is not regular, or it is
    over `JOB_BYTES` (checked by `stat` first, and again on what was read)."""
    path = folder / "state.json"                                             # the job's state
    if folder.is_symlink() or path.is_symlink():                             # a link: never followed
        return None                                                          # nothing read
    info = path.stat()                                                       # not a link: the file itself
    if not modes.S_ISREG(info.st_mode) or info.st_size > JOB_BYTES:          # a folder, a pipe, too big
        return None                                                          # nothing read
    data = path.read_bytes()                                                 # small: whole
    return data if len(data) <= JOB_BYTES else None                          # grown meanwhile: refused


def _said(data: bytes) -> JobFile | None:
    """The parent a job file's bytes name: a JSON object's non-empty string `FIELD`, else `JobFile(None)`; None for
    content that is not a JSON object."""
    try:
        value = json.loads(data)                                             # UTF-8 (or 16, 32) JSON
    except (ValueError, RecursionError):                                     # not JSON, not text, nested too deep
        return None                                                          # not read whole
    if not isinstance(value, dict):                                          # a list, a string, a number
        return None                                                          # not a job file's shape
    field = value.get(FIELD)                                                 # the parent, when it is a fork
    return JobFile(field if isinstance(field, str) and field else None)      # read whole: a parent, or none
