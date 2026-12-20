"""H5 (C6 of the look's second round), the page's half: the Diff numbers gone once seen (the person, 9 December: «when i open the diff
tab, i want the number of the diff to be gone instead of sticking there indefinitely»), in headless Chrome over the
backend built in process on the fakes with the scene `diff` (the guide's checkout; the clock stands still, so each
poll is the test's). No session is started.

The guide selected: the Diff tab says `Diff +80,-48` and its row `+80,-48`. The Diff tab shown: both gone at once (the
`tab` command puts the rows again). Back to the Session tab: still gone. A file grows while the Session tab is shown
(as `test_diff_folded.py` grows one): at the next poll both are back with the new sums, `+83,-48`. Persistence across
a restart is the use case's and the store's (`tests/usecases/test_diff_seen.py`, `tests/contract/
test_diff_seen_store.py`; M-3).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_diff_seen.py [--shots DIR]
"""
import asyncio                                                               # the browser and the server
import json                                                                  # values written into page scripts
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from aiohttp.test_utils import TestServer                                    # aiohttp's own in-process server
from ade import launcher                                                     # the real composition
from ade.api.access import new_code                                          # the window's one-time code
from ade.model.tree import MODIFIED, FsEvent                                 # an edit on disk
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.pane_page import command                                      # a command as the page sends it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.app import FIXTURE_HOME, fake_adapters                      # the fakes
from tests.fakes.scenes import diff                                          # the guide's checkout

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE, LINKS = "0000000d", "guide/links.py"                                  # «write the api guide»; its new file (38 lines)
DRAWN = (f"(() => {{ const t = document.querySelector('.tab-diff'), r = document.querySelector("
         f"'#sessions .row[data-key=\"{GUIDE}\"] .counts'); return [t ? t.innerText.replace(/\\s+/g, ' ').trim() : null, "
         f"r ? r.innerText.trim() : null]; }})()")                           # [the Diff tab's words, the row's sums]


async def served(root: Path):
    """The backend over the fakes with the scene `diff`, started and served in process; (backend, server)."""
    adapters = fake_adapters(root, home=FIXTURE_HOME)                        # the fakes, a clock that stands still
    diff.prepare(adapters, root)                                             # the look's rows; the guide's checkout
    backend = launcher.build(adapters)                                       # the real wiring
    server = TestServer(backend.app, host="127.0.0.1")                       # a free port
    await server.start_server()                                              # serving
    backend.access.port = server.port                                        # the Host check can pass
    await launcher.start(backend)                                            # settings, view, one read of the list
    return backend, server                                                   # ready for a window


async def polled(backend, page, expression: str) -> None:
    """Poll the list (the clock stands still) until `expression` holds in the page: the Diff tab's read and its watcher
    run beside the polls, so their sums reach a row at a later poll."""
    for _ in range(60):                                                      # 15 s at most
        await backend.sessions.poll_once()                                   # the rows pushed again
        if await page.eval(f"(() => {{ try {{ return !!({expression}); }} catch (e) {{ return false; }} }})()"):
            return                                                           # pushed
        await asyncio.sleep(0.25)                                            # the reads go on
    raise AssertionError(f"never held: {expression}")                        # a failure, not a hang


async def drawn(page, want: list) -> list:
    """Wait until the tab and the row draw `want`; what they draw (what they drew instead, when they never do)."""
    try:
        return await until(page, f"(d => JSON.stringify(d) === {json.dumps(json.dumps(want))} && d)({DRAWN})", 15)
    except AssertionError:                                                   # never drawn so
        return await page.eval(DRAWN)                                        # judged by the test's assertion


async def seen_then_back(person, backend) -> dict:
    """Shown, seen, still seen on the Session tab, back with new sums after a file grew."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await command(page, "wing", {"wing": "bar", "shown": True})              # the list drawn
    await command(page, "select", {"session": GUIDE})                        # the guide
    await polled(backend, page, f"window.__ade.state().rows.find((r) => r.key === {GUIDE!r}).counts")  # its sums
    seen["before"] = await drawn(page, ["Diff +80,-48", "+80,-48"])          # both drawn
    await command(page, "tab", {"tab": "diff"})                              # the Diff tab shown: no poll
    seen["shown"] = await drawn(page, ["Diff", ""])                          # both gone at once
    await person.shot("diff-seen-shown")
    await command(page, "tab", {"tab": "session"})                           # back to the session
    await backend.sessions.poll_once()                                       # a poll with the same sums
    seen["back"] = await drawn(page, ["Diff", ""])                           # still gone
    backend.adapters.fs.add_file(f"{diff.GUIDE}/{LINKS}", "".join(f"step_{n} = {n}\n" for n in range(41)))  # 3 more
    backend.adapters.watch.push(FsEvent(MODIFIED, f"{diff.GUIDE}/{LINKS}"))  # the watcher sees it
    await polled(backend, page, f"window.__ade.state().rows.find((r) => r.key === {GUIDE!r}).counts.added === 83")
    seen["grown"] = await drawn(page, ["Diff +83,-48", "+83,-48"])           # back, with the new sums
    await person.shot("diff-seen-grown")
    return seen                                                              # for the assertions


def test_the_diff_numbers_go_once_seen_and_come_back_when_they_change(tmp_path, request):
    """H5's browser check: every value read once, then judged."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        backend, server = await served(tmp_path / "app")                     # in process
        code = new_code(backend.access, backend.adapters.clock.monotonic())  # the window's address
        person = AutoPerson(f"http://127.0.0.1:{server.port}/{code}", evidence, tmp_path / "chrome-profile")
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await seen_then_back(person, backend)                     # the checks
        finally:
            await person.stop()                                              # Chrome ends
            await launcher.stop(backend)                                     # the poll and the pty
            await server.close()                                             # the server ends
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: numbers that stick after the Diff tab was shown, come back on the Session tab, or never come back.
    assert seen == {"before": ["Diff +80,-48", "+80,-48"], "shown": ["Diff", ""], "back": ["Diff", ""],
                    "grown": ["Diff +83,-48", "+83,-48"]}
