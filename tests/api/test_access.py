"""Access to the page, in four tests (the secret on every request, a code that works once, a foreign origin refused,
a loopback host name), so that the app never serves without its checks. Each drives the real application; the
rules alone are also asked directly. The fixed list of assets (more than one style sheet) is tested here too.
"""
import asyncio                                                               # the in-process server
import re                                                                    # the shell's links

from ade.api import access as rules                                          # the rules, tested alone
from ade.api.server import WEB_DIR                                           # the page's own folder
from tests.api.served import served                                          # the served backend

EVIL = "http://evil.example"                                                 # another page's origin
SHEET_LINK = re.compile(r'<link rel="stylesheet" href="([^"]+)">')           # a style sheet the shell links


def test_secret_on_every_request(tmp_path):
    """The page, an asset, the command route and the state socket answer only under `/<secret>/`; anything else,
    a wrong secret included, is 404; every answer forbids the Referer."""
    async def body():
        async with served(tmp_path) as (backend, client):
            secret = backend.access.secret                                   # kept in memory only
            for path in ("/", "/style.css", "/js/main.js", "/vendor/xterm.mjs", "/state", "/wrong-secret/"):
                response = await client.get(path)                            # no secret, or a wrong one
                assert response.status == 404, path                          # not found, like any unknown address
                assert response.headers["Referrer-Policy"] == "no-referrer"  # even on a refusal
            assert (await client.post("/command", json={"name": "state", "args": {}})).status == 404
            for path, kind in (("/", "text/html"), ("/style.css", "text/css"), ("/js/main.js", "text/javascript"),
                               ("/vendor/xterm.mjs", "text/javascript")):
                response = await client.get(f"/{secret}{path}")              # the same addresses, with the secret
                assert response.status == 200 and response.headers["Content-Type"].startswith(kind), path
                assert response.headers["Referrer-Policy"] == "no-referrer" and response.headers["Cache-Control"] == "no-store"
            assert (await client.get(f"/{secret}/js/../launcher.py")).status == 404  # nothing outside the fixed list
            assert (await client.get(f"/{secret}/vendor/VENDOR.md")).status == 404   # not a module, not a style sheet
    asyncio.run(body())
    held = rules.Access(secret="s3cret", token="t0ken", port=4000)           # a made-up access state
    assert rules.check_page_request(held, "127.0.0.1:4000", None, "/s3cret/js/api.js") is None
    assert rules.check_page_request(held, "127.0.0.1:4000", None, "/s3cre/") == rules.Refusal(404, "not found")
    assert rules.check_page_request(held, "127.0.0.1:4000", None, "/s3cret") == rules.Refusal(404, "not found")


def _page_folder(root):
    """A page folder of its own: the shell, two root sheets, a module, and files that are not the page's."""
    web = root / "web"                                                       # the folder the server reads at start
    (web / "js").mkdir(parents=True)                                         # its modules' folder
    (web / "index.html").write_text("<!doctype html>\n", encoding="utf-8")  # the shell
    (web / "style.css").write_text(":root {}\n", encoding="utf-8")          # the first sheet
    (web / "second.css").write_text(".second {}\n", encoding="utf-8")       # another sheet at the root
    (web / "notes.txt").write_text("not a sheet\n", encoding="utf-8")       # at the root, not a sheet
    (web / "js" / "main.js").write_text("export {};\n", encoding="utf-8")   # a module
    (root / "outside.css").write_text(".outside {}\n", encoding="utf-8")    # a sheet beside the folder, not in it
    return web                                                               # served in place of `ade/web`


def test_every_root_sheet_is_served(tmp_path):
    """Every `*.css` directly in the page's folder at start is served as `text/css` under the secret, by name;
    a sheet that is not there, a file of the root that is not a sheet, and a name that leaves the folder are 404,
    and the secret is still required."""
    async def body():
        async with served(tmp_path, web_dir=_page_folder(tmp_path)) as (backend, client):
            secret = backend.access.secret                                   # kept in memory only
            for name in ("style.css", "second.css"):                         # both root sheets
                response = await client.get(f"/{secret}/{name}")             # by name, under the secret
                assert response.status == 200 and response.headers["Content-Type"].startswith("text/css"), name
                assert response.headers["Cache-Control"] == "no-store"       # the same headers as any answer
            for path in ("missing.css", "index.html", "notes.txt", "..%2Foutside.css", "js/..%2F..%2Foutside.css"):
                assert (await client.get(f"/{secret}/{path}")).status == 404, path  # not on the fixed list
            for path in ("/second.css", "/wrong-secret/second.css"):         # no secret, or a wrong one
                assert (await client.get(path)).status == 404, path          # the secret is still required
            assert (await client.get(f"/{secret}/")).status == 200           # the page itself still answers
    asyncio.run(body())


def test_every_sheet_the_shell_links_is_served(tmp_path):
    """Each style sheet `index.html` links, in its order, is served as `text/css`; every root sheet is linked by the
    shell (a layer's own sheet is served under `layer/`, never among the page's)."""
    links = SHEET_LINK.findall((WEB_DIR / "index.html").read_text(encoding="utf-8"))  # in the shell's order
    assert links[:2] == ["vendor/xterm.css", "style.css"]                    # the widget's, then the shared one
    assert sorted(links[1:]) == sorted(p.name for p in WEB_DIR.glob("*.css"))  # none unlinked
    async def body():
        async with served(tmp_path) as (backend, client):
            for link in links:                                               # each sheet a page can ask for
                response = await client.get(f"/{backend.access.secret}/{link}")  # as the page asks for it
                assert response.status == 200 and response.headers["Content-Type"].startswith("text/css"), link
    asyncio.run(body())


def test_code_works_once(tmp_path):
    """`/<one-time code>` redirects to `/<secret>/` once; again, unknown, or after ten seconds, it is 404."""
    async def body():
        async with served(tmp_path) as (backend, client):
            clock = backend.adapters.clock                                   # the fake clock
            code = rules.new_code(backend.access, clock.monotonic())         # as `Backend.open_window` mints it
            first = await client.get(f"/{code}", allow_redirects=False)      # the browser's first request
            assert first.status == 302 and first.headers["Location"] == f"/{backend.access.secret}/"
            assert first.headers["Referrer-Policy"] == "no-referrer"         # the code never leaves in a Referer
            assert (await client.get(f"/{code}", allow_redirects=False)).status == 404  # spent
            assert (await client.get("/never-minted", allow_redirects=False)).status == 404  # unknown
            late = rules.new_code(backend.access, clock.monotonic())         # a second code
            await clock.advance(10.5)                                        # its ten seconds pass
            assert (await client.get(f"/{late}", allow_redirects=False)).status == 404  # dead
            backend.open_window()                                            # what the launcher does at start
            opened = backend.adapters.browser.opened[-1]                     # the address the browser was given
            assert opened.startswith(f"http://127.0.0.1:{backend.access.port}/") and backend.access.secret not in opened
    asyncio.run(body())
    held = rules.Access(secret="s", token="t", port=1)                       # the rule alone
    code = rules.new_code(held, now=100.0)                                   # lives until 110.0
    assert rules.redeem_code(held, code, now=109.9) is True and rules.redeem_code(held, code, now=109.9) is False
    assert rules.redeem_code(held, rules.new_code(held, now=100.0), now=110.1) is False  # past its life


def test_foreign_origin_refused(tmp_path):
    """A request carrying another page's `Origin` is refused, the socket included; the app's own passes, and one
    with no `Origin` passes with the secret."""
    async def body():
        async with served(tmp_path) as (backend, client):
            secret, own = backend.access.secret, f"http://127.0.0.1:{backend.access.port}"  # the page's own origin
            assert (await client.get(f"/{secret}/", headers={"Origin": EVIL})).status == 403
            post = await client.post(f"/{secret}/command", json={"name": "state", "args": {}}, headers={"Origin": EVIL})
            assert post.status == 403 and await post.text() == "origin refused"
            socket = await client.get(f"/{secret}/state", headers={"Origin": EVIL, "Upgrade": "websocket",
                                      "Connection": "Upgrade", "Sec-WebSocket-Version": "13",
                                      "Sec-WebSocket-Key": "dGhlIHNhbXBsZSBub25jZQ=="})  # a handshake from elsewhere
            assert socket.status == 403                                      # no socket for another page
            assert (await client.get(f"/{secret}/", headers={"Origin": own})).status == 200
            assert (await client.get(f"/{secret}/")).status == 200           # no Origin: the secret is enough
    asyncio.run(body())
    held = rules.Access(secret="s", token="t", port=4000)                    # the rule alone
    assert rules.check_page_request(held, "localhost:4000", "http://localhost:4000", "/s/") is None
    assert rules.check_page_request(held, "localhost:4000", "http://127.0.0.1:4001", "/s/") == rules.Refusal(403, "origin refused")
    assert rules.check_page_request(held, "localhost:4000", "null", "/s/") == rules.Refusal(403, "origin refused")


def test_host_is_loopback_name(tmp_path):
    """`Host` must be `127.0.0.1:<port>` or `localhost:<port>`: any other name, or another port, is refused
    before the secret is even looked at."""
    async def body():
        async with served(tmp_path) as (backend, client):
            secret, port = backend.access.secret, backend.access.port       # the real secret, the real port
            for host in (f"evil.example:{port}", f"127.0.0.1:{port + 1}", "127.0.0.1", f"127.0.0.1.evil.example:{port}"):
                response = await client.get(f"/{secret}/", headers={"Host": host})  # the right secret, the wrong name
                assert response.status == 403 and await response.text() == "host refused", host
            assert (await client.get(f"/{secret}/", headers={"Host": f"localhost:{port}"})).status == 200
    asyncio.run(body())
    unbound = rules.Access(secret="s", token="t")                            # before the socket is bound
    assert rules.check_page_request(unbound, "127.0.0.1:0", None, "/s/") == rules.Refusal(403, "host refused")
    assert rules.check_source(rules.Access("s", "t", 4000), None, None) == rules.Refusal(403, "host refused")
