"""The layer's seam on the page, a layer installed, in headless Chrome over the fake app with the made-up layer of
the public suite (`--layer tests.fakes.layer_madeup`): its module, listed by the backend in the one form, is imported
from `layer/`, links its sheet from there, and draws its one mark right after the line's spacer, before `#marks` and
`#controls`, also after a fold to the session alone and back; a row's answer reaches the page as given and its
`search` word is matched by the filter. Addresses of any other form put into the state after the start (past the
backend's filter) are never requested by the page. With no layer nothing is loaded. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_layer_seam.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # every value, printed
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the repository, the evidence

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
MADE_UP = "tests.fakes.layer_madeup"                                         # the made-up layer
WITH_LAYER = ("--layer", MADE_UP, "--scene", f"{MADE_UP}.scene")             # installed, with its answers
ORDER = """(() => { const out = []; for (let n = document.querySelector('#tabs > .spacer'); n; n = n.nextElementSibling)
  out.push(n.id ? '#' + n.id : n.className); return out; })()"""          # the line from its spacer on
SEEN = """(() => { const m = document.querySelector('#tabs .madeup-mark'), rel = (u) => u.split('/').slice(4).join('/');
  return {text: m ? m.textContent : null, weight: m ? getComputedStyle(m).fontWeight : null,
    sheets: [...document.querySelectorAll('link[rel=stylesheet]')].map((l) => rel(l.href)).filter((p) => p.startsWith('layer/')),
    asked: [...new Set(performance.getEntriesByType('resource').map((e) => rel(e.name)))]
      .filter((p) => p.startsWith('layer/') || p.startsWith('js/made_up')).sort(),
    extensions: window.__ade.state().extensions}; })()"""                  # the mark; what was asked under `layer/`
LAYERS = "Object.fromEntries(window.__ade.state().rows.map((r) => [r.key, r.layer]))"  # each row's answer, as pushed


async def app_with(*args: str) -> "tuple[asyncio.subprocess.Process, str]":
    """Start `python -m tests.fakes.app <args>` and read the address it prints."""
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", *args, cwd=str(REPO),
                                               stdout=asyncio.subprocess.PIPE)  # the real server over the fakes
    line = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    assert line.startswith("ADDRESS http://127.0.0.1:"), line                # loopback, with a one-time code
    return app, line.split(" ", 1)[1].strip()                                # the process and its address


def run(tmp_path, request, args: "tuple[str, ...]", checks) -> dict:
    """The fake app with `args`, headless Chrome at 1440×900 with the manager unfolded, then `checks(person)`."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await app_with(*args)                                     # serving
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            await person.page.viewport(1440, 900)                            # the drawn window's size
            await person.key("q", CTRL)                                      # the reserved chord: the manager
            await until(person.page, "!document.getElementById('bar').hidden")  # unfolded
            return await checks(person)                                      # the case's own
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends, by its pid
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    return asyncio.run(body())                                               # one run


async def layer_checks(person) -> dict:
    """The first row selected, its mark and the line; the other two rows; a fold and back; the filter's word."""
    page, seen = person.page, {}                                             # the page; what was found
    await command(page, "select", {"session": "00000001", "now": True})      # the row with a mark
    seen["first"] = await until(page, f"(s => s.text === 'made-up mark one' && s)({SEEN})", 15.0)  # drawn
    seen["order"], seen["layers"] = await page.eval(ORDER), await until(page, LAYERS)  # the line; the answers
    await command(page, "fold", {})                                          # the session alone
    await until(page, "document.getElementById('app').hasAttribute('data-alone')")
    seen["alone"] = await page.eval(ORDER)                                   # `#marks` at the corner meanwhile
    await command(page, "unfold", {})                                        # back
    await until(page, "!document.getElementById('app').hasAttribute('data-alone')")
    seen["back"] = await until(page, f"(o => o.includes('#marks') && o)({ORDER})")  # the marks in the line again
    await command(page, "select", {"session": "00000002", "now": True})      # the row whose read fails
    seen["failed"] = await until(page, f"(s => s.text === '' && s)({SEEN})")  # no mark
    await command(page, "filter", {"text": "made-up-word"})                  # the layer's `search` word
    seen["filtered"] = await until(page, "(s => s && s.text === 'made-up-word' && s.keys)(window.__ade.state().search)")
    await person.shot("layer-seam-made-up")                                  # evidence
    return seen                                                              # for the assertions


def test_the_made_up_layer_draws_after_the_spacer_with_its_sheet_from_layer(tmp_path, request):
    """Installed: its one module and sheet asked from `layer/`, its mark after the spacer, before and after a fold;
    the rows' answers as given (a mapping, `failed` alone, none); its `search` word matched by the filter."""
    seen = run(tmp_path, request, WITH_LAYER, layer_checks)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the module not loaded, loaded from elsewhere than `layer/`, its sheet not linked from there, or an
    # address of another form listed (the made-up layer offers one: the backend refuses it).
    first = seen["first"]                                                    # the first row selected
    assert first["extensions"] == [{"name": "madeup_mark", "module": "../layer/madeup_mark.js"}]
    assert first["asked"] == ["layer/madeup_mark.css", "layer/madeup_mark.js"] and first["sheets"] == ["layer/madeup_mark.css"]
    assert first["weight"] == "700"                                          # its sheet applied
    # Catches: a layer's nodes put before `#marks` (in the corner while the session is alone), or out of the order.
    assert seen["order"] == seen["back"] == ["spacer", "madeup-mark", "#marks", "#controls"]
    assert seen["alone"] == ["spacer", "madeup-mark", "#controls"]           # `#marks` at the corner, the mark stays
    # Catches: an answer changed on its way, a failed row given more than `failed`, or the filter blind to the word.
    assert seen["layers"] == {"00000003": None, "00000002": {"failed": True},
                              "00000001": {"mark": "made-up mark one", "search": "made-up-word",
                                           "nested": {"made-up": [1, 2.5, None]}}}
    assert seen["failed"]["text"] == "" and seen["filtered"] == ["00000001"]


async def refusal_checks(person) -> dict:
    """The state's extensions once the made-up layer has put its bad addresses there, then what the page asked."""
    page = person.page                                                       # the page
    await until(page, "window.__ade.state().extensions.length === 6", 15.0)  # its module and five of other forms
    await asyncio.sleep(1.5)                                                 # time for any import to be asked
    return await page.eval(SEEN)                                             # what the page asked for


def test_the_page_never_imports_an_address_of_another_form(tmp_path, request):
    """Addresses put into the state after the start, past the backend's filter: none is ever requested."""
    seen = run(tmp_path, request, (*WITH_LAYER, "--scene", f"{MADE_UP}.bad_after_start"), refusal_checks)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: the page importing whatever the state lists (`./…`, `..` out of `layer/`, a folder, a query, a sheet).
    assert [e["module"] for e in seen["extensions"]][1:] == ["./made_up_page.js", "../layer/../js/made_up_page.js",
                                                            "../layer/sub/made_up.js", "../layer/madeup_mark.js?y",
                                                            "../layer/made_up_sheet.css"]  # listed, past the filter
    assert seen["asked"] == ["layer/madeup_mark.css", "layer/madeup_mark.js"]  # the one module and its sheet only


async def plain_checks(person) -> dict:
    """With no layer: the line from its spacer on, and what was asked under `layer/`."""
    await command(person.page, "select", {"session": "00000001", "now": True})  # a row selected
    await asyncio.sleep(1.0)                                                 # a poll
    return {"order": await person.page.eval(ORDER), **await person.page.eval(SEEN)}  # the line; the requests


def test_without_a_layer_nothing_is_loaded_and_nothing_stands_after_the_spacer(tmp_path, request):
    """The fake app untold (`--layer` not given): no extension, no request under `layer/`, the spacer then the marks."""
    seen = run(tmp_path, request, (), plain_checks)                          # no layer
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: a module or a sheet of a layer loaded, or a node in the layer's place, where none is installed.
    assert (seen["extensions"], seen["asked"], seen["sheets"], seen["text"]) == ([], [], [], None)
    assert seen["order"] == ["spacer", "#marks", "#controls"]                # nothing between
