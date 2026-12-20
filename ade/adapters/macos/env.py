"""The second host's environment reader: the first host's in every answer but the app's own folders.

On the second host an application's files go under `~/Library/Application Support/<name>` (Electron's `appData` and
`userData`; Apple's convention); nothing is written in `~/Library/Preferences` or `~/Library/Caches`. No `XDG_*`
variable is read there. The base is `<home>/Library/Application Support/haides`: the data folder is the base, the
config folder `<base>/config`, and the runtime files (the control file, the claim) go where the first host puts them
with no runtime folder: in the data folder (a per-user folder cleared at logout is not known there). The log stays in
the data folder, as on the first host. The shell's copy of this rule is `shell/paths.js`.
"""
from __future__ import annotations

from ade.adapters.env import APP_NAME, AppDirs, Env                          # the first host's reader; the folders

LIBRARY, SUPPORT = "Library", "Application Support"                          # under the home, as the system names them


class MacEnv(Env):
    """`Env`, but the app's own folders are under the home's application support folder."""

    def app_dirs(self) -> AppDirs:
        """The app's own folders under `<home>/Library/Application Support/haides`; no `XDG_*` variable is read."""
        home = self.home()                                                   # `$HOME`, else the account's
        base = home / LIBRARY / SUPPORT / APP_NAME                           # the app's one folder
        return AppDirs(config=base / "config", data=base, runtime=base, home=home)  # runtime: as with no runtime folder
