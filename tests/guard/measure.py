"""The guard's measurements, printed: `wc -l` of every module, the longest function,
the import graph the guard computed.

    .venv/bin/python -m tests.guard.measure
"""
import sys                                                                   # the exit code
from pathlib import Path                                                     # the root

from tests.guard.jswalk import js_files                                      # the page's modules
from tests.guard.pywalk import py_files                                      # the app's modules

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root


def module_lines(root: Path) -> "list[tuple[str, int]]":
    """(path, lines) of every module of the app, Python and JavaScript, as `wc -l` counts."""
    return [(f.rel, f.lines) for f in py_files(root, "ade")] + [(f.rel, f.lines) for f in js_files(root)]  # both


def longest_function(root: Path) -> "tuple[str, int]":
    """(path::name, lines) of the longest function of the app, in either language."""
    sizes = [(f"{f.rel}::{name}", last - first + 1)                          # every function with its size
             for f in py_files(root, "ade") + js_files(root) for name, first, last in f.functions()]
    return max(sizes, key=lambda item: item[1], default=("none", 0))         # the longest, or a stand-in


def import_graph(root: Path) -> "dict[str, list[str]]":
    """module → the modules of the app it imports, as the layers rule reads them."""
    known = {f.module for f in py_files(root, "ade")}                        # the app's own modules
    return {f.module: sorted({m for m, _line in f.imports() if m in known and m != f.module})  # edges inside the app
            for f in py_files(root, "ade")}


def report(root: Path = REPO) -> str:
    """The three measurements as text."""
    sizes = module_lines(root)                                               # every module
    name, longest = longest_function(root)                                   # the longest function
    lines = [f"{n:5d} {rel}" for rel, n in sizes]                            # `wc -l` style
    lines.append(f"{sum(n for _rel, n in sizes):5d} total in {len(sizes)} modules; the largest: "
                 f"{max(sizes, key=lambda s: s[1], default=('none', 0))}")   # the total and the largest module
    lines.append(f"longest function: {name} ({longest} lines)")              # against the budget of 50
    lines += [f"{module} -> {', '.join(targets) or '-'}" for module, targets in import_graph(root).items()]  # the graph
    return "\n".join(lines)                                                  # one block of text


if __name__ == "__main__":                                                   # run as a module
    print(report())                                                          # for the live report
    sys.exit(0)                                                              # nothing can fail here
