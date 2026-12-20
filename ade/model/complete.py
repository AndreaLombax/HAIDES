"""The «another folder» field of the new-session panel as a shell's line (completed as the person's shell does, the
most used path first, in the person's words: «an
auto completion of the most used path, just like we do in our zsh terminal»). Everything the field decides is decided
here, with nothing read: the matches and their order, what the dim line says, what is drawn grey, what →, Tab and
Enter write, whether Tab opens the list. `usecases.folders` reads what this asks for (`to_list`) and hands it back.

- An empty field (spaces only too: the text is trimmed first): the dim line empty, nothing grey, Enter starts nothing,
  Tab lists the used folders (`model.used`) in their one order.
- A bare text (no `/`, no `~` mark in front) is matched against the used folders as the list writes them (`~/…`,
  never the home's own segments) by a part of a name, any case, «how well» first (a last segment that starts with it,
  then one that holds it, then an earlier segment that holds it), then their order; with none matching, it is read
  as a path under the home. A bare text is never a folder's whole path: it is completed first.
- A path (`/…`, `~` or `~/…`; any other text with a `/` inside is read under the home, `~/` written before it): the
  entries of the directory at hand that continue its last segment (`matching`). It is a folder's whole path when that
  directory lists its last segment (or it ends in `/` and the directory was read), or when it is a used folder.
- The dim line says the folder the next Enter leads to, in the form the field would hold (`~/…` for a bare text or
  one typed under `~`, absolute for one typed absolute), never with a last `/` (the root aside): the whole path, else
  the best match, else why the directory cannot be read, else `no folder matches`. Grey is the rest of the best match
  when it continues the text letter for letter. → , End and Enter write the best match; only Tab writes a last `/`.

Hidden folders are offered only once the typed name begins with a dot. Only directories are ever listed.
"""
from __future__ import annotations

import posixpath                                                             # lexical path arithmetic: no disk
from dataclasses import dataclass                                            # what was typed, read
from typing import Iterable, Sequence, TypedDict                             # the names listed; the answer's shape

from ade.model.session import shown_path                                     # a folder as the person reads it
from ade.model.used import UsedFolder                                        # a folder sessions run in

HOME_MARK = "~"                                                              # the home, as a person types it
EMPTY, BARE, PATH = "empty", "bare", "path"                                  # the three kinds of text
NO_MATCH = "no folder matches"                                               # the dim line with nothing to offer


class FolderMatchState(TypedDict):
    """The answer of `folders` (here, beside its rule, not in
    `model.state`): the page writes from it and decides nothing."""
    said: str                                                                # the dim line: where the next Enter leads
    suggestion: str | None                                                   # drawn grey after the typed text
    suggested: str | None                                                    # what →, End and Enter write; None: Enter starts
    completed: str | None                                                    # what Tab writes; None: nothing
    opens: bool                                                              # whether Tab opens the list
    names: list[str]                                                         # the list's rows, at most the cap
    more: int                                                                # how many rows the cap left out
    typed_directory: str                                                     # what precedes a row in the field ('': whole paths)
    absolute: str | None                                                     # the text absolute, what `start` takes; None: empty
    shown: str | None                                                        # `absolute` as read, `~/…` under the home; None: empty


@dataclass(frozen=True)
class Typed:
    """The field's text, read (`read_typed`)."""
    text: str                                                                # trimmed, as the field holds it
    kind: str                                                                # EMPTY, BARE or PATH
    path: str                                                                # read as a path (`~/…` for a text under the home)
    directory: str                                                           # the directory at hand, absolute
    prefix: str                                                              # its last segment: what an entry continues
    written: str                                                             # what precedes an entry in the field
    full: str                                                                # `path` absolute: what a start takes
    home: str                                                                # the home it is read against


def _home_marked(text: str) -> bool:
    """`~` alone or `~/…`: the home mark (`~user` is a name, never another person's home)."""
    return text == HOME_MARK or text.startswith(HOME_MARK + "/")             # the two spellings


def absolute(typed: str, home: str) -> str:
    """What was typed, absolute: `~` and `~/…` read against `home`, an absolute path as it is (never normalised: the
    start resolves it on disk, `link/..` is not the link's parent), any other text under the home
    (nothing is refused for its form)."""
    base = home.rstrip("/") or "/"                                           # the home, one spelling
    if typed == HOME_MARK:                                                   # the home itself
        return base                                                          # as given
    if typed.startswith(HOME_MARK + "/"):                                    # under it: `~/a/` → `<home>/a/`
        return posixpath.join(base, typed[2:])                               # joined
    return typed if posixpath.isabs(typed) else posixpath.join(base, typed)  # as typed, or under the home


def typed_parts(typed: str, home: str) -> tuple[str, str]:
    """(the directory to list, the prefix its names must begin with): `~` lists the home; `…/` lists that directory
    with an empty prefix; `…/name` lists the parent, the prefix `name`; a text with no mark is under the home."""
    full = absolute(typed, home)                                             # read against the home
    if typed == HOME_MARK:                                                   # the home itself
        return full, ""                                                      # its folders, all of them
    head, _sep, prefix = full.rpartition("/")                                # the parent, the last segment
    return head or "/", prefix                                               # `/x` lists the root


def typed_directory(typed: str) -> str:
    """What precedes a name in the field, in the form typed (the person's shell keeps `~/`): the
    text up to and including its last `/`; `~` alone is `~/`."""
    if typed == HOME_MARK:                                                   # the home itself
        return HOME_MARK + "/"                                               # its names follow `~/`
    return typed[:typed.rfind("/") + 1]                                      # up to the last `/`, as typed


def read_typed(typed: str, home: str) -> Typed:
    """The field's text, trimmed and read: empty; a bare text (no `/`, no home mark, not absolute), read under the
    home when no used folder matches it; or a path (absolute, `~`, `~/…`, or a text with a `/` inside, read under the
    home: `a/b` is `~/a/b`, `..` and `~user` are bare names under the home)."""
    text = typed.strip()                                                     # spaces only: empty
    if not text:                                                             # nothing typed
        return Typed(text, EMPTY, "", "", "", "", "", home)                  # nothing to read
    marked = _home_marked(text) or posixpath.isabs(text)                     # a path as typed
    path = text if marked else f"{HOME_MARK}/{text}"                         # else under the home
    kind = PATH if marked or "/" in text else BARE                           # `a/b` is a path under the home
    directory, prefix = typed_parts(path, home)                              # what to list, what to continue
    return Typed(text, kind, path, directory, prefix, typed_directory(path), absolute(path, home), home)


def _by_name(name: str) -> tuple[str, str]:
    """The order of a list: by name whatever the case, the exact name breaking a tie."""
    return name.casefold(), name                                             # `Alpha` before `alpha`


def matching(names: Iterable[str], prefix: str, cap: int) -> tuple[list[str], int]:
    """The names that begin with `prefix` whatever its case, those that begin with it in the exact case first, each
    group by name (`_by_name`); only when none begins with it, the names that contain it whatever its case.
    A hidden name only when `prefix` begins with a dot. At most `cap`, and how many are left out."""
    hidden = prefix.startswith(".")                                          # asked for by its dot
    offered = [n for n in names if hidden or not n.startswith(".")]          # hidden ones left out unasked
    folded = prefix.casefold()                                               # the typed part, case aside
    exact = sorted((n for n in offered if n.startswith(prefix)), key=_by_name)  # as typed, first
    other = sorted((n for n in offered if not n.startswith(prefix) and n.casefold().startswith(folded)), key=_by_name)
    found = exact + other or sorted((n for n in offered if folded in n.casefold()), key=_by_name)  # else a part of one
    return found[:cap], max(0, len(found) - cap)                             # shown; left out


def _how_well(folded: str, shown: str) -> int | None:
    """How well a bare text (case folded) matches a used folder as the list writes it: 0 its last segment starts with
    it, 1 its last segment holds it, 2 an earlier segment holds it, None not at all. The home mark is no segment."""
    segments = [s.casefold() for s in shown.split("/") if s and s != HOME_MARK]  # never the home's own segments
    if not segments:                                                         # the home itself, or the root
        return None                                                          # nothing to match
    if segments[-1].startswith(folded):                                      # the best
        return 0
    if folded in segments[-1]:                                               # inside the last name
        return 1
    return 2 if any(folded in s for s in segments[:-1]) else None            # an earlier name, or none


def _ranked(text: str, used: Sequence[UsedFolder]) -> list[UsedFolder]:
    """The used folders a bare text matches: how well first, then their one order (`used` is given in it)."""
    folded = text.casefold()                                                 # any case
    scored = [(_how_well(folded, f.shown), i, f) for i, f in enumerate(used)]  # each folder's rank and place
    return [f for well, _i, f in sorted((s for s in scored if s[0] is not None), key=lambda s: s[:2])]


def to_list(typed: Typed, used: Sequence[UsedFolder]) -> str | None:
    """The directory the use case lists for this text, or None: nothing for an empty field, nothing for a bare text
    a used folder matches; the home for another bare text; a path's directory at hand."""
    if typed.kind == EMPTY or (typed.kind == BARE and _ranked(typed.text, used)):  # nothing to read
        return None
    return typed.directory                                                   # the one read


def _strip(path: str) -> str:
    """A path with no last `/` (the root keeps its one; `~/` is `~`): the one spelling of the dim line."""
    return path.rstrip("/") or "/"                                           # `~/code/` → `~/code`


def _under(directory: str, name: str) -> str:
    """`name` under `directory`, one `/` between (the root included)."""
    return f"{directory.rstrip('/')}/{name}"                                 # `/` + `srv` → `/srv`


def _shared(matches: Sequence[str]) -> int:
    """How many characters the matches share at their beginning, letter by letter whatever the case."""
    first, size = matches[0], min(len(m) for m in matches)                   # the first match; the shortest length
    for i in range(size):                                                    # each place
        if any(m[i].casefold() != first[i].casefold() for m in matches[1:]):  # a match differs here
            return i                                                         # shared up to here
    return size                                                              # the shortest one, whole


def _forms(typed: Typed, folder: UsedFolder) -> tuple[str, ...]:
    """A used folder in the form of the text: `~/…` for a text under `~`; else absolute, as listed and under the home
    as given (on this machine `/home` is a link: a folder listed `/var/home/…` is typed either way)."""
    if typed.path.startswith(HOME_MARK):                                     # typed under the home mark
        return (folder.shown,)                                               # as the list writes it
    under = absolute(folder.shown, typed.home) if _home_marked(folder.shown) else folder.path  # under the home given
    return tuple(dict.fromkeys((folder.path, under)))                        # each once


def _going_on(typed: Typed, used: Sequence[UsedFolder]) -> str | None:
    """The first used folder, in their order, that goes on from the text letter for letter, in the text's form."""
    for folder in used:                                                      # in their one order
        for form in _forms(typed, folder):                                   # in the text's form
            if len(form) > len(typed.path) and form.startswith(typed.path):  # it goes on from it
                return form                                                  # the best match
    return None                                                              # none


def _whole(typed: Typed, used: Sequence[UsedFolder], names: Sequence[str] | None) -> bool:
    """Whether a path names a folder: a used folder (whether or not on disk: a start in one that is gone is answered
    as any start is), or an entry of the directory at hand (or that directory itself, for `…/` and `~`)."""
    if any(_strip(typed.path) in _forms(typed, folder) for folder in used):  # a used folder, as typed
        return True
    return names is not None and (typed.prefix == "" or typed.prefix in names)  # on disk, as the listing says


def _state(typed: Typed, said: str, best: str | None, tab: tuple[str | None, bool], rows: Sequence[str],
           cap: int, directory: str) -> FolderMatchState:
    """The answer: grey only where the best match continues the text letter for letter; the rows capped."""
    grey = best[len(typed.text):] if best and len(best) > len(typed.text) and best.startswith(typed.text) else None
    return FolderMatchState(said=said, suggestion=grey, suggested=best, completed=tab[0], opens=tab[1],
                            names=list(rows[:cap]), more=max(0, len(rows) - cap), typed_directory=directory,
                            absolute=typed.full or None,                     # the rows' form; what a start takes
                            shown=shown_path(typed.full, (typed.home,)) if typed.full else None)  # as read


def _said(typed: Typed, best: str | None, why: str | None) -> str:
    """The dim line with no whole path: the best match, else why the directory cannot be read, else none matches."""
    return best or (f"{typed.written}: {why}" if why else NO_MATCH)          # the note as typed, never the raw error


def _bare(typed: Typed, used: Sequence[UsedFolder], names: Sequence[str] | None, why: str | None,
          cap: int) -> FolderMatchState:
    """A bare text: the used folders it matches, else the home's entries that continue it, all as whole paths. One
    candidate: Tab writes it with its `/`; several: the text stays and Tab opens the list."""
    rows = [f.shown for f in _ranked(typed.text, used)]                      # the used folders first
    if not rows and names is not None:                                       # none: a path under the home
        rows = [_under(typed.written, n) for n in matching(names, typed.prefix, len(names))[0]]  # `~/…`
    best = rows[0] if rows else None                                         # where Enter leads
    tab = (f"{rows[0]}/", False) if len(rows) == 1 else (None, len(rows) > 1)  # one: into it; several: the list
    return _state(typed, _said(typed, best, why), best, tab, rows, cap, "")  # rows are whole paths


def _tab_path(typed: Typed, every: Sequence[str]) -> tuple[str | None, bool]:
    """Tab on a path: one entry written with its `/`; several, their common beginning written when it adds to the
    text, and the list opens; none, nothing."""
    if len(every) == 1:                                                      # one folder: into it
        return f"{_under(typed.written, every[0])}/", False                  # its path and a `/`
    if not every:                                                            # nothing continues it
        return None, False                                                   # nothing written, nothing opens
    spelled = every[0][:_shared(every)]                                      # in the names' own spelling
    text = _under(typed.written, spelled)                                    # the shared beginning, in the form typed
    return (text if len(spelled) >= len(typed.prefix) and text != typed.path else None), True  # it adds, or not


def _path(typed: Typed, used: Sequence[UsedFolder], names: Sequence[str] | None, why: str | None,
          cap: int) -> FolderMatchState:
    """A path: a folder's whole path starts with Enter; else the first used folder that goes on from it letter for
    letter, else the first entry that continues its last segment."""
    every = matching(names, typed.prefix, len(names))[0] if names is not None else []  # every entry that continues
    if _whole(typed, used, names):                                           # a folder: Enter starts in it
        return _state(typed, _strip(typed.path), None, _tab_path(typed, every), every, cap, typed.written)
    best = _going_on(typed, used) or (_under(typed.written, every[0]) if every else None)  # where Enter leads
    return _state(typed, _said(typed, best, why), best, _tab_path(typed, every), every, cap, typed.written)


def _empty(used: Sequence[UsedFolder], cap: int) -> FolderMatchState:
    """An empty field: nothing said, nothing written, no start; Tab lists the used folders in their order."""
    rows = [f.shown for f in used]                                           # in their one order
    return FolderMatchState(said="", suggestion=None, suggested=None, completed=None, opens=bool(rows),
                            names=rows[:cap], more=max(0, len(rows) - cap), typed_directory="", absolute=None,
                            shown=None)                                      # nothing typed: nothing to write


def answer(typed: Typed, used: Sequence[UsedFolder], names: Sequence[str] | None, why: str | None,
           cap: int) -> FolderMatchState:
    """The field's answer for `typed` (`read_typed`), given the used folders in their order (`model.used`), the
    names of the directory `to_list` named (None when nothing was read or it could not be), why it could not be read
    (the app's words), and the list's cap."""
    if typed.kind == EMPTY:                                                  # nothing typed
        return _empty(used, cap)
    if typed.kind == BARE:                                                   # a name
        return _bare(typed, used, names, why, cap)
    return _path(typed, used, names, why, cap)                               # a path
