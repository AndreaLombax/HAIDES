"""Python walkers of the mechanical guard: sizes, imports, calls, names and string literals.

Everything is read from the syntax tree; a walker never imports or runs a module of the app.
"""
import ast                                                                   # the syntax tree
from dataclasses import dataclass                                            # small records
from pathlib import Path                                                     # files

SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)               # what gives a name to a scope
DOC_OWNERS = (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)  # what may start with a docstring


@dataclass(frozen=True)
class Use:
    """One call or one dotted name, with where it stands."""
    name: str                                                                # dotted, aliases resolved: `os.write`
    line: int                                                                # 1-based
    scope: str                                                               # `Terminal.send_input`, or `<module>`
    node: ast.AST                                                            # the call or the name itself

    @property
    def attr(self) -> str:
        """The last segment: `feed_pty` of `self._pty.feed_pty`."""
        return self.name.rsplit(".", 1)[-1]                                  # after the last dot


class PyFile:
    """One Python file of the tree, parsed once."""

    def __init__(self, root: Path, path: Path):
        """Read and parse `path`; `rel` is its path from `root`, with forward slashes."""
        self.path, self.rel = path, path.relative_to(root).as_posix()        # where it is; how rules name it
        self.text = path.read_text(encoding="utf-8")                         # the source
        self.lines = self.text.count("\n")                                   # as `wc -l` counts
        self.tree = ast.parse(self.text, filename=str(path))                 # the syntax tree
        parts = self.rel[:-3].split("/")                                     # `ade/model/view.py` → ade, model, view
        self.module = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)  # its dotted name
        self.package = ".".join(parts[:-1])                                  # the package relative imports start from
        self._aliases: "dict[str, str] | None" = None                        # filled on first use

    def _absolute(self, node: ast.ImportFrom) -> str:
        """The absolute module of a `from … import`, relative dots resolved against this file's package."""
        if not node.level:                                                   # already absolute
            return node.module or ""                                         # as written
        base = self.package.split(".") if self.package else []               # the package's segments
        base = base[:len(base) - (node.level - 1)]                           # one level up per extra dot
        return ".".join(base + ([node.module] if node.module else []))       # joined with what follows the dots

    def imports(self) -> "list[tuple[str, int]]":
        """Every module this file imports, absolute; `from a import b` yields `a` and `a.b` (b may be a module)."""
        found = []                                                           # (dotted module, line)
        for node in ast.walk(self.tree):                                     # imports inside functions count too
            if isinstance(node, ast.Import):                                 # import a.b [as c]
                found += [(alias.name, node.lineno) for alias in node.names]  # each named module
            elif isinstance(node, ast.ImportFrom):                           # from a import b
                module = self._absolute(node)                                # dots resolved
                found.append((module, node.lineno))                          # the module itself
                found += [(f"{module}.{alias.name}", node.lineno) for alias in node.names]  # and each name of it
        return found                                                         # in file order per statement

    def aliases(self) -> "dict[str, str]":
        """Local name → what it stands for: `import os as o` gives o → os; `from os import write` gives write → os.write."""
        if self._aliases is None:                                            # computed once
            table = {}                                                       # local name → dotted
            for node in ast.walk(self.tree):                                 # every import statement
                if isinstance(node, ast.Import):                             # import a.b [as c]
                    for alias in node.names:                                 # each module
                        table[alias.asname or alias.name.split(".")[0]] = alias.name if alias.asname else alias.name.split(".")[0]
                elif isinstance(node, ast.ImportFrom):                       # from a import b [as c]
                    module = self._absolute(node)                            # dots resolved
                    for alias in node.names:                                 # each name
                        table[alias.asname or alias.name] = f"{module}.{alias.name}"  # the name's full path
            self._aliases = table                                            # kept
        return self._aliases                                                 # the table

    def dotted(self, node: ast.AST) -> str:
        """`a.b.c` for a chain of attributes on a name, the first name resolved through the aliases."""
        parts = []                                                           # segments, last first
        while isinstance(node, ast.Attribute):                               # peel the attributes
            parts.append(node.attr)                                          # one segment
            node = node.value                                                # what it is an attribute of
        parts.append(self.aliases().get(node.id, node.id) if isinstance(node, ast.Name) else "?")  # the root
        return ".".join(reversed(parts))                                     # root first

    def _scoped(self):
        """Every node with the name of the function it stands in (`Class.method`), or `<module>`."""
        stack = [(self.tree, "")]                                            # (node, enclosing qualname)
        while stack:                                                         # depth first
            node, scope = stack.pop()                                        # the next node
            yield node, scope or "<module>"                                  # handed out
            inner = f"{scope}.{node.name}".lstrip(".") if isinstance(node, SCOPES) else scope  # a new scope starts
            stack += [(child, inner) for child in ast.iter_child_nodes(node)]  # its children stand in it

    def calls(self) -> "list[Use]":
        """Every call, by its dotted callee."""
        return [Use(self.dotted(node.func), node.lineno, scope, node)        # one per call expression
                for node, scope in self._scoped() if isinstance(node, ast.Call)]

    def names(self) -> "list[Use]":
        """Every name and every attribute chain that is read, dotted."""
        return [Use(self.dotted(node), node.lineno, scope, node)             # `os.environ`, `pytest.mark.skip`
                for node, scope in self._scoped() if isinstance(node, (ast.Attribute, ast.Name))]

    def strings(self) -> "list[tuple[str, int]]":
        """Every string literal that is not a docstring, with its line."""
        docs = set()                                                         # ids of the docstring nodes
        for node in ast.walk(self.tree):                                     # every module, class and function
            body = getattr(node, "body", None) if isinstance(node, DOC_OWNERS) else None  # its statements
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                docs.add(id(body[0].value))                                  # its first statement is its docstring
        return [(node.value, node.lineno) for node in ast.walk(self.tree)    # the other string constants
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs]

    def functions(self) -> "list[tuple[str, int, int]]":
        """Every function as (qualified name, first line, last line), nested ones included."""
        return [(f"{scope}.{node.name}" if scope != "<module>" else node.name, node.lineno, node.end_lineno or node.lineno)
                for node, scope in self._scoped() if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]

    def assigned(self, name: str) -> "ast.AST | None":
        """The value assigned to a module-level name, or None."""
        for node in self.tree.body:                                          # top-level statements only
            if isinstance(node, ast.Assign):                                 # NAME = value
                targets: "list[ast.expr]" = node.targets                     # one statement may assign several names
            elif isinstance(node, ast.AnnAssign):                            # NAME: type = value
                targets = [node.target]                                      # exactly one
            else:                                                            # not an assignment
                continue                                                     # the next statement
            if any(isinstance(t, ast.Name) and t.id == name for t in targets):  # this is the one
                return node.value                                            # its value (None for a bare annotation)
        return None                                                          # not assigned here


def py_files(root: Path, *subdirs: str) -> "list[PyFile]":
    """The Python files under `root/<subdir>` for each subdir, caches left out, sorted by path."""
    found = []                                                               # parsed files
    for sub in subdirs:                                                      # each tree asked for
        base = root / sub                                                    # a folder, or one file
        paths = [base] if base.is_file() else sorted(base.rglob("*.py")) if base.is_dir() else []  # what is there
        found += [PyFile(root, p) for p in paths if "__pycache__" not in p.parts]  # parsed
    return found                                                             # in order
