"""A layer's module address has one form, tested the same way in the backend and in the page (gate 9):
`^\\.\\./layer/[A-Za-z0-9_-]+(\\.[A-Za-z0-9_-]+)*\\.m?js$`. The backend keeps only such addresses in the
state's `extensions` (`usecases.layer_seam.extensions`); the page's `js/main` imports an extension only through one
function whose body tests the same form (its refusal in the browser: `tests/e2e/test_layer_seam.py`). The cases are
the same on both sides.
"""
import re                                                                    # the page's form, read from its source

import pytest                                                                # the cases

from ade.api.server import WEB_DIR                                           # the page's modules
from ade.usecases import layer_seam                                          # the backend's side

FORM = r"^\.\./layer/[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*\.m?js$"               # the one form, written out
ACCEPTED = ["../layer/x.js", "../layer/a.b-c.mjs"]                           # the brief's two
REFUSED = ["./main.js", "../layer/../js/main.js", "../layer/sub/x.js", "../layer/x.js?y", "../layer/x.css",
           "../layer/x.js\n", "../layer/.js", "/layer/x.js", "../layer/x y.js"]  # the brief's five, and four more
FUNCTION = re.compile(r"function extensionAddress\(module\) \{(.*?)\n\}", re.S)  # the page's one function
LITERAL = re.compile(r"/(\^\\\.\\\.\\/layer\\/.*?\$)/")                      # the regular expression in its body


def page_form() -> str:
    """The form the page's function tests, read from `js/main.js` (its `\\/` written as `/`)."""
    body = FUNCTION.search((WEB_DIR / "js/main.js").read_text(encoding="utf-8")).group(1)  # the function's body
    return LITERAL.search(body).group(1).replace("\\/", "/")                 # the literal, as a pattern


def test_both_sides_hold_the_same_form():
    # Catches: the page and the backend drifting apart, one of them accepting an address the other refuses.
    assert layer_seam.ADDRESS.pattern == FORM and page_form() == FORM


@pytest.mark.parametrize("address", ACCEPTED + REFUSED)
def test_the_same_cases_on_both_sides(address):
    # Catches: `..`, a folder inside, a query, a sheet or another module of the page taken as a layer's module.
    want = address in ACCEPTED                                               # written out above
    assert bool(re.fullmatch(page_form(), address)) is want                  # the page's function
    kept, refused = layer_seam.extensions((address,))                        # the backend's filter
    assert (len(kept), refused) == ((1, 0) if want else (0, 1))              # kept, or counted as refused
