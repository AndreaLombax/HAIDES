#!/usr/bin/env python3
"""An optional extra of HAIDES: a status line for Claude Code in the app's look. One line: the model, then three
meters, the context, the 5-hour usage window and the week, each with its percentage and one dim note (the tokens in
the context; the time until the window resets).

- A meter is ten places: a band a third of the row high for each tenth used (U+1FB0B, which the terminal draws
  itself; where a terminal lacks it, set `USED` to the thinner `━`), a dot (`·`) for each tenth left, so the used part
  is seen by its weight as well as by its colour.
- Each place has its own colour, the same in every meter: from the `haides` palette's teal at the first place,
  through its yellow and its orange, to its red at the last one, so a meter's end says how far it went (a low one
  ends in teal, one at 80% in orange, a full one in red).
- The number is plain text, and takes the colour its meter ends on from 70%.
- The four colours are the `haides` palette's own (`ade/model/palette.py`), written here as 24-bit colours (a
  terminal without them shows others); the dots are the terminal's bright black, labels and notes are dim; nothing
  is bold. They are the dark palette's: on a light ground the teal reads weak.

To turn it on, add this block to Claude Code's settings (the user's settings file, or a project's
`.claude/settings.json`), with `<path>` the folder this repository is in:

    "statusLine": {"type": "command", "command": "python3 <path>/extras/statusline.py", "refreshInterval": 60}

Claude Code pipes one JSON object on stdin at every update (https://code.claude.com/docs/en/statusline) and shows the
one line printed; the refresh draws it again every minute, since the two countdowns move with the clock. Standard
library only, no network, nothing written. A payload that cannot be read or drawn prints an empty line, never a
traceback. Not part of the app: it imports nothing of `ade`, nothing of `ade` imports it, and no build ships it.
"""
import json                                                                  # the payload
import sys                                                                   # stdin
import time                                                                  # the countdowns

RESET, DIM, REST = "\033[0m", "\033[2m", "\033[90m"                          # plain; dim words; bright black dots
TEAL, YELLOW = "#10b8b8", "#e6c560"                                          # `haides`: its accent, its bright yellow
ORANGE, RED = "#ff8f3f", "#f2606f"                                           # its orange, its bright red
STOPS = ((0.0, TEAL), (0.55, YELLOW), (0.8, ORANGE), (1.0, RED))               # where in a meter each stands
PLACES, USED, LEFT = 10, "\U0001FB0B", "·"                                   # the width; a tenth used; a tenth left
WARN = 70                                                                    # the number is coloured from here


def rgb(colour: str) -> "list[int]":
    """A `#rrggbb` colour as its three numbers."""
    return [int(colour[at:at + 2], 16) for at in (1, 3, 5)]                  # red, green, blue


def shade(place: int) -> str:
    """The colour of one place, as its escape code: the stops' colours, mixed by where the place stands."""
    at = place / (PLACES - 1)                                                # 0 at the first place, 1 at the last
    for (start, low), (end, high) in zip(STOPS, STOPS[1:]):                  # each stretch between two stops
        if at <= end:                                                        # the place stands in this one
            share = (at - start) / (end - start)                             # how far along the stretch
            mixed = [round(a + (b - a) * share) for a, b in zip(rgb(low), rgb(high))]  # the two colours, mixed
            red, green, blue = mixed                                         # its three numbers
            return f"\033[38;2;{red};{green};{blue}m"                        # a 24-bit foreground
    return ""                                                                # past the last stop: no place stands there


def reached(pct: float) -> int:
    """How many of the meter's places a percentage fills: the nearest whole one, none to all."""
    return int(round(min(max(pct, 0), 100) / 100 * PLACES))                  # 0 to 10


def tone(pct: float) -> str:
    """The colour a level ends on: its last reached place's; none while it reaches no place."""
    marks = reached(pct)                                                     # the places it fills
    return shade(marks - 1) if marks else ""                                 # the last one's colour


def gauge(pct: "float | None") -> str:
    """The meter: each reached place a band in its own colour, the rest as faint dots."""
    level = 0.0 if pct is None else pct                                      # nothing used while there is no figure
    marks = reached(level)                                                   # the places it fills
    used = "".join(f"{shade(place)}{USED}" for place in range(marks))        # the line, place by place
    return f"{used}{RESET}{REST}{LEFT * (PLACES - marks)}{RESET}"            # then the dots left


def until(resets_at: "float | None") -> str:
    """The time until a reset given in epoch seconds: `5d22h`, `2h14m`, `47m`, `now`; empty when unknown."""
    if not resets_at:                                                        # not in the payload
        return ""                                                            # nothing said
    left = int(resets_at - time.time())                                      # seconds from now
    if left <= 0:                                                            # the window has turned
        return "now"                                                         # said so
    days, rest = divmod(left, 86400)                                         # whole days
    hours, rest = divmod(rest, 3600)                                         # whole hours
    if days:                                                                 # the week's window
        return f"{days}d{hours}h"                                            # days and hours
    return f"{hours}h{rest // 60:02d}m" if hours else f"{rest // 60}m"       # hours and minutes, or minutes


def tokens(count: "float | None") -> str:
    """A token count in short: `512`, `5.6k`, `57k`, `1.05M`; empty for none."""
    if not count:                                                            # none, or zero
        return ""                                                            # nothing said
    if count < 1000:                                                         # under a thousand
        return str(int(count))                                               # as it is
    if count < 10_000:                                                       # one decimal under ten thousand
        return f"{count / 1000:.1f}k"                                        # 5.6k
    return f"{round(count / 1000)}k" if count < 1_000_000 else f"{count / 1_000_000:.2f}M"  # 57k, or 1.05M


def segment(label: str, pct: "float | None", note: str = "") -> str:
    """One meter with its dim label, its number (in the colour its meter ends on from `WARN`) and its dim note."""
    number = "--" if pct is None else f"{pct:.0f}%"                          # the figure, or none yet
    lit = tone(pct) if pct is not None and pct >= WARN else ""               # the number follows a high meter only
    tail = f" {DIM}{note}{RESET}" if note else ""                            # the note, when there is one
    return f"{DIM}{label}{RESET} {gauge(pct)} {lit}{number}{RESET}{tail}"    # label, meter, number, note


def line(data: dict) -> str:
    """The one line for a payload; anything it cannot read in it raises, and `main` prints an empty line."""
    window = data.get("context_window") or {}                                # the context's figures
    limits = data.get("rate_limits") or {}                                   # the two usage windows
    five, week = limits.get("five_hour") or {}, limits.get("seven_day") or {}  # each, or empty
    name = (data.get("model") or {}).get("display_name") or "?"              # the model, or a mark for none
    parts = [name,                                                           # the model, plain
             segment("ctx", window.get("used_percentage"), tokens(window.get("total_input_tokens"))),  # context
             segment("5h", five.get("used_percentage"), until(five.get("resets_at"))),  # the 5-hour window
             segment("wk", week.get("used_percentage"), until(week.get("resets_at")))]  # the week
    return f"  {DIM}·{RESET}  ".join(parts)                                  # one line, dim dots between


def main() -> None:
    """Read the payload and print the one line; a payload that cannot be read or drawn prints an empty line."""
    try:                                                                     # nothing here may stop the drawing
        print(line(json.load(sys.stdin)))                                    # what Claude Code sent, drawn
    except Exception:                                                        # empty, broken, or of another shape
        print("")                                                            # an empty line, never a traceback


if __name__ == "__main__":
    main()                                                                   # run as the status line's command
