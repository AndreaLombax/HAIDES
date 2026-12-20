"""Palette, font, size and the other settings; palette import. Every change is checked by the pure
models, written by the store, and put into the pushed tree.

A file that cannot be used at start (damaged, or holding a refused value) never stops the start: its part takes
the defaults, and the problem is logged (`settings.problem`) with the store's or the model's own words, and pushed
in `settings.problems` (the page says it) until a change writes the settings whole again.
"""
from __future__ import annotations

import json                                                                  # a refused file's raw text
import posixpath                                                             # an import's path, lexically
from dataclasses import asdict, replace                                      # settings ↔ a stored mapping

from ade.adapters.font_lister import FontLister                              # the installed monospace families
from ade.adapters.log import Log                                             # events
from ade.adapters.settings_store import SettingsStore, StoreError            # settings, keys, palette files
from ade.adapters.terminal_profiles import ProfilesError, TerminalProfiles   # the terminal's colour profiles
from ade.model.keymap import DEFAULT_KEYS, KeymapError, window_chords        # the key map of a first start; kept chords
from ade.model.keymap import validate as validate_keys                       # a kept key map, checked
from ade.model.palette import (ANSI_NAMES, BUILTIN, Palette, PaletteError, apply_limits,  # the derived colours
                               from_file)                                    # and a palette file read
from ade.model.palette_import import (from_terminal_profile, from_vscode_theme, parse_profiles,  # two formats
                                      vscode_include)                        # and a theme's include
from ade.model.settings import (DEFAULTS, IMPORT_MAX_BYTES, PERSON_ONLY, SettingError, Settings,  # the shape
                                validate, zoom_step)                         # and its limits; the zoom's step
from ade.model.state import Problem, settings_state                          # the settings as the page takes them
from ade.model.terminal_font import NoTerminalFont, terminal_font           # the terminal's own font
from ade.usecases.view import ViewHub                                        # where the settings are pushed

IMPORT_SOURCES = ("file", "vscode", "profile")                               # the three sources of a palette
_PROBLEM_KIND = "settings"                                                   # a `Problem`'s kind for these files
_WHOLE, _SECONDS = ("cap", "keys_minutes"), ("quiet_seconds",)               # person-only settings by type
_SWATCHES = ("purple", "blue", "green", "yellow", "orange", "red")           # the panel's six squares
_NOTES = {"haides": "Ink and teal flame", "haides-light": "Ink and teal flame, light", "dark": "Monokai",
          "light": "neutral, generic"}                                       # where each built-in palette comes from
_NAME_CHARS = 180                                                            # an imported name, under the store's 200
_ASIDE_WORDS = ". A change keeps the file as found beside it, as settings.json.refused-<time>"  # the form: none kept yet


def _theme_name(name: str, fallback: str) -> str:
    """An imported palette's file name: its own name, else `fallback` (a file's name, a profile's id), with no
    folder, hidden or control character; a built-in palette's name is marked, so an import never hides one."""
    for candidate in (name, fallback):                                       # the palette's name first
        clean = "".join(c for c in candidate if c.isprintable()).replace("/", "-").replace("\\", "-")  # one segment
        clean = clean.strip().lstrip(".").strip()[:_NAME_CHARS].strip()      # not hidden, not too long
        if clean:                                                            # something is left
            return f"{clean} (imported)" if clean in BUILTIN else clean      # never a built-in's name
    return "imported"                                                        # nothing usable in either


def _palette_file(palette: Palette, name: str) -> dict[str, object]:
    """A palette as the app's own file (`model.palette.from_file`'s format): what it states, never what is
    derived from it, so its limits are judged again each time it is read."""
    data: dict[str, object] = {"name": name, "kind": palette.kind, "ground": palette.ground, "text": palette.text,
                               "cursor": palette.cursor}                     # its own fields
    data.update(zip(ANSI_NAMES, palette.ansi))                               # the 16 by name
    if palette.roles:                                                        # roles the source stated outright
        data["roles"] = dict(palette.roles)                                  # kept as stated
    return data                                                              # written by the store


def _beside(path: str, include: str) -> str:
    """The file a theme includes, read in the theme's own folder only; else `PaletteError` on `include`."""
    folder = posixpath.dirname(path)                                         # the theme's folder
    target = posixpath.normpath(posixpath.join(folder, include))             # as written, lexically
    if posixpath.dirname(target) != folder:                                  # another folder, or a climb out
        raise PaletteError("include", f"{include!r} is not in the theme's own folder")  # refused before any read
    return target                                                            # followed once


def _command_names() -> frozenset[str]:
    """Every name of the command table, read from the five families' `SPECS`: the table enters each family's
    `SPECS` whole (`tests/usecases/test_command_names.py`), so these are `Table.names()`. Imported here, at the
    call, because `commands.arrange` imports this module."""
    from ade.usecases.commands import FAMILIES                               # the table's registration list
    return frozenset(spec.name for family in FAMILIES for spec in family.SPECS)  # the table's names


def _from_text(name: str, value: object) -> object:
    """A person-only setting's value as its type: the `setting` command sends text (`""` is no cap). Text that
    is no number stays text, for `model.settings.validate` to refuse by name."""
    if not isinstance(value, str):                                           # a number already
        return value                                                         # checked as it is
    text = value.strip()                                                     # what was typed
    if name == "cap" and not text:                                           # left empty
        return None                                                          # no cap
    try:
        return int(text) if name in _WHOLE else float(text) if name in _SECONDS else text  # by type
    except ValueError:                                                       # not a number
        return value                                                         # refused by the model, named


class SettingsService:
    """The settings as they are now, and the one way to change them."""

    def __init__(self, store: SettingsStore, fonts: FontLister, profiles: TerminalProfiles, hub: ViewHub, log: Log):
        """Starts from the defaults; `load` reads what was stored."""
        self._store, self._fonts, self._profiles, self._hub, self._log = store, fonts, profiles, hub, log
        self._settings: Settings = DEFAULTS                                  # until `load`
        self._palette: Palette | None = None                                 # derived by `load` and `set_palette`
        self._problems: dict[str, Problem] = {}                              # part → what `load` could not use
        self.folder_dialog = False                                           # set by the launcher after its check
        self._unstored: frozenset[str] = frozenset()                         # `font`, `size` absent from the kept file
        self._terminal_family: str | None = None                             # the terminal's own family, once read

    def load(self) -> None:
        """At start: `store.load_settings()` through `model.settings.validate`, `store.load_keys()` through
        `model.keymap.validate`, the palette through `model.palette.from_file`, `derive` and `apply_limits`; then
        `hub.put("settings", …)` and `hub.put("keys", …)`. A file that fails its check is reported in the log and
        the defaults apply.

        Each part falls back alone: a damaged key map leaves the settings as kept, a palette that cannot be read
        leaves the other settings. The layout is the hub's (`ViewHub.restore`, called right after this)."""
        self._problems = {}                                                  # this start's
        self._settings = self._kept_settings()                               # or the defaults, said
        self._palette = self._kept_palette()                                 # or the default palette, said
        keys = self._kept_keys()                                             # or the default map, said
        self._push()                                                         # the settings as the page takes them
        self._hub.put("keys", keys)                                          # the checked key map
        self._hub.put("window_keys", window_chords(keys))                    # its chords kept from the session

    def get(self) -> Settings:
        """The settings as they are now."""
        return self._settings                                                # read by the table, the terminal, the launches

    def palette(self) -> Palette:
        """The current palette, derived; its `kind` decides the `-ansi` theme of the next launch."""
        if self._palette is None:                                            # before `load`
            self._palette = self._read_palette(self._settings.palette)       # the setting's palette
        return self._palette                                                 # derived, limits applied

    def themes(self) -> list[dict[str, object]]:
        """The palettes on offer: the built-in ones and `store.list_themes()`, each with its name, kind and
        swatches (the `themes` command).

        Each entry: `name`, `kind`, `builtin`, `note`, `ground`, `swatches` (purple, blue, green, yellow, orange,
        red, after the limits), `failed` (the roles that took the text colour) and `problem` (a file of `themes/`
        that is no palette, said and drawn without swatches)."""
        imported = sorted(self._store.list_themes(), key=lambda name: (name.casefold(), name))  # as a person reads
        return [self._theme(name, True) for name in BUILTIN] + [self._theme(name, False) for name in imported]

    async def profiles(self) -> list[dict[str, object]] | None:
        """The terminal's colour profiles (`profiles.dump_raw()` through `model.palette_import.parse_profiles`),
        each with whether it can be imported and why not (the `profiles` command).

        None (not a list) when `dconf` is missing or stores no profile, as the adapter answers; a failing `dconf`
        raises `ProfilesError`, never an empty list (hence the annotation)."""
        raw = await self._profiles.dump_raw()                                # `dconf dump`, read-only
        if raw is None:                                                      # no dconf, or nothing stored
            return None                                                      # the panel says there are none
        return [{"id": p.id, "name": p.name, "importable": p.importable, "reason": p.reason}  # as listed
                for p in parse_profiles(raw)]                                # in the `list` key's order

    async def fonts(self) -> dict[str, object]:
        """The `fonts` command's answer: `families`, `fonts.monospace_families()` with the terminal's own family
        first (None when the machine cannot list them), and `terminal`, that family, or None when the start read
        none (the page says «the terminal's own first» only then)."""
        families = await self._fonts.monospace_families()                    # a failing fc-list raises, raw kept
        own = self._terminal_family                                          # read at start, or None
        if families is not None and own is not None:                         # a list, and the terminal's family
            families = [own, *(f for f in families if f != own)]             # first, once
        return {"families": families, "terminal": own}                      # the list, and which is the terminal's

    async def load_terminal_font(self) -> None:
        """At start, right after `load` (the launcher awaits it before the first poll, so that no page draws one
        font and then another): the family and size of GNOME Terminal's default
        profile (`model.terminal_font`, from the dump `profiles` reads), kept for `fonts`. On a first start (no
        `font` in the kept file; no `size`: its size too) they are the settings in use, pushed, never written. No
        `dconf`, an unreadable dump, a profile that uses the system's font or none in the dump: today's default,
        said once in the log (`settings.terminal_font`)."""
        try:
            raw = await self._profiles.dump_raw()                            # `dconf dump`, read-only
            if raw is None:                                                  # no dconf, or nothing stored
                raise NoTerminalFont("no dconf, or no terminal profile stored")
            font = terminal_font(raw)                                        # the default profile's own font
        except (ProfilesError, NoTerminalFont) as error:                     # none to take
            self._log.event("settings.terminal_font", error=str(error))      # said once; the default stays
            return
        self._terminal_family = font.family                                  # first in `fonts`
        first = {k: v for k, v in (("font", font.family), ("size", font.px)) if k in self._unstored}  # a first start's
        if not first:                                                        # the person's own font is kept
            return                                                           # nothing to change
        try:
            self._settings = validate({**asdict(self._settings), **first})   # checked as any value
        except SettingError as error:                                        # a family the setting refuses
            self._log.event("settings.terminal_font", error=str(error))      # said once; the default stays
            return
        self._push()                                                         # before any page draws

    def set_palette(self, name: str) -> None:
        """Apply a palette at once: read (`store.read_theme` or a built-in), `from_file`, `derive`,
        `apply_limits`, save the setting, push `model.state.settings_state`.

        A name that names no palette, or a file that is not a palette (a colour missing, named), raises
        `SettingError` on `palette` with the reason; nothing changes."""
        try:
            palette = self._read_palette(name)                               # built in, or of themes/
        except (StoreError, PaletteError) as error:                          # none such, or not a palette
            raise SettingError("palette", str(error)) from error             # the model's refusal, with the reason
        self._keep(self._changed("palette", name), palette)                  # kept, then pushed

    def set_font(self, family: str) -> None:
        """Set the font of the page and of the terminal widget, save, push."""
        self._keep(self._changed("font", family), self.palette())            # any name the machine may have

    def set_size(self, px: int) -> None:
        """Set the font size within `FONT_SIZE_MIN`..`FONT_SIZE_MAX` (`model.settings.validate`), save, push."""
        self._keep(self._changed("size", px), self.palette())                # 9 to 24

    def set_zoom(self, percent: int) -> None:
        """Set the zoom, `ZOOM_MIN`..`ZOOM_MAX` percent (`model.settings.validate`), save, push: the page takes it as
        `--zoom` and the terminal's font as `drawn_px`."""
        self._keep(self._changed("zoom", percent), self.palette())           # 50 to 200

    def zoom_by(self, direction: int) -> None:
        """One step of the zoom up (`direction` positive) or down, held in the range (`model.settings.zoom_step`),
        saved and pushed as `set_zoom`."""
        self.set_zoom(zoom_step(self._settings.zoom, direction))             # the next multiple of the step

    def set_corners(self, value: str) -> None:
        """Set `corners` to `square` or `round`, save, push; the page gets it only as the `--radius` variable of
        `model.palette.style_vars`."""
        self._keep(self._changed("corners", value), self.palette())          # one of CORNERS

    def set_colours(self, value: str) -> None:
        """Set `colours` to `quiet` or `coloured` («Coloured labels»: labels in filled blocks, as a
        cosmetic), save, push; checked by `model.settings.validate` as `corners` is (`SettingError` naming it). The page
        reads it in the pushed settings' `values`."""
        self._keep(self._changed("colours", value), self.palette())          # one of COLOURS

    def set_edge_peek(self, value: str) -> None:
        """Set `edge_peek` to `on` or `off` (a hidden region shown while the pointer rests at its edge of
        the window), save, push; checked by `model.settings.validate` as `corners` is (`SettingError` naming it)."""
        self._keep(self._changed("edge_peek", value), self.palette())        # one of EDGE_PEEK

    def keep_last_choice(self, model: str | None, effort: str | None) -> None:
        """Keep the model and the effort of a person's start that worked (`Lifecycle.start_for_person`
        is its one caller), None for one that ran on Claude Code's own default (auto: the word itself is never kept),
        save, push; each checked by `model.settings.validate` (`SettingError` naming the field).
        The same choice again writes nothing. Not written while the start's settings or palette could not be used (a
        whole write would put the defaults over the person's file), nor when the save fails: the start worked, so a
        failure here is logged (`settings.last_choice`) and never raised."""
        settings = validate({**asdict(self._settings), "last_model": model, "last_effort": effort})  # checked first
        if settings == self._settings or {"settings", "palette"} & self._problems.keys():  # nothing new; or a problem
            return                                                           # the file stays as it is
        try:
            self._keep(settings, self.palette())                             # whole, then pushed
        except StoreError as error:                                          # the disk refused it
            self._log.event("settings.last_choice", error=str(error))        # said in the log; the start stands

    async def import_palette(self, source: str, value: str) -> str:
        """Import a palette from one of `IMPORT_SOURCES` and return its name: `file` and `vscode` read the one
        file `value` names (`store.read_import_file`, bounded; a theme's include followed once in the same
        folder), `profile` takes the profile whose id is `value`. The result is written with `store.write_theme`
        and listed; it is not applied.

        A path is absolute. The name is the palette's own (a VS Code theme's is its file's name, a profile's its
        visible name), marked when it is a built-in palette's. A missing colour raises `PaletteError` naming it."""
        if source == "profile":                                              # one of the terminal's profiles
            palette, fallback = await self._profile_palette(value), value    # its id when it has no name
        elif source in IMPORT_SOURCES:                                       # a file of either format
            palette, fallback = self._file_palette(source, value)            # its file's name when it has none
        else:                                                                # the table checks the choice first
            raise ValueError(f"import-palette takes a source of {list(IMPORT_SOURCES)}, not {source!r}")
        apply_limits(palette)                                                # derived once: a palette that works
        name = _theme_name(palette.name, fallback)                           # a plain file name
        self._store.write_theme(name, _palette_file(palette, name))          # `themes/<name>.json`, listed
        self._log.event("palette.imported", name=name, reason=source)        # what was written, from where
        return name                                                          # not applied

    def set_person_only(self, name: str, value: object) -> None:
        """Change one of `model.settings.PERSON_ONLY` (the cap, the quiet period, the switch's duration,
        `notify`, `key_menu`, `updates`, `sound`, `start`). The table has already refused this command to an outside
        caller.

        Text is read as the setting's type (`""` for the cap is no cap); any other setting's name raises
        `SettingError` naming it."""
        if name not in PERSON_ONLY:                                          # not one of the eight
            raise SettingError(name, "not a setting only a person changes")  # refused, named
        self._keep(self._changed(name, _from_text(name, value)), self.palette())  # checked, kept, pushed

    def _changed(self, name: str, value: object) -> Settings:
        """The settings with one value changed, checked whole by `model.settings.validate` (`SettingError`)."""
        return validate({**asdict(self._settings), name: value})             # the model decides

    def _keep(self, settings: Settings, palette: Palette) -> None:
        """Save the settings whole, then make them current and push: a save that fails changes nothing. The file
        written whole ends the problems `load` had with it and with its palette (the key map's stay). While the
        settings file's own problem stands, the file as found is set aside first (`_set_aside`)."""
        if "settings" in self._problems:                                     # the start refused the file itself
            self._set_aside()                                                # kept beside it, or nothing written
        self._store.save_settings(asdict(settings))                          # `settings.json`, whole
        self._settings, self._palette = settings, palette                    # current
        for part in ("settings", "palette"):                                 # what the new file settles
            self._problems.pop(part, None)                                   # no longer true
        self._push()                                                         # to every page

    def _set_aside(self) -> None:
        """The refused `settings.json` copied beside it as found (`store.set_aside_settings`), its name logged
        (`settings.aside`). A copy the store refuses refuses the change, in words that name the file: the person's
        values are never lost to save a change."""
        try:
            name = self._store.set_aside_settings()                          # None: no file to keep
        except StoreError as error:                                          # unreadable, or the folder refuses
            raise StoreError(f"the change is not saved: settings.json could not be kept aside first: {error}") \
                from error                                                   # nothing written
        if name is not None:                                                 # a copy was made
            self._log.event("settings.aside", name=name)                     # where the file was kept

    def _push(self) -> None:
        """Put the settings as the page takes them: values, variables, the widget's theme, kind, failed roles."""
        self._hub.put("settings", settings_state(self._settings, self.palette(), list(self._problems.values()),
                                                 self.folder_dialog))         # the folder dialog found at start

    def _read_palette(self, name: str) -> Palette:
        """A palette by name, derived and with its limits applied: a built-in one, else `themes/<name>.json`.
        Raises `StoreError` (no such file) or `PaletteError` (a colour missing or malformed, named)."""
        data = BUILTIN[name] if name in BUILTIN else self._store.read_theme(name)  # a file in either case
        return apply_limits(from_file(data))                                 # derived, limits applied

    def _theme(self, name: str, builtin: bool) -> dict[str, object]:
        """One entry of `themes`: the palette read, derived and limited; a file that is no palette carries its
        problem instead of swatches."""
        entry: dict[str, object] = {"name": name, "kind": None, "builtin": builtin, "note": _NOTES.get(name, "")
                                    if builtin else "imported", "ground": None, "swatches": [], "failed": [],
                                    "problem": None}                         # what the panel draws
        try:
            if not builtin and name in BUILTIN:                              # a file named like a built-in palette
                raise PaletteError("name", "a built-in palette has this name: this file cannot be chosen")
            palette = apply_limits(from_file(BUILTIN[name] if builtin else self._store.read_theme(name)))
        except (StoreError, PaletteError) as error:                          # unreadable, or a colour missing
            entry["problem"] = Problem(kind=_PROBLEM_KIND, message=str(error), raw=None)  # said, not drawn
            return entry                                                     # listed all the same
        entry.update(kind=palette.kind, ground=palette.ground, failed=list(palette.failed),  # as derived
                     swatches=[palette.roles[role] for role in _SWATCHES])  # the six roles, limits applied
        return entry                                                         # for the panel

    def _file_palette(self, source: str, path: str) -> tuple[Palette, str]:
        """The palette of an import file (`file`: the app's format; `vscode`: a colour theme and its include),
        and the file's name for a palette that has none."""
        if not posixpath.isabs(path):                                        # no folder to read it from
            raise ValueError(f"{path}: give the file's absolute path")       # refused before any read
        path = posixpath.normpath(path)                                      # one spelling
        text = self._store.read_import_file(path, IMPORT_MAX_BYTES)          # bounded, as data
        stem = posixpath.splitext(posixpath.basename(path))[0]               # `open-dark.json` → `open-dark`
        if source == "file":                                                 # the app's own format
            try:
                data = json.loads(text)                                      # a palette file
            except ValueError as error:                                      # damaged
                raise PaletteError("palette", f"not a palette file: {error}") from error  # said
            return from_file(data), stem                                     # a missing colour named
        include = vscode_include(text)                                       # e.g. `./dark_vs.json`, or None
        included = None if include is None else self._store.read_import_file(_beside(path, include), IMPORT_MAX_BYTES)
        return from_vscode_theme(text, stem, included), stem                 # its terminal colours

    async def _profile_palette(self, profile_id: str) -> Palette:
        """The palette of the terminal profile whose id is `profile_id`; one not listed raises `LookupError`, one
        with no colours of its own `PaletteError` with its reason."""
        raw = await self._profiles.dump_raw()                                # `dconf dump`, read-only
        listed = parse_profiles(raw) if raw is not None else ()              # none without dconf
        profile = next((p for p in listed if p.id == profile_id), None)      # the one asked for
        if profile is None:                                                  # not in the list
            raise LookupError(f"no terminal profile has the id {profile_id!r}")  # said
        return from_terminal_profile(profile)                                # refused when not importable

    def _said(self, setting: str, message: str, raw: str | None, then: str = "") -> None:
        """Keep and log one problem of `load`: the defaults apply to that part, and that is said; `then`, what a
        change will do about it, is added to the words the page shows, never to the log's."""
        self._problems[setting] = Problem(kind=_PROBLEM_KIND, message=message + then, raw=raw)  # kept, one per part
        self._log.event("settings.problem", setting=setting, error=message)  # said

    def _kept_settings(self) -> Settings:
        """`settings.json` checked; the defaults when it is missing, damaged or holds a refused value."""
        try:
            data = self._store.load_settings()                               # `{}` when there is none
        except StoreError as error:                                          # damaged
            self._said("settings", f"settings.json cannot be read, the default settings apply: {error}", str(error),
                       _ASIDE_WORDS)                                         # and what a change will do
            return DEFAULTS                                                  # the defaults, said
        try:
            kept = validate(data)                                            # every value within its limits
            self._unstored = frozenset({"font", "size"} - set(data))         # a first start's
            return kept                                                      # as kept
        except SettingError as error:                                        # a refused value, or an unknown key
            self._said("settings", f"settings.json holds a refused value, the default settings apply: {error}",
                       json.dumps(data, ensure_ascii=False, default=str), _ASIDE_WORDS)  # the file as read; a change
            return DEFAULTS                                                  # never half a file

    def _kept_palette(self) -> Palette:
        """The kept setting's palette; the default palette when it cannot be read (the setting follows it)."""
        try:
            return self._read_palette(self._settings.palette)                # built in, or imported
        except (StoreError, PaletteError) as error:                          # gone, or not a palette any more
            self._said("palette", f"the palette «{self._settings.palette}» cannot be used, the default palette "
                       f"applies: {error}", str(error))                      # said with the reason
            self._settings = replace(self._settings, palette=DEFAULTS.palette)  # the panel shows what applies
            return self._read_palette(DEFAULTS.palette)                      # built in: always readable

    def _kept_keys(self) -> dict[str, str]:
        """`keys.json` checked against the table's names; the default map when it is missing,
        damaged or refused."""
        try:
            data = self._store.load_keys()                                   # None when there is none
        except StoreError as error:                                          # damaged
            self._said("keys", f"keys.json cannot be read, the default key map applies: {error}", str(error))
            return dict(DEFAULT_KEYS)                                        # the default map, said
        if data is None:                                                     # never written
            return dict(DEFAULT_KEYS)                                        # a first start
        try:
            return validate_keys(data, _command_names())                     # every value a command or a page action
        except KeymapError as error:                                         # an unknown name, a bad chord
            self._said("keys", f"keys.json is refused, the default key map applies: {error}",
                       json.dumps(data, ensure_ascii=False, default=str))    # the map as read
            return dict(DEFAULT_KEYS)                                        # never half a map
