"""`adapters.self_exec`: whether the app is packaged, and the command line that runs a helper in
both forms. «Packaged» is given to the functions (or put on `sys` for the one reader); nothing is built or frozen."""
import sys                                                                   # the interpreter

import pytest                                                                # an expected refusal

from ade.adapters import self_exec                                           # under test


def test_from_source_a_helper_is_a_module_run_by_the_apps_own_interpreter():
    # Catches: the watcher's helper started some other way than it always was from source (`fs_watch.py`'s line).
    assert self_exec.helper_argv("watch", packaged=False) == [sys.executable, "-m", "ade.adapters._watch_helper"]


def test_packaged_a_helper_is_the_app_itself_with_the_helper_flag_and_its_name():
    # Catches: `-m` given to a packaged program, which has no interpreter to run a module with.
    assert self_exec.helper_argv("watch", packaged=True) == [sys.executable, "--helper", "watch"]


def test_packaged_is_read_from_the_interpreter(monkeypatch):
    # Catches: a test run (from source) taken for the packaged app, or the frozen flag never seen.
    assert self_exec.is_packaged() is False                                  # from source: `sys.frozen` absent
    assert self_exec.helper_argv("watch")[1] == "-m"                         # as this process is
    monkeypatch.setattr(sys, "frozen", True, raising=False)                  # as a packaged interpreter has it
    assert self_exec.is_packaged() is True and self_exec.helper_argv("watch")[1:] == ["--helper", "watch"]


def test_the_helpers_are_one_closed_tuple():
    # Catches: a helper name taken from outside reaching `importlib` (any module of the app could be run).
    assert self_exec.HELPERS == (("watch", "ade.adapters._watch_helper"),)   # the one helper today
    for name in ("", "ade.adapters._watch_helper", "../watch", "launcher"):  # a module, a path, a word
        with pytest.raises(self_exec.UnknownHelper, match="the helpers are watch"):
            self_exec.helper_argv(name, packaged=True)
        with pytest.raises(self_exec.UnknownHelper):
            self_exec.helper_main(name)


def test_a_helpers_main_is_its_own_module_main():
    # Catches: a dispatch that runs another function than the one `-m` would run.
    from ade.adapters import _watch_helper                                   # the helper itself
    assert self_exec.helper_main("watch") is _watch_helper.main              # the very function
