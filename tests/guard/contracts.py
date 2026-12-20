"""The contracts of the package as a flat mapping, read from the source: every public name of every Python module
with its signature, every export of every page module, every command of the table.

`tools/freeze_contracts.py` writes this mapping to `tests/contracts.lock`; `tests/test_contracts.py` compares the
lock with the tree. A key is `<module>:<name>` (a class member is `<Class>.<member>`), `page:<file>:<export>` or
`command:<name>`. A constant is frozen by its name only; a command by its kind and arguments.
"""
import ast                                                                   # signatures as written
from pathlib import Path                                                     # the root

from tests.guard.jswalk import js_files                                      # the page's exports
from tests.guard.pywalk import py_files                                      # the app's modules

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)                          # sync and async alike


def _public(name: str) -> bool:
    """A name others may use: no leading underscore, except a class's `__init__`."""
    return not name.startswith("_") or name == "__init__"                    # the constructor is a contract too


def _function(node) -> str:
    """A function's signature as written: `async def (a: int, b: str='x') -> bool`, a property as `property -> T`."""
    returns = f" -> {ast.unparse(node.returns)}" if node.returns else ""     # the return annotation
    if any(ast.unparse(d) == "property" for d in node.decorator_list):       # read as an attribute
        return f"property{returns}"                                          # its type is the contract
    kind = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"  # a coroutine stays one
    return f"{kind} ({ast.unparse(node.args)}){returns}"                     # arguments, defaults, annotations


def _targets(node) -> "list[str]":
    """The names one assignment statement binds: `A = 1`, `A: int = 1`, `A, B = 1, 2`."""
    targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
    names = []                                                               # bound names
    for target in targets:                                                   # each left-hand side
        elements = target.elts if isinstance(target, ast.Tuple) else [target]  # a tuple binds several
        names += [e.id for e in elements if isinstance(e, ast.Name)]         # plain names only
    return names                                                             # in order


def _class(module: str, node: ast.ClassDef) -> "dict[str, str]":
    """A class and its public members: methods by signature, fields by annotation, enum members by value."""
    decorators = "".join(f"@{ast.unparse(d)} " for d in node.decorator_list)  # `@dataclass(frozen=True) `
    bases = ", ".join(ast.unparse(b) for b in node.bases + [k.value for k in node.keywords])  # what it derives from
    out = {f"{module}:{node.name}": f"{decorators}class({bases})"}           # the class itself
    for item in node.body:                                                   # its own statements
        if isinstance(item, FUNCTIONS) and _public(item.name):               # a method or a property
            out[f"{module}:{node.name}.{item.name}"] = _function(item)       # by signature
        elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name) and _public(item.target.id):
            out[f"{module}:{node.name}.{item.target.id}"] = f": {ast.unparse(item.annotation)}"  # a field's type
        elif isinstance(item, ast.Assign):                                   # an enum member, a class constant
            out.update({f"{module}:{node.name}.{name}": f"= {ast.unparse(item.value)}"
                        for name in _targets(item) if _public(name)})        # by value: these travel on the wire
    return out                                                               # the class's part of the mapping


def python_contracts(root: Path) -> "dict[str, str]":
    """Every public name each module of `ade/` defines, with its signature."""
    out = {}                                                                 # key → signature
    for f in py_files(root, "ade"):                                          # every module of the app
        for node in f.tree.body:                                             # top-level statements only
            if isinstance(node, FUNCTIONS) and _public(node.name):           # a function
                out[f"{f.module}:{node.name}"] = _function(node)             # by signature
            elif isinstance(node, ast.ClassDef) and _public(node.name):      # a class
                out.update(_class(f.module, node))                           # with its members
            else:                                                            # perhaps a constant
                out.update({f"{f.module}:{name}": "constant" for name in _targets(node) if _public(name)})
    return out                                                               # the Python half


def page_contracts(root: Path) -> "dict[str, str]":
    """Every export of every module of the page, with its parameters where it is a function."""
    out = {}                                                                 # key → parameters
    for f in js_files(root):                                                 # the page's own modules
        for export in f.exports():                                           # `mount(el)`, `default`, a constant
            name, _, params = export.partition("(")                          # the name, then what is in the brackets
            out[f"page:{f.rel[len('ade/web/'):]}:{name}"] = f"({params}" if params else "export"
    return out                                                               # the page's half


def command_contracts() -> "dict[str, str]":
    """Every command of the table: its family, kind, arguments and whether it changes the shared view."""
    from ade.usecases.commands import FAMILIES                               # the registration list (imported late)
    out = {}                                                                 # key → description
    for family in FAMILIES:                                                  # each of the five
        for spec in family.SPECS:                                            # each command
            args = ", ".join(f"{a.name}{'' if a.required else '?'}: {a.type}{list(a.choices) if a.choices else ''}"
                             for a in spec.args)                             # `session: session, open?: bool`
            view = " view" if spec.changes_view else f" view-if:{spec.view_if}" if spec.view_if else ""
            out[f"command:{spec.name}"] = f"{family.FAMILY} {spec.kind.value} ({args}){view}"
    return out                                                               # the table's half


def current(root: Path) -> "dict[str, str]":
    """The whole mapping, as the tree has it now."""
    return {**python_contracts(root), **page_contracts(root), **command_contracts()}  # three halves, one mapping


def compare(locked: "dict[str, str]", now: "dict[str, str]") -> "tuple[list[str], list[str], list[str]]":
    """(removed, changed, added): keys of the lock that are gone, keys whose signature differs, keys that are new."""
    removed = sorted(key for key in locked if key not in now)                # a frozen name that is gone
    changed = sorted(f"{key}: {locked[key]}  →  {now[key]}" for key in locked if key in now and now[key] != locked[key])
    added = sorted(key for key in now if key not in locked)                  # new names: allowed, and listed
    return removed, changed, added                                           # what the test reports
