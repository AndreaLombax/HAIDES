"""The pane's cards: what the Session tab says where the pane shows no
terminal. Pure: the kinds, their words and whether a click on the card opens the
selected session (`select … open`). The page draws a card as pushed and holds no rule of its own.

A card stands where no pty is shown: nothing selected, an interactive row (it lives in another terminal), a
background row with no process that was passed over, an attach waiting for its rest or its fresh read, a list that
could not be read, a selection that is not listed, an attach that could not start, a launch that could not start.
A pty that is shown (running, or ended with its output on screen) has no card: its note says what is beside it. An
attach's pty just opened keeps `attaching` over it until its first bytes, or `LOADER_MAX_S` (`after_attach`).

A session of another terminal brought here: the card `elsewhere` of a row that has a `sessionId` carries
the control `bring it here` (`elsewhere`), pressed twice; a row keyed by its pid cannot be resumed by id and has none.
A bring shows `bringing`, and a bring that failed `not_brought` with its case's words and what still works: the
control again, or a click that tries again (`not_ended`, `not_continued`, `copied`, `unknown_ended`,
`unknown_continued`, `still_there`). The armed words say that an answer being written is lost whatever the session is
doing: it was measured, and the card is built once when the pane is given the row, so it cannot follow `busy`.

A session that was open when the app or the machine stopped is drawn from the app's record with the card
`asleep`; a click or ↵ wakes it by its conversation's id: `waking` while it runs, and a wake that failed `not_woken`
with its case's words, in the voice of a bring's but of no other terminal (`wake_failed`, `wake_unknown`,
`wake_copied`, `listed_now`). A wake or a bring of a conversation that has no transcript runs nothing and says so
(`never_sent`).

Claude Code absent, too old or not logged in is a card of its verdict's own kind while nothing is selected
(`verdict_card`): its title and lines are the verdict's (`model.supported`), the last line the command to run.
"""
from __future__ import annotations

from ade.model.state import CardState, ControlState, TrustOffer              # the pushed shapes
from ade.model.trust import OFFER                                            # the trust act's words
from ade.model.supported import Verdict                                      # Claude Code's verdict

NONE, ELSEWHERE, ASLEEP, ATTACHING = "none", "elsewhere", "asleep", "attaching"  # the kinds, by name
UNREAD, NOT_LISTED, NOT_READ = "unread", "not_listed", "not_read"            # (cont.)
FAILED, NOT_STARTED = "failed", "not_started"                                # (cont.)
BRINGING, NOT_BROUGHT = "bringing", "not_brought"                            # a bring
WAKING, NOT_WOKEN = "waking", "not_woken"                                    # a wake
NOT_TRUSTED = "not_trusted"                                                  # a bring's or a wake's resume, its folder
_WORDS: dict[str, tuple[str, tuple[str, ...], bool]] = {                     # kind → (title, lines, opens)
    NONE: ("No session selected", (), False),
    ELSEWHERE: ("Open in another terminal", (
        "This session was started with claude in a terminal, and Claude Code lets another window attach only to "
        "background sessions.",
        "Type /bg in that terminal and it moves here. Until then its files, diff and artifacts are shown here."), False),
    ASLEEP: ("Asleep", ("↵ or a click wakes it. Its conversation is kept; a process starts again.",), True),
    ATTACHING: ("Attaching…", (), False),
    UNREAD: ("Not attached", ("the list could not be read, so it was not attached",), True),
    NOT_LISTED: ("{key}, left selected, is not listed now", (), False),
    NOT_READ: ("{key}, left selected: the list could not be read yet, so it is not attached", (), False),
    FAILED: ("Could not attach", ("the session's folder is gone, or claude cannot run there",), True),
    NOT_STARTED: ("Not started", ("{reason}",), False),
    BRINGING: ("Bringing it here…", (), False),                              # the spinner of `attaching`
    WAKING: ("Waking it…", (), False),                                       # the same spinner
}
BRING = ControlState(words="bring it here",                                  # the control of `elsewhere`
                     armed="again to end it there and continue it here · an answer it is still writing is lost · esc")
NOT_BROUGHT_TITLE = "Not brought here"                                       # every end of a bring that failed
NOT_ENDED, NOTHING_CHANGED = "It did not end there.", "Nothing was changed."  # the hang-up did not end it
NOT_CONTINUED = "It ended there and could not be continued here."            # the resume did not list it
TRY_AGAIN = "↵ or a click tries again."                                      # what still works then
COPIED = "Claude Code started a copy: the session is still open in the other terminal."  # another conversation
UNKNOWN_ENDED = "Not known whether it ended there: the list could not be read."  # step 2 read nothing
UNKNOWN_CONTINUED = "It ended there; not known whether it continues here: the list could not be read."  # step 3 or 4
STILL_THERE = "It is listed in the other terminal: nothing was run."         # a retry finds it open there again
NOT_WOKEN_TITLE = "Not woken"                                                # every end of a wake that failed
WAKE_FAILED = "It could not be woken."                                       # the resume did not list it
WAKE_UNKNOWN = "Not known whether it was woken: the list could not be read."  # step 3 or 4 read nothing
WAKE_COPIED = "Claude Code started a copy: another conversation in this folder; this one was not woken."
LISTED_NOW = "Its row is listed again: nothing was run."                     # its key listed meanwhile
NEVER_SENT = "Nothing was ever sent in this session, so there is nothing to continue."  # no transcript: no resume
FORGET_IT = "It can be forgotten from the list: hide it, then forget it in the history."  # what still works then


def card(kind: str, key: str | None = None, reason: str | None = None) -> CardState:
    """The card of `kind`, its words filled: `key` names the selection that is not listed (`not_listed`,
    `not_read`), `reason` says why a launch could not start (`not_started`), as the launch raised it. An unknown kind
    raises `ValueError`: a pane never draws a card with no words. No card of the table carries a control."""
    if kind not in _WORDS:                                                   # a kind of no table
        raise ValueError(f"not a kind of card: {kind!r}")                    # refused: the build's mistake
    title, lines, opens = _WORDS[kind]                                       # the kind's own words
    fill = {"key": key or "", "reason": reason or ""}                        # what a card may take
    return CardState(kind=kind, title=title.format(**fill), lines=[line.format(**fill) for line in lines],
                     opens=opens, control=None)                              # plain JSON


def verdict_card(said: Verdict) -> CardState:
    """The card of Claude Code's verdict: its own kind, its title and lines as `model.supported` words them
    (the last line the command to run); a click opens nothing, no control. Shown only while nothing is selected."""
    return CardState(kind=said.kind, title=said.title, lines=list(said.lines), opens=False, control=None)  # plain JSON


def elsewhere(session_id: str | None) -> CardState:
    """The card of an interactive row: `elsewhere`, with the control `bring it here` when the row has a
    `sessionId` (a conversation `claude --resume` can take), and none for a row keyed by its pid."""
    return CardState(**{**card(ELSEWHERE), "control": ControlState(**BRING) if session_id else None})


def _brought(lines: list[str], opens: bool, again: bool) -> CardState:
    """A card `not_brought`: its lines; `opens` when ↵ or a click tries again; `again` when it carries the control."""
    return CardState(kind=NOT_BROUGHT, title=NOT_BROUGHT_TITLE, lines=lines, opens=opens,
                     control=ControlState(**BRING) if again else None)       # plain JSON


def not_ended(said: str | None = None, nothing_sent: bool = False) -> CardState:
    """It did not end there (still listed at the bound, or the hang-up raised: then with the system's or the
    adapter's words, and nothing was sent): the row is still listed and selected; the control again."""
    return _brought([NOT_ENDED, *([said] if said else []), *([NOTHING_CHANGED] if nothing_sent else [])], False, True)


def not_continued(said: str | None) -> CardState:
    """It ended there and could not be continued here: Claude Code's own words when it printed any, then what still
    works (the conversation is kept: ↵ or a click tries again)."""
    return _brought([NOT_CONTINUED, *([said] if said else []), TRY_AGAIN], True, False)


def copied() -> CardState:
    """Claude Code started a copy (a new background row of another conversation in that folder): it stays listed as
    any other; the app deletes nothing."""
    return _brought([COPIED], False, False)


def unknown_ended(said: str | None) -> CardState:
    """No read of the list could be read after the hang-up: not known whether it ended (the read's message); ↵ or a
    click tries again, which reads first and runs nothing while it is listed there."""
    return _brought([UNKNOWN_ENDED, *([said] if said else []), TRY_AGAIN], True, False)


def unknown_continued(said: str | None) -> CardState:
    """No read of the list could be read before or after the resume: not known whether it continues here (the read's
    message); ↵ or a click tries again, which runs nothing when it is listed here already."""
    return _brought([UNKNOWN_CONTINUED, *([said] if said else []), TRY_AGAIN], True, False)


def still_there() -> CardState:
    """A retry found the interactive row listed again: nothing was run; the control again."""
    return _brought([STILL_THERE], False, True)


def _woken(lines: list[str], opens: bool) -> CardState:
    """A card `not_woken`: its lines; `opens` when ↵ or a click tries again. No control."""
    return CardState(kind=NOT_WOKEN, title=NOT_WOKEN_TITLE, lines=lines, opens=opens, control=None)  # plain JSON


def not_trusted(wake: bool, said: str | None, offer: TrustOffer) -> CardState:
    """A bring's or a wake's resume refused for its folder (`model.trust.untrusted`): the case's first line, Claude
    Code's own words, and the control «trust this folder and open it», one press (`trust`). No click opens it."""
    title, first = (NOT_WOKEN_TITLE, WAKE_FAILED) if wake else (NOT_BROUGHT_TITLE, NOT_CONTINUED)  # the case's voice
    return CardState(kind=NOT_TRUSTED, title=title, lines=[first, *([said] if said else [])], opens=False,
                     control=ControlState(words=OFFER, armed=OFFER, trust=offer))  # plain JSON


def wake_failed(said: str | None) -> CardState:
    """The resume did not list it: Claude Code's own words when it printed any, then ↵ or a click tries again."""
    return _woken([WAKE_FAILED, *([said] if said else []), TRY_AGAIN], True)


def wake_unknown(said: str | None) -> CardState:
    """No read of the list could be read before or after the resume: not known whether it was woken (the read's
    message); ↵ or a click tries again, which runs nothing when its conversation is listed by then."""
    return _woken([WAKE_UNKNOWN, *([said] if said else []), TRY_AGAIN], True)


def wake_copied() -> CardState:
    """Claude Code started a copy (a new background row of another conversation in that folder): it stays listed as
    any other; the app deletes nothing."""
    return _woken([WAKE_COPIED], False)


def listed_now() -> CardState:
    """Its key is listed again meanwhile (another conversation under its short id): nothing was run."""
    return _woken([LISTED_NOW], False)


def never_sent(wake: bool) -> CardState:
    """Nothing was ever sent in the session (its conversation has no transcript: Claude Code writes one at the first
    message, and a resume of one with none fails later in its daemon): no resume line was run, there is nothing to
    continue, and it can be forgotten from the list. A wake's card (`not_woken`) or a bring's (`not_brought`); a click
    opens nothing (a try again would find the same), no control."""
    lines = [NEVER_SENT, FORGET_IT]                                          # the same words for both
    return _woken(lines, False) if wake else _brought(lines, False, False)   # in its own voice


LOADER_MAX_S = 3.0                                                           # an attach silent this long: the widget anyway


def after_attach(card: CardState | None, bytes_given: bool, waited_s: float) -> CardState | None:
    """The pane's card while an attach's pty is open:
    `attaching` stays until the pty's first bytes were given to the pages (`bytes_given`), or until `LOADER_MAX_S`
    passed with none (`waited_s`); then no card, and the widget is shown. Any other card, and none, is kept as it is
    (an attach that ended says so in its note, with no card)."""
    if card is None or card["kind"] != ATTACHING:                            # not the loader
        return card                                                          # as it is
    return None if bytes_given or waited_s >= LOADER_MAX_S else card         # gone, or still loading
