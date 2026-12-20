"""`elsewhere`, `adopt` and the refusal to stop a session outside the app, through the real routes: the page's
`/<secret>/command` and the control endpoint `/control` answer them alike, over the fakes with the fixture's third row
named a session outside the app. Every expected value is written out here.
"""
import asyncio                                                               # the routes are async

from tests.api.control_served import served_with_control                    # the real application, both routes
from tests.fakes.app import fake_adapters                                    # the fakes
from tests.fakes.own import all_but                                          # the fakes' claim policy

STRANGER = "00000003"                                                        # the fixture's third row
REFUSED = ("made-up text 3 runs outside the app: `adopt` it first, or open it from the new-session panel")


def test_both_routes_list_refuse_and_adopt_a_session_outside_the_app(tmp_path):
    # Catches: a way in that names a session outside the app to `stop` (the control endpoint is a second path), or
    # one that cannot reach `elsewhere` or `adopt`.
    async def body():
        adapters = fake_adapters(tmp_path, home="/home/user")                # the fixture's three rows
        adapters.claim = all_but([STRANGER])                                 # the third outside the app
        async with served_with_control(tmp_path, adapters) as (backend, client):
            await backend.sessions.poll_once()
            page = lambda name, args: client.post(f"/{backend.access.secret}/command", json={"name": name, "args": args})
            control = lambda name, args: client.post("/control", json={"command": name, "args": args, "caller": None},
                                                     headers={"Authorization": f"Bearer {backend.access.token}"})
            listed = [await (await way("elsewhere", {})).json() for way in (page, control)]
            stops = [await (await way("stop", {"session": STRANGER})).json() for way in (page, control)]
            adopted = await (await control("adopt", {"session": STRANGER})).json()
            after = await (await page("elsewhere", {})).json()
            return listed, stops, adopted, after, [r["key"] for r in backend.hub.state()["rows"]], backend.adapters.cli
    listed, stops, adopted, after, rows, cli = asyncio.run(body())
    assert listed[0] == listed[1] == {"ok": True, "result": [{"key": STRANGER, "name": "made-up text 3",
                                                              "folder": "~/project-1",
                                                              "words": "started outside the app · working"}]}
    assert stops == [{"ok": False, "error": REFUSED}] * 2 and "stop" not in [n for n, _ in cli.calls]
    assert adopted["ok"] is True and after == {"ok": True, "result": []} and STRANGER in rows
