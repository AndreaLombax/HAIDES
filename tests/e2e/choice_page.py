"""What the browser checks of the new-session panel's choice share: a real press on a value of `Model` and of
`Effort` before Enter (the row «Model and effort» opened first, when it is folded), and the rows shown and the launch
line as drawn."""
from __future__ import annotations

import json                                                                  # values into a page expression

from tests.e2e.test_settings import click                                    # a real click in an element's middle
from tests.e2e.test_window import until                                      # a page condition

ROWS = """(() => [...document.querySelectorAll('.panel-new .choice-line')].filter((r) => !!r.offsetParent).map((r) => ({
  row: r.dataset.row, word: r.querySelector('.choice-word').textContent,
  values: [...r.querySelectorAll('.choice-btn')].map((b) => b.textContent),
  chosen: [...r.querySelectorAll('.choice-btn.chosen')].map((b) => b.textContent)})))()"""  # each row shown, as drawn
LINE = "document.querySelector('.panel-new > .launch-line').dataset.line"     # the launch line, whole
FOLD = ".panel-new .choice-fold"                                             # the row «Model and effort»
OPENED = f"document.querySelector('{FOLD}').getAttribute('aria-expanded') === 'true'"  # its two rows shown


def value(row: str, word: str) -> str:
    """The selector of one value of a row."""
    return f".panel-new .choice-line[data-row={row}] .choice-btn[data-value={json.dumps(word)}]"  # by its data


async def unfold(person) -> None:
    """The row «Model and effort» opened by a real press, unless it is open already."""
    if not await person.page.eval(OPENED):                                   # folded, as at every opening
        await click(person, FOLD)                                            # a press opens it
        await until(person.page, OPENED)                                     # the two rows shown


async def choose(person, model: str, effort: str) -> None:
    """Press `model` in the row `Model` and `effort` in the row `Effort` (real clicks: the focus stays where it is), and
    wait until the launch line says both."""
    await unfold(person)                                                     # the two rows shown
    await click(person, value("model", model))                               # the model
    await click(person, value("effort", effort))                             # the effort
    await until(person.page, f"{LINE}.includes(' · {model} · {effort} · ')")  # the line says them
