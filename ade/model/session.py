"""One entry of `claude agents --json --all` → a row of the session list. Pure.

The raw `state`, `status` and `waitingFor` stay on the row beside the whole entry as Claude Code wrote it:
session data comes from a research preview, so nothing is thrown away and a changed shape is an error with a type.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # the row and its small records
from enum import Enum                                                        # the groups
from pathlib import PurePosixPath                                            # a folder's segments (no disk)
from typing import Mapping, Sequence                                         # read-only inputs

from ade.model.changes import Counts                                         # a row's `+n,-n`

KINDS = ("background", "interactive")                                        # the entry's `kind` [agent-view:816-827]
STATES = ("working", "blocked", "done", "failed", "stopped")                 # a background entry's `state`
STATUSES = ("busy", "waiting", "idle")                                       # `status`, while the process lives
WAITING_PERMISSION, WAITING_INPUT = "permission prompt", "input needed"      # the two `waitingFor` values with words
WORDS_APPROVAL, WORDS_QUESTION, WORDS_NEEDS_YOU = "needs approval", "asks a question", "needs you"  # the orange three
WORDS_FIRST_PROMPT, WORDS_WORKING, WORDS_YOUR_TURN = "waiting for your first prompt", "working", "your turn"
WORDS_ELSEWHERE = "open in another terminal"                                 # an interactive session
WORDS_READY = "ready"                                                        # its turn ended, nobody looked yet
WORDS_ASLEEP = "asleep · a click wakes it"                                   # a row of the app's record
ORANGE = frozenset({WORDS_APPROVAL, WORDS_QUESTION, WORDS_NEEDS_YOU})        # orange means «needs you», nothing else
_HINTS_WAITING = {WAITING_PERMISSION: "needs you: a permission prompt is waiting",  # the hover's first line
                  WAITING_INPUT: "needs you: it asks a question"}            # for the two named waits
_HINT_NEEDS_YOU = "needs you: it stopped and waits for you"                  # any other block
_HINT_SEEN = "your turn: it asked a question you have seen"                  # a question seen, nothing said since
_HINT_IDLE = "your turn: nothing is running (interrupted, or just woken)"    # `working`, a pid, `idle`
_HINT_ASLEEP = "asleep: it was open when the app or the machine stopped; ↵ or a click wakes it"  # recorded
_HINT_READY = "ready: it finished and you have not looked at it yet"         # «ready» (`model/ready_mark`)
_HINTS = {"done": "your turn: it finished", "working": WORDS_WORKING,        # the states that are not blocked
          "failed": "failed: not running", "stopped": "stopped: not running"}


class Group(str, Enum):
    """What a row is doing, a fact of the row: the dot's tone and the counter. It does not
    order the list («Rows never move»: `order_rows`)."""
    NEEDS_YOU = "needs_you"                                                  # blocked on a person
    WORKING = "working"                                                      # busy
    DONE = "done"                                                            # finished its turn: «your turn»
    ENDED = "ended"                                                          # failed or stopped
    INTERACTIVE = "interactive"                                              # open in another terminal: read-only


class EntryShapeError(ValueError):
    """An entry that no longer has the documented shape: shown raw, never hidden."""

    def __init__(self, reason: str, raw: object):
        """`reason` says what is missing or of the wrong type; `raw` is the entry as Claude Code wrote it."""
        super().__init__(reason)                                             # the message
        self.reason, self.raw = reason, raw                                  # kept for the state's `rows_problem`


class SessionNameError(LookupError):
    """A command named a session that no row, or more than one row, answers to."""

    def __init__(self, name: str, candidates: Sequence[str]):
        """`candidates` is empty for an unknown name and holds the matching row keys for an ambiguous one."""
        super().__init__(f"no single session is named {name!r}")             # the message
        self.name, self.candidates = name, tuple(candidates)                 # refused with the candidates


@dataclass(frozen=True)
class Words:
    """The words of a row's second line, and whether they are orange."""
    text: str                                                                # one of the WORDS_* above, or the raw state
    orange: bool                                                             # True for the three of ORANGE only


@dataclass(frozen=True)
class FolderCount:
    """One line of the new-session panel's table."""
    path: str                                                                # a folder sessions run in
    sessions: int                                                            # how many rows have it as `cwd`


@dataclass(frozen=True)
class Row:
    """One session as the list shows it. The first block is the entry, parsed; `raw` is the entry itself."""
    key: str                                                                 # `row_key(entry)`: stable across polls
    kind: str                                                                # `background` or `interactive`
    cwd: str                                                                 # re-read at every poll (the follow rule)
    started_at: int                                                          # `startedAt`, milliseconds
    id: str | None                                                           # a background session's short id
    session_id: str | None                                                   # `sessionId`: the conversation's id
    name: str | None                                                         # `name`, when set
    pid: int | None                                                          # present while the process lives
    state: str | None                                                        # raw `state`
    status: str | None                                                       # raw `status`
    waiting_for: str | None                                                  # raw `waitingFor`
    raw: Mapping[str, object]                                                # the entry as written
    has_prompt: bool | None = None                                           # None: not looked up or unreadable; read as True
    counts: Counts | None = None                                             # the first diff group's sums
    caller: str | None = None                                                # who started it, when an outside caller did
    layer: Mapping[str, object] | None = None                                # an optional layer's answer, as given
    seen: bool = False                                                       # its question seen, nothing said since
    first_started_at: int | None = None                                      # the start first seen for it; None:
                                                                             # `started_at`
    waiting_since: float | None = None                                       # wall-clock seconds it has needed you since
                                                                             # (`usecases/seen`); None: no wait
    recorded: bool = False                                                   # drawn from the app's record: asleep, not
                                                                             # listed (`model/record`)
    label: str | None = None                                                 # the app's own name for it
    counts_seen: bool = False                                                # `counts` equal the sums last in view on
                                                                             # its Diff tab (`usecases/diff_seen`)
    behind: str = ""                                                         # `model.behind`'s words: its process runs
                                                                             # an older Claude Code than the installed
    ready: bool = False                                                      # its turn ended while nobody looked at it
                                                                             # (`model/ready_mark`): set on the rows
                                                                             # pushed, never on a row as read


def _field(entry: Mapping[str, object], key: str, kind: type, required: bool) -> object:
    """One field of the entry: its value; None when it is absent or null and not required. A required field that
    is missing, or any field of another type, raises `EntryShapeError` with the whole entry (never a default)."""
    value = entry.get(key)                                                   # absent and null read alike
    if value is None:                                                        # not there
        if required:                                                         # a field the shape promises
            raise EntryShapeError(f"{key} is missing", entry)                # a changed shape, shown raw
        return None                                                          # an optional field left out
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):  # `True` is an int in Python
        raise EntryShapeError(f"{key} is not a {kind.__name__}: {value!r}", entry)  # a changed shape
    if kind is str and value == "" and required:                             # an empty id or cwd names nothing
        raise EntryShapeError(f"{key} is empty", entry)                      # a changed shape
    return value                                                             # as written


def _kind_of(entry: Mapping[str, object]) -> str:
    """The entry's `kind`, checked to be one of `KINDS`: it decides whether the row may be acted on."""
    if not isinstance(entry, Mapping):                                       # a list, a string, a number
        raise EntryShapeError("the entry is not an object", entry)           # nothing can be read from it
    kind = _field(entry, "kind", str, True)                                  # always present
    if kind not in KINDS:                                                    # a kind this version does not know
        raise EntryShapeError(f"kind {kind!r} is not one of {KINDS}", entry)  # never read as either
    return kind                                                              # `background` or `interactive`


def row_key(entry: Mapping[str, object]) -> str:
    """The key a row keeps across polls: a background entry's `id`; an interactive one's `sessionId`, else its
    `pid`, prefixed `sid:` or `pid:` so that it cannot collide with a short id. An entry that gives none
    of them raises `EntryShapeError`."""
    if _kind_of(entry) == "background":                                      # a background session has an id
        return _field(entry, "id", str, True)                                # the short id `claude attach` takes
    session_id = _field(entry, "sessionId", str, False)                      # an interactive one: its conversation
    if session_id:                                                           # set, and not empty
        return f"sid:{session_id}"                                           # prefixed: never a short id
    pid = _field(entry, "pid", int, False)                                   # else its process
    if pid is not None:                                                      # the process lives
        return f"pid:{pid}"                                                  # prefixed: never a short id
    raise EntryShapeError("an interactive entry with neither sessionId nor pid", entry)  # nothing to key it by


def row_from_entry(entry: Mapping[str, object]) -> Row:
    """Parse one entry (always `cwd`, `kind`, `startedAt`; the rest by kind and state). Raises
    `EntryShapeError` when a field that is always present is missing or of another type. Enrichment
    (`has_prompt`, `counts`, `caller`, `layer`) is added later by `usecases.sessions` with `dataclasses.replace`.

    A background entry always carries `id` and `state`. A `kind` or a `state` this version does not know raises
    too: both decide what the row shows and allows, so neither is ever read as a default. `status` and
    `waitingFor` are kept as written whatever their value (an unknown `waitingFor` reads «needs you»)."""
    key, kind = row_key(entry), _kind_of(entry)                              # both check the entry's shape
    state = _field(entry, "state", str, kind == "background")                # required of a background entry
    if state is not None and state not in STATES:                            # a state this version does not know
        raise EntryShapeError(f"state {state!r} is not one of {STATES}", entry)  # never grouped by a guess
    return Row(key=key, kind=kind,                                           # the key and the kind, checked above
               cwd=_field(entry, "cwd", str, True),                          # always present
               started_at=_field(entry, "startedAt", int, True),             # always present, milliseconds
               id=_field(entry, "id", str, False),                           # background only
               session_id=_field(entry, "sessionId", str, False),            # when set
               name=_field(entry, "name", str, False),                       # when set
               pid=_field(entry, "pid", int, False),                         # while the process lives
               state=state,                                                  # raw
               status=_field(entry, "status", str, False),                   # raw
               waiting_for=_field(entry, "waitingFor", str, False),          # raw
               raw=dict(entry))                                              # the entry as written


def _first_prompt_wait(row: Row) -> bool:
    """A session with no prompt yet: blocked, nothing named in `waitingFor`, and a transcript that was
    read and holds no prompt. `has_prompt` None (not read, unreadable) reads as a prompt given."""
    return row.state == "blocked" and row.waiting_for is None and row.has_prompt is False  # all three


def answer_awaited(row: Row) -> bool:
    """A question at the end of a turn: a background row blocked with nothing named in `waitingFor`
    that has had a prompt (`has_prompt` None reads as one). The one block a look can calm: a pending dialog
    (`waitingFor` set) stops the agent in the middle of its work, and the first-prompt wait is calm already."""
    return row.kind == "background" and row.state == "blocked" and row.waiting_for is None \
        and row.has_prompt is not False                                      # all four


def _seen(row: Row) -> bool:
    """A question the person has seen with nothing said since (`Row.seen`, given by `usecases/seen`)."""
    return row.seen and answer_awaited(row)                                  # only such a block is ever seen


def _idle_at_prompt(row: Row) -> bool:
    """A background row Claude Code lists `working` while nothing runs (measured on 2026-11-20: a session
    interrupted with Esc, or just woken, reads `state: working, status: idle` with a `pid`, the pair unchanged for
    30 s). Exactly that pair: `working` with `busy`, `waiting`, no `status`, or no `pid` still reads «working»."""
    return row.kind == "background" and row.state == "working" and row.pid is not None \
        and row.status == "idle"                                             # all four


def _background_state(row: Row) -> str:
    """The state of a background row, checked: a hand-built row with none, or an unknown one, is refused."""
    if row.state not in STATES:                                              # `row_from_entry` never builds one
        raise EntryShapeError(f"state {row.state!r} is not one of {STATES}", row.raw)  # never a default
    return row.state                                                         # one of STATES


_GROUPS = {"working": Group.WORKING, "done": Group.DONE, "failed": Group.ENDED, "stopped": Group.ENDED}  # not blocked


def group_of(row: Row) -> Group:
    """The row's group: needs you (blocked, except the first-prompt wait and a question seen, both with done),
    working, done, failed or stopped, interactive. A seen question is in done at once (rows never move,
    so nothing waits for the selection to leave it). A row listed `working` while nothing runs
    (`_idle_at_prompt`) is in done. A row of the app's record (`recorded`) is ended: it is not running."""
    if row.recorded:                                                         # drawn from the record, asleep
        return Group.ENDED                                                   # never needs you, never works
    if row.kind == "interactive":                                            # open in another terminal
        return Group.INTERACTIVE                                             # whatever its state says
    state = _background_state(row)                                           # one of STATES
    if state == "blocked":                                                   # waiting on someone
        calm = _first_prompt_wait(row) or _seen(row)                         # no prompt yet; a question seen
        return Group.DONE if calm else Group.NEEDS_YOU                       # the person's turn, or needs you
    if _idle_at_prompt(row):                                                 # interrupted, or just woken
        return Group.DONE                                                    # the person's turn
    return _GROUPS[state]                                                    # working, done, ended


_WORDS = {"working": WORDS_WORKING, "done": WORDS_YOUR_TURN, "failed": "failed", "stopped": "stopped"}  # not blocked


def state_words(row: Row) -> Words:
    """The words for the row's state, with orange for «needs approval», «asks a question» and «needs you»
    only. A blocked row with no `waitingFor` and `has_prompt` False reads «waiting for your first prompt»; a
    question the person has seen reads «your turn», not orange, and so does
    a row listed `working` while nothing runs (`_idle_at_prompt`). A row of the app's record reads `WORDS_ASLEEP`, never
    orange. A row stamped `ready` (`model/ready_mark`) whose words would be «your turn» reads `WORDS_READY`, never
    orange; any other words outrank the stamp (orange first)."""
    words = _read_words(row)                                                 # as the list says it
    return Words(WORDS_READY, False) if row.ready and words.text == WORDS_YOUR_TURN else words  # ready, or as read


def _read_words(row: Row) -> Words:
    """`state_words` of the row as read, whatever its stamp."""
    if row.recorded:                                                         # drawn from the record, asleep
        return Words(WORDS_ASLEEP, False)                                    # a click wakes it; never orange
    if row.kind == "interactive":                                            # read-only here
        return Words(WORDS_ELSEWHERE, False)                                 # never orange
    state = _background_state(row)                                           # one of STATES
    if _idle_at_prompt(row):                                                 # interrupted, or just woken
        return Words(WORDS_YOUR_TURN, False)                                 # never orange
    if state != "blocked":                                                   # working, done, failed, stopped
        return Words(_WORDS[state], False)                                   # never orange
    if row.waiting_for == WAITING_PERMISSION:                                # a permission prompt
        return Words(WORDS_APPROVAL, True)                                   # orange
    if row.waiting_for == WAITING_INPUT:                                     # a question
        return Words(WORDS_QUESTION, True)                                   # orange
    if _first_prompt_wait(row):                                              # a session with no prompt yet
        return Words(WORDS_FIRST_PROMPT, False)                              # calm, without orange
    if _seen(row):                                                           # its question seen, nothing said since
        return Words(WORDS_YOUR_TURN, False)                                 # calm: not counted in «n need you»
    return Words(WORDS_NEEDS_YOU, True)                                      # any other blocked entry: orange


def tone_of(row: Row) -> str:
    """The dot's tone, one of four classes of the sheets: `orange` exactly when the words are orange, `alive` exactly
    when the row is in `Group.WORKING` (the accent, breathing: `accent.css`), `ready` exactly when the words are
    `WORDS_READY` (its own green, lit and still: style.css), `dim` for everything else (the person's turn, a row that
    is not running, an interactive row, whose dot stays hollow)."""
    words = state_words(row)                                                 # the second line's
    if words.orange:                                                         # needs you
        return "orange"                                                      # its words are orange too
    if words.text == WORDS_READY:                                            # finished, nobody looked yet
        return "ready"                                                       # its own green
    return "alive" if group_of(row) is Group.WORKING else "dim"              # working; anything else


def hint_of(row: Row) -> str:
    """The first line of the row's hover, in words (the person: «need explanation or hovering»): what the
    words and the dot mean, one line for each case of `state_words`, `needs you:` or `your turn:` first where the two
    groups meet. A row of the app's record says that it is asleep and how it wakes; a row that reads `WORDS_READY`
    says that it finished and was not looked at yet."""
    if state_words(row).text == WORDS_READY:                                 # stamped and at its turn
        return _HINT_READY                                                   # what the green dot means
    if row.recorded:                                                         # drawn from the record, asleep
        return _HINT_ASLEEP                                                  # why it is there, how it wakes
    if row.kind == "interactive":                                            # read-only here
        return WORDS_ELSEWHERE                                               # open in another terminal
    state = _background_state(row)                                           # one of STATES
    if _idle_at_prompt(row):                                                 # interrupted, or just woken
        return _HINT_IDLE                                                    # nothing is running
    if state != "blocked":                                                   # working, done, failed, stopped
        return _HINTS[state]                                                 # one line each
    if row.waiting_for in _HINTS_WAITING:                                    # a permission prompt, or a question
        return _HINTS_WAITING[row.waiting_for]                               # needs you
    if _first_prompt_wait(row):                                              # a session with no prompt yet
        return WORDS_FIRST_PROMPT                                            # as its words
    return _HINT_SEEN if _seen(row) else _HINT_NEEDS_YOU                     # seen; any other block


def order_rows(rows: Sequence[Row]) -> tuple[Row, ...]:
    """The rows by the start first seen for each (`first_started_at`, None reading `started_at`), newest first, the
    key as tie-break, whatever the kind and the state («Rows never move»): a new
    session comes on top and nothing else moves a row, a restart or a wake included."""
    return tuple(sorted(rows, key=lambda r: (-_first_start(r), r.key)))     # newest first, then by key


def _first_start(row: Row) -> int:
    """The start a row is ordered by: the first one seen for it, else the one listed."""
    return row.started_at if row.first_started_at is None else row.first_started_at  # milliseconds


def waited_words(seconds: float) -> str:
    """How long a row has waited, in words, rounded down: nothing under a minute (or
    for a wait the wall clock places in the future), then `3m` … `59m`, `1h` … `23h` (an hour at 60 minutes), `1d` …
    (a day at 24 hours)."""
    minutes = int(seconds // 60) if seconds >= 60 else 0                     # whole minutes, rounded down
    if minutes < 1:                                                          # under a minute, or set back
        return ""                                                            # nothing said
    if minutes < 60:                                                         # under an hour
        return f"{minutes}m"                                                 # `3m`
    hours = minutes // 60                                                    # whole hours
    return f"{hours}h" if hours < 24 else f"{hours // 24}d"                  # `2h`, or whole days


def next_waiting(rows: Sequence[Row], selected: str | None) -> str | None:
    """The row `w` goes to: the orange rows in the order of their wait, longest first,
    equal instants in the list's order (`rows` as given) and a row with no instant last; the one after `selected` in
    that order, the first when `selected` is not one of them, round after the last. None with no orange row, or with
    the only one already selected."""
    waiting = [row for row in rows if state_words(row).orange]               # who needs you, in the list's order
    order = sorted(range(len(waiting)), key=lambda i: (waiting[i].waiting_since is None,  # no instant last
                                                       waiting[i].waiting_since or 0.0, i))  # longest, then the list
    keys = [waiting[i].key for i in order]                                   # by the wait
    if selected not in keys:                                                 # none selected, or a calm row
        return keys[0] if keys else None                                     # the longest wait, or nowhere
    after = keys[(keys.index(selected) + 1) % len(keys)]                     # the next, round after the last
    return None if after == selected else after                              # the only one: nothing changes


def followed_key(rows: Sequence[Row], selected: str | None) -> str | None:
    """Where the selection follows its conversation: when `selected` is an interactive row's key
    `sid:<S>`, no row of `rows` has it any more, and exactly one background row has `session_id` S (`/bg` typed in
    the other terminal, or a bring), that row's key; else None (two candidates are never guessed between)."""
    if not selected or not selected.startswith("sid:") or any(r.key == selected for r in rows):  # not one, or listed
        return None                                                          # nothing to follow
    same = [r.key for r in rows if r.kind == "background" and r.session_id == selected[4:]]  # its conversation here
    return same[0] if len(same) == 1 else None                               # the one row, or none


def followed_conversation(rows: Sequence[Row], selected: str | None, drawn: Mapping[str, str]) -> str | None:
    """Where the selection follows a drawn row's conversation: when
    `selected` is a key of `drawn` (a drawn row's key → its conversation), no row of `rows` holds it, and exactly one
    row of `rows`, of either kind, has that conversation (woken under another short id, or open in a plain
    terminal), that row's key; else None (two candidates are never guessed between)."""
    conversation = drawn.get(selected) if selected else None                 # a drawn row's conversation
    if conversation is None or any(r.key == selected for r in rows):        # not one, or its key listed
        return None                                                          # nothing to follow
    same = [r.key for r in rows if r.session_id == conversation]             # its conversation, either kind
    return same[0] if len(same) == 1 else None                               # the one row, or none


NOBODY_WAITS, NOBODY_ELSE_WAITS = "no session needs you", "no other session needs you"  # `w`'s two refusals


def nobody_waits(rows: Sequence[Row], selected: str | None) -> str:
    """Why `w` has nowhere to go, asked when `next_waiting` gives None: `NOBODY_ELSE_WAITS` when the selected row
    is orange (it is then the only one), else
    `NOBODY_WAITS` (no row is orange). The words of `next-waiting`'s refusal."""
    mine = any(row.key == selected and state_words(row).orange for row in rows)  # the selected row waits
    return NOBODY_ELSE_WAITS if mine else NOBODY_WAITS                        # which of the two


def actions_for(row: Row) -> tuple[str, ...]:
    """The command names that apply to the row (the key menu shows the keys that apply): none of `stop`,
    `restart`, `delete` or a terminal for an interactive row; `stop` only while `pid` is present.

    An interactive row is only selected (its diff and tree are shown). A background row adds its terminal
    (`keys`, `logs`), `stop` while its process lives, `restart` and `delete`. A row of the app's record is only
    selected: its open is the wake, a person's. Every row that names a conversation (all but a `pid:`
    row) is also hidden and renamed, whatever its kind."""
    named = ("hide", "rename") if row.session_id else ()                     # recorded: the app's own
    if row.kind == "interactive" or row.recorded:                            # read-only, or asleep: no terminal yet
        return ("select", *named)                                            # its diff and tree are still shown
    names = ["select", "keys", "logs"]                                       # selected, typed into, its output read
    if row.pid is not None:                                                  # the process lives
        names.append("stop")                                                 # only then can it be stopped
    return tuple(names + ["restart", "delete", *named])                      # running or not


def folder_counts(rows: Sequence[Row], first: str | None = None) -> tuple[FolderCount, ...]:
    """The new-session panel's table: each folder with its number of open sessions, `first` (the selected
    session's folder) on top even when it has none. Every listed row counts, a row of the app's record never (it
    is not open); the other folders follow by number of sessions, most first, then by path."""
    counts: dict[str, int] = {}                                              # folder → rows in it
    for row in (r for r in rows if not r.recorded):                          # every listed session, none asleep
        counts[row.cwd] = counts.get(row.cwd, 0) + 1                         # counted in its folder
    head = [FolderCount(first, counts.get(first, 0))] if first else []       # the pre-chosen folder on top
    rest = sorted((p for p in counts if p != first), key=lambda p: (-counts[p], p))  # the others
    return tuple(head + [FolderCount(p, counts[p]) for p in rest])           # one line each


def shown_path(path: str, homes: Sequence[str]) -> str:
    """A folder as the person reads it (`~/code/billing`): `~` when `path` is one of `homes`,
    `~/rest` when it lies under one, else `path` unchanged. Compared segment by segment, so `/home/annabel` is not
    under `/home/anna`; a trailing slash names the same folder. `homes` holds the home as the environment gives it
    and the same home resolved on disk (on this machine `/home` is a link to `/var/home`, and a session's folder can
    be written either way); a home that is the root, empty or relative is no home. Lexical: nothing is resolved."""
    parts = PurePosixPath(path).parts                                        # `/a/b/` → ('/', 'a', 'b')
    for home in homes:                                                       # as given, then resolved
        base = PurePosixPath(home).parts                                     # the home's segments
        if len(base) < 2 or base[0] != "/":                                  # the root, empty or relative
            continue                                                         # would make every folder `~`
        if parts[:len(base)] == base:                                        # the home itself, or under it
            return "/".join(("~", *parts[len(base):]))                       # `~` or `~/rest`
    return path                                                              # outside every home: as written


def find_row(rows: Sequence[Row], name: str) -> Row:
    """The row a command names: by `id`, a unique prefix of it, or the exact `name`. Raises
    `SessionNameError` with the candidates when none or several answer.

    The row's own key also names it exactly (`sid:…`, `pid:…`: the only name of an interactive row with none).
    Exact matches (key, id, name) are tried first, then prefixes of an id; an empty string names nobody."""
    if not name:                                                             # an empty prefix would match every row
        raise SessionNameError(name, ())                                     # names nobody
    exact = [r for r in rows if name in (r.key, r.id, r.name)]               # the key, the id or the name, exactly
    if not exact:                                                            # then a prefix of an id
        exact = [r for r in rows if r.id is not None and r.id.startswith(name)]  # background rows only
    if len(exact) != 1:                                                      # none, or ambiguous
        raise SessionNameError(name, [r.key for r in exact])                 # refused with the candidates
    return exact[0]                                                          # the one row
