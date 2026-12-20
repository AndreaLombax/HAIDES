"""«Rows never move» through `usecases/sessions` over the fakes: over the polls one
session goes working → done → asks a question → seen, and three are restarted with a newer `startedAt` (the same id
and `sessionId`; a new id and the same `sessionId`; the same id and a new `sessionId`); the pushed keys keep their
order at every poll, the first start seen being kept by the row's key and by its conversation. A session that
appears later is on top. Every expected order is written out here.
"""
import asyncio                                                               # the use cases are async

from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.test_seen import on_screen, talk                         # a look at a question, as a page makes it

T = 1794508000000                                                            # a made-up start, milliseconds
A, B, C, D, LATER = "0000000a", "0000000b", "0000000c", "0000000e", "0000000f"  # the rows' keys
C_AGAIN = "0000000d"                                                         # C's id after its restart (a new id)
STAGES = {"working": {"state": "working", "status": "busy"}, "done": {"state": "done", "status": "idle"},
          "asks": {"state": "blocked", "status": "idle"}}                    # A's states, in the recorded shape


def sid(key: str) -> str:
    """A key's made-up conversation id (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # as `rig.entry` writes it


def listing(stage: str, restarted: bool = False, later: bool = False) -> list:
    """The list at one poll: A at `stage`; B, C, D as first started or restarted with a newer `startedAt`; LATER
    started after every other row, when listed."""
    rows = [entry(A, startedAt=T + 300, **STAGES[stage]),                    # the row whose state changes
            entry(B, startedAt=T + (900 if restarted else 200)),             # the same id, the same conversation
            entry(C_AGAIN if restarted else C, startedAt=T + (901 if restarted else 100), sessionId=sid(C)),  # new id
            entry(D, startedAt=T + (902 if restarted else 50),               # the same id, a new conversation
                  sessionId=sid("00000123") if restarted else sid(D))]
    return rows + ([entry(LATER, startedAt=T + 950)] if later else [])       # the newest of all


def test_the_pushed_order_never_moves_and_a_later_session_is_on_top(tmp_path):
    # Catches: a row that jumps when its state changes or when it is restarted (sorted by group, then by the
    # `startedAt` listed now), or a new session put anywhere but on top.
    async def body():
        rig = Rig(tmp_path, listing("working"))                              # A works
        pushed = []                                                          # the keys and A's words at each poll
        async def poll(rows):                                                # one read of the list as given
            rig.cli.entries = rows                                           # what `claude agents` says now
            await rig.sessions.poll_once()                                   # read, ordered, pushed
            state = rig.hub.state()["rows"]                                  # as the page draws them
            pushed.append(([r["key"] for r in state], next(r["words"] for r in state if r["key"] == A)))
        await poll(listing("working"))                                       # green
        await poll(listing("done"))                                          # your turn
        talk(rig, A)                                                         # a prompt and an answer that asks
        await poll(listing("asks"))                                          # orange
        await on_screen(rig, A)                                              # its live terminal on a reported screen
        await poll(listing("asks"))                                          # the look begins
        await rig.clock.advance(1.0)                                         # a second of looking
        await poll(listing("asks"))                                          # seen: calm
        await poll(listing("asks", restarted=True))                          # three restarts at once
        await poll(listing("asks", restarted=True, later=True))              # a new session
        return pushed
    pushed = asyncio.run(body())
    first = [A, B, C, D]                                                     # by the first start seen, newest first
    assert pushed == [(first, "working"), (first, "ready"), (first, "needs you"), (first, "needs you"),
                      (first, ""), ([A, B, C_AGAIN, D], ""),
                      ([LATER, A, B, C_AGAIN, D], "")]                       # A's turn ended unseen: «ready»;
                                                                             # at rest («your turn»): no words
