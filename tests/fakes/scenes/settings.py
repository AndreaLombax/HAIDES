"""The scene `settings` (`--scene settings`): four monospace families by name, the terminal profiles of
the fixture, and three files a person could import from the panel: a VS Code theme with its include, and a palette
file in the app's format, a light one. Nothing is imported or chosen beforehand, so the panel opens on its three
built-in palettes. Every colour and name of a file here is made up.
"""
from __future__ import annotations

import json                                                                  # the palette file offered
from pathlib import Path                                                     # the fixtures

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"                  # made-up files in the real formats
THEMES_DIR = "/home/user/themes"                                             # where the offered files are said to be
FAMILIES = ["Hack Nerd Font Mono", "MesloLGS Nerd Font Mono", "Source Code Pro", "Adwaita Mono"]  # by name only
DAWN = {                                                                     # a light palette file, made up
    "name": "made-up dawn", "kind": "light", "ground": "#f6f4ee", "text": "#26221c",
    "black": "#26221c", "red": "#a8322a", "green": "#2f6e2c", "yellow": "#7a5c00", "blue": "#2a55a0",
    "magenta": "#83388e", "cyan": "#1d6f72", "white": "#c9c4ba", "bright_black": "#6b655c",
    "bright_red": "#c4453c", "bright_green": "#3f8a3a", "bright_yellow": "#946f00", "bright_blue": "#3a68b8",
    "bright_magenta": "#9a4aa6", "bright_cyan": "#258387", "bright_white": "#fdfcf8",
}
OFFERED = {                                                                  # path → text, as `read_import_file` reads it
    f"{THEMES_DIR}/open-dark.json": (FIXTURES / "vscode-theme-open.json").read_text(encoding="utf-8"),
    f"{THEMES_DIR}/made-up-base.json": '{"type": "dark", "colors": {"editor.background": "#202020"}}',
    f"{THEMES_DIR}/made-up-dawn.json": json.dumps(DAWN),
}


def prepare(adapters, root: Path) -> None:
    """The font lister lists the four families; the store offers the three files; the profiles are the fixture's."""
    adapters.fonts.families = list(FAMILIES)                                 # what `fc-list` would list
    adapters.store.imports.update(OFFERED)                                   # what an import may read
