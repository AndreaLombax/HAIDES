"""The thin real path, in process, no browser: the state socket pushes the empty state, and a command
that is not built yet answers so, with the stage that builds it.
"""
import asyncio                                                               # the in-process server
import json                                                                  # the fixture
from pathlib import Path                                                     # its place

from tests.api.served import served                                          # the served backend

EMPTY = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "state-empty.json").read_text(encoding="utf-8"))


def test_empty_state_pushed(tmp_path):
    """A page that opens the state socket gets `{type: state, state}` at once, and the state is the fixture."""
    async def body():
        async with served(tmp_path) as (backend, client):
            socket = await client.ws_connect(f"/{backend.access.secret}/state")  # as `js/api.openState` does
            frame = await asyncio.wait_for(socket.receive_json(), 5)         # the first frame, unasked
            assert frame == {"type": "state", "state": EMPTY}                # the whole empty tree
            second = await client.ws_connect(f"/{backend.access.secret}/state")  # a second page
            assert (await asyncio.wait_for(second.receive_json(), 5))["state"] == EMPTY  # draws the same state
            await socket.close()                                             # the pages leave
            await second.close()
            await asyncio.sleep(0)                                           # the handlers see the close
    asyncio.run(body())


def test_unbuilt_command_answers_not_built(tmp_path):
    """A known command answers `not built: <name> (stage <n>)` with the stage that owns it; an unknown one and a
    malformed request are refused; all with the table's `{ok: false, error}` shape."""
    async def body():
        async with served(tmp_path) as (backend, client):
            url = f"/{backend.access.secret}/command"                        # where `js/api.sendCommand` posts

            async def call(payload):
                """One POST; its status and its JSON answer."""
                response = await client.post(url, json=payload)              # as the page sends it
                return response.status, await response.json()                # what the page reads

            assert await call({"name": "select", "args": {"session": "00000001"}}) == (  # its handler runs; no poll yet
                200, {"ok": False, "error": "no single session is named '00000001'"})
            assert await call({"name": "open-link", "args": {"text": "./a.py"}}) == (  # its handler runs; nothing selected
                200, {"ok": False, "error": "not opened: ./a.py names a file, and no session is selected"})
            assert await call({"name": "keys", "args": {"session": "00000001", "text": "x"}}) == (  # its handler runs
                200, {"ok": False, "error": "no single session is named '00000001'"})
            assert await call({"name": "state"}) == (200, {"ok": True, "result": EMPTY})  # the empty state
            assert await call({"name": "corners", "args": {"value": "round"}}) == (  # its handler runs; after `state`: it pushes
                200, {"ok": True, "result": None})
            assert await call({"name": "diff", "args": {"session": "00000001"}}) == (  # its session is checked first
                200, {"ok": False, "error": "no single session is named '00000001'"})
            assert await call({"name": "no-such-command", "args": {}}) == (
                200, {"ok": False, "error": "unknown command: no-such-command"})
            assert await call({"args": {}}) == (400, {"ok": False, "error": "a command is {name, args} as JSON"})
            assert await call({"name": "select", "args": ["00000001"]}) == (
                400, {"ok": False, "error": "a command is {name, args} as JSON"})
            form = await client.post(url, data={"name": "select"})           # a form post from another page's form
            assert form.status == 400                                        # JSON only
    asyncio.run(body())


ARGS = {                                                                     # valid arguments for each command
    "diff": {"session": "00000001"}, "file-diff": {"session": "00000001", "path": "a.py"},
    "ls": {"session": "00000001"}, "file": {"session": "00000001", "path": "a.py"},
    "artifacts": {"session": "00000001"}, "subagents": {"session": "00000001"},
    "subagent-items": {"session": "00000001", "agent": "a1"}, "logs": {"session": "00000001"},
    "select": {"session": "00000001"}, "open-file": {"path": "a.py"}, "open-link": {"text": "./a.py"},
    "reveal-link": {"text": "./a.py"},                                       # a clicked path, in its folder
    "reveal-file": {"path": "a.py"}, "open-default": {"path": "a.py"},       # a Files row's two acts
    "link": {"text": "./a.py"},                                              # a clicked link's text
    "wing": {"wing": "bar", "shown": True}, "collapse": {"section": "files", "collapsed": True},
    "palette": {"name": "dark"}, "font": {"family": "x"}, "size": {"px": 14}, "corners": {"value": "round"},
    "edge-peek": {"value": "off"},                                           # the edge peek off
    "colours": {"value": "coloured"},                                        # the coloured labels
    "zoom": {"percent": 110},                                                # a percent of the range
    "import-palette": {"source": "file", "value": "/x.json"}, "start": {"folder": "relative/x"},
    "stop": {"session": "00000001"}, "restart": {"session": "00000001"}, "delete": {"session": "00000001"},
    "keys": {"session": "00000001", "text": "x"}, "keys-switch": {"on": True}, "setting": {"name": "cap", "value": ""},
    "folders": {"typed": "~/"},                                              # the folders under the home
    "pick-folder": {},                                                       # the system's folder dialog
    "bring": {"session": "00000001"},                                        # a background row
    "shell": {"shown": True},                                                # no shell socket open
    "end-shell": {"slot": 1},                                                # the drawer's ✕ of the second place
    "diff-unfold": {"path": "a.py", "unfolded": True},                       # one file of the Diff tab
    "worktree": {"path": "/home/user/x"}, "worktrees": {"session": "00000001"},  # a worktree; the session's
    "hide": {"session": "00000003"},                                         # hidden (no later command names it)
    "restore": {"session_id": "00000000-0000-4000-8000-0000000000ff"},       # names no hidden entry
    "forget": {"session_id": "00000000-0000-4000-8000-0000000000ff"},        # the same
    "rename": {"session": "00000002", "label": "made-up label"},             # a label kept
    "pin": {"session": "00000002"},                                          # pinned: the other way
    "filter-folder": {"folder": "/made-up/none"},                            # no session runs there: refused
    "adopt": {"session": "00000001"},                                        # own already (the fakes' policy)
    "resumable": {"folder": "/home/user/project-1"},                         # no transcript: no row
    "resume": {"session_id": "00000000-0000-4000-8000-0000000000ff", "folder": "relative/x"},  # refused at once
    "trust": {"session_id": "00000000-0000-4000-8000-0000000000ff", "folder": "relative/x"},  # refused at once
    "agent-view": {"folder": "relative/x"},                                  # refused at once: no pty opens
}
LAST = ("hide-all",)                                                         # called after every other command: it
                                                                             # hides the two rows `hide` leaves
NOT_BUILT: dict[str, str] = {}  # command → the stage that builds it: none left, every command is built
ERRORS = {"subagent-items": "00000001 has no subagent 'a1'",                 # reached their handlers, and said why
          "keys": "the keys switch is off",                                  # the rule's first refusal
          "start": "the folder must be an absolute path, not 'relative/x'",
          "delete": "`claude rm 00000001` ended with exit code 0",           # the fake still lists it: not deleted
          "import-palette": "/x.json: no such file",                         # the store's words
          "open-link": "not opened: ./a.py names a file, and no session is selected",  # its handler runs: nothing selected
          "reveal-link": "not shown: ./a.py names a file, and no session is selected",  # the same: nothing selected
          "reveal-file": "not shown: a.py names a file, and no session is selected",  # a Files row's: the same
          "open-default": "not opened: a.py names a file, and no session is selected",  # the same
          "file": "a.py: no such file or folder in the checkout",            # the tree over `Changes`: the app's words, no raw error
          "ls": "the session's folder: no such file or folder in the checkout",  # not on the fake disk
          "centre": "no file is open: the session is hidden only beside an open file",  # nothing open
          "redraw": "redraw: no session is attached in the pane",            # nothing attached
          "pick-folder": "no folder dialog here: type a path",               # the fakes have none
          "next-waiting": "no session needs you",                            # no orange row, said why
          "bring": "made-up text 1 is not open in another terminal: nothing was done",  # a background row
          "diff-unfold": "no session is selected: the Diff tab unfolds the selected session's files",  # none selected
          "worktree": "worktree: /home/user/x is not a worktree of this session's repository: nothing changed",  # not one
          "restore": "restore: no hidden session has the id 00000000-0000-4000-8000-0000000000ff",  # none hidden
          "forget": "forget: no hidden session has the id 00000000-0000-4000-8000-0000000000ff",  # none hidden
          "filter-folder": "filter-folder: no session in the list runs in /made-up/none",  # nothing to show
          "shell": "shell: no page is open: a shell starts from a window",   # never by itself
          "end-shell": "shell: no session is selected",                      # called before `select`, by name
          "open-shell": "shell: no session is selected",                     # called before `select`, by name
          "adopt": "adopt: made-up text 1 is in the list already: nothing was done",  # every fake row is own
          "resume": "the folder must be an absolute path, not 'relative/x'",  # the folder checked first
          "trust": "the folder must be an absolute path, not 'relative/x'",  # before the pane is touched
          "agent-view": "the folder must be an absolute path, not 'relative/x'"}  # before the pane is touched


def test_every_command_is_reachable_and_says_its_stage(tmp_path):
    """Each of the 81 names reaches its handler through the page's route with valid arguments: every command
    answers from its use case; one whose use case is not built says which stage builds it. `hide-all` is called last
    (it hides every row the list draws, which the later commands of the name order would name)."""
    async def body():
        async with served(tmp_path) as (backend, client):
            await backend.sessions.poll_once()                               # the fixture's three sessions
            names = [entry["name"] for entry in backend.table.listing()]     # the table's own listing
            assert len(names) == 81 and names == sorted(names)               # every command, by name
            for name in [n for n in names if n not in LAST] + list(LAST):    # each through the real route
                payload = {"name": name, "args": ARGS.get(name, {})}         # as the page sends it
                answer = await (await client.post(f"/{backend.access.secret}/command", json=payload)).json()
                if name in NOT_BUILT:                                        # a use case not built
                    assert answer == {"ok": False, "error": f"not built: {name} (stage {NOT_BUILT[name]})"}, answer
                elif name in ERRORS:                                         # refused by its own handler
                    assert answer == {"ok": False, "error": ERRORS[name]}, answer
                else:                                                        # built: it answered
                    assert answer["ok"] is True, (name, answer)              # from its use case
    asyncio.run(body())
