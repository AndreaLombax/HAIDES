"""The cover: a selected row with no process (a lost one drawn from the record, or a
listed one that is not running) shows its conversation's last lines, put as `panels.cover` by `Transcripts.follow`
from a read of the file's end and emptied by `let_go`; a running row shows none. Every expected value is written out
here.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # transcript lines

from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.usecases.rig import entry                                         # made-up entries
from tests.usecases.test_recorded_rows import A, L, NEEDS, SID_L, T, before, restarted  # a lost row

D = "0000000d"                                                               # a listed row that is not running
SID_D = "00000000-0000-4000-8000-00000000000d"                               # its conversation (the rig's rule)


def jsonl(*lines) -> bytes:
    """Lines as a transcript holds them."""
    return b"".join(json.dumps(line).encode() + b"\n" for line in lines)     # JSON lines


def said(who: str, words: str) -> dict:
    """A person's prompt or the assistant's text."""
    if who == "user":                                                        # the person
        return {"type": "user", "message": {"role": "user", "content": words}}
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": words}]}}


def test_a_row_with_no_process_shows_its_last_lines_and_a_running_row_none(tmp_path):
    # Catches: a sleeping session shown with nothing of what it was doing (the person cannot tell which one to wake),
    # a cover left on screen for the next row, a cover read for a running row, or its lines logged.
    async def body():
        rig = await restarted(tmp_path, before(), [entry(A, startedAt=T + 300, **NEEDS),
                                                    entry(D, pid=None, startedAt=T + 50)])  # L lost, D not running
        rig.transcripts_reader.write(SID_L, jsonl(said("user", "made-up ask of L"), said("assistant", "made-up L")))
        rig.transcripts_reader.write(SID_D, jsonl(said("user", "made-up ask of D")))
        rig.join()                                                           # a page
        seen = []                                                            # the cover after each select
        for key in (L, D, A):                                                # lost; not running; running
            await rig.table.call("select", {"session": key}, PAGE_CALLER)    # an arrow
            gone = rig.hub.state()["panels"]["cover"]                        # at once: the last row's is gone
            await rig.sessions.follow()                                      # waits for the select's re-root (its lock)
            seen.append((gone, rig.hub.state()["panels"]["cover"]))
        return seen, [fields for _, fields in rig.log.events if "made-up" in json.dumps(fields)]
    seen, logged = asyncio.run(body())
    assert seen == [([], ["> made-up ask of L", "", "made-up L"]), ([], ["> made-up ask of D"]), ([], [])]
    assert logged == []                                                      # nothing of it in the log


def test_a_row_with_no_conversation_file_shows_no_cover(tmp_path):
    # Catches: an error, or the last row's cover, for a lost session whose file is not there (none written yet).
    async def body():
        rig = await restarted(tmp_path, before(), [entry(A, startedAt=T + 300, **NEEDS)])  # L lost, no file
        rig.join()
        await rig.table.call("select", {"session": L}, PAGE_CALLER)          # an arrow onto it
        await rig.sessions.follow()                                          # waits for the select's re-root
        return rig.hub.state()["panels"]["cover"], rig.hub.state()["terminal"]["card"]["kind"]
    assert asyncio.run(body()) == ([], "asleep")
