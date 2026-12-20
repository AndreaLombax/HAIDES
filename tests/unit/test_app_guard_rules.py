"""The guard's two rules of the app, each fed the thing it exists to refuse in a temporary tree (the
manner of `tests/guard/test_matchers.py`, which is not edited): the shell's mode sits above every layer, so no use
case may import it; only `adapters/self_exec` knows whether the app is packaged."""
from pathlib import Path                                                     # the temporary tree

import pytest                                                                # parametrised cases

from tests.guard import rules_outside, rules_py                              # the rules under test

FROZEN = [                                                                   # every way a module could ask
    "import sys\nX = sys.frozen\n",                                          # the attribute (raises from source)
    "import sys\nX = getattr(sys, 'frozen', False)\n",                       # the idiom: no `sys.frozen` name in it
    "import sys as s\nX = getattr(s, \"frozen\", False)\n",                  # under another name
    "import sys\nX = hasattr(sys, 'frozen')\n",                              # asked another way
    "import sys\nX = sys._MEIPASS\n",                                        # the packager's folder
    "import sys\nX = getattr(sys, '_MEIPASS', None)\n",
    "from sys import frozen\n",                                              # imported by name
]


def planted(root: Path, rel: str, text: str) -> None:
    """Write `text` at `root/rel`, its folders made."""
    path = root / rel                                                        # where the rule will look
    path.parent.mkdir(parents=True, exist_ok=True)                           # its folders
    path.write_text(text, encoding="utf-8")                                  # the planted source


@pytest.mark.parametrize("rel", ["ade/usecases/x.py", "ade/api/x.py", "ade/adapters/x.py", "ade/model/x.py"])
def test_no_layer_imports_the_shell_mode(tmp_path, rel):
    # Catches: a use case (or any layer) reaching up into the shell's assembly, which builds every adapter.
    planted(tmp_path, rel, "from ade import shell_mode\n")                   # upward
    assert any("imports point one way" in v for v in rules_py.layers(tmp_path)), rules_py.layers(tmp_path)


def test_the_entry_point_and_the_shell_mode_may_import_the_top(tmp_path):
    # Catches: a rule so wide that `__main__` could no longer dispatch to the mode, or the mode no longer build.
    planted(tmp_path, "ade/__main__.py", "from ade import launcher, shell_mode\n")  # the dispatch
    planted(tmp_path, "ade/shell_mode.py", "from ade import launcher\nfrom ade.adapters import parent_link\n")
    assert rules_py.layers(tmp_path) == []                                   # both allowed


@pytest.mark.parametrize("text", FROZEN)
def test_only_self_exec_knows_whether_the_app_is_packaged(tmp_path, text):
    # Catches: a second module deciding on its own whether it runs packaged (the `getattr` form is
    # invisible to a rule on names alone), so that a check giving «packaged» to `self_exec` would miss it.
    planted(tmp_path, "ade/usecases/x.py", text)                             # anywhere but its home
    found = rules_outside.outside_calls(tmp_path)                            # the rule's answer
    assert len(found) == 1 and "only ade/adapters/self_exec.py knows whether the app is packaged" in found[0], found


@pytest.mark.parametrize("text", FROZEN)
def test_self_exec_may_ask(tmp_path, text):
    # Catches: a rule that bites its own home, so that nothing could ever read it.
    planted(tmp_path, "ade/adapters/self_exec.py", text)                     # its home
    assert rules_outside.outside_calls(tmp_path) == []                       # allowed there


def test_other_attributes_of_sys_pass(tmp_path):
    # Catches: a rule so wide that the interpreter's other names (`sys.executable`, `_base_executable`) are refused.
    planted(tmp_path, "ade/adapters/x.py", "import sys\nX = sys.executable, getattr(sys, '_base_executable', None)\n")
    assert rules_outside.outside_calls(tmp_path) == []                       # untouched
