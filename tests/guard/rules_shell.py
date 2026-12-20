"""Rules of the guard on the shell: the desktop window's own
JavaScript under `shell/`, read with the same walker as the page's (`jswalk`), never run.

What the walker sees, and so what each rule reads: `js_files(root, sub)` parses the `*.js` of ONE folder; `leaves()`
gives identifiers, property names, destructured names and string fragments, never a comment; `imports()` sees no
`require`, so a module is named by its string. Every rule walks the product's modules, `shell/*.js`, unless it says
otherwise; the checks under `shell/test/` get the budgets and the no-skip rule; `shell/node_modules/`, `packaging/` and
the documents are outside every rule. Each rule takes the repository's root and returns its violations as text; an
empty list is a pass. Each is proved to bite in `tests/unit/test_shell_guard_rules.py`.
"""
from pathlib import Path                                                     # the root

from tests.guard.jswalk import js_files                                      # the modules, parsed
from tests.guard.rules_py import FUNCTION_LINES, MODULE_LINES                # one budget for every language

SHELL = "shell"                                                              # the shell's folder
CHECKS = "shell/test"                                                        # its checks' folder, and those under it
VENDORED = "node_modules"                                                    # installed by npm: never read
NAMES = frozenset({"identifier", "property_identifier", "shorthand_property_identifier_pattern",
                   "shorthand_property_identifier"})                         # every kind a name is read as
PROCESS_HOMES = frozenset({"shell/backend.js", "shell/cli.js"})              # the only modules that start a process
PRODUCT_HOME = "shell/product.js"                                            # the only reader of the product's file
PROCESS_MODULE = "child_process"                                             # Node's module that starts one
PROCESS_NAME = "utilityProcess"                                              # Electron's way to start one
NETWORK_MODULES = frozenset({"http", "https", "net", "electron-updater"})    # with or without `node:`
UPDATER = "electron-updater"                                                 # the updater's module
UPDATER_HOME = "shell/updates.js"                                            # the ONE module that may name it
NETWORK_NAMES = frozenset({"fetch", "XMLHttpRequest", "WebSocket", "net"})   # the ways out by name
SANDBOX_OFF = ("no-sandbox", "disable-gpu-sandbox")                          # the switches that turn it off
SWITCH_READER = "shell/sandbox.js"                                           # the one module that may READ `no-sandbox`
READ_SWITCH = "no-sandbox"                                                   # the one switch it may name
APPEND = ("appendSwitch", "appendArgument")                                  # how a module would add a switch
NO_ACCELERATION = "disableHardwareAcceleration"                              # never called by the app
SKIPS = frozenset({"skip", "todo", "only"})                                  # Node's runner passes them silently
HOST_HOME = "shell/host.js"                                                  # the ONE module that names the system
SYSTEM_NAME = "platform"                                                     # Node's word for it, by any name


def _module(text: str) -> str:
    """A module's name without Node's `node:` prefix."""
    return text[len("node:"):] if text.startswith("node:") else text         # `node:net` → `net`


def _check_folders(root: Path) -> "list[str]":
    """`shell/test` and every folder under it, outside `node_modules`, as paths from the root."""
    base = root / CHECKS                                                     # the checks' folder
    if not base.is_dir():                                                    # none yet
        return []                                                            # nothing to read
    folders = [base] + sorted(p for p in base.rglob("*") if p.is_dir() and VENDORED not in p.parts)  # every one
    return [p.relative_to(root).as_posix() for p in folders]                 # as `js_files` takes them


def shell_sizes(root: Path) -> "list[str]":
    """A module over 500 lines or a function over 50, in `shell/*.js` and in each folder of the checks."""
    out = []                                                                 # violations
    for sub in [SHELL, *_check_folders(root)]:                               # the product, then the checks
        for f in js_files(root, sub):                                        # each module
            if f.lines > MODULE_LINES:                                       # the module's budget
                out.append(f"{f.rel}: {f.lines} lines, over {MODULE_LINES}")  # named with its size
            out += [f"{f.rel}::{name}: {last - first + 1} lines, over {FUNCTION_LINES}"  # the function's budget
                    for name, first, last in f.functions() if last - first + 1 > FUNCTION_LINES]
    return out                                                               # empty when all fit


def shell_processes(root: Path) -> "list[str]":
    """Only `backend.js` and `cli.js` start a process: Node's `child_process` (with or without `node:`) named as a
    module, and Electron's `utilityProcess` named in any way, nowhere else."""
    out = []                                                                 # violations
    for f in js_files(root, SHELL):                                          # the product's modules
        if f.rel in PROCESS_HOMES:                                           # its two homes
            continue                                                         # allowed there
        for kind, text, line in f.leaves():                                  # every token outside comments
            if (kind == "string_fragment" and _module(text) == PROCESS_MODULE) or (kind in NAMES and text == PROCESS_NAME):
                out.append(f"{f.rel}:{line}: {text}: only {sorted(PROCESS_HOMES)} start a process")
    return out                                                               # empty when they are the only ones


def shell_network(root: Path) -> "list[str]":
    """No module of the shell names the network or an updater: `http`, `https`, `net` (with or without `node:`) or
    `electron-updater` as a module's name, or `fetch`, `XMLHttpRequest`, `WebSocket`, `net` as a name. An address
    inside a longer string (the loopback the backend binds) is not a module's name. ONE exception (as
    `shell_sandbox` allows one module to read its switch): `shell/updates.js` may name `electron-updater`, the app's
    one request to the outside, and nothing else of this list."""
    out = []                                                                 # violations
    for f in js_files(root, SHELL):                                          # the product's modules
        for kind, text, line in f.leaves():                                  # every token outside comments
            module = kind == "string_fragment" and _module(text) in NETWORK_MODULES  # a module, by its name
            if module and f.rel == UPDATER_HOME and text == UPDATER:         # the updater, in its one home
                continue                                                     # allowed there only
            if module or (kind in NAMES and text in NETWORK_NAMES):          # or a way out, by name
                out.append(f"{f.rel}:{line}: {text}: the shell makes no request of its own")
    return out                                                               # empty when it names none


def shell_product_file(root: Path) -> "list[str]":
    """Only `product.js` reads the product's file: its name in a string nowhere else."""
    return [f"{f.rel}:{line}: {text!r}: only {PRODUCT_HOME} reads the product's file"
            for f in js_files(root, SHELL) if f.rel != PRODUCT_HOME
            for kind, text, line in f.leaves() if kind == "string_fragment" and "product.json" in text]


def _named_switch(f, text: str) -> bool:
    """A string naming a switch that turns the sandbox off, outside the one module allowed to READ `no-sandbox`
    (electron-builder's AppImage launcher adds it by itself, and the shell must see it to
    refuse to run); `disable-gpu-sandbox` is named nowhere."""
    if f.rel == SWITCH_READER and READ_SWITCH in text and "disable-gpu-sandbox" not in text:  # read there only
        return False                                                         # allowed: its calls are checked apart
    return any(off in text for off in SANDBOX_OFF)                           # named anywhere else


def _appended(f, argument: str) -> bool:
    """An argument of `appendSwitch`/`appendArgument` that names `no-sandbox` where naming it is allowed (the reader's
    module): adding it there is refused; anywhere else the name itself is refused already."""
    return READ_SWITCH in argument and not _named_switch(f, argument)       # allowed to name, never to add


def shell_sandbox(root: Path) -> "list[str]":
    """The sandbox is never switched off: no switch that does it (`no-sandbox`, `--no-sandbox`,
    `disable-gpu-sandbox`) in a string, except `no-sandbox` READ in `shell/sandbox.js`; no such switch appended
    (`appendSwitch`, `appendArgument`) anywhere, that module included (elsewhere naming it is refused already, so each
    offence is said once); no property `sandbox` followed by `false`; no `disableHardwareAcceleration`."""
    out = []                                                                 # violations
    for f in js_files(root, SHELL):                                          # the product's modules
        leaves = f.leaves()                                                  # in source order
        for i, (kind, text, line) in enumerate(leaves):                      # every token outside comments
            switch = kind == "string_fragment" and _named_switch(f, text)    # a switch that turns it off, named
            off = kind in NAMES and text == "sandbox" and any(k == "false" for k, _, _ in leaves[i + 1:i + 3])  # `sandbox: false`
            if switch or off or (kind in NAMES and text == NO_ACCELERATION):  # any of the three
                out.append(f"{f.rel}:{line}: {text}: the app never switches its sandbox off")
        out += [f"{f.rel}:{line}: {callee}: the app never adds a switch that turns its sandbox off"  # the reader's
                for callee, args, line in f.calls() if callee.split(".")[-1] in APPEND  # own module, appending it
                and any(_appended(f, node.text.decode("utf-8", "replace")) for node in args)]
    return out                                                               # empty when it stays on


def shell_host(root: Path) -> "list[str]":
    """Only `shell/host.js` names the system the shell runs on: in the product's modules, no identifier and no
    property named `platform` (`process.platform`, `os.platform()`, `const { platform } = require('node:os')`) and no
    `os.type` anywhere else (the walker gives tokens, not dotted names: `os`, `.`, `type`). Every other module is given
    the host as `d.host`."""
    out = []                                                                 # violations
    for f in js_files(root, SHELL):                                          # the product's modules
        leaves = [] if f.rel == HOST_HOME else f.leaves()                    # its one home is not read
        for i, (kind, text, line) in enumerate(leaves):                      # every token outside comments
            after = [token for _, token, _ in leaves[i + 1:i + 3]]           # the two tokens that follow
            typed = kind == "identifier" and text == "os" and after == [".", "type"]  # `os.type`: three tokens
            if typed or (kind in NAMES and text == SYSTEM_NAME):             # `os.type`, or the word itself
                out.append(f"{f.rel}:{line}: {'os.type' if typed else text}: only {HOST_HOME} names the system")
    return out                                                               # empty when it is asked in one place


def shell_module_kinds(root: Path) -> "list[str]":
    """CommonJS for the whole folder: no `.mjs` and no `.cjs` anywhere under `shell/` (its `node_modules` aside)."""
    base = root / SHELL                                                      # the shell's folder
    if not base.is_dir():                                                    # none yet
        return []                                                            # nothing to read
    return [f"{p.relative_to(root).as_posix()}: the shell is CommonJS; no .mjs, no .cjs"
            for p in sorted(base.rglob("*")) if p.suffix in (".mjs", ".cjs") and VENDORED not in p.parts]


def shell_check_skips(root: Path) -> "list[str]":
    """No check of the shell is skipped, left to do or run alone: the names `skip`, `todo` and `only` nowhere in the
    checks' folders (Node's runner does not fail on a skipped or `todo` test; the common rules forbid them)."""
    return [f"{f.rel}:{line}: {text}: a check runs, or it is not written"
            for sub in _check_folders(root) for f in js_files(root, sub)
            for kind, text, line in f.leaves() if kind in NAMES and text in SKIPS]
