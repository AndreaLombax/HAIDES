"""`adapters.self_exec.client_argv`: the client's command line for the launcher the packaged app
writes for its sessions, and none from source. «Packaged» is given to the function or put on `sys` for the one reader,
as `test_self_exec.py` does; nothing is built or frozen."""
import sys                                                                   # the interpreter

from ade.adapters import self_exec                                           # under test


def test_packaged_the_client_is_the_app_itself():
    # Catches: a launcher that runs something else than the frozen program (its `<command> …` reaches the client).
    assert self_exec.client_argv(packaged=True) == [sys.executable]          # `<the app> <command> …`


def test_from_source_there_is_no_client_command_line():
    # Catches: a launcher written from source, which would put the app's interpreter ahead of the person's own `ade`.
    assert self_exec.client_argv(packaged=False) is None                     # nothing to write


def test_packaged_is_read_from_the_interpreter(monkeypatch):
    # Catches: `client_argv()` with no argument that does not ask whether this process is packaged.
    assert self_exec.client_argv() is None                                   # from source: `sys.frozen` absent
    monkeypatch.setattr(sys, "frozen", True, raising=False)                  # as a packaged interpreter has it
    assert self_exec.client_argv() == [sys.executable]                       # as this process is


def test_an_interpreter_that_cannot_name_itself_gives_an_empty_program(monkeypatch):
    # Catches: `[None]` handed on as a command line (`sys.executable` may be None), which the launcher could not
    # refuse by its own rule (an empty or relative program).
    monkeypatch.setattr(sys, "executable", None)                             # «the real path cannot be found»
    assert self_exec.client_argv(packaged=True) == [""]                      # refused by the launcher's write
