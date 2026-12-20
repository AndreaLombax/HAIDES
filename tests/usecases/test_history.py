"""`history` through the table over the fakes: the hidden entries, the
last hidden first, fifty at most, each `name · folder · since` and its first prompt cut at 80, read from at most 64 KB
of its conversation's start and never written to the log; with none, nothing. Every expected value is written out
here; every line is made up.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # a transcript's lines

from ade.model.record import HIDDEN, Entry, Record                           # hidden entries, as the record holds them
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who calls
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

WALL = 1_800_000_000.0                                                       # the fake wall clock's first instant
OUTSIDE = Caller(Via.CONTROL, None, "a script")                              # an outside caller
SECRET = "made-up words of a first prompt that must never reach the log"     # a prompt's words


def sid(n: int) -> str:
    """A made-up conversation id."""
    return f"00000000-0000-4000-8000-{n:012x}"                              # unique per n


def hidden(n: int, ago: float, name: "str | None" = None, label: "str | None" = None) -> Entry:
    """A hidden, unlisted entry of the conversation `n`, hidden `ago` seconds before the fake clock's start."""
    return Entry(sid(n), f"{n:08x}", None, "background", name, label, "/home/user/garden", 1, WALL - ago - 60, HIDDEN,
                 WALL - ago)                                                 # out of the list


def prompt_line(text: str) -> bytes:
    """A person's prompt, as a transcript holds it."""
    return json.dumps({"type": "user", "message": {"role": "user", "content": text}}).encode() + b"\n"


async def answered(tmp_path, record: Record, caller=PAGE_CALLER, files=None) -> tuple:
    """A rig over `record`, its conversations written (`files`: n → bytes), `history` asked; the answer and the rig."""
    rig = Rig(tmp_path, [entry("000000ff")])                                 # one listed row, no hidden one
    rig.adapters.record.record = record                                      # what the last run kept
    for n, data in (files or {}).items():                                    # each conversation's file
        rig.transcripts_reader.write(sid(n), data, project="-home-user-garden")
    await rig.sessions.load_record()
    await rig.sessions.poll_once()
    return await rig.table.call("history", {}, caller), rig


def test_the_history_lists_the_hidden_last_hidden_first_with_its_words_and_never_logs_a_prompt(tmp_path):
    # Catches: the history in another order, a label left out, a prompt shown whole or not at all, or a prompt's
    # words written to the log (an outside caller's command is logged by name only).
    record = Record(None, {sid(1): hidden(1, 7200, "made-up older"), sid(2): hidden(2, 30, None, "my label"),
                           sid(3): hidden(3, 86400 * 3, "made-up oldest")})
    files = {1: prompt_line(SECRET + " " + "z" * 40), 2: prompt_line("made-up short prompt")}  # 3 has no file

    async def body():
        answer, rig = await answered(tmp_path, record, OUTSIDE, files)       # an outside caller, logged
        page = await rig.table.call("history", {}, PAGE_CALLER)              # the page, the same answer
        return answer, page, json.dumps(rig.log.events)
    answer, page, log = asyncio.run(body())
    assert answer == page and answer["ok"] is True
    assert answer["result"] == [
        {"session_id": sid(2), "name": "my label", "folder": "garden", "since": "just now",
         "prompt": "made-up short prompt"},
        {"session_id": sid(1), "name": "made-up older", "folder": "garden", "since": "2h ago",
         "prompt": (SECRET + " " + "z" * 40)[:79] + "…"},
        {"session_id": sid(3), "name": "made-up oldest", "folder": "garden", "since": "3d ago", "prompt": None}]
    assert "made-up words" not in log and "history" in log                   # logged by name only


def test_fifty_of_fifty_one_hidden_are_listed_and_none_gives_an_empty_list(tmp_path):
    # Catches: a history with no limit (a panel of every session ever hidden), or the oldest kept over the newest.
    record = Record(None, {sid(n): hidden(n, 100 * n) for n in range(1, 52)})  # 51, the first hidden last

    async def body():
        many, _rig = await answered(tmp_path / "a", record)
        none, _rig = await answered(tmp_path / "b", Record(None, {}))
        return many["result"], none
    listed, none = asyncio.run(body())
    assert len(listed) == 50 and listed[0]["session_id"] == sid(1) and listed[-1]["session_id"] == sid(50)
    assert none == {"ok": True, "result": []}


def test_a_conversation_of_nine_megabytes_is_read_for_sixty_four_kilobytes_only(tmp_path):
    # Catches: the whole file read for 80 characters (up to 400 MB for fifty entries at each opening).
    record = Record(None, {sid(1): hidden(1, 60, "made-up big")})            # one hidden entry

    async def body():
        rig = Rig(tmp_path, [entry("000000ff")])
        rig.adapters.record.record = record
        rig.transcripts_reader.write_repeated(sid(1), prompt_line("made-up big prompt"), 9 * 1024 * 1024,
                                              project="-home-user-garden")   # 9 MB of prompts
        await rig.sessions.load_record(); await rig.sessions.poll_once()
        answer = await rig.table.call("history", {}, PAGE_CALLER)
        return answer["result"][0]["prompt"], [n for _p, n in rig.transcripts_reader.started]
    words, asked = asyncio.run(body())
    assert words == "made-up big prompt" and asked == [65536]                # one read, the bound
