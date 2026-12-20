"""The settings panel in its groups, in headless Chrome on the fake app with the scene `whole`, at 1440×900 with the
manager unfolded: the heads Look, Alerts, Start, then «More»'s row in a box of its own (the account is the top bar's);
with every row closed the panel does not scroll; `Theme` says the chosen palette, a press opens its list, a choice
applies at once, the row says it and the list stays; «More» opens a second box with the rows it holds and loses its
dim words; `Open on` sends `setting` and marks the button pressed; the panel opened again has every row closed.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_settings_groups.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.settings_page import click, into_view, unfold                 # real presses; a row in view
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OPEN = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})), 1)"  # as `,` opens it
ORDER = """[...document.querySelector('.panel-settings').children].filter((e) => e.matches('.field-head, .settings-box'))
  .map((e) => (e.matches('.field-head') ? e.innerText.trim() : e.className.replace('settings-box settings-box-', ''))
    + (e.hidden ? ' hidden' : ''))"""                                       # heads and boxes, in order
FOLDS = """[...document.querySelectorAll('.panel-settings .settings-fold')].map((f) => [
  f.querySelector('.settings-word').textContent, f.getAttribute('aria-expanded'),
  f.querySelector('.settings-end').innerText.replace(/\\s+/g, ' ').trim(),
  (f.querySelector('.settings-end svg') || {getAttribute: () => null}).getAttribute('data-icon')])"""  # each row
SHOWN = """['.settings-themes', '.settings-fonts', '.settings-box-more'].map((s) => !!document.querySelector(s).offsetParent)"""
SCROLL = "(p => [p.scrollHeight, p.clientHeight])(document.getElementById('panel'))"  # the element that scrolls
VALUES = "(v => [v.palette, v.font, v.start])(window.__ade.state().settings.values)"  # as pushed
MORE = """[...document.querySelectorAll('.settings-box-more > .settings-line, .settings-box-more > .settings-import')]
  .map((l) => l.innerText.split('\\n')[0].trim())"""                       # its lines and the import's, in order
START = """[...document.querySelectorAll('.settings-box-start .settings-btn')].map((b) => [b.innerText.trim(),
  b.classList.contains('chosen')])"""                                        # `Open on`'s buttons, the chosen marked


async def checks(person, _app) -> dict:
    """Closed, Theme opened and a palette chosen, More opened, Open on pressed, the panel again."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # 1440×900, the manager
    await page.eval(OPEN)                                                    # `,`
    await until(page, "document.querySelectorAll('.settings-themes .settings-row').length === 4 && "
                      "document.querySelectorAll('.settings-fonts .settings-row').length > 1", 10.0)  # both read
    seen["values"] = await page.eval(VALUES)                                 # a first start's
    seen["closed"] = {"order": await page.eval(ORDER), "folds": await page.eval(FOLDS), "shown": await page.eval(SHOWN),
                      "scroll": await page.eval(SCROLL), "start": await page.eval(START)}  # every row closed
    await person.shot("settings-groups-01-closed")
    await unfold(person, "Theme")                                            # a real press
    seen["theme"] = {"folds": await page.eval(FOLDS), "shown": await page.eval(SHOWN)}  # its list under it
    await click(person, ".settings-themes .settings-row", "Dark\n")          # a choice
    seen["dark"] = await until(page, f"(v => v[0] === 'dark' && v)({VALUES})")  # applied, pushed
    seen["chosen"] = {"folds": await page.eval(FOLDS), "shown": await page.eval(SHOWN)}  # the row says it
    await unfold(person, "More")                                             # a real press
    seen["more"] = {"order": await page.eval(ORDER), "folds": await page.eval(FOLDS), "rows": await page.eval(MORE)}
    await person.shot("settings-groups-02-more")
    await into_view(page, ".settings-box-start .settings-btn", "session alone")  # in the panel's view
    await click(person, ".settings-box-start .settings-btn", "session alone")  # `Open on`
    seen["sent"] = await until(page, f"(v => v[2] === 'session_alone' && v)({VALUES})")  # the setting, pushed
    seen["start"] = await until(page, f"(b => b[2][1] && b)({START})")       # marked
    await person.key("Escape")                                               # `esc close`
    await until(page, "document.getElementById('panel').hidden")             # closed
    await page.eval(OPEN)                                                    # again
    await until(page, "document.querySelectorAll('.settings-themes .settings-row').length === 4")
    seen["again"] = {"folds": await page.eval(FOLDS), "shown": await page.eval(SHOWN)}  # every row closed
    return seen                                                              # for the assertions


def test_the_settings_in_their_groups(tmp_path, request):
    """Heads, boxes, no scrolling closed, the folds of Theme and More, Open on, closed again at each opening."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    palette, font, start = seen["values"]                                    # a first start's values
    names = "corners · labels · key menu · edge peek · remote typing · import a palette"  # «More», closed
    closed = [["Theme", "false", palette, "chevron-right"], ["Font", "false", font, "chevron-right"],
              ["More", "false", names, "chevron-right"]]                     # every row closed
    c = seen["closed"]                                                       # at opening
    # Catches: a head or a box out of the picture's order, «More» without its own box, the account back in Settings, or a
    # closed row's content shown.
    assert c["order"] == ["Look", "look", "Alerts", "alerts", "Start", "start", "more-row", "more hidden"]
    assert c["folds"] == closed and c["shown"] == [False, False, False]
    # Catches: a panel that scrolls with every row closed at the study's window size.
    assert c["scroll"][0] <= c["scroll"][1], c["scroll"]
    # Catches: `Open on` with another set of buttons than the three values that exist, or the default not marked.
    assert start == "start_screen" and c["start"] == [["start screen", True], ["as I left it", False],
                                                     ["session alone", False]]
    # Catches: a press that does not open the list in place, or a choice that closes it or leaves the row's value.
    assert seen["theme"]["folds"][0][1:] == ["true", palette, "chevron-down"] and seen["theme"]["shown"][0] is True
    assert seen["dark"][0] == "dark" and seen["chosen"]["folds"][0][1:] == ["true", "dark", "chevron-down"]
    assert seen["chosen"]["shown"] == [True, False, False]
    # Catches: «More» opening elsewhere than a second box under its row, keeping its dim words, or a row missing.
    assert seen["more"]["order"][-2:] == ["more-row", "more"]
    assert seen["more"]["folds"][2] == ["More", "true", "", "chevron-down"]
    assert seen["more"]["rows"] == ["Corners", "Coloured labels", "Key menu", "Edge peek", "Remote typing",
                                    "+ import a palette…"]
    # Catches: `Open on` not sent as the person's setting, or sent and not marked from the pushed state.
    assert seen["sent"][2] == "session_alone" and seen["start"] == [["start screen", False], ["as I left it", False],
                                                                    ["session alone", True]]
    # Catches: a row left open from the last opening.
    assert [f[1] for f in seen["again"]["folds"]] == ["false"] * 3 and seen["again"]["shown"] == [False, False, False]
