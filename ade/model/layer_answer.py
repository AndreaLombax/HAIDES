"""What an optional layer's answer for one row is: a mapping of string keys to JSON values, or
None. Pure. The core passes an answer on as given (`Row.layer`, the pushed row's `layer`) and reads ONE key of it,
`SEARCH` (one more word the sessions' filter matches); it writes one, `FAILED`, alone on a row whose answer could not
be had (the layer raised, or answered what is not an answer: `usecases.layer_seam.row_answer`). Nothing else of an
answer is read or named by the app.
"""
from __future__ import annotations

import math                                                                  # a number JSON can carry
from typing import Mapping                                                   # an answer

SEARCH = "search"                                                            # the one key the core reads: a string
FAILED = "failed"                                                            # the one key the core writes
MAX_DEPTH = 32                                                               # nesting past this is not an answer (a loop)
_PLAIN = (str, bool, int, type(None))                                        # JSON's plain values (a float apart)


def _json(value: object, depth: int) -> bool:
    """True for a JSON value at `depth` levels down: plain, a finite number, a list (or a tuple) of them, a mapping of
    string keys to them; False past `MAX_DEPTH` levels."""
    if isinstance(value, float):                                             # a number
        return math.isfinite(value)                                          # NaN and the infinities are not JSON
    if isinstance(value, _PLAIN):                                            # a string, a boolean, a whole number, null
        return True                                                          # as it is
    if depth >= MAX_DEPTH:                                                   # too deep: a loop of references
        return False                                                         # never walked to its end
    if isinstance(value, (list, tuple)):                                     # an array
        return all(_json(item, depth + 1) for item in value)                 # every item
    if isinstance(value, Mapping):                                           # an object
        return all(isinstance(key, str) and _json(item, depth + 1) for key, item in value.items())
    return False                                                             # bytes, a set, any other object


def is_answer(value: object) -> bool:
    """True for an answer: None, or a mapping of string keys to JSON values."""
    return value is None or (isinstance(value, Mapping) and _json(value, 0))  # the whole of it


def failed() -> dict[str, object]:
    """The one answer the core writes: `{"failed": True}` and nothing else, a new mapping each time."""
    return {FAILED: True}                                                    # the row's whole answer


def search_word(answer: Mapping[str, object] | None) -> str | None:
    """The answer's `SEARCH` when it is a string, else None."""
    word = answer.get(SEARCH) if answer else None                            # the one key read
    return word if isinstance(word, str) else None                           # a string, or nothing
