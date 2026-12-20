"""The rows through the API: each pushed row carries exactly the `state`, `status` and `waitingFor` of its entry in
the same poll, and the entry itself beside the parsed fields.
"""
import asyncio                                                               # the in-process server
import json                                                                  # the fixture
from pathlib import Path                                                     # its place

from tests.api.served import served                                          # the served backend

FIXTURE = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "agents-list-run-p.json")
                     .read_text(encoding="utf-8"))["data"]                   # three entries of run P (2.1.322)
BLOCKED = {"id": "0000000d", "cwd": "/home/user/project-1", "kind": "background", "startedAt": 1794508600000,
           "sessionId": "00000000-0000-4000-8000-00000000000d", "status": "waiting", "state": "blocked",
           "waitingFor": "made-up reason", "pid": 4343}                      # a waitingFor this version has no words for
QUIET = {"id": "0000000e", "cwd": "/home/user/project-1", "kind": "background", "startedAt": 1794508700000,
         "state": "stopped"}                                                 # no status, no waitingFor, no process


def test_raw_entry_beside_row(tmp_path):
    # Catches: a row whose state, status or waitingFor came from an older poll, from a default, or from the parsed
    # words instead of the entry; and an API row that drops the raw entry (nothing thrown away).
    async def body():
        async with served(tmp_path) as (backend, client):
            entries = [dict(e) for e in FIXTURE] + [dict(BLOCKED), dict(QUIET)]  # the recorded three and two more
            backend.adapters.cli.entries = entries                           # what the list prints
            socket = await client.ws_connect(f"/{backend.access.secret}/state")  # as `js/api.openState` does
            await asyncio.wait_for(socket.receive_json(), 5)                 # the empty tree
            await backend.sessions.poll_once()                               # one poll
            rows = (await asyncio.wait_for(socket.receive_json(), 5))["state"]["rows"]  # pushed by it
            by_key = {row["key"]: row for row in rows}                       # every row, by its key
            assert sorted(by_key) == ["00000001", "00000002", "00000003", "0000000d", "0000000e"]
            assert (by_key["0000000e"]["status"], by_key["0000000e"]["waiting_for"]) == (None, None)  # never a default
            for e in entries:                                                # each entry of this poll
                row = by_key[e["id"]]                                        # its row
                assert row["raw"] == e                                       # the entry as written, beside the row
                assert (row["state"], row["status"], row["waiting_for"]) == (e["state"], e.get("status"), e.get("waitingFor"))
            assert by_key["0000000d"]["words"] == "needs you" and by_key["0000000d"]["orange"] is True  # its words
            assert by_key["00000003"]["state"] == "working" and by_key["00000003"]["status"] == "busy"  # as recorded
            entries[0]["status"] = "busy"                                    # the next poll reports another status
            entries[0]["state"] = "working"                                  # and another state
            await backend.sessions.poll_once()                               # the next poll
            rows = (await asyncio.wait_for(socket.receive_json(), 5))["state"]["rows"]
            first = next(row for row in rows if row["key"] == "00000001")    # the changed one
            assert (first["state"], first["status"], first["raw"]["state"]) == ("working", "busy", "working")
            await socket.close()                                             # the page leaves
    asyncio.run(body())
