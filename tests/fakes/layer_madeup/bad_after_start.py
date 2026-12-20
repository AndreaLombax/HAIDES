"""A test-only scene of the made-up layer (`--scene tests.fakes.layer_madeup.bad_after_start`): addresses of every form
the page must refuse, put into the state's `extensions` one second after the start, past the seam's filter, so that
the page's own test is the only thing between them and an import. Each would be a request of its own if imported."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes import layer_madeup                                         # the made-up layer

BAD = ("./made_up_page.js", "../layer/../js/made_up_page.js", "../layer/sub/made_up.js", "../layer/madeup_mark.js?y",
       "../layer/made_up_sheet.css")                                         # the brief's refused forms, made up


def prepare(adapters, root: Path) -> None:
    """The made-up layer puts `BAD` beside its own module, after the start."""
    layer_madeup.BAD_AFTER_START = BAD                                       # read by its `install`
