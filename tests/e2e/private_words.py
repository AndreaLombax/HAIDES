"""The real-session harness's private words: what is never typed into a session and how a guard's prompt is
recognised, as an optional layer's package gives them (its `PRIVATE_WORDS`, a tuple of strings), when that package
can be imported; none when it cannot. The interlock (`tests/e2e/interlock.py`) and the dialog rule
(`tests/e2e/dialogs.py`) read them here, so that no public file holds them. With no package, the interlock refuses
what it refuses without them (a control character, an empty text), and the dialog rule knows a guard by its word.
"""
from __future__ import annotations

import importlib                                                             # the package, by its name

from ade import launcher                                                     # the one place that names the package


def private_words(name: "str | None" = None) -> "tuple[str, ...]":
    """The tuple `PRIVATE_WORDS` of the package `name` (the launcher's `LAYER_PACKAGE` when None); empty when no
    package of exactly that name exists, or it gives none. A package that exists and fails to import raises."""
    package = launcher.LAYER_PACKAGE if name is None else name               # the launcher's, unless told
    if package is None:                                                      # no package asked for
        return ()                                                            # no words
    try:
        module = importlib.import_module(package)                            # its code runs here
    except ModuleNotFoundError as error:                                     # absent, or broken inside
        if error.name != package:                                            # broken: said, never hidden
            raise                                                            # its own traceback
        return ()                                                            # absent: no words
    return tuple(str(word) for word in getattr(module, "PRIVATE_WORDS", ()))  # its own, as given
