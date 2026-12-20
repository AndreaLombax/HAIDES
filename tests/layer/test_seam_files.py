"""The layer's page files (gate 9): the files directly in the layer's `web` folder whose names
end in `.js`, `.mjs` or `.css` are served under the one fixed prefix `layer/`, listed once when the layer is
installed, with the page's own content types and headers; nothing else of the folder, no folder inside it, no link
that leaves it; a layer's file never takes the address of one of the page's own; with no layer, `layer/…` answers as
any unknown address. The real application over the fakes, served in process; every file is made up.
"""
import asyncio                                                               # the in-process server
import os                                                                    # a link that leaves the folder

from yarl import URL                                                         # an address sent as written

from ade.api.server import LAYER_FILES, WEB_DIR                              # the mapping the seam fills; the page
from ade.usecases import layer_seam                                          # under test
from tests.api.served import served                                          # the served backend
from tests.layer.planted import plant                                        # a made-up package

SOURCE = '''
from pathlib import Path
class Made:
    web, modules = Path(__file__).resolve().parent / "web", ("../layer/mark.js",)
    async def state(self, session_id, cwd):
        return None
def install(backend):
    return Made()
'''
FILES = {"web/mark.js": "// made-up mark\n", "web/a.b-c.mjs": "// made-up module\n", "web/sheet.css": "/* made up */\n",
         "web/notes.txt": "made-up notes\n", "web/sub/x.js": "// made-up, in a folder inside\n",
         "web/main.js": "// a made-up module named as the page's own\n", "web/style.css": "/* named as the page's */\n"}
HEADERS = ("Content-Type", "Referrer-Policy", "Cache-Control")               # what every asset answers with


def layer_folder(tmp_path, monkeypatch, name: str):
    """The planted package's `web` folder, with a link that leaves it and one that stays inside."""
    folder = plant(tmp_path, monkeypatch, name, SOURCE, FILES) / "web"      # the package's page files
    (tmp_path / "outside.js").write_text("// made-up, outside the folder\n", encoding="utf-8")  # a file elsewhere
    os.symlink(tmp_path / "outside.js", folder / "out.js")                   # a link that leaves the folder
    os.symlink(folder / "mark.js", folder / "inside.js")                     # a link to a file of the folder
    return folder                                                            # for the case


def test_only_the_layer_s_own_modules_and_sheets_directly_in_its_folder(tmp_path, monkeypatch):
    # Catches: a text file, a folder inside or a link that leaves the folder listed, or a page module left out.
    folder = layer_folder(tmp_path, monkeypatch, "made_up_files_layer")      # the made-up folder
    assert sorted(layer_seam.files_of(folder)) == ["a.b-c.mjs", "inside.js", "main.js", "mark.js", "sheet.css",
                                                   "style.css"]             # by name, nothing else
    assert layer_seam.files_of(None) == {}                                   # a layer with no page files


def test_served_under_layer_with_the_page_s_headers_and_never_in_the_page_s_place(tmp_path, monkeypatch):
    # Catches: a layer's file served with other headers or another type, a file outside the list served, a file added
    # after the start served, or a layer's `main.js` or `style.css` answering at the page's own address.
    layer_folder(tmp_path, monkeypatch, "made_up_served_layer")              # the made-up package
    async def body():
        async with served(tmp_path / "app") as (backend, client):
            assert layer_seam.install(backend, "made_up_served_layer", backend.app[LAYER_FILES]) == "installed"
            (tmp_path / "planted/made_up_served_layer/web/late.js").write_text("// late\n", encoding="utf-8")
            get = lambda path: client.get(URL(f"/{backend.access.secret}/{path}", encoded=True))  # as written
            seen = {}                                                        # path → (status, headers, body)
            for path in ("layer/mark.js", "layer/a.b-c.mjs", "layer/sheet.css", "layer/inside.js", "layer/main.js",
                         "layer/notes.txt", "layer/sub", "layer/out.js", "layer/late.js", "layer/%2e%2e",
                         "js/main.js", "style.css"):                         # each address a page could ask for
                response = await get(path)                                   # asked
                seen[path] = (response.status, {h: response.headers.get(h) for h in HEADERS}, await response.text())
            return seen
    seen = asyncio.run(body())
    page_js = seen["js/main.js"][1]                                          # the page's own module's headers
    assert seen["layer/mark.js"] == (200, page_js, "// made-up mark\n")      # the same headers as the page's
    assert seen["layer/a.b-c.mjs"][:2] == (200, page_js) and seen["layer/inside.js"][0] == 200
    assert seen["layer/sheet.css"][:2] == (200, {**page_js, "Content-Type": "text/css"})  # a sheet, as the page's
    assert seen["layer/main.js"][2] == "// a made-up module named as the page's own\n"  # under `layer/` only
    for path in ("layer/notes.txt", "layer/sub", "layer/out.js", "layer/late.js", "layer/%2e%2e"):  # refused
        assert seen[path][0] == 404, path
    assert seen["js/main.js"][2] == (WEB_DIR / "js/main.js").read_text(encoding="utf-8")  # the page's own, unchanged
    assert seen["style.css"][2] == (WEB_DIR / "style.css").read_text(encoding="utf-8")


def test_with_no_layer_layer_addresses_answer_as_unknown_ones(tmp_path):
    # Catches: a route of the layer served (or answering otherwise than an unknown address) where none is installed.
    async def body():
        async with served(tmp_path) as (backend, client):
            secret = backend.access.secret                                   # under it
            return [(await client.get(f"/{secret}/{path}")).status for path in ("layer/anything.js", "nothing/x.js")]
    assert asyncio.run(body()) == [404, 404]                                 # alike
