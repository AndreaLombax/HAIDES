"""Contract of `adapters.env`: every value read from a made-up environment, never from the person's own (except the
one test that proves `Env()` reads the process environment, on a variable the test sets itself)."""
import os                                                                    # the account's uid
import pwd                                                                   # the account's home folder
from pathlib import Path                                                     # folders

import pytest                                                                # parametrised fakes

from ade.adapters.env import PTY_TERM, SESSION_NAMES, TERMINAL_NAMES, AppDirs, Env  # under test
from tests.fakes.env import FakeEnv                                          # the fake, same promise on the pty


def test_config_dir_honours_claude_config_dir():
    """`CLAUDE_CONFIG_DIR` wins; unset or empty, it is `$HOME/.claude`.
    Would catch: assuming `~/.claude` on a machine where the variable points elsewhere (this one)."""
    assert Env({"HOME": "/h", "CLAUDE_CONFIG_DIR": "/h/Documents/claude"}).config_dir() == Path("/h/Documents/claude")
    assert Env({"HOME": "/h"}).config_dir() == Path("/h/.claude")            # the documented default
    assert Env({"HOME": "/h", "CLAUDE_CONFIG_DIR": ""}).config_dir() == Path("/h/.claude")  # empty is unset


def test_app_dirs_follow_xdg_with_their_fallbacks():
    """The three folders follow the XDG variables; unset, empty or relative ones fall back; with no runtime
    directory the control file goes to the data folder. Would catch: writing outside the app's folders."""
    env = Env({"HOME": "/h", "XDG_CONFIG_HOME": "/c", "XDG_DATA_HOME": "/d", "XDG_RUNTIME_DIR": "/run/user/1"})
    assert env.app_dirs() == AppDirs(config=Path("/c/haides"), data=Path("/d/haides"), runtime=Path("/run/user/1/haides"),
                                     home=Path("/h"))                        # every variable used
    bare = Env({"HOME": "/h", "XDG_CONFIG_HOME": "", "XDG_DATA_HOME": "relative/data"})  # invalid values
    assert bare.app_dirs() == AppDirs(config=Path("/h/.config/haides"), data=Path("/h/.local/share/haides"),
                                      runtime=Path("/h/.local/share/haides"), home=Path("/h"))  # the fallbacks


def test_home_without_a_usable_home_variable_is_the_accounts():
    """With no `HOME` (or a relative one) the home is the account's, never the current folder.
    Would catch: folders created under wherever the backend happened to start."""
    account = Path(pwd.getpwuid(os.getuid()).pw_dir)                         # the password database's answer
    assert Env({}).app_dirs().home == account and Env({"HOME": "rel"}).config_dir() == account / ".claude"


def test_home_is_public_and_is_the_home_the_list_is_read_from():
    """`Env.home()`: `$HOME` as written when absolute (a link in it is not resolved here), else the account's; the
    same folder `app_dirs().home` names. Would catch: two readings of the home that disagree."""
    account = Path(pwd.getpwuid(os.getuid()).pw_dir)                         # the password database's answer
    assert Env({"HOME": "/home/anna"}).home() == Path("/home/anna")          # as the environment gives it
    assert Env({}).home() == account and Env({"HOME": "rel"}).home() == account  # unusable: the account's
    assert Env({"HOME": "/h"}).home() == Env({"HOME": "/h"}).app_dirs().home  # one home
    assert FakeEnv(Path("/t")).home() == Path("/t/home") and FakeEnv(Path("/t"), home=Path("/home/user")).home() \
        == Path("/home/user")                                                # the fake's, made up


def test_caller_session_id_is_the_variable_or_none():
    """The session that runs `ade <command>`, or None for a script; an empty value names nobody.
    Would catch: an empty string recorded as a caller."""
    assert Env({"CLAUDE_CODE_SESSION_ID": "sid-1"}).caller_session_id() == "sid-1"   # a session
    assert Env({}).caller_session_id() is None and Env({"CLAUDE_CODE_SESSION_ID": ""}).caller_session_id() is None


def test_pty_environment_keeps_the_launchers_and_drops_terminal_and_session_names():
    """Every terminal-identity name (listed or by prefix) and the seven session variables are removed; `TERM`
    and `COLORTERM` are the widget's; everything else, `CLAUDE_CONFIG_DIR` included, is kept; the source is not
    changed. Would catch: a session believing it runs in GNOME Terminal, or inheriting the launcher's session."""
    source = {name: "x" for name in SESSION_NAMES | TERMINAL_NAMES}           # every name that must go
    source.update({"VTE_SOMETHING_NEW": "1", "KITTY_LISTEN_ON": "1", "TMUX_TMPDIR": "/t", "TERM": "dumb",
                   "PATH": "/usr/bin", "HOME": "/h", "LANG": "it_IT.UTF-8", "CLAUDE_CONFIG_DIR": "/h/c",
                   "CLAUDE_CODE_USE_BEDROCK": "0"})                          # prefixed ones, and ones to keep
    before = dict(source)                                                    # to prove the source is untouched
    assert Env(source).pty_environment() == {"PATH": "/usr/bin", "HOME": "/h", "LANG": "it_IT.UTF-8",
                                             "CLAUDE_CONFIG_DIR": "/h/c", "CLAUDE_CODE_USE_BEDROCK": "0",
                                             "TERM": "xterm-256color", "COLORTERM": "truecolor"}
    assert source == before                                                  # a copy was made
    assert SESSION_NAMES == {"CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_CHILD_SESSION",
                             "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN",
                             "CLAUDE_JOB_DIR"}                               # the seven a session sets, written out


def test_env_with_no_mapping_reads_the_process_environment(monkeypatch, tmp_path):
    """`Env()` reads the process's own environment at each call (the launcher's case).
    Would catch: an environment frozen at construction, or one read from somewhere else."""
    env = Env()                                                              # built before the change
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))                   # a value only this test sets
    assert env.config_dir() == tmp_path                                      # read at the call


@pytest.mark.parametrize("make", [lambda root: Env({"HOME": str(root), "VTE_VERSION": "1", "CLAUDECODE": "1"}),
                                  FakeEnv], ids=["real", "fake"])
def test_pty_environment_promise_holds_for_the_fake_too(make, tmp_path):
    """Both give the widget's terminal names and none of the removed ones.
    Would catch: a fake whose pty environment tests could not tell from a leaking one."""
    environment = make(tmp_path).pty_environment()                           # the environment of a pty
    assert {k: environment[k] for k in PTY_TERM} == {"TERM": "xterm-256color", "COLORTERM": "truecolor"}
    assert not (set(environment) & (SESSION_NAMES | TERMINAL_NAMES))         # nothing removed is there
