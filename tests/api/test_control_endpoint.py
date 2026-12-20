"""The control endpoint's own work: a request is `{command, args, caller}` as JSON, the caller is named by its
row when it passed a listed session's id, else «a script», and the answer is the table's, unchanged.
"""
import asyncio                                                               # the in-process server

from ade.api.control import ROUTE, SCRIPT                                    # `/control`; a caller with no session
from ade.usecases.commands.table import Caller, Via                          # the record the table gets
from tests.api.control_served import served_with_control                     # the page and the endpoint, one port
from tests.fakes.app import fake_adapters                                    # the fakes, to list an unnamed row

MALFORMED = "a command is {command, args, caller} as JSON"                   # what a malformed request is told


def test_a_malformed_request_is_refused_before_the_table(tmp_path):
    # Catches: a body that is not JSON, or of another shape, reaching the table (or crashing the endpoint), and a
    # caller that is not a session id taken as one.
    async def body():
        async with served_with_control(tmp_path) as (backend, client):
            bearer = {"Authorization": f"Bearer {backend.access.token}"}     # the right token
            bodies = [{"data": "command=state"}, {"json": ["state"]}, {"json": {"args": {}}},
                      {"json": {"command": 7}}, {"json": {"command": "state", "args": ["x"]}},
                      {"json": {"command": "state", "caller": 12}}]          # a form, a list, no name, …
            for sent in bodies:                                              # each one
                response = await client.post(ROUTE, headers=bearer, **sent)  # posted with the token
                assert response.status == 400, sent                         # refused as malformed
                assert await response.json() == {"ok": False, "error": MALFORMED}, sent
            assert backend.hub.state()["driving"]["outside"] is None         # nothing reached the table
            assert [e for e in backend.adapters.log.events if e[0] == "command"] == []  # nor its log line
            plain = await client.post(ROUTE, headers=bearer, json={"command": "state"})  # args and caller left out
            assert plain.status == 200 and (await plain.json())["ok"] is True  # both are optional
    asyncio.run(body())


def test_the_caller_is_named_by_its_row(tmp_path):
    # Catches: a notice that names the wrong caller (the person cannot tell who moved the view), a caller's id
    # shown raw instead of its row, or an unknown id shown as if it were a session.
    async def body():
        adapters = fake_adapters(tmp_path)                                   # the fixture's three sessions …
        adapters.cli.entries = adapters.cli.entries + [{"pid": 5151, "cwd": "/home/user/project-2",
                                                        "kind": "interactive", "startedAt": 1794508100000,
                                                        "sessionId": "00000000-0000-4000-8000-0000000000b1"}]
        async with served_with_control(tmp_path, adapters) as (backend, client):  # … and an unnamed interactive one
            await backend.sessions.poll_once()                               # listed
            bearer = {"Authorization": f"Bearer {backend.access.token}"}     # the right token
            cases = [("00000000-0000-4000-8000-000000000002", "made-up text 2"),  # a named row: its name
                     ("00000000-0000-4000-8000-0000000000b1", "sid:00000000-0000-4000-8000-0000000000b1"),  # its key
                     ("00000000-0000-4000-8000-00000000ffff", SCRIPT), (None, SCRIPT)]  # not listed; none passed
            for caller, label in cases:                                      # each caller in turn
                await client.post(ROUTE, headers=bearer, json={"command": "state", "args": {}, "caller": caller})
                assert backend.hub.state()["driving"]["outside"]["caller"] == label, caller  # the notice's caller
            assert [e[1]["caller"] for e in backend.adapters.log.events if e[0] == "command"] == [
                "made-up text 2", "sid:00000000-0000-4000-8000-0000000000b1", SCRIPT, SCRIPT]  # one line each
    asyncio.run(body())


def test_the_answer_is_the_tables_unchanged(tmp_path):
    # Catches: an endpoint that rewrites, wraps or drops part of the table's answer, or calls it as the page.
    async def body():
        async with served_with_control(tmp_path) as (backend, client):
            await backend.sessions.poll_once()                               # three sessions listed
            bearer = {"Authorization": f"Bearer {backend.access.token}"}     # the right token
            sent = {"command": "subagents", "args": {"session": "made-up"}, "caller": None}  # a refused read
            answer = await (await client.post(ROUTE, headers=bearer, json=sent)).json()  # through the endpoint
            direct = await backend.table.call("subagents", {"session": "made-up"}, Caller(Via.CONTROL, None, SCRIPT))
            assert answer == direct and answer["ok"] is False                # the same words
            listing = await (await client.post(ROUTE, headers=bearer, json={"command": "commands"})).json()
            assert listing == {"ok": True, "result": backend.table.listing()}  # the table as the table lists it
            unknown = await (await client.post(ROUTE, headers=bearer, json={"command": "no-such"})).json()
            assert unknown == {"ok": False, "error": "unknown command: no-such"}  # the table's own refusal
    asyncio.run(body())
