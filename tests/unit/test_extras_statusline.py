"""`extras/statusline.py`: the optional status line for Claude Code, loaded by its path (it is no module of `ade`).

One line for a payload of the real shape, a line of dashes for an empty one, an empty line for a payload that cannot
be read or drawn; the meter's ten places each in its own colour, from the palette's teal to its red; the number plain
under 70% and in its meter's last colour from there; the four colours the `haides` palette's own, so that the extra
cannot drift from the app.
"""
import ast                                                                   # the script's imports, read
import importlib.util                                                        # the script, loaded by its path
import io                                                                    # a payload on stdin
import json                                                                  # payloads
import re                                                                    # the escapes, taken out
import sys                                                                   # stdin, replaced
from pathlib import Path                                                     # files
from types import SimpleNamespace                                            # a clock that stands still

import pytest                                                                # parametrised payloads

from ade.model.palette import BUILTIN                                        # the palettes the app ships

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SCRIPT = REPO / "extras" / "statusline.py"                                   # the extra
NOW = 1_800_000_000.0                                                        # a made-up instant, epoch seconds
ESCAPE = re.compile(r"\x1b\[[0-9;]*m")                                       # a colour or a reset
COLOUR = re.compile(r"\x1b\[38;2;(\d+);(\d+);(\d+)m")                        # a 24-bit foreground
REAL = {"model": {"id": "made-up-model", "display_name": "Made-up Model"},  # the payload's shape, made-up values
        "context_window": {"used_percentage": 42.4, "total_input_tokens": 57_312},
        "rate_limits": {"five_hour": {"used_percentage": 81.0, "resets_at": NOW + 2 * 3600 + 14 * 60 + 30},
                        "seven_day": {"used_percentage": 23.0, "resets_at": NOW + 5 * 86400 + 22 * 3600 + 30}}}


def load():
    """The script as a module of its own, its clock standing at `NOW`."""
    spec = importlib.util.spec_from_file_location("haides_statusline", SCRIPT)  # by its path
    script = importlib.util.module_from_spec(spec)                           # a fresh module
    spec.loader.exec_module(script)                                          # its top level run (no `main`)
    script.time = SimpleNamespace(time=lambda: NOW)                          # the countdowns from a fixed instant
    return script                                                            # for the checks


def printed(monkeypatch, capsys, text: str) -> str:
    """What `main` prints for `text` on stdin."""
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))                     # the payload
    load().main()                                                            # one update
    return capsys.readouterr().out                                           # all of it


def rgb(code: str) -> "tuple[int, int, int]":
    """The three numbers of a 24-bit foreground escape."""
    return tuple(int(n) for n in COLOUR.fullmatch(code).groups())            # red, green, blue


def far(a, b) -> float:
    """How far two colours are, in plain RGB."""
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5                    # a straight line


def test_a_payload_of_the_real_shape_prints_one_line_with_the_model_and_three_meters(monkeypatch, capsys):
    # Catches: a field read under another name (a meter that stays at `--`), or a second line Claude Code would drop.
    out = printed(monkeypatch, capsys, json.dumps(REAL))                     # one update
    used, left = "\U0001FB0B", "·"                                           # a tenth used; a tenth left
    assert out.count("\n") == 1 and out.endswith("\n")                       # one line
    meters = (f"ctx {used * 4}{left * 6} 42% 57k", f"5h {used * 8}{left * 2} 81% 2h14m",  # each meter, plain
              f"wk {used * 2}{left * 8} 23% 5d22h")                         # the week's
    assert ESCAPE.sub("", out).rstrip("\n") == "  ·  ".join(("Made-up Model", *meters))  # the line, its colours out


def test_an_empty_payload_prints_a_line_of_dashes(monkeypatch, capsys):
    # Catches: an empty object that raises (no line at all) instead of saying there is nothing yet.
    out = printed(monkeypatch, capsys, "{}")                                 # nothing known
    dots = "·" * 10                                                          # every place left
    assert ESCAPE.sub("", out) == f"?  ·  ctx {dots} --  ·  5h {dots} --  ·  wk {dots} --\n"


@pytest.mark.parametrize("text", ["{not json", "", "null", "[]", "3", '"words"',
                                  json.dumps({"context_window": {"used_percentage": "81"}}),
                                  json.dumps({"rate_limits": {"five_hour": {"used_percentage": [1]}}})])
def test_a_payload_that_cannot_be_read_or_drawn_prints_one_empty_line(monkeypatch, capsys, text):
    # Catches: a traceback in the status line (Claude Code would show nothing, or the error) for a broken payload,
    # valid JSON that is not an object, or a figure that is not a number.
    assert printed(monkeypatch, capsys, text) == "\n"                        # one empty line, nothing else


def test_a_null_name_is_drawn_as_a_mark_never_a_traceback(monkeypatch, capsys):
    # Catches: `None` printed as the model's name, or a crash on a model with no name.
    out = printed(monkeypatch, capsys, json.dumps({**REAL, "model": {"display_name": None}}))  # no name
    assert out.count("\n") == 1 and ESCAPE.sub("", out).startswith("?  ·  ctx ")  # the mark, then the meters


def test_each_place_has_its_own_colour_from_the_palette_s_teal_to_its_red():
    # Catches: a meter whose places repeat a colour, or a ramp that no longer starts on the teal or ends on the red.
    script = load()                                                          # the module
    shades = [script.shade(place) for place in range(script.PLACES)]         # the ten places' colours
    assert shades[0] == "\x1b[38;2;%d;%d;%dm" % tuple(script.rgb(script.TEAL))  # the first place: the teal
    assert len(set(shades)) == script.PLACES                                 # ten places, ten colours
    assert rgb(script.tone(100)) == tuple(script.rgb(script.RED))            # full: it ends on the red
    at_81 = rgb(script.tone(81))                                             # where a meter at 81% ends
    assert far(at_81, script.rgb(script.ORANGE)) < far(at_81, script.rgb(script.YELLOW))  # nearer the orange
    assert COLOUR.findall(script.gauge(81))[-1] == COLOUR.fullmatch(script.tone(81)).groups()  # the drawn end


def test_the_number_is_plain_under_70_and_takes_its_meter_s_last_colour_from_70():
    # Catches: every number coloured (the line loud at rest), or a high one in a colour its meter does not end on.
    script = load()                                                          # the module
    assert f"{script.RESET} 69%{script.RESET}" in script.segment("ctx", 69)  # plain: no colour before it
    assert f"{script.RESET} {script.tone(70)}70%{script.RESET}" in script.segment("ctx", 70)  # the meter's last
    assert script.tone(70) == script.shade(6)                                # 70% fills seven places


def test_the_four_colours_are_the_haides_palette_s_own():
    # Catches: the extra's colours drifting from the app's palette when one of them is retuned.
    script, haides = load(), BUILTIN["haides"]                               # the module; the palette
    assert script.TEAL.lower() == haides["roles"]["accent"].lower()          # the accent
    assert script.YELLOW.lower() == haides["bright_yellow"].lower()          # its bright yellow
    assert script.ORANGE.lower() == haides["roles"]["orange"].lower()        # its orange
    assert script.RED.lower() == haides["bright_red"].lower()                # its bright red


def test_the_extra_imports_only_the_standard_library_and_nothing_imports_it():
    # Catches: the extra grown into the app (an import of `ade`), or the app reaching for the extra.
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))                     # the script, read
    names = {alias.name for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
             for alias in node.names} | {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert names == {"json", "sys", "time"}                                  # the standard library, three modules
    users = [p for p in (REPO / "ade").rglob("*.py") if "extras" in p.read_text(encoding="utf-8")]  # the app
    assert users == []                                                       # nothing of `ade` names it
