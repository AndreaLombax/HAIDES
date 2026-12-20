# PyInstaller spec of the frozen backend, run inside the build image by
# `packaging/build.py backend` (`python3 -m PyInstaller --distpath /out/dist … /src/packaging/backend.spec`).
#
# The result is a FOLDER, `backend`, whose executable is `ade` (the contract with the shell: it starts
# `<resources>/backend/ade --shell`), the bundle's top folder `_internal` beside it. Inside: every module of `ade`,
# the helpers `ade.adapters.self_exec.HELPERS` names (each imported by name at run time, so no analysis finds them),
# and `ade/web` as data at `ade/web` under the top folder, where `ade/api/server.py` looks for the page
# (`Path(__file__).resolve().parent.parent / "web"`). The entry runs `ade.__main__:main`, as the console script does.
# `product.json` and `pyproject.toml` are copied to the top folder, beside the package, where About and `ade about`
# read them (`ade/adapters/product_files.py`: the folder `ade` lies in).
# SPECPATH is set by PyInstaller: this file's folder.
import ast                                                                   # HELPERS, read without importing ade
import sys                                                                   # the search path of the analysis
from pathlib import Path                                                     # the tree

from PyInstaller.utils.hooks import collect_submodules                      # every module of a package

ROOT = Path(SPECPATH).resolve().parent                                       # the repository's root (/src)
sys.path.insert(0, str(ROOT))                                                # `ade` found by collect_submodules


def helper_modules() -> list[str]:
    """The modules of `HELPERS` in ade/adapters/self_exec.py, read from its source (a closed literal tuple)."""
    tree = ast.parse((ROOT / "ade" / "adapters" / "self_exec.py").read_text(encoding="utf-8"))  # never imported
    for node in tree.body:                                                   # the module's statements
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "HELPERS":  # `HELPERS: … = (…)`
            return [module for _name, module in ast.literal_eval(node.value)]  # (name, module) pairs
    raise SystemExit("backend.spec: HELPERS not found in ade/adapters/self_exec.py")  # the contract moved


analysis = Analysis(                                                         # what the bundle holds
    [str(ROOT / "packaging" / "entry" / "ade_backend.py")],                  # the entry: `ade.__main__:main`
    pathex=[str(ROOT)],                                                      # `ade` from the worktree
    datas=[(str(ROOT / "ade" / "web"), "ade/web"), (str(ROOT / "product.json"), "."),  # the page; the product's
           (str(ROOT / "pyproject.toml"), ".")],                             # two files, at `_internal`
    hiddenimports=sorted(set(collect_submodules("ade") + helper_modules())),  # every module; the helpers by name
    excludes=["tkinter"],                                                    # no window toolkit of Python's own
    noarchive=False,                                                         # pure modules in the archive
)
archive = PYZ(analysis.pure)                                                 # the pure modules
program = EXE(archive, analysis.scripts, [], exclude_binaries=True, name="ade",  # the executable, `ade`
              console=True, strip=False, upx=False)                          # a console program, nothing rewritten
COLLECT(program, analysis.binaries, analysis.datas, name="backend", strip=False, upx=False)  # the folder `backend`
