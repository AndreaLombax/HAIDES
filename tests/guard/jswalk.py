"""JavaScript walkers of the mechanical guard: the page's modules read with tree-sitter, never run.

No JavaScript runtime may be required, so the page has no automated test beyond what is read here.
"""
from pathlib import Path                                                     # files

import tree_sitter_javascript as tsjs                                        # the grammar for ES modules
from tree_sitter import Language, Parser                                     # the pinned parser

_PARSER = Parser(Language(tsjs.language()))                                  # one parser for every file
FUNCTIONS = frozenset({"function_declaration", "function_expression", "arrow_function", "method_definition",
                       "generator_function_declaration", "generator_function"})  # what counts as a function
DECLARATIONS = frozenset({"function_declaration", "generator_function_declaration", "class_declaration"})


def _text(node) -> str:
    """A node's source text."""
    return node.text.decode("utf-8", "replace")                              # bytes → text


class JsFile:
    """One JavaScript module of the page, parsed once."""

    def __init__(self, root: Path, path: Path):
        """Read and parse `path`; `rel` is its path from `root`, with forward slashes."""
        self.path, self.rel = path, path.relative_to(root).as_posix()        # where it is; how rules name it
        self.source = path.read_bytes()                                      # the source
        self.lines = self.source.count(b"\n")                                # as `wc -l` counts
        self.root = _PARSER.parse(self.source).root_node                     # the syntax tree

    def nodes(self):
        """Every node, depth first, in source order."""
        stack = [self.root]                                                  # nodes to visit
        while stack:                                                         # until none is left
            node = stack.pop()                                               # the next one
            yield node                                                       # handed out
            stack += reversed(node.children)                                 # children next, first child first

    def functions(self) -> "list[tuple[str, int, int]]":
        """Every function as (name or kind, first line, last line)."""
        found = []                                                           # (name, first, last)
        for node in self.nodes():                                            # every node
            if node.type in FUNCTIONS:                                       # a function of some kind
                name = node.child_by_field_name("name")                      # declarations and methods have one
                found.append((_text(name) if name else node.type, node.start_point.row + 1, node.end_point.row + 1))
        return found                                                         # in source order

    def leaves(self) -> "list[tuple[str, str, int]]":
        """Every token outside comments as (type, text, line): identifiers, string fragments, operators."""
        return [(node.type, _text(node), node.start_point.row + 1)           # one per token
                for node in self.nodes() if not node.children and node.type != "comment"]

    def calls(self) -> "list[tuple[str, list, int]]":
        """Every call as (callee text, argument nodes, line); a dynamic import's callee reads `import`."""
        found = []                                                           # (callee, arguments, line)
        for node in self.nodes():                                            # every node
            if node.type == "call_expression":                               # f(…), a.f(…), import(…)
                args = node.child_by_field_name("arguments")                 # the parenthesised list
                found.append((_text(node.child_by_field_name("function")),   # the callee as written
                              list(args.named_children) if args else [], node.start_point.row + 1))
        return found                                                         # in source order

    def imports(self) -> "list[tuple[str, int]]":
        """The source of every static `import … from`, with its line."""
        found = []                                                           # (source, line)
        for node in self.nodes():                                            # every node
            source = node.child_by_field_name("source") if node.type in ("import_statement", "export_statement") else None
            if source is not None:                                           # `from "<source>"`
                found.append((_text(source)[1:-1], node.start_point.row + 1))  # without its quotes
        return found                                                         # in source order

    def exports(self) -> "list[str]":
        """Every exported name with its parameters where it is a function: `mount(el)`, `RESIZE_DELAY`, `default`."""
        found = []                                                           # signatures
        for node in self.root.children:                                      # exports are top-level statements
            if node.type != "export_statement":                              # something else
                continue                                                     # the next one
            decl = node.child_by_field_name("declaration")                   # export function/class/const …
            default = "default " if any(c.type == "default" for c in node.children) else ""  # `export default`
            if decl is not None and decl.type in DECLARATIONS:               # a function or a class
                params = decl.child_by_field_name("parameters")              # a class has none
                found.append(default + _text(decl.child_by_field_name("name")) + (_text(params) if params else ""))
            elif decl is not None:                                           # const a = …, b = …
                found += [_text(d.child_by_field_name("name")) for d in decl.named_children if d.type == "variable_declarator"]
            else:                                                            # export { a, b as c } or export default <value>
                found += [_text(s.child_by_field_name("alias") or s.child_by_field_name("name"))
                          for clause in node.children if clause.type == "export_clause"
                          for s in clause.named_children] or (["default"] if default else [])
        return found                                                         # in source order


def js_files(root: Path, sub: str = "ade/web/js") -> "list[JsFile]":
    """The page's own modules, `root/<sub>/*.js`, sorted; the vendored widget is not among them."""
    base = root / sub                                                        # the folder of the page's modules
    return [JsFile(root, p) for p in sorted(base.glob("*.js"))] if base.is_dir() else []  # parsed, in order
