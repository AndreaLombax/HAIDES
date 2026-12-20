"""Scenes of the fake app: the one plug point through which a check serves something of its own (a checkout with
changes, a tree, a settings store with themes, a control endpoint) without editing
`tests/fakes/app.py`.

    .venv/bin/python -m tests.fakes.app --scene <name> [--scene <name>]…

A scene is a module of this package, `tests/fakes/scenes/<name>.py`, whose name is letters, digits and `_` only, and
which defines one function:

    def prepare(adapters: launcher.Adapters, root: Path) -> None

For each `--scene` in the order given, the app imports the module and calls `prepare` after its default fakes are
made (the real clock, the `cat -v` pty, a refused `stop`, the home `/home/user`) and before `launcher.build(adapters)`.
`adapters` is the `launcher.Adapters` it may change, or whose fields it may replace; `root` is the app's temporary
folder (removed at the end only when it is empty). A name with no module, or a module without `prepare`, ends the
app with a message on standard error and exit code 2 before anything is served. `--look` is the scene `look`.
"""
