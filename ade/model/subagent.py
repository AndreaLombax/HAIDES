"""A subagent's meta file and transcript lines → a strip entry, readable items, whether it works elsewhere.
Pure. The meta shape is that of `tests/fixtures/subagent-meta-after-stop.json`; the paths a subagent
edited come from `model.transcript.edited_paths` over its own lines.
"""
from __future__ import annotations

import json                                                                  # a tool call's input, as text
import posixpath                                                             # lexical path arithmetic: no disk
from dataclasses import dataclass                                            # the entry, an item
from enum import Enum                                                        # the three marks
from typing import Iterable, Mapping                                         # the meta file, parsed lines

from ade.model.paths import is_inside                                        # confinement by path arithmetic
from ade.model.settings import SUBAGENT_RUNNING_MAX_S                        # how long a running file may stay unwritten


class Mark(str, Enum):
    """The three marks of a subagent in the strip. `finished` is only ever true or absent, and true also for a
    subagent stopped with its session: the tick means ended, not succeeded."""
    DONE = "✓"                                                               # `finished` is true
    RUNNING = "◐"                                                            # no flag, the process lives, written lately
    ENDED = "ended"                                                          # otherwise


@dataclass(frozen=True)
class StripEntry:
    """One subagent in the strip under the terminal."""
    agent: str                                                               # the `agentId` of its file names
    type: str                                                                # `agentType`
    description: str                                                         # `description`
    mark: Mark                                                               # one of the three
    elsewhere: bool = False                                                  # it works in a worktree of its own


@dataclass(frozen=True)
class Item:
    """One readable piece of a subagent's transcript."""
    kind: str                                                                # `prompt`, `text`, `tool` or `result`
    text: str                                                                # what is shown
    name: str | None = None                                                  # a tool's name


_WORKTREES = ".claude/worktrees"                                             # where Claude Code puts a worktree


def _text_of(meta: Mapping[str, object], key: str) -> str:
    """A text field of the meta file, `""` when absent or of another type: the strip shows what there is."""
    value = meta.get(key) if isinstance(meta, Mapping) else None             # the meta file is an object
    return value if isinstance(value, str) else ""                           # display only


def strip_entry(agent: str, meta: Mapping[str, object], session_alive: bool, written_at: float | None = None,
                now: float | None = None) -> StripEntry:
    """The entry for one meta file, its mark by the rule above; `session_alive` is the row's `pid` being present.
    Only `finished: true` is the tick; anything else (absent, false, another type) reads as not finished. Running
    also asks that the subagent's file was written within `SUBAGENT_RUNNING_MAX_S` of `now` (without it, dozens
    read running although they had ended days ago with no flag); `written_at` and `now` are wall-clock
    seconds given by the caller (the model reads no clock), and when either is None the time is not asked (the rule
    before this task)."""
    finished = isinstance(meta, Mapping) and meta.get("finished") is True    # true or absent on 2.1.322
    fresh = written_at is None or now is None or now - written_at <= SUBAGENT_RUNNING_MAX_S  # written lately
    mark = Mark.DONE if finished else Mark.RUNNING if session_alive and fresh else Mark.ENDED  # the three marks
    return StripEntry(agent=agent, type=_text_of(meta, "agentType"), description=_text_of(meta, "description"),
                      mark=mark)                                             # `elsewhere` comes from its lines


def strip_order(entries: Iterable[tuple[StripEntry, float | None]]) -> tuple[StripEntry, ...]:
    """The strip's order: the running ones first, by agent id (a running file is written all the time:
    ordered by its time, the line would reshuffle at every poll, under the pointer); then the others, most recently
    written first (a time not known counts as the most recent), the agent id between equals."""
    pairs = list(entries)                                                    # (entry, its file's time)
    running = sorted((e for e, _ in pairs if e.mark is Mark.RUNNING), key=lambda e: e.agent)  # by id
    others = sorted(((e, t) for e, t in pairs if e.mark is not Mark.RUNNING),
                    key=lambda p: (-(p[1] if p[1] is not None else float("inf")), p[0].agent))  # newest first
    return tuple(running) + tuple(e for e, _ in others)                      # one line's order


def _result_text(content: object) -> str:
    """A tool result's content as text: a string, or the `text` of its blocks joined by line ends."""
    if isinstance(content, str):                                             # the fixture's shape
        return content                                                       # as written
    blocks = [b for b in content if isinstance(b, Mapping)] if isinstance(content, list) else []  # its blocks
    return "\n".join(str(b.get("text", "")) for b in blocks if b.get("type") == "text")  # their text, else ""


def _user_items(content: object) -> list[Item]:
    """A `user` line: its prompt text, or the results of tool calls."""
    if isinstance(content, str):                                             # the prompt the subagent was given
        return [Item("prompt", content)] if content.strip() else []          # an empty one shows nothing
    out = []                                                                 # its blocks, in order
    for block in content if isinstance(content, list) else []:               # text, results
        if not isinstance(block, Mapping):                                   # not a block
            continue                                                         # nothing to show
        if block.get("type") == "tool_result":                               # a tool's answer
            out.append(Item("result", _result_text(block.get("content"))))   # its text
        elif block.get("type") == "text" and str(block.get("text", "")).strip():  # prompt text in blocks
            out.append(Item("prompt", str(block.get("text"))))               # as written
    return out                                                               # possibly empty


def _assistant_items(content: object) -> list[Item]:
    """An `assistant` line: its text and its tool calls (a call as its input in JSON); thinking is not shown."""
    out = []                                                                 # its blocks, in order
    for block in content if isinstance(content, list) else []:               # text, tool_use, thinking
        if not isinstance(block, Mapping):                                   # not a block
            continue                                                         # nothing to show
        if block.get("type") == "text" and str(block.get("text", "")).strip():  # the model's words
            out.append(Item("text", str(block.get("text"))))                 # as written
        elif block.get("type") == "tool_use":                                # a tool call
            name = block.get("name") if isinstance(block.get("name"), str) else None  # the tool's name
            out.append(Item("tool", json.dumps(block.get("input"), ensure_ascii=False, sort_keys=True), name))
    return out                                                               # possibly empty


def items(lines: Iterable[Mapping[str, object]]) -> tuple[Item, ...]:
    """Prompts, text, tool calls and results of a subagent's transcript, in order, for its read-only view.
    Meta lines and every other line type (system, permission mode, …) are not items."""
    out: list[Item] = []                                                     # the view's items
    for line in lines:                                                       # every line read
        message = line.get("message")                                        # the turn's message
        content = message.get("content") if isinstance(message, Mapping) else None  # string or blocks
        if line.get("isMeta") is True:                                       # a meta line
            continue                                                         # not shown
        if line.get("type") == "user":                                       # a prompt or tool results
            out += _user_items(content)                                      # in order
        elif line.get("type") == "assistant":                                # the model's text and calls
            out += _assistant_items(content)                                 # in order
    return tuple(out)                                                        # read-only


def works_elsewhere(lines: Iterable[Mapping[str, object]], checkout: str) -> bool:
    """True when the `cwd` of its transcript lines lies outside the session's checkout: a subagent with
    `isolation: worktree`, which no field of its meta file names. Its edits are then not the session's.

    Claude Code places a worktree at `<checkout>/.claude/worktrees/<name>`: lexically inside, yet
    another checkout, so a `cwd` there counts as elsewhere too. Lines without a `cwd` say nothing."""
    nested = posixpath.join(checkout, _WORKTREES)                            # where a worktree of this checkout lives
    for line in lines:                                                       # every line read
        cwd = line.get("cwd")                                                # where the subagent ran
        if isinstance(cwd, str) and cwd and (not is_inside(checkout, cwd) or is_inside(nested, cwd)):
            return True                                                      # another checkout
    return False                                                             # every cwd inside, or none given
