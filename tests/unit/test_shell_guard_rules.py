"""The guard's rules on the shell, each fed the thing it exists to refuse in a temporary tree (the
manner of `tests/unit/test_app_guard_rules.py`): the forms the walker must catch are these
(`node:child_process`, a destructured `net`, `appendSwitch('no-sandbox')`, `sandbox: false`); each rule's own home,
and the loopback address inside a longer string, pass."""
from pathlib import Path                                                     # the temporary tree

import pytest                                                                # parametrised cases

from tests.guard import rules_shell                                          # the rules under test


def planted(root: Path, rel: str, text: str) -> None:
    """Write `text` at `root/rel`, its folders made."""
    path = root / rel                                                        # where the rule will look
    path.parent.mkdir(parents=True, exist_ok=True)                           # its folders
    path.write_text(text, encoding="utf-8")                                  # the planted source


def function_of(lines: int) -> str:
    """A function `f` of exactly `lines` lines."""
    return "function f() {\n" + "  x();\n" * (lines - 2) + "}\n"             # its first and last line, the body


@pytest.mark.parametrize("rel", ["shell/x.js", "shell/test/x.js", "shell/test/unit/x.test.js", "shell/test/e2e/x.js"])
def test_a_module_over_500_lines_is_refused_in_the_shell_and_in_each_folder_of_its_checks(tmp_path, rel):
    # Catches: a monolith grown in the shell or in its checks, which the page's budget rule never reads.
    planted(tmp_path, rel, "x();\n" * 501)                                   # one line over
    assert rules_shell.shell_sizes(tmp_path) == [f"{rel}: 501 lines, over 500"]


@pytest.mark.parametrize("rel", ["shell/x.js", "shell/test/unit/x.test.js"])
def test_a_function_over_50_lines_is_refused(tmp_path, rel):
    # Catches: a function's budget left unread in the shell's JavaScript.
    planted(tmp_path, rel, function_of(51))                                  # one line over
    assert rules_shell.shell_sizes(tmp_path) == [f"{rel}::f: 51 lines, over 50"]
    planted(tmp_path, rel, function_of(50))                                  # at the budget
    assert rules_shell.shell_sizes(tmp_path) == []                           # allowed


def test_node_modules_is_never_read(tmp_path):
    # Catches: Electron's own package (thousands of lines) refused, or a rule that cannot run once it is installed.
    planted(tmp_path, "shell/test/node_modules/x.js", "x();\n" * 501 + "it.skip('x');\n")  # installed, not ours
    planted(tmp_path, "shell/node_modules/x/index.mjs", "require('node:http');\n")  # Electron's or anyone's
    assert [rule(tmp_path) for rule in (rules_shell.shell_sizes, rules_shell.shell_check_skips,
                                        rules_shell.shell_module_kinds)] == [[], [], []]


@pytest.mark.parametrize("text", ["const cp = require('node:child_process');\n", "const cp = require('child_process');\n",
                                  "const { utilityProcess } = require('electron');\n",
                                  "electron.utilityProcess.fork('x');\n"])
def test_only_backend_and_cli_start_a_process(tmp_path, text):
    # Catches: a second module that starts a process (the `node:` form and Electron's utilityProcess included).
    planted(tmp_path, "shell/main.js", text)                                 # anywhere but its homes
    found = rules_shell.shell_processes(tmp_path)                            # the rule's answer
    assert len(found) == 1 and found[0].startswith("shell/main.js:1:"), found


@pytest.mark.parametrize("text", ["const h = process.platform;\n", "const { platform } = require('node:os');\n",
                                  "const t = require('node:os').platform();\n", "const os = require('node:os');\nos.type();\n"])
def test_only_host_names_the_system(tmp_path, text):
    # Catches: a second module that asks the system's name (by `process`, `os`, or destructured), so that two places
    # could decide the host apart, or a check could never force it.
    planted(tmp_path, "shell/main.js", text)                                 # anywhere but its home
    found = rules_shell.shell_host(tmp_path)                                 # the rule's answer
    assert len(found) == 1 and found[0].startswith("shell/main.js:") and "only shell/host.js" in found[0], found


def test_host_may_name_the_system_and_the_others_may_use_os(tmp_path):
    # Catches: a rule that bites its own home, its checks, or every use of Node's `os` (the account's home is read so).
    planted(tmp_path, "shell/host.js", "function host(proc = process) { return proc.platform; }\n")  # its home
    planted(tmp_path, "shell/paths.js", "const os = require('node:os');\nconst h = os.userInfo().homedir;\n"
            "const k = node.type;\nconst s = 'platform';\n")                # another `type`; the word in a string
    planted(tmp_path, "shell/test/unit/host.test.js", "assert.equal(host(), named(process.platform));\n")  # a check
    assert rules_shell.shell_host(tmp_path) == []                            # all allowed


@pytest.mark.parametrize("home", ["shell/backend.js", "shell/cli.js"])
def test_the_two_homes_may_start_a_process(tmp_path, home):
    # Catches: a rule that bites its own homes, so that the backend could never be started.
    planted(tmp_path, home, "const childProcess = require('node:child_process');\n")  # its home
    assert rules_shell.shell_processes(tmp_path) == []                       # allowed


@pytest.mark.parametrize("text", ["require('node:http');\n", "require('https');\n", "require('node:net');\n",
                                  "const { net, app } = require('electron');\n", "require('electron-updater');\n",
                                  "fetch('x');\n", "new XMLHttpRequest();\n", "new WebSocket('x');\n",
                                  "electron.net.request('x');\n"])
def test_no_module_names_the_network_or_an_updater(tmp_path, text):
    # Catches: a request of the shell's own (a destructured `net` arrives as a shorthand pattern, not an identifier).
    planted(tmp_path, "shell/guard.js", text)                                # any module
    assert len(rules_shell.shell_network(tmp_path)) == 1, rules_shell.shell_network(tmp_path)


def test_the_loopback_inside_a_longer_string_is_not_a_module_name(tmp_path):
    # Catches: a rule so wide that the guard's own origin compare (`http://127.0.0.1:`) or a scheme check is refused.
    planted(tmp_path, "shell/guard.js", "const a = `http://127.0.0.1:${p}`; const s = new Set(['http:', 'https:']);\n")
    assert rules_shell.shell_network(tmp_path) == []                         # not a module's name


def test_only_product_js_reads_the_products_file(tmp_path):
    # Catches: a second reader of the product's file, whose values would drift from the one reader's checks.
    planted(tmp_path, "shell/words.js", "const p = require('../product.json');\n")  # read elsewhere
    found = rules_shell.shell_product_file(tmp_path)                         # refused
    planted(tmp_path, "shell/product.js", "const FILE = 'product.json';\n")  # its home
    assert len(found) == 1 and found[0].startswith("shell/words.js:1:") and len(rules_shell.shell_product_file(tmp_path)) == 1


@pytest.mark.parametrize("text", ["app.commandLine.appendSwitch('no-sandbox');\n", "const a = ['--no-sandbox'];\n",
                                  "app.commandLine.appendSwitch('disable-gpu-sandbox');\n",
                                  "new BrowserWindow({ webPreferences: { sandbox: false } });\n",
                                  "prefs.sandbox = false;\n", "app.disableHardwareAcceleration();\n"])
def test_the_sandbox_is_never_switched_off(tmp_path, text):
    # Catches: the sandbox switched off by a switch (with or without its dashes), a preference or the GPU's switch.
    planted(tmp_path, "shell/main.js", text)                                 # anywhere in the product
    assert len(rules_shell.shell_sandbox(tmp_path)) == 1, rules_shell.shell_sandbox(tmp_path)


def test_the_sandbox_kept_on_passes(tmp_path):
    # Catches: a rule that refuses the window's own `sandbox: true`.
    planted(tmp_path, "shell/guard.js", "const p = { contextIsolation: true, sandbox: true, nodeIntegration: false };\n")
    assert rules_shell.shell_sandbox(tmp_path) == []                         # allowed


@pytest.mark.parametrize("rel", ["shell/x.mjs", "shell/x.cjs", "shell/test/unit/x.test.mjs"])
def test_no_mjs_and_no_cjs_under_the_shell(tmp_path, rel):
    # Catches: an ES module (a sandboxed preload cannot be one; one loaded after `ready` misses the start's order).
    planted(tmp_path, rel, "export const x = 1;\n")                          # another module kind
    assert rules_shell.shell_module_kinds(tmp_path) == [f"{rel}: the shell is CommonJS; no .mjs, no .cjs"]


@pytest.mark.parametrize("text", ["test.skip('x', () => {});\n", "test('x', { skip: true }, () => {});\n",
                                  "test.todo('x');\n", "test.only('x', () => {});\n", "t.skip();\n"])
def test_no_check_of_the_shell_is_skipped(tmp_path, text):
    # Catches: a Node check skipped or left to do (Node's runner does not fail on either), or one run alone.
    planted(tmp_path, "shell/test/unit/x.test.js", text)                     # in the checks
    assert len(rules_shell.shell_check_skips(tmp_path)) == 1, rules_shell.shell_check_skips(tmp_path)


def test_an_empty_tree_passes_every_rule(tmp_path):
    # Catches: a rule that fails on a tree with no shell yet (the guard runs on every tree).
    rules = [rules_shell.shell_sizes, rules_shell.shell_processes, rules_shell.shell_network, rules_shell.shell_product_file,
             rules_shell.shell_sandbox, rules_shell.shell_module_kinds, rules_shell.shell_check_skips]
    assert [rule(tmp_path) for rule in rules] == [[]] * 7                    # nothing to read


def test_the_one_module_may_read_the_switch_that_turns_the_sandbox_off(tmp_path):
    # Catches: a rule so wide that the shell cannot even see that a launcher switched its sandbox off (electron-builder's
    # AppImage AppRun adds `--no-sandbox` by itself where user namespaces are refused), so it would run unsandboxed.
    planted(tmp_path, "shell/sandbox.js", "const off = (line) => line.hasSwitch('no-sandbox');\n")  # read only
    assert rules_shell.shell_sandbox(tmp_path) == []                         # allowed in its one module


@pytest.mark.parametrize("text", ["app.commandLine.appendSwitch('no-sandbox');\n",
                                  "app.commandLine.appendArgument('--no-sandbox');\n",
                                  "app.commandLine.appendSwitch('disable-gpu-sandbox');\n",
                                  "new BrowserWindow({ webPreferences: { sandbox: false } });\n",
                                  "app.disableHardwareAcceleration();\n"])
def test_the_one_module_may_not_switch_the_sandbox_off_itself(tmp_path, text):
    # Catches: the reader's own module used to turn the sandbox off (the allowance is for reading the switch only).
    planted(tmp_path, "shell/sandbox.js", text)                              # its home, writing
    assert len(rules_shell.shell_sandbox(tmp_path)) == 1, rules_shell.shell_sandbox(tmp_path)


def test_a_second_module_naming_the_switch_fails_even_to_read_it(tmp_path):
    # Catches: the switch read in two places, so that the one module's refusal could be bypassed or drift.
    planted(tmp_path, "shell/sandbox.js", "const off = (line) => line.hasSwitch('no-sandbox');\n")  # its home
    planted(tmp_path, "shell/main.js", "const off = app.commandLine.hasSwitch('no-sandbox');\n")  # a second reader
    found = rules_shell.shell_sandbox(tmp_path)                              # the rule's answer
    assert len(found) == 1 and found[0].startswith("shell/main.js:1:"), found


def test_the_updates_module_may_name_the_updater(tmp_path):
    # Catches: a rule so wide that the app's one request to the outside cannot be made at all.
    planted(tmp_path, "shell/updates.js", "const load = () => require('electron-updater');\n")  # its one home
    assert rules_shell.shell_network(tmp_path) == []                         # allowed there


@pytest.mark.parametrize("rel", ["shell/update_bridge.js", "shell/main.js", "shell/replace.js"])
def test_a_second_module_naming_the_updater_is_refused(tmp_path, rel):
    # Catches: the updater loaded (or its request made) from a second module, beside the one the guard allows.
    planted(tmp_path, "shell/updates.js", "require('electron-updater');\n")  # the allowed one
    planted(tmp_path, rel, "const u = require('electron-updater');\n")       # a second one
    found = rules_shell.shell_network(tmp_path)                              # the rule's answer
    assert len(found) == 1 and found[0].startswith(f"{rel}:1:"), found


@pytest.mark.parametrize("text", ["require('node:http');\n", "require('https');\n", "require('net');\n",
                                  "fetch('x');\n", "const { net } = require('electron');\n",
                                  "require('electron-updater'); require('node:https');\n"])
def test_the_updates_module_may_name_nothing_else_of_the_network(tmp_path, text):
    # Catches: the allowance for the updater widened into a module that makes requests of its own.
    planted(tmp_path, "shell/updates.js", text)                              # the updater's home
    found = rules_shell.shell_network(tmp_path)                              # the rule's answer
    assert len(found) == 1 and found[0].startswith("shell/updates.js:1:"), found
