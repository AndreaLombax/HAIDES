"""Rules of the guard on the page: budgets, the one module that talks to the backend, command
names, the one radius variable, plain relative ES modules, and the one import of an extension in its one form.

Each rule takes the repository's root and returns its violations as text; an empty list is a pass. The vendored
widget under `ade/web/vendor/` is never read (see `exceptions.ALLOWED["page"]`).
"""
import re                                                                    # the style sheet and the shell are text
from pathlib import Path                                                     # the root

from tests.guard.jswalk import js_files                                      # the page's modules, parsed
from tests.guard.rules_py import FUNCTION_LINES, MODULE_LINES                # one budget for both languages

WEB = "ade/web"                                                              # the page's folder
API, KEYS, MAIN = f"{WEB}/js/api.js", f"{WEB}/js/keys.js", f"{WEB}/js/main.js"  # the network's; the keys'; the entry
NETWORK_WORDS = frozenset({"fetch", "WebSocket"})                            # allowed in js/api only
BANNED_WORDS = frozenset({"XMLHttpRequest", "EventSource", "sendBeacon"})    # other ways out: nowhere
RADIUS_VAR = "--radius"                                                      # the one style variable
DECLARATION = re.compile(r"([\w-]+)\s*:\s*([^;{}]+)")                        # `property: value` in a style sheet
STATIC_IMPORT = re.compile(r"^(\./[\w.-]+\.js|\.\./vendor/[\w.-]+\.mjs)$")   # a sibling module, or the vendored widget
ADDRESS_FUNCTION = "extensionAddress"                                        # js/main's one test of an extension's address
ADDRESS_FORM = r"/^\.\.\/layer\/[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*\.m?js$/"  # the form it tests (the backend's own)


def _styles(root: Path) -> "list[tuple[str, str]]":
    """The page's style sheets as (path, text without comments)."""
    return [(p.relative_to(root).as_posix(), re.sub(r"/\*.*?\*/", "", p.read_text(encoding="utf-8"), flags=re.S))
            for p in sorted((root / WEB).glob("*.css"))] if (root / WEB).is_dir() else []  # style.css and its splits


def _shell(root: Path) -> "list[tuple[str, str]]":
    """The page's shell as (path, text without comments), when it exists."""
    path = root / WEB / "index.html"                                         # the one page
    return [(f"{WEB}/index.html", re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S))] \
        if path.is_file() else []                                            # no shell yet: nothing to read


def page_sizes(root: Path) -> "list[str]":
    """A page module over 500 lines or a function over 50: the budgets bind JavaScript too."""
    out = []                                                                 # violations
    for f in js_files(root):                                                 # the page's own modules
        if f.lines > MODULE_LINES:                                           # the module's budget
            out.append(f"{f.rel}: {f.lines} lines, over {MODULE_LINES}")     # named with its size
        out += [f"{f.rel}::{name}: {last - first + 1} lines, over {FUNCTION_LINES}"  # the function's budget
                for name, first, last in f.functions() if last - first + 1 > FUNCTION_LINES]
    return out                                                               # empty when all fit


def page_network(root: Path) -> "list[str]":
    """`fetch` and `WebSocket` only in `js/api`; no other way out of the page anywhere."""
    out = []                                                                 # violations
    for f in js_files(root):                                                 # the page's own modules
        for kind, text, line in f.leaves():                                  # every token outside comments
            if kind not in ("identifier", "property_identifier"):            # only names count
                continue                                                     # the next token
            if text in BANNED_WORDS or (text in NETWORK_WORDS and f.rel != API):  # a way out, in the wrong place
                out.append(f"{f.rel}:{line}: {text}: the page talks to the backend only through {API}")
    return out                                                               # empty when js/api is the only door


def command_names() -> "frozenset[str]":
    """The names of the command table, read from the five families' `SPECS` (imported only when a page calls)."""
    from ade.usecases.commands import FAMILIES                               # the registration list of the table
    return frozenset(spec.name for family in FAMILIES for spec in family.SPECS)  # every name of the table


def page_commands(root: Path, names: "frozenset[str] | None" = None) -> "list[str]":
    """Every `sendCommand` call passes a string literal that is a name of the table, except in `js/keys`, whose
    names come from the key map the backend has checked."""
    out = []                                                                 # violations
    for f in js_files(root):                                                 # the page's own modules
        for callee, args, line in f.calls():                                 # every call
            if callee.split(".")[-1] != "sendCommand" or f.rel == KEYS:      # another call, or the key map's module
                continue                                                     # the next call
            names = command_names() if names is None else names              # the table, read once it is needed
            first = args[0] if args else None                                # the command's name
            literal = first.text.decode()[1:-1] if first is not None and first.type == "string" else None  # a plain string
            if literal is None:                                              # a variable, a template, nothing
                out.append(f"{f.rel}:{line}: sendCommand must be given the command's name as a string literal")
            elif literal not in names:                                       # a name the table does not have
                out.append(f"{f.rel}:{line}: sendCommand({literal!r}): no such command in the table")
    return out                                                               # empty when page and table agree


def page_radius(root: Path) -> "list[str]":
    """The word `radius` appears in a style property or a script only as the variable `--radius`."""
    out = [f"{f.rel}:{line}: {text!r}: a corner's radius is set only through {RADIUS_VAR}"  # a script
           for f in js_files(root) for kind, text, line in f.leaves()
           if "radius" in text.lower() and not (kind == "string_fragment" and text == RADIUS_VAR)]
    for rel, text in _styles(root):                                          # a style sheet
        kept = DECLARATION.sub(lambda m: "" if _radius_declaration_ok(m.group(1), m.group(2)) else m.group(0), text)
        out += [f"{rel}: {m.group(0).strip()!r}: a box takes its radius from var({RADIUS_VAR}) only"
                for m in re.finditer(r"[^;{}]*radius[^;{}]*", kept, flags=re.I)]  # whatever mention is left
    out += [f"{rel}: the shell sets no radius" for rel, text in _shell(root) if "radius" in text.lower()]
    return out                                                               # empty when one variable rules them all


def _radius_declaration_ok(prop: str, value: str) -> bool:
    """`--radius: <value>` defines the variable; `<x>-radius: var(--radius)` uses it; nothing else is allowed."""
    if "radius" not in prop.lower() and "radius" not in value.lower():       # a declaration about something else
        return False                                                         # left in place, it mentions no radius
    return prop == RADIUS_VAR or (prop.endswith("radius") and value.strip() == f"var({RADIUS_VAR})")  # the two forms


def page_extension_import(root: Path) -> "list[str]":
    """`js/main` holds one `import()`, and it takes the result of `extensionAddress(…)`, the one function of `js/main`
    whose body tests the one form of an extension's address (`ADDRESS_FORM`): anything else is never imported."""
    main = next((f for f in js_files(root) if f.rel == MAIN), None)          # the page's entry
    if main is None:                                                         # no page yet
        return []                                                            # nothing to read
    imports = [(args, line) for callee, args, line in main.calls() if callee == "import"]  # every dynamic import
    out = [f"{MAIN}: {len(imports)} dynamic import(): exactly one loads the extensions"] if len(imports) != 1 else []
    for args, line in imports:                                               # each one
        arg = args[0] if len(args) == 1 else None                            # its one argument
        callee = arg.child_by_field_name("function") if arg is not None and arg.type == "call_expression" else None
        if callee is None or callee.text.decode() != ADDRESS_FUNCTION:       # not the function's result
            out.append(f"{MAIN}:{line}: import() takes {ADDRESS_FUNCTION}(…)'s result, nothing else")
    lines = main.source.decode("utf-8", "replace").splitlines()              # the module's lines
    bodies = ["\n".join(lines[first - 1:last]) for name, first, last in main.functions() if name == ADDRESS_FUNCTION]
    if len(bodies) != 1 or ADDRESS_FORM not in bodies[0]:                    # none, two, or another form
        out.append(f"{MAIN}: one function {ADDRESS_FUNCTION} tests {ADDRESS_FORM}: {len(bodies)} found, or another form")
    return out                                                               # empty when the one way in holds


def page_imports(root: Path) -> "list[str]":
    """Native ES modules, no bundler, no CDN: a static import names a sibling module or the vendored widget; the
    dynamic `import()` stands in `js/main` alone (the extensions the state lists)."""
    out = []                                                                 # violations
    for f in js_files(root):                                                 # the page's own modules
        out += [f"{f.rel}:{line}: import from {source!r}: only ./<module>.js and ../vendor/<file>.mjs"
                for source, line in f.imports() if not STATIC_IMPORT.match(source)]  # a bare or remote specifier
        out += [f"{f.rel}:{line}: a dynamic import(): only {MAIN} loads modules at run time"
                for callee, _args, line in f.calls() if callee == "import" and f.rel != MAIN]
    return out                                                               # empty when imports are plain
