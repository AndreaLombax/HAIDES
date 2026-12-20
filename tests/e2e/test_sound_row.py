"""The settings panel's row «Sound»: the person's setting `sound`, `on` `off`, the Sessions box's last line, after
«Notifications» and its note, drawn as «Updates» is (the word, then `on` `off`, the chosen one inverse). On the fake app
with the scene `whole` in headless Chrome: the panel opened as its key opens it; `on` chosen at a first start; a real
press on its `off` sends `setting`, the backend pushes `off`, the row draws it, «Notifications» unchanged. A picture at
1440×900 (`--shots DIR`). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_sound_row.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome, the page
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OPEN = "(() => { document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})); return 1; })()"
LINES = """[...document.querySelectorAll('.panel-settings .settings-box-alerts .settings-line')].map((l) => [
  l.innerText.replace(/\\s+/g, ' ').trim(), [...l.querySelectorAll('.settings-btn.chosen')].map((b) => b.innerText)])"""
LAST = """(() => { const box = document.querySelector('.panel-settings .settings-box-alerts');
  const lines = [...box.querySelectorAll('.settings-line')]; const last = lines[lines.length - 1];
  const note = box.querySelector('.settings-notify-note');
  return [box.lastElementChild === last, !!(note.compareDocumentPosition(last) & Node.DOCUMENT_POSITION_FOLLOWING)]; })()"""
PRESS_OFF = """(() => { const r = [...document.querySelectorAll('.settings-line')].find((l) =>
  l.querySelector('.settings-word').innerText === 'Sound');
  const b = [...r.querySelectorAll('.settings-btn')].find((e) => e.innerText.trim() === 'off');
  b.scrollIntoView({block: 'center'}); const x = b.getBoundingClientRect();
  return [x.left + x.width / 2, x.top + x.height / 2]; })()"""                # the row's `off`, where it is drawn


async def row_checks(person, _app) -> dict:
    """The panel opened; its Alerts box read; the row's `off` pressed; read again; the picture."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await page.eval(OPEN)                                                    # `,`
    await until(page, "document.querySelectorAll('.panel-settings .settings-box-alerts .settings-line').length >= 2")
    await asyncio.sleep(0.5)                                                 # the reads' answers drawn
    seen["before"] = await page.eval(LINES)                                  # each line, its chosen value
    seen["last"] = await page.eval(LAST)                                     # its box's last, after the note
    x, y = await page.eval(PRESS_OFF)                                        # the row's `off`
    await asyncio.sleep(0.3)                                                 # the scroll settles before the press
    await (await person.front()).mouse(x, y)                                 # pressed and released
    seen["pushed"] = await until(page, "window.__ade.state().settings.values.sound === 'off' && 'off'")
    seen["after"] = await until(page, f"(l => l.some((x) => x[0] === 'Sound on off' && x[1][0] === 'off') && l)({LINES})")
    seen["notify"] = await page.eval("window.__ade.state().settings.values.notify")  # the other setting
    await person.shot("sound-row-off-1440x900")                              # the picture
    return seen                                                              # for the assertions


def test_the_sound_row_ends_the_sessions_box_and_a_press_on_its_off_is_pushed(tmp_path, request):
    """`Sound on off` after «Notifications», `on` chosen at a first start; `off` pressed: pushed, drawn inverse."""
    seen = run_pair(tmp_path, request, ("whole",), row_checks)               # the scene `whole`
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the row missing, out of its place (before «Notifications» or its note), or `off` at a first start.
    assert seen["before"] == [["Notifications off needs you all", ["all"]], ["Sound on off", ["on"]]]  # Alerts' two
    assert seen["last"] == [True, True]           # Sound ends the box (the account has a box of its own), after the note
    # Catches: a press not sent as the person's setting, sent and not drawn back, or one that moves «Notifications».
    assert seen["pushed"] == "off" and seen["after"][-1] == ["Sound on off", ["off"]]
    assert seen["after"][-2] == ["Notifications off needs you all", ["all"]] and seen["notify"] == "all"
