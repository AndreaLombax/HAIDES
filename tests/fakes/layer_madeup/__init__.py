"""A made-up optional layer: it keeps the launcher's seam alive in the public suite (the seam with a layer). Nothing of
it is shipped; the fake app installs it only when told, `python -m tests.fakes.app --layer tests.fakes.layer_madeup`.

`install(backend)` returns one `MadeUp`: its `state()` answers from `ANSWERS` (a session id → a mapping, or an
exception to raise; any other session: None), set by its scene (`tests.fakes.layer_madeup.scene`); its `web` folder
holds one module, which draws ONE made-up mark right after the line's spacer, and one sheet; its `modules` lists that
module and one address of another form, which the seam refuses and counts.

A test-only path, for the page's own refusal: when `BAD_AFTER_START` holds addresses (set by the scene
`tests.fakes.layer_madeup.bad_after_start`), `install` also puts them into the state's `extensions` one second
after the start, through the hub, past the seam's filter, so that only the page's own test stands between them and
an import. A real layer never calls the hub: the seam puts its `extensions`.
"""
from __future__ import annotations

from pathlib import Path                                                     # its page files
from typing import Mapping                                                   # an answer

WEB = Path(__file__).resolve().parent / "web"                                # one module, one sheet
MODULE = "../layer/madeup_mark.js"                                           # its module's address, of the one form
MODULES = (MODULE, "./madeup_mark.js")                                       # and one of another form: refused, counted
ANSWERS: dict[str, object] = {}                                              # session id → answer or exception (its scene)
BAD_AFTER_START: tuple[str, ...] = ()                                        # test-only: addresses past the seam's filter
BAD_AFTER_S = 1.0                                                            # how long after the start they are put


class MadeUp:
    """The one object `install` returns: what the seam reads of a layer."""
    web, modules = WEB, MODULES                                              # read once by the seam

    async def state(self, session_id: str | None, cwd: str) -> Mapping[str, object] | None:
        """`ANSWERS[session_id]`, raised when it is an exception; None for a session it has nothing for."""
        answer = ANSWERS.get(session_id or "")                               # the scene's
        if isinstance(answer, Exception):                                    # a row whose read fails
            raise answer                                                     # the seam marks it `failed`
        return answer                                                        # as given


def install(backend) -> MadeUp:
    """The seam's one call; with `BAD_AFTER_START`, the test-only push of addresses the seam would refuse."""
    if BAD_AFTER_START:                                                      # the page's own refusal under test
        listed = [{"name": "madeup_mark", "module": MODULE}, *({"name": "bad", "module": m} for m in BAD_AFTER_START)]
        backend.adapters.clock.call_later(BAD_AFTER_S, lambda: backend.hub.put("extensions", listed))  # past the filter
    return MadeUp()                                                          # installed
