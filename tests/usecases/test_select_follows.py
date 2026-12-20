"""The panels follow a selection at once. `select` empties Files, the
Diff tab, the Artifacts and the strip in the same step as the view moves, and re-roots them in a task it does not
wait for; nothing of another session is ever pushed under the new selection, not for one push, and a note belongs
to the row it was read for. On the rig: the clock never ticks a poll, every push is recorded (a page sampled every
50 ms can miss one stale push: this file is the gate).

Three made-up rows: A in a folder that is gone («the session's folder is gone»), B and C in folders with one file
each. Each row's transcript edits one file and publishes one page, and each has one subagent, all named after the
row, so that a pushed panel tells whose it is by what it holds.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # a panel searched as the page gets it

from ade.model.tree import ADDED, FsEvent                                    # a watcher's batch
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.test_transcripts import WRITES, jsonl, with_path         # a recorded edit line, re-aimed
from tests.start_choice import CHOICE                                        # every start's model and effort

A, B, C = "0000000a", "0000000b", "0000000c"                                 # three sessions
GONE, TWO, THREE = "/home/user/gone", "/home/user/project-2", "/home/user/project-3"  # A's folder is never made
CWD = {A: GONE, B: TWO, C: THREE}                                            # each row's folder
SID = {key: f"00000000-0000-4000-8000-{int(key, 16):012x}" for key in CWD}   # as `rig.entry` writes them
MARKS = {key: (f"only-in-{key[-1]}", CWD[key]) for key in CWD}               # what only that row's panels hold
PANELS = ("files", "diff", "artifacts", "strip")                             # the four panels of the selected row
FAILED = ("follow.failed", "diff.feed.failed", "diff.refresh.failed", "transcript.unreadable")  # a failure logged


def setup(tmp_path) -> "tuple[Rig, list, list]":
    """The rig with the three rows; every push recorded; the re-root tasks `select` starts, kept."""
    rig = Rig(tmp_path, [entry(key, cwd=CWD[key]) for key in CWD])           # three live sessions
    for key in (B, C):                                                       # the two folders that exist
        rig.fs.add_file(f"{CWD[key]}/{MARKS[key][0]}.txt", "made-up\n")      # one file each
    for key in CWD:                                                          # each row's conversation
        tag = MARKS[key][0]                                                  # `only-in-a`…
        link = {"type": "frame-link", "frameUrl": f"https://example.invalid/{tag}", "title": f"{tag} page"}
        path = rig.transcripts_reader.write(SID[key], jsonl(with_path(WRITES[0], f"{CWD[key]}/{tag}.md"), link))
        rig.transcripts_reader.add_subagent(path, f"{tag}-agent", b"", {"agentType": "Explore", "description": tag})
    pushes: list = []                                                        # every tree a page was pushed
    rig.hub.subscribe(pushes.append)                                         # one page
    return rig, pushes, reroots(rig)                                         # for the test


def reroots(rig) -> list:
    """The tasks `Sessions.follow_soon` starts (a spy over it), so that a test awaits them; none on a tree that
    has no `follow_soon` (the test then fails on the panels, the reason it exists)."""
    tasks: list = []                                                         # in order
    soon = getattr(rig.sessions, "follow_soon", None)                        # the method under test
    if soon is not None:                                                     # built
        def spy():
            """The real call, its task kept."""
            task = soon()                                                    # started
            tasks.append(task)                                               # kept
            return task                                                      # as the caller expects
        rig.sessions.follow_soon = spy                                       # `select` and a start call it by attribute
    return tasks                                                             # filled as they start


async def drain(tasks: list) -> None:
    """Every re-root started so far, and any it led to, ended."""
    while any(not t.done() for t in tasks):                                  # one still running
        await asyncio.gather(*tasks)                                         # ended


async def select(rig, key: str, **args) -> dict:
    """The page's `select`, as a click or an arrow sends it."""
    return await rig.table.call("select", {"session": key, **args}, PAGE_CALLER)  # its answer


def holding(state, key: str) -> list:
    """The panels of `state` that hold something of row `key`'s."""
    return [p for p in PANELS if any(m in json.dumps(state["panels"][p]) for m in MARKS[key])]


def empty(state) -> bool:
    """The four panels in their empty shape (`follow(None)`'s), but Files, which may hold the new selection's own tree
    already: its group does not wait for the transcript's read."""
    p = state["panels"]                                                      # as pushed
    own = p["files"] is None or "files" in holding(state, state["view"]["selected"])  # nothing, or the new row's
    return own and p["diff"] is None and p["artifacts"] == [] and p["strip"] == []


def foreign(pushes: list) -> list:
    """(index, panel, row) for every panel of a push that holds a row other than that push's own selection: what a
    page would draw under another session's name."""
    return [(i, p, key) for i, s in enumerate(pushes) for key in CWD if key != s["view"]["selected"]
            for p in holding(s, key)]


SIGNED = (("files", "tree"), ("diff", "changes"), ("artifacts", "transcripts"))  # a panel and its follower


def page(rig, received: list) -> asyncio.Task:
    """What a page receives, appended to `received` as ("state", tree): the hub's trees through a queue, the newest
    waiting one taken whenever the sender wakes, as `api/server.py`'s `_send_states` sends them (so never a tree in
    the middle of a synchronous step); and ("ended", follower, key) when a follower's `follow` returns or raises."""
    queue: asyncio.Queue = asyncio.Queue()                                   # trees waiting to be sent
    rig.hub.subscribe(queue.put_nowait)                                      # every change, as a page subscribes
    for _panel, name in SIGNED:                                              # each follower with a sign
        follower, original = getattr(rig.backend, name), getattr(rig.backend, name).follow  # as built

        async def follow(row, name=name, original=original):
            """The real re-root, its end recorded."""
            try:
                await original(row)                                          # as built
            finally:                                                         # read or failed
                received.append(("ended", name, row and row.key))            # before its name leaves
        follower.follow = follow                                             # `Sessions` calls it by attribute

    async def sender():
        """The newest tree waiting, each time it wakes."""
        while True:                                                          # until cancelled
            state = await queue.get()                                        # the next tree
            while not queue.empty():                                         # newer ones meanwhile
                state = queue.get_nowait()                                   # the newest replaces it
            received.append(("state", state))                                # what the page draws
    return asyncio.get_running_loop().create_task(sender())                  # cancelled by the test


def unsigned(received: list) -> list:
    """(index, panel) of every received tree that holds the selection last sent (a ("select", key) entry), one of its
    panels empty, and that panel not named in `panels.pending` while its follower had not ended since that select:
    what the page would draw as «none in this session», or hide, before the panel's read ended."""
    out, sent, ended = [], None, set()                                       # what is found; the select; its ends
    for i, (kind, *item) in enumerate(received):                             # in the order the page saw them
        if kind == "select":                                                 # the person's click
            sent, ended = item[0], set()                                     # its followers start anew
        elif kind == "ended":                                                # a follower ended
            ended.update([item[0]] if item[1] == sent else [])               # for the selection sent
        elif sent is not None and item[0]["view"]["selected"] == sent:       # a tree under that selection
            p = item[0]["panels"]                                            # as received
            gaps = {"files": p["files"] is None, "diff": p["diff"] is None, "artifacts": p["artifacts"] == []}
            out += [(i, panel) for panel, name in SIGNED if gaps[panel] and panel not in p["pending"]
                    and name not in ended]                                   # empty, unsigned, still reading
    return out


def holding_any(pushes: list, key: str) -> list:
    """The indexes of the pushes that hold anything of row `key`'s."""
    return [i for i, s in enumerate(pushes) if holding(s, key)]


def from_view(pushes: list, key: str) -> list:
    """The pushes from the first one whose selection is `key` on: the view moved, so the emptying is done (the
    emptying's own pushes, one per panel, come under the old selection, `foreign` checks them)."""
    first = next((i for i, s in enumerate(pushes) if s["view"]["selected"] == key), len(pushes))  # the view's push
    return pushes[first:]                                                    # from there on


def gone_note_under(pushes: list) -> list:
    """The selection of every push whose Files says «is gone»."""
    return [s["view"]["selected"] for s in pushes if "is gone" in json.dumps(s["panels"]["files"])]


def hold_transcript(rig, key: str) -> asyncio.Event:
    """Row `key`'s transcript is found only once the returned event is set (a slow first read of a follower)."""
    gate, original = asyncio.Event(), rig.transcripts_reader.find_transcript  # the real fake's answer, later

    async def find_transcript(session_id):
        """Held for `key`'s conversation until the gate opens."""
        if session_id == SID[key]:                                           # that row's
            await gate.wait()                                                # slow
        return await original(session_id)                                    # as found
    rig.transcripts_reader.find_transcript = find_transcript                 # used by `Transcripts`
    return gate                                                              # the test opens it


async def rooted(rig, tasks, key: str) -> None:
    """Listed, then `key` selected and its panels re-rooted, then one poll (the starting point of each case, the
    same where only a poll re-roots)."""
    await rig.sessions.poll_once()                                           # the rows
    assert (await select(rig, key))["ok"]                                    # selected
    await drain(tasks)                                                       # re-rooted
    await rig.sessions.poll_once()                                           # settled as a poll leaves it
    assert holding(rig.hub.state(), key) == list(PANELS), holding(rig.hub.state(), key)  # its four panels


def test_a_select_re_roots_the_panels_without_a_poll(tmp_path):
    # Catches: the panels re-rooted by the poll alone, so that for up to two seconds Files, the Diff tab and
    # the Artifacts under the new selection are the previous session's.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)                                          # A's panels, its note «is gone»
        answer = await select(rig, B)                                        # a click on B
        await drain(tasks)                                                   # its re-root, no poll
        assert answer["ok"] and rig.hub.view.selected == B                   # answered
        assert holding(rig.hub.state(), B) == list(PANELS)                   # the four panels are B's
        assert holding(rig.hub.state(), A) == []                             # nothing of A is left
    asyncio.run(body())


def test_every_push_from_the_select_on_is_empty_or_the_new_rows(tmp_path):
    # Catches: one push, or several, with the new selection and the old row's panels (the «is gone» note of
    # one session under another's name, its tree still clickable).
    # And (G2): a tree the page receives with the new selection, an empty panel and no sign for it while its read is
    # under way (the page would draw «none in this session», or hide Files, for a frame).
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)                                          # A, «is gone»
        received: list = []                                                  # what a page gets, and the ends
        sender = page(rig, received)                                         # one page, as the server sends
        mark = len(pushes)                                                   # from the select on
        received.append(("select", B))                                       # the click
        await select(rig, B)                                                 # A → B
        await drain(tasks)
        moved = [s for s in pushes[mark:] if s["view"]["selected"] == B]     # once the view moved
        assert moved and holding_any(moved, A) == []                         # never A's under B
        mark = len(pushes)
        received.append(("select", A))                                       # the click back
        await select(rig, A)                                                 # B → A
        await drain(tasks)
        await rig.settle()                                                   # the last trees sent
        sender.cancel()                                                      # the page closes
        moved = [s for s in pushes[mark:] if s["view"]["selected"] == A]
        assert moved and holding_any(moved, B) == []                         # never B's under A
        assert foreign(pushes) == []                                         # no push ever: a row under another's name
        assert set(gone_note_under(pushes)) == {A}                           # the note only ever under A
        trees = [item[1] for item in received if item[0] == "state"]         # what the page drew
        assert unsigned(received) == [] and trees[-1]["panels"]["pending"] == []  # signed while read; none at the end
        assert any(t["panels"]["pending"] and t["view"]["selected"] == B for t in trees)  # B's signs were drawn
    asyncio.run(body())


def test_a_select_never_waits_for_the_panels_reads(tmp_path):
    # Catches: a select that awaits the re-root (↵ waits for its answer before the terminal takes the keys, so
    # typing would wait for git and a transcript read), or that answers with the old row's panels shown.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)
        gate = hold_transcript(rig, B)                                       # B's first read held
        answer = await asyncio.wait_for(select(rig, B), 2.0)                 # answered all the same
        assert answer["ok"] and rig.hub.view.selected == B                   # selected
        assert empty(rig.hub.state())                                        # the panels empty meanwhile
        gate.set()                                                           # the read ends
        await drain(tasks)
        assert holding(rig.hub.state(), B) == list(PANELS)                   # then B's
    asyncio.run(body())


def test_two_selects_in_a_row_end_on_the_second(tmp_path):
    # Catches: the first select's re-root, overtaken while its read was held, writing or pushing its row after
    # the second select emptied the panels (a re-root that does not check it is still the current one).
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)
        gate = hold_transcript(rig, B)                                       # B's re-root held at its first read
        await select(rig, B)                                                 # the first click
        await rig.settle()                                                   # its re-root started, held
        mark = len(pushes)                                                   # the second select's emptying on
        await select(rig, C)                                                 # the second click
        gate.set()                                                           # B's read ends now
        await drain(tasks)
        assert rig.hub.view.selected == C and holding(rig.hub.state(), C) == list(PANELS)  # C's
        assert holding_any(pushes[mark:], B) == [] and foreign(pushes) == []  # nothing of B after it
    asyncio.run(body())


def test_a_b_a_with_b_s_attach_held_ends_on_a(tmp_path):
    # Catches: `Sessions.let_go` not forgetting what it held, so that A → B → A finds A «held already» and never
    # re-roots: Files and Diff empty for good.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)
        gate, original = asyncio.Event(), rig.terminal.attach_now            # B's attach takes its time

        async def attach_now(row):
            """Held until the gate opens."""
            await gate.wait()                                                # slow
            await original(row)                                              # then as built
        rig.terminal.attach_now = attach_now                                 # a click's attach
        first = asyncio.create_task(select(rig, B, now=True))                # a click on B
        second = asyncio.create_task(select(rig, A))                         # back to A at once
        await second                                                         # answered
        gate.set()                                                           # B's attach ends
        await first
        await drain(tasks)
        assert rig.hub.view.selected == A and holding(rig.hub.state(), A) == list(PANELS)  # A's, not empty
    asyncio.run(body())


def failures(rig) -> list:
    """The failures the backend logged."""
    return [(kind, fields) for kind, fields in rig.log.events if kind in FAILED]  # a follower or a feed that failed


def test_a_watcher_batch_of_the_old_row_between_the_emptying_and_the_re_root_pushes_nothing(tmp_path):
    # Catches: the old row's watcher, still running until the re-root stops it, feeding the tree a batch that lists
    # the old folder again and pushes it under the new selection (or ends in a logged `TypeError`).
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, C)                                          # C's tree
        await rig.settle()                                                   # C's watcher started (a kept task)
        assert rig.adapters.watch.live == 1                                  # its stream open: the batch is heard
        gate = hold_transcript(rig, B)                                       # B's re-root held at its first read
        await select(rig, B)                                                 # emptied; the re-root waits
        await rig.settle()
        mark = len(pushes)                                                   # between the emptying and the re-root
        rig.fs.add_file(f"{THREE}/made-up-new.txt", "new\n")                 # a file appears in C's folder
        rig.adapters.watch.push(FsEvent(ADDED, f"{THREE}/made-up-new.txt"))  # C's watcher's batch
        for _ in range(4):                                                   # the consumer reads it, the tree hears it
            await rig.settle()
        assert pushes[mark:] == [] and failures(rig) == []                   # nothing pushed, nothing failed
        gate.set()                                                           # B's read ends
        await drain(tasks)
        assert holding(rig.hub.state(), B) == list(PANELS) and holding_any(pushes[mark:], C) == []
    asyncio.run(body())


def test_a_watcher_batch_in_flight_when_the_select_lands_pushes_nothing(tmp_path):
    # Catches: a batch of the old row whose tree read was under way when the selection moved: it wrote the old
    # row's marks and listings into the emptied tree, and pushed them, or failed on the emptied place (`TypeError`).
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, C)                                          # C's tree
        await rig.settle()                                                   # C's watcher started (a kept task)
        assert rig.adapters.watch.live == 1                                  # its stream open: the batch is heard
        status, original = asyncio.Event(), rig.backend.changes.status       # the tree's own status read, held

        async def held_status(row):
            """The tree's read of the marks waits for the gate."""
            await status.wait()                                              # slow
            return await original(row)                                       # as read
        rig.backend.changes.status = held_status                             # what `Tree._remark` calls
        rig.fs.add_file(f"{THREE}/made-up-new.txt", "new\n")                 # a file appears in C's folder
        rig.adapters.watch.push(FsEvent(ADDED, f"{THREE}/made-up-new.txt"))  # C's batch: the tree's read starts
        for _ in range(4):
            await rig.settle()                                               # held inside `Tree.on_events`
        gate = hold_transcript(rig, B)                                       # B's re-root held too
        mark = len(pushes)                                                   # the select from here
        await select(rig, B)                                                 # lands while the batch is in flight
        await rig.settle()
        status.set()                                                         # the batch's read ends
        for _ in range(4):
            await rig.settle()
        moved = from_view(pushes[mark:], B)                                  # once B is selected
        assert moved and holding_any(moved, C) == [] and failures(rig) == []  # nothing of C, nothing failed
        rig.backend.changes.status = original                                # B's tree reads as built
        gate.set()
        await drain(tasks)
        assert holding(rig.hub.state(), B) == list(PANELS) and foreign(pushes) == []
    asyncio.run(body())


def test_a_polls_refresh_in_flight_for_the_old_row_pushes_nothing_afterwards(tmp_path):
    # Catches: `Transcripts.refresh`, which the poll calls outside any lock, pushing the old row's pages and
    # subagents after the selection moved (it had no guard at all).
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)
        gate = hold_transcript(rig, A)                                       # A's next read held
        poll = asyncio.create_task(rig.sessions.poll_once())                 # a poll: A's strip and pages read again
        await rig.settle()                                                   # held in A's refresh
        mark = len(pushes)
        await select(rig, B)                                                 # the person moves on
        await drain(tasks)                                                   # B's panels
        gate.set()                                                           # A's read ends
        await poll
        await rig.settle()
        moved = from_view(pushes[mark:], B)                                  # once B is selected
        assert moved and holding_any(moved, A) == [] and holding(rig.hub.state(), B) == list(PANELS)
        assert foreign(pushes) == []
    asyncio.run(body())


def test_a_poll_between_the_emptying_and_the_re_root_reads_the_new_row_once(tmp_path):
    # Catches: a poll's re-root and a click's interleaving (two re-roots of one row, or the old row's), or the
    # panels left empty because each thinks the other did it.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)
        calls = {name: [] for name in ("transcripts", "changes", "tree")}    # each follower's re-roots
        for name, calls_of in calls.items():
            follower = getattr(rig.backend, name)                            # the use case
            original = follower.follow                                       # as built

            async def follow(row, original=original, calls_of=calls_of):
                """Recorded, then re-rooted as built."""
                calls_of.append(None if row is None else row.key)            # which row
                await original(row)                                          # the real re-root
            follower.follow = follow                                         # `Sessions` calls it by attribute
        gate, list_raw = asyncio.Event(), rig.cli.list_raw                   # the poll's list read, held

        async def held_list(home):
            """The list answers once the gate opens."""
            await gate.wait()                                                # slow
            return await list_raw(home)                                      # as listed
        rig.cli.list_raw = held_list                                         # what the poll reads
        poll = asyncio.create_task(rig.sessions.poll_once())                 # the poll waits on the list
        await rig.settle()
        mark = len(pushes)
        gate.set()                                                           # the poll resumes right after …
        await select(rig, B)                                                 # … the select's emptying
        await poll
        await drain(tasks)
        assert calls == {"transcripts": [B], "changes": [B], "tree": [B]}    # re-rooted once, on B
        moved = from_view(pushes[mark:], B)                                  # once B is selected
        assert holding(rig.hub.state(), B) == list(PANELS) and moved and holding_any(moved, A) == []
        assert foreign(pushes) == []
    asyncio.run(body())


def test_a_persons_start_empties_before_selecting_and_re_roots_with_no_poll(tmp_path):
    # Catches: `Lifecycle._settle` selecting the new session with `hub.apply` alone, so that the previous
    # session's panels stay under the new one until a poll.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        rig.cli.entries = [entry(A, cwd=GONE), entry(B, cwd=TWO)]            # C is not there yet
        await rooted(rig, tasks, A)
        rig.join()                                                           # a page: the launch runs in the pane
        mark = len(pushes)
        start = asyncio.create_task(rig.lifecycle.start_for_person(THREE, **CHOICE))   # a person's start in C's folder
        await rig.settle()                                                   # its launch runs
        rig.cli.entries = [*rig.cli.entries, entry(C, cwd=THREE)]            # the new session is listed
        rig.pty.end(0)                                                       # the launch ends
        started = await start
        polls = [name for name, _cwd in rig.cli.calls].count("list_raw")     # the reads so far
        await drain(tasks)                                                   # its re-root
        assert started.selected and rig.hub.view.selected == C               # selected
        assert holding(rig.hub.state(), C) == list(PANELS)                   # C's panels
        assert [name for name, _cwd in rig.cli.calls].count("list_raw") == polls  # with no poll
        moved = from_view(pushes[mark:], C)                                  # once C is selected
        assert foreign(pushes[mark:]) == [] and moved and holding_any(moved, A) == []
    asyncio.run(body())


def test_two_selects_with_the_first_re_root_held_at_the_trees_status_read_log_no_failure(tmp_path):
    # Catches: the tree's re-root of the first row, let go during its status read (the marks), going on to
    # list the emptied place: a `TypeError` that `Sessions.follow` logs as `follow.failed`.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)
        gate, status = asyncio.Event(), rig.backend.changes.status           # the tree's status read, held for B

        async def held_status(row):
            """B's marks answer once the gate opens."""
            if row.key == B:                                                 # the first re-root's
                await gate.wait()                                            # slow
            return await status(row)                                         # as read
        rig.backend.changes.status = held_status                             # what `Tree._remark` calls
        await select(rig, B)                                                 # the first click
        for _ in range(4):
            await rig.settle()                                               # its re-root reaches the tree's read
        await select(rig, C)                                                 # the second click
        gate.set()                                                           # B's read ends
        await drain(tasks)
        await rig.settle()
        assert failures(rig) == []                                           # nothing raised, nothing logged
        assert rig.hub.view.selected == C and holding(rig.hub.state(), C) == list(PANELS) and foreign(pushes) == []
    asyncio.run(body())


def first_folder(rig) -> str:
    """The new-session panel's pre-chosen folder: the first entry of `panels.folders`."""
    return rig.hub.state()["panels"]["folders"][0]["path"]                   # the selected session's, on top


def test_the_new_session_panels_first_folder_follows_a_select_without_a_poll(tmp_path):
    # Catches: `panels.folders` put at the poll alone, so that for up to one poll after a click the panel
    # pre-chooses the previous session's folder and Enter starts a session there.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        await rooted(rig, tasks, A)
        assert first_folder(rig) == GONE                                     # A's, as the poll put it
        await select(rig, B)                                                 # a click on B
        await drain(tasks)                                                   # its re-root, no poll
        assert first_folder(rig) == TWO                                      # B's folder first
    asyncio.run(body())


def test_the_new_session_panels_first_folder_follows_a_start_that_selects(tmp_path):
    # Catches: the same lag after a person's start that selects its new session.
    async def body():
        rig, pushes, tasks = setup(tmp_path)                                 # three rows
        rig.cli.entries = [entry(A, cwd=GONE), entry(B, cwd=TWO)]            # C is not there yet
        await rooted(rig, tasks, A)
        rig.join()                                                           # a page: the launch runs in the pane
        start = asyncio.create_task(rig.lifecycle.start_for_person(THREE, **CHOICE))   # a person's start in C's folder
        await rig.settle()                                                   # its launch runs
        rig.cli.entries = [*rig.cli.entries, entry(C, cwd=THREE)]            # the new session is listed
        rig.pty.end(0)                                                       # the launch ends
        assert (await start).selected                                        # C selected
        await drain(tasks)                                                   # its re-root, no poll
        assert first_folder(rig) == THREE                                    # C's folder first
    asyncio.run(body())
