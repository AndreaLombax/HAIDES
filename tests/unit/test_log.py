"""The log's closed list: never terminal bytes, prompts, key text, file contents or diff text."""
import json                                                                  # the written lines

import pytest                                                                # expected refusals

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.log import FIELDS, Log, LogFieldError                      # under test

REFUSED = [                                                                  # each must be refused, nothing written
    ("command", {"prompt": "made-up prompt"}),                               # a field for a prompt
    ("command", {"text": "made-up text"}),                                   # key text
    ("terminal", {"data": "made-up output"}),                                # terminal output
    ("file", {"content": "made-up file text"}),                              # a file's contents
    ("diff", {"diff": "+made-up line"}),                                     # diff text
    ("command", {"error": b"\x1b[31mmade-up bytes"}),                        # bytes in a listed field
    ("command", {"error": {"text": "made-up"}}),                             # an object in a listed field
    ("launch", {"argv": ("claude", "--bg", "--", "made-up prompt")}),         # a line whose prompt is not redacted
    ("launch", {"argv": ["claude", "--", "<prompt>", "made-up"]}),           # more after the mark
    ("made-up text a person typed", {}),                                     # text as the kind
]


def test_log_fields_are_the_closed_list(tmp_path):
    """A field outside `FIELDS` is refused, and no terminal bytes, prompt or file text can be logged: the closed
    list is written out here, so that adding `prompt` to it fails this test. Would catch: any unlisted name, bytes,
    an object or an unredacted prompt reaching the file."""
    assert FIELDS == frozenset({"argv", "caller", "code", "cols", "command", "command_kind", "count", "cwd", "error",
                                "ms", "name", "outcome", "page", "path", "pid", "port", "reason", "rows", "session",
                                "setting", "size", "state", "status", "version"})  # the closed list, written out
    env = Env({"HOME": str(tmp_path), "XDG_DATA_HOME": str(tmp_path / "data")})  # the log goes under tmp_path
    log = Log(env)                                                           # the real log
    for kind, fields in REFUSED:                                             # each refusal
        with pytest.raises(LogFieldError):                                   # refused
            log.event(kind, **fields)
    log.event("launch", argv=("claude", "--bg", "--settings", "{}", "--", "<prompt>"), cwd="/home/user/project-1")
    log.event("command", command="select", caller="a script", outcome="ok", ms=12)  # plain values
    lines = (tmp_path / "data" / "haides" / "haides.log").read_text(encoding="utf-8").splitlines()  # what reached the file
    assert [{k: v for k, v in json.loads(line).items() if k != "at"} for line in lines] == [
        {"kind": "launch", "argv": ["claude", "--bg", "--settings", "{}", "--", "<prompt>"], "cwd": "/home/user/project-1"},
        {"kind": "command", "command": "select", "caller": "a script", "outcome": "ok", "ms": 12},
    ]                                                                        # the two accepted events, nothing else
