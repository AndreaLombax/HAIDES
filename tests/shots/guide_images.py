"""Make the pictures of the README and of `docs/guide.md` from the fake app, so that a release makes them again.

    .venv/bin/python -m tests.shots.guide_images --to docs/images [--only <name>]

For each row of `tests/shots/frames.py` (or the one `--only` names) it starts the fake app (`tests.fakes.app`) with
the row's scenes, opens its page in headless Chrome (`tests/shots/chrome.py`), presses the row's session, applies the
palette, takes the row's steps and writes the PNG under `--to`. Never a real window and never a real session: the fake
app runs no `claude`, its sessions and folders are made up, its terminal is a `cat -v` pty.

The fake app is given an environment of four variables only, `HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME` and
`XDG_RUNTIME_DIR`, each set to one new temporary folder this script makes and removes at the end, so that nothing it
starts can reach the person's own settings or data folders. Exit 0 when every picture was written, 1 when one failed
(said on standard error, with its name), 2 for an unknown `--only`.
"""
from __future__ import annotations

import argparse                                                              # --to, --only
import asyncio                                                               # the app's process, Chrome
import json                                                                  # a command's body, a selector
import signal                                                                # the fake app's end
import sys                                                                   # the interpreter, the exit code
import tempfile                                                              # the fake app's own folder
from pathlib import Path                                                     # files

from tests.shots import chrome, frames                                       # the browser; the table

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
ENV_KEYS = ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR")   # the fake app's whole environment
READY = "document.documentElement.dataset.state === 'ready'"                 # the page drew its first state
FOCUSED = "!!document.activeElement && !!document.activeElement.closest('#term')"  # the terminal has the keys
IN_LIST = "!!document.activeElement && !!document.activeElement.closest('#sessions')"  # the list has them
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"  # the list asked to take them
CTRL = 2                                                                     # the protocol's modifier bit for Ctrl


def app_env(folder: Path) -> "dict[str, str]":
    """The fake app's environment: the four variables of `ENV_KEYS`, each the folder this script made, and nothing
    else of the caller's."""
    return {key: str(folder) for key in ENV_KEYS}                            # one folder, made for this run


async def until(page, expression: str, timeout: float = 15.0):
    """The value of `expression` once it is truthy; `TimeoutError` naming it at the deadline."""
    end = asyncio.get_running_loop().time() + timeout                        # bounded
    while True:
        try:
            value = await page.eval(expression)                              # now
        except RuntimeError:                                                 # the page still loading
            value = None                                                     # asked again
        if value:                                                            # holds
            return value                                                     # seen
        if asyncio.get_running_loop().time() > end:                          # gave up
            raise TimeoutError(f"never held: {expression}")                  # named
        await asyncio.sleep(0.2)                                             # a pause


async def start_app(scenes: "tuple[str, ...]", env: "dict[str, str]"):
    """The fake app started with `scenes` and `env`: its process and the address it printed."""
    args = [arg for scene in scenes for arg in ("--scene", scene)]           # in the order given
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", *args, cwd=str(REPO), env=env,
                                               stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    line = (await asyncio.wait_for(app.stdout.readline(), 30)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    if not line.startswith("ADDRESS http://127.0.0.1:"):                     # it did not start
        app.send_signal(signal.SIGTERM)                                      # ended
        raise RuntimeError("the fake app did not print its address")         # said
    return app, line.split(" ", 1)[1].strip()                                # the process and its address


async def post(page, body: str) -> None:
    """One command of the table, posted as the page posts it."""
    await page.eval("fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                    f"body: {json.dumps(body)}}})")                          # the page's own route


async def press(page, selector: str) -> None:
    """A press in the middle of the first shown element that matches `selector`."""
    box = await until(page, f"(() => {{ const e = [...document.querySelectorAll({json.dumps(selector)})]"
                            ".find((e) => e.offsetParent); if (!e) return null; const r = e.getBoundingClientRect();"
                            " return [r.left + r.width / 2, r.top + r.height / 2]; })()")  # where it is drawn
    await page.mouse(box[0], box[1])                                         # pressed and released


async def type_line(page, line: str) -> None:
    """`line` typed into the session's terminal, padded to a whole number of its rows so that the next one starts
    at the left."""
    if not await page.eval(FOCUSED):                                         # the list has the keys
        await page.key("Enter")                                              # ↵: type in the selected session
        await until(page, FOCUSED)                                           # the terminal has them
    cols = await page.eval("window.__ade.size().cols")                       # the terminal's width
    rows = -(-len(line) // cols)                                             # the rows it takes, at least one
    await page.type_text(line.ljust(rows * cols), pause=0)                   # one key at a time, no pause


async def step(page, what: str, value: str) -> None:
    """One step of a row, as `tests/shots/frames.py` defines it."""
    if what == "type":                                                       # a line in the terminal
        await type_line(page, value)                                         # padded
    elif what == "key":                                                      # a key of the list's map
        await page.eval(TO_LIST)                                             # the list takes the keys
        await until(page, IN_LIST)                                           # it has them
        await page.key(value)                                                # as the checks press one
    elif what == "back":                                                     # Ctrl+Q
        await page.key("q", CTRL)                                            # the keys back to the list
    elif what == "command":                                                  # one command of the table
        await post(page, value)                                              # as the page posts it
    elif what == "panel":                                                    # a panel opened
        await page.eval(f"document.dispatchEvent(new CustomEvent('ade:panel', {{detail: {json.dumps(value)}}}))")
    elif what == "click":                                                    # a press
        await press(page, value)                                             # in its middle
    elif what == "wait":                                                     # a condition
        await until(page, value)                                             # held
    else:                                                                    # a step the table does not define
        raise ValueError(f"unknown step {what!r}")                           # never ignored


async def picture(browser, frame: frames.Frame, env: "dict[str, str]") -> bytes:
    """The PNG of one row: the fake app started, its page driven, the window taken; the app ended after."""
    app, url = await start_app(frame.scenes, env)                            # the row's scenes
    page = await browser.new_page(url, *frame.size)                          # the window's size
    try:
        await until(page, READY, 30)                                         # the first state drawn
        await page.key("q", CTRL)                                            # the manager unfolded, the list focused
        await until(page, "!document.getElementById('bar').hidden")          # unfolded
        await post(page, json.dumps({"name": "palette", "args": {"name": frame.palette}}))  # the row's palette
        await until(page, f"window.__ade.state().settings.values.palette === {json.dumps(frame.palette)}")  # applied
        await press(page, f"#sessions .row[data-key={json.dumps(frame.row)}]")  # the row pressed
        await until(page, f"window.__ade.state().view.selected === {json.dumps(frame.row)}")  # selected
        for what, value in frame.steps:                                      # in order
            await step(page, what, value)                                    # each one
        return await chrome.png_of_page(page)                                # the window as drawn
    finally:
        await browser.close_page(page)                                       # the page
        app.send_signal(signal.SIGTERM)                                      # the fake app ends
        await asyncio.wait_for(app.wait(), 15)                               # reaped


async def make(rows: "tuple[frames.Frame, ...]", to: Path) -> int:
    """Every row's PNG written under `to`; 0, or 1 when one failed (named on standard error)."""
    failed = 0                                                               # pictures not made
    with tempfile.TemporaryDirectory(prefix="haides-home-") as folder:      # the fake app's own, removed after
        env = app_env(Path(folder))                                          # its whole environment
        async with chrome.browser() as browser:                              # one Chrome for every row
            for frame in rows:                                               # in the table's order
                try:
                    (to / frame.name).write_bytes(await picture(browser, frame, env))  # written
                    print(f"wrote {frame.name}", flush=True)                 # said
                except (RuntimeError, TimeoutError, ValueError) as error:    # one picture failed
                    print(f"failed {frame.name}: {error}", file=sys.stderr, flush=True)  # named
                    failed = 1                                               # the exit code
    return failed                                                            # 0 or 1


def main(argv: "list[str] | None" = None) -> int:
    """Parse `--to` and `--only`, then make the pictures; the exit code of the docstring."""
    parser = argparse.ArgumentParser(description="make the guide's pictures from the fake app")  # the options
    parser.add_argument("--to", type=Path, required=True, help="the folder the PNGs are written to")
    parser.add_argument("--only", default=None, help="one file name of the table")
    args = parser.parse_args(argv)                                           # parsed
    rows = tuple(f for f in frames.FRAMES if args.only in (None, f.name))   # every row, or the one named
    if not rows:                                                             # no such row
        print(f"no picture named {args.only!r}: {', '.join(frames.names())}", file=sys.stderr)  # the choices
        return 2                                                             # refused
    args.to.mkdir(parents=True, exist_ok=True)                               # the folder
    return asyncio.run(make(rows, args.to))                                  # the pictures


if __name__ == "__main__":                                                   # `python -m tests.shots.guide_images`
    sys.exit(main())                                                         # 0, 1 or 2
