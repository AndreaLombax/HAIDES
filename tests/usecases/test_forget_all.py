"""`forget-all` through the table over the fakes (the history cleared in one go): every hidden entry the history lists,
the last hidden first, forgotten one after the other as `forget` forgets it (Claude Code's own delete first for one it
still lists in the background); one whose delete is refused is said in Claude Code's words and kept, and the rest go
on. A person's command only. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who calls
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

TOP, MID, LOW = "0000000c", "0000000b", "0000000a"                           # the list's order, newest first
OUTSIDE = Caller(Via.CONTROL, None, "a script")                              # an outside caller
REFUSED = "made-up: the session refused to be deleted"                       # Claude Code's words for a refusal


def sid(key: str) -> str:
    """A key's made-up conversation id (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # as `rig.entry` writes it


async def three_hidden(tmp_path) -> Rig:
    """TOP, MID, LOW listed stopped, own, hidden by the person in that order a second apart (held: listed); then the
    list no longer lists TOP and LOW (let go), MID still listed in the background."""
    rig = Rig(tmp_path, [entry(TOP, pid=None), entry(MID, pid=None), entry(LOW, pid=None)])  # stopped: no stop
    await rig.sessions.load_record()                                         # a first start: written from here on
    await rig.sessions.poll_once()                                           # all three recorded
    for key in (TOP, MID, LOW):                                              # the last hidden: LOW
        assert (await rig.table.call("hide", {"session": key}, PAGE_CALLER))["ok"]
        await rig.clock.advance(1)                                           # one second apart
    rig.cli.entries = [entry(MID, pid=None)]                                 # TOP and LOW left the list
    await rig.sessions.poll_once()                                           # let go; MID still held
    return rig


def test_forget_all_forgets_every_hidden_entry_and_says_the_one_claude_code_refused(tmp_path):
    # Catches: a forget all that stops at the first refusal (the rest left), drops an entry whose delete was refused
    # (the conversation still listed by Claude Code, forgotten by the app), or answers without saying which failed.
    async def body():
        rig = await three_hidden(tmp_path)                                   # three hidden, MID still listed
        rig.cli.outcomes["remove"] = (1, "", REFUSED + "\n")                 # Claude Code refuses MID's delete
        answer = await rig.table.call("forget-all", {}, PAGE_CALLER)         # the history's control, pressed twice
        removed = [line.argv[2] for line in rig.cli.lines if line.argv[1] == "rm"]  # the deletes run
        return answer, removed, sorted(rig.adapters.record.record.entries)
    answer, removed, left = asyncio.run(body())
    assert answer == {"ok": True, "result": {"forgotten": [sid(LOW), sid(TOP)],
                                             "failed": [{"session_id": sid(MID), "error": REFUSED}]}}
    assert removed == [MID] and left == [sid(MID)]                           # only the listed one asked; kept


def test_forget_all_is_a_persons_command_and_with_nothing_hidden_forgets_nothing(tmp_path):
    # Catches: every hidden session forgotten for good by a script, or a forget all that fails with nothing hidden.
    async def body():
        rig = await three_hidden(tmp_path)                                   # three hidden
        outside = await rig.table.call("forget-all", {}, OUTSIDE)            # a script
        kept = sorted(rig.adapters.record.record.entries)                    # nothing forgotten
        empty = Rig(tmp_path / "2", [entry(TOP)])                            # nothing hidden
        await empty.sessions.load_record(); await empty.sessions.poll_once()
        return outside, kept, await empty.table.call("forget-all", {}, PAGE_CALLER)
    outside, kept, none = asyncio.run(body())
    assert outside == {"ok": False, "error": "forget-all: a person's command, refused at the control endpoint"}
    assert kept == [sid(LOW), sid(MID), sid(TOP)]                            # all three still there
    assert none == {"ok": True, "result": {"forgotten": [], "failed": []}}
