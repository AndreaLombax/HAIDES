"""The whole browser suite, once, then each failed test again alone: a page that never reached its first drawn state
fails a test inside a long run and passes alone, and the run names those tests instead of turning red on them.

    .venv/bin/python tools/run_browser.py [pytest arguments…]

One whole run, `pytest -q --e2e tests/e2e/` with the arguments given; then each test it lists as `FAILED` or `ERROR`
in its short summary runs alone, in a process of its own, up to twice (one more try than a single rerun: two checks
have passed only at their second try alone). A test that passes alone is a start-up failure; one that fails twice
alone is a failure. The number passed is read from pytest's own summary line, never counted here. The last line is
`BROWSER PASS: <n> passed, <k> start-up failures` (exit 0) or `BROWSER FAIL: <m> failed alone` (exit 1). A run that
broke for any other cause is never a pass: an exit code other than 0 and 1 (an interruption, a collection error, an
internal or usage error, no test collected, a signal), an exit 1 with no failed id read, or no summary line at all.
Standard library only.
"""
import re                                                                    # the summary's lines
import subprocess                                                            # pytest, in a process of its own
import sys                                                                   # the interpreter, the exit code
from pathlib import Path                                                     # the repository's root

REPO = Path(__file__).resolve().parents[1]                                   # where pytest runs
SUITE = "tests/e2e/"                                                         # the browser suite
TRIES = 2                                                                    # runs alone before a test counts as failed
FAILED_LINE = re.compile(r"^(?:FAILED|ERROR) (\S.*?)(?: - .*)?$")            # a short-summary line: its id, its message
SUMMARY = re.compile(r"^=*\s*(?:\d+ \w+(?:, )?)+ in [\d.]+s\b")              # pytest's last line, with or without bars


def failed_ids(text: str) -> "list[str]":
    """The ids of the `FAILED` and `ERROR` lines of a pytest output's short summary (the lines after its last «short
    test summary info» heading, or all of them when it has none), in order, each once."""
    found = []                                                               # in the summary's order
    summary = text.rsplit("short test summary info", 1)[-1]                  # not a test's own captured output
    for line in summary.splitlines():                                        # each line
        match = FAILED_LINE.match(line.strip())                              # `FAILED <id> - <message>`
        if match and match.group(1) not in found:                            # a new id
            found.append(match.group(1))                                     # kept
    return found                                                             # empty when none failed


def passed_count(text: str) -> "int | None":
    """The number passed in pytest's own summary line (0 when it names none), or None when there is no such line."""
    lines = [line for line in text.splitlines() if SUMMARY.match(line.strip())]  # summary lines
    if not lines:                                                            # the run never reached its end
        return None                                                          # nothing to read
    counted = re.search(r"(\d+) passed", lines[-1])                          # the last one's count
    return int(counted.group(1)) if counted else 0                           # as pytest wrote it


def rerun_alone(node_id: str, tries: int, run) -> bool:
    """`node_id` run alone by `run`, up to `tries` times; True at its first pass, False when every try fails."""
    for _ in range(tries):                                                   # at most `tries` runs
        code, _text = run([node_id])                                         # one process, this test alone
        if code == 0:                                                        # it passed
            return True                                                      # a start-up failure
    return False                                                             # failed alone


def pytest_run(args: "list[str]") -> "tuple[int, str]":
    """`pytest -q --e2e <args>` in its own process from the repository's root, its output printed as it comes and
    kept; (its exit code, a negative one for a signal; its output)."""
    line = [sys.executable, "-m", "pytest", "-q", "--e2e", *args]            # the interpreter running this script
    kept = []                                                                # the output, for the summary
    with subprocess.Popen(line, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as child:
        for chunk in child.stdout:                                           # line by line, as it comes
            sys.stdout.write(chunk)                                          # shown
            kept.append(chunk)                                               # kept
    return child.returncode, "".join(kept)                                   # waited for by the `with`


def verdict(code: int, text: str, run) -> "tuple[bool, str]":
    """The whole run's verdict from its exit code and output, the failed tests run alone through `run`: (passed,
    the last line)."""
    passed, ids = passed_count(text), failed_ids(text)                       # pytest's count; its failed ids
    broken = ("pytest printed no summary line" if passed is None else f"pytest exited {code}" if code not in (0, 1)
              else "pytest exited 1 and named no failed test" if code == 1 and not ids else "")  # any other cause
    if broken:                                                               # never a pass
        return False, f"BROWSER FAIL: 0 failed alone; the whole run broke: {broken}"  # said
    startup = [i for i in ids if code == 1 and rerun_alone(i, TRIES, run)]   # passed alone
    alone = [i for i in ids if code == 1 and i not in startup]               # failed alone
    for node_id in startup:                                                  # each start-up failure
        print(f"run_browser: start-up failure, passed alone: {node_id}")     # named
    for node_id in alone:                                                    # each real failure
        print(f"run_browser: failed alone {TRIES} times: {node_id}")         # named
    if alone:                                                                # a real failure
        return False, f"BROWSER FAIL: {len(alone)} failed alone"             # the run fails
    return True, f"BROWSER PASS: {passed} passed, {len(startup)} start-up failures"  # every failure passed alone


def main(argv: "list[str] | None" = None, run=pytest_run) -> int:
    """The whole run with `argv`, the reruns, the last line; 0 for a pass, 1 otherwise."""
    code, text = run([SUITE, *(sys.argv[1:] if argv is None else argv)])     # the whole suite, once
    ok, last = verdict(code, text, run)                                      # the reruns, the verdict
    print(last)                                                              # the last line
    return 0 if ok else 1                                                    # gating


if __name__ == "__main__":                                                   # run as a script
    sys.exit(main())                                                         # 0 or 1
