"""Access to the control endpoint: the token opens the command table and nothing else, and the
endpoint takes it only from a loopback host, with no browser origin, compared in constant time. Kept apart from
`test_access.py`, which checks the page's own access.
"""
import asyncio                                                               # the in-process server

import aiohttp                                                               # a refused socket handshake
import pytest                                                                # the expected refusal

from ade.api import access as rules                                          # the rule, asked alone
from ade.api.control import ROUTE                                            # `/control`
from tests.api.control_served import served_with_control                     # the page and the endpoint, one port

EVIL = "http://evil.example"                                                 # another page's origin


def test_control_token_opens_the_table_only(tmp_path):
    # Catches: a token that opens the page, an asset or a socket (the terminal input among them); and a control
    # endpoint that answers without the token, with a wrong one, from a browser page, or under a foreign host name.
    async def body():
        async with served_with_control(tmp_path) as (backend, client):
            token, port = backend.access.token, backend.access.port          # the control token; the bound port
            bearer = {"Authorization": f"Bearer {token}"}                    # as `ade` sends it
            for path in ("/", f"/{token}/", f"/{token}/style.css", f"/{token}/js/main.js", f"/{token}/state",
                         f"/{token}/term", "/command"):                      # the page's addresses, and its routes bare
                response = await client.get(path, headers=bearer)            # the token in its header
                assert response.status == 404, path                          # nothing of the page opens
            command = await client.post(f"/{token}/command", json={"name": "state", "args": {}}, headers=bearer)
            assert command.status == 404                                    # the page's command route stays shut
            for route in ("state", "term"):                                  # the two sockets
                with pytest.raises(aiohttp.WSServerHandshakeError) as refused:
                    await client.ws_connect(f"/{token}/{route}", headers=bearer)  # the token as the secret
                assert refused.value.status == 404, route                    # no socket

            async def post(headers):
                """`state` posted to the control endpoint with these headers; (status, JSON answer)."""
                answer = await client.post(ROUTE, json={"command": "state", "args": {}, "caller": None}, headers=headers)
                return answer.status, await answer.json()                    # what `ade` reads

            refusals = [({}, 401), ({"Authorization": "Bearer wrong-token"}, 401), ({"Authorization": token}, 401),
                        ({"Authorization": f"Basic {token}"}, 401), ({"Authorization": f"Bearer {token}x"}, 401),
                        ({**bearer, "Origin": f"http://127.0.0.1:{port}"}, 403), ({**bearer, "Origin": EVIL}, 403),
                        ({**bearer, "Origin": "null"}, 403), ({**bearer, "Host": f"evil.example:{port}"}, 403),
                        ({**bearer, "Host": f"127.0.0.1:{port + 1}"}, 403)]  # each refused before the table
            for headers, status in refusals:                                 # one at a time
                seen = await post(headers)                                   # refused
                assert seen[0] == status and seen[1]["ok"] is False, (headers, seen)
                assert token not in seen[1]["error"], headers                # the token is never said back
            assert backend.hub.state()["driving"]["outside"] is None         # no refused call reached the table
            status, answer = await post(bearer)                              # the token, loopback, no origin
            assert status == 200 and answer["ok"] is True and answer["result"]["version"] == 1  # the table answered
            assert (await post({**bearer, "Host": f"localhost:{port}"}))[0] == 200  # the other loopback name
    asyncio.run(body())


def test_the_rule_alone():
    # Catches: a rule that lets the app's own origin through (a page of the app holding the token), takes the token
    # without its scheme, or looks at the token before the host.
    held = rules.Access(secret="s3cret", token="t0ken", port=4000)           # a made-up access state
    check = rules.check_control_request                                      # under test
    assert check(held, "127.0.0.1:4000", None, "Bearer t0ken") is None       # the one way in
    assert check(held, "localhost:4000", None, "Bearer t0ken") is None       # the other loopback name
    assert check(held, "127.0.0.1:4000", None, None) == rules.TOKEN_REFUSED  # no header
    assert check(held, "127.0.0.1:4000", None, "t0ken") == rules.TOKEN_REFUSED  # no scheme
    assert check(held, "127.0.0.1:4000", None, "Bearer s3cret") == rules.TOKEN_REFUSED  # the page's secret
    assert check(held, "127.0.0.1:4000", None, "Bearer ") == rules.TOKEN_REFUSED  # an empty token
    assert check(held, "127.0.0.1:4000", "http://127.0.0.1:4000", "Bearer t0ken") == rules.ORIGIN_REFUSED  # a page
    assert check(held, "evil.example:4000", None, "Bearer t0ken") == rules.HOST_REFUSED  # a foreign name
    assert check(held, "evil.example:4000", EVIL, None) == rules.HOST_REFUSED  # the host first
    assert check(rules.Access("s", "t"), "127.0.0.1:0", None, "Bearer t") == rules.HOST_REFUSED  # before the bind
