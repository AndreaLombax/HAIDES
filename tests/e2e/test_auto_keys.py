"""The row «Model and effort» by the keys only, in headless Chrome on the fake app with the scene `start_choice` (a
launch prints its redacted line in the pane), at 1440×900. From the prompt: Tab reaches the row, Tab again the prompt
while it is folded; → on the row opens it and ← folds it, the focus staying there; opened, Tab and ↓ walk the row,
`Model`, `Effort`, ↑ and Shift+Tab walk back (↑ from `Model` is the row); on `Effort` → steps from `auto`, the first
value, to `low`; then Enter starts with `--effort low` and no `--model`. No key leaves the panel or moves the folder.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_auto_keys.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.choice_page import FOLD, LINE                                 # the row; the launch line, whole
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SHIFT = 8                                                                    # Shift's modifier bit
FOCUS = "(e => e.dataset.row || e.className)(document.activeElement)"       # where the keys go
FOLDER = "document.querySelector('.panel-new .folders .folder.chosen').dataset.path"  # the table's chosen folder
STATE = f"""[document.querySelector('{FOLD}').getAttribute('aria-expanded'),
  document.querySelector('{FOLD} .choice-value').textContent]"""            # opened or folded; what it says
LAUNCHED = "(s => s.split('\\n').filter((l) => l.includes('claude --bg')).pop() || null)(window.__ade.screen())"
WALK = (("Tab", 0), ("Tab", 0), ("Tab", 0), ("ArrowRight", 0), ("ArrowDown", 0), ("ArrowUp", 0), ("Tab", 0),
        ("Tab", 0), ("ArrowRight", 0), ("Tab", SHIFT), ("ArrowUp", 0), ("ArrowLeft", 0), ("Tab", SHIFT))  # the keys


async def checks(person, app) -> dict:
    """The walk, one key at a time, then Enter."""
    page, seen, steps = person.page, {}, []                                  # the page; what was found; per key
    await page.viewport(1440, 900)                                           # the study's window
    await until(page, "window.__ade.state().settings.models.length === 4")   # the lists pushed
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # `+`
    await until(page, f"!!document.querySelector('{FOLD}')")                 # open
    seen["start"] = [await page.eval(FOCUS), await page.eval(STATE)]         # the prompt has the keys
    for key, mods in WALK:                                                   # one key at a time
        await person.key(key, mods)                                          # pressed
        await page.eval("new Promise((r) => requestAnimationFrame(() => r(1)))")  # drawn
        steps.append([key, mods, await page.eval(FOCUS), await page.eval(STATE), await page.eval(FOLDER),
                      await page.eval("document.getElementById('panel').hidden")])  # where everything is
    seen["steps"], seen["line"] = steps, await page.eval(LINE)               # the walk; what will run
    await person.shot("auto-keys-01-before-enter")
    await person.key("Enter")                                                # from the prompt: the launch runs
    seen["launched"] = await until(page, LAUNCHED, 15.0)                     # its own line, redacted
    return seen                                                              # for the assertions


def test_the_row_by_the_keys_only(tmp_path, request):
    """Open the row, choose an effort, start: by the keys only."""
    seen = run_pair(tmp_path, request, ("start_choice",), checks)            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    steps = seen["steps"]                                                    # [key, mods, focus, state, folder, hidden]
    assert seen["start"] == ["first-prompt", ["false", "Auto"]]              # folded, on Auto, the prompt's keys
    # Catches: a walk that skips the row, enters hidden rows while folded, leaves the panel, or a ↑ from `Model` that
    # goes past the row.
    assert [s[2] for s in steps] == ["model-effort", "first-prompt", "model-effort", "model-effort", "model", "model-effort",
                                     "model", "effort", "effort", "model", "model-effort", "model-effort", "first-prompt"]
    # Catches: → or ← not opening or folding the row, or ← → on `Effort` not starting from `auto`.
    assert [s[3] for s in steps] == [["false", "Auto"]] * 3 + [["true", "Auto"]] * 5 + [["true", "auto · low"]] * 3 + [
        ["false", "auto · low"]] * 2
    # Catches: a key of the row changing the folder's choice or closing the panel.
    assert len({s[4] for s in steps}) == 1 and not any(s[5] for s in steps)
    assert seen["line"] == "claude --bg · ~/project-1 · low · edits in place"  # the effort only
    # Catches: the start without the effort chosen by the keys, or with a model nobody chose.
    assert seen["launched"].startswith("claude --bg --effort low --settings ") and "--model" not in seen["launched"]
