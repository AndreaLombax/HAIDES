"""The frozen backend's entry: what the console script `ade = ade.__main__:main` of pyproject.toml
runs, as a file, since PyInstaller starts from a script. It lives in a folder of its own because PyInstaller puts the
script's folder on the search path of its analysis: no other module of packaging/ may be found there by accident."""
import sys                                                                   # the exit code

from ade.__main__ import main                                                # the app's one entry

sys.exit(main())                                                             # as the console script does
