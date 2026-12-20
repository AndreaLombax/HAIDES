"""The contracts between the layers, checked mechanically: a fake has its adapter's public names and
signatures; a stub names its own module and function; the frozen names are still there (`tests/contracts.lock`).
"""
import ast                                                                   # reading the stubs
import importlib                                                             # the fakes' modules
import inspect                                                               # names and signatures
import json                                                                  # the lock
import re                                                                    # a stub's message
import warnings                                                              # added names are listed, not failed
from pathlib import Path                                                     # the tree

import pytest                                                                # parametrised fakes

from tests.guard import contracts                                            # the reader the freeze tool shares

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
FAKES = sorted(p.stem for p in (REPO / "tests" / "fakes").glob("*.py") if p.stem not in ("__init__", "app"))
LOCK = REPO / "tests" / "contracts.lock"                                     # written by tools/freeze_contracts.py
STUB = re.compile(r"^stage (2|3|4[C-G]|5): ([a-z_.]+)$")                     # `stage <n>: <module>.<name>`


def public_methods(cls) -> "dict[str, object]":
    """The public callables a class defines or inherits, by name."""
    return {name: member for name, member in inspect.getmembers(cls, callable) if not name.startswith("_")}


@pytest.mark.parametrize("module", FAKES)
def test_fake_matches_adapter_signatures(module):
    """Every fake that exists has the public names of its adapter, each with the same signature and the same
    kind (a coroutine stays a coroutine): a use case cannot tell the two apart."""
    fakes = [cls for _name, cls in inspect.getmembers(importlib.import_module(f"tests.fakes.{module}"), inspect.isclass)
             if hasattr(cls, "ADAPTER")]                                     # the classes that stand for an adapter
    assert fakes, f"tests/fakes/{module}.py names no ADAPTER"                # a fake says what it fakes
    for fake in fakes:                                                       # usually one per module
        real, mine = public_methods(fake.ADAPTER), public_methods(fake)      # both sides' public names
        assert set(real) <= set(mine), f"{fake.__name__} lacks {sorted(set(real) - set(mine))}"
        for name, method in real.items():                                    # each public name of the adapter
            assert str(inspect.signature(mine[name])) == str(inspect.signature(method)), f"{fake.__name__}.{name}"
            assert inspect.iscoroutinefunction(mine[name]) == inspect.iscoroutinefunction(method), f"{fake.__name__}.{name}"


def stubs() -> "list[tuple[str, str, str]]":
    """Every `raise NotImplementedError("stage …")` of the app as (file, enclosing function, message)."""
    found = []                                                               # (file, function, message)
    for path in sorted((REPO / "ade").rglob("*.py")):                        # every module of the app
        tree = ast.parse(path.read_text(encoding="utf-8"))                   # its syntax tree
        for func in ast.walk(tree):                                          # every function
            if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):  # something else
                continue                                                     # the next node
            for node in func.body:                                           # its own statements, not nested ones
                call = node.exc if isinstance(node, ast.Raise) else None     # `raise <call>`
                if isinstance(call, ast.Call) and getattr(call.func, "id", "") == "NotImplementedError" and call.args \
                        and isinstance(call.args[0], ast.Constant):          # a literal message
                    found.append((path.relative_to(REPO).as_posix(), func.name, call.args[0].value))
    return found                                                             # in file order


FINISHED_STAGES = {"2", "3", "4C", "4D", "4E", "4F", "4G", "5"}                 # merged stages leave no stub; a stage adds itself at its end


def test_stubs_name_their_stage_and_themselves():
    """A stub's one line reads `stage <n>: <module>.<name>`, with its own module's path and its own name, so the
    message of a call that is not built yet says exactly what is missing and who owns it."""
    listed = stubs()                                                         # every stub still in the app
    for rel, function, message in listed:                                    # each one
        match = STUB.match(message)                                          # the agreed form
        assert match, f"{rel}::{function}: {message!r}"                      # stage, colon, dotted name
        assert match.group(1) not in FINISHED_STAGES, f"{rel}::{function} is still a stub of a merged stage"  # built
        module = rel[len("ade/"):-len(".py")].replace("/", ".")              # `usecases.commands.table`
        assert match.group(2) == f"{module}.{function}", f"{rel}::{function}: {message!r}"  # names itself


def test_lock_matches_package():
    """Every name frozen in `tests/contracts.lock` is still there with the same signature: a removed or changed
    one fails, with the list; added ones are listed in a warning and do not fail. A contract is changed once,
    for everybody, and `tools/freeze_contracts.py` then runs again."""
    locked = json.loads(LOCK.read_text(encoding="utf-8"))                    # the frozen mapping
    removed, changed, added = contracts.compare(locked, contracts.current(REPO))  # against the tree
    if added:                                                                # allowed: later stages add names
        warnings.warn(f"{len(added)} names added since the freeze: {', '.join(added)}", stacklevel=1)
    assert not removed and not changed, "frozen contracts moved:\n" + "\n".join(  # the list is the message
        [f"removed  {name}" for name in removed] + [f"changed  {name}" for name in changed])


def test_the_lock_reader_sees_removed_changed_and_added():
    """The comparison itself, on made-up mappings: a removal and a change are reported, an addition is apart."""
    locked = {"m:f": "def (a: int) -> int", "m:g": "def ()", "page:js/x.js:mount": "(el)"}  # as frozen
    now = {"m:f": "def (a: str) -> int", "page:js/x.js:mount": "(el)", "m:h": "def ()"}     # g gone, f changed, h new
    assert contracts.compare(locked, now) == (["m:g"], ["m:f: def (a: int) -> int  →  def (a: str) -> int"], ["m:h"])
