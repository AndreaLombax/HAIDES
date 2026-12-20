"""`adapters.client_launcher`: the client's launcher, written in the test's own folder and run for
real BY ITS PATH (never through `sh`: that would pass with a wrong mode or no `#!` line), on a stand-in program
written beside it that prints each argument it gets between `<` and `>`, one a line. Nothing of the person's is read or
run: no `ade`, no `claude`, no shell of theirs."""
import os                                                                    # the umask, the modes
import stat                                                                  # a mode, read
import subprocess                                                            # the launcher, run
from pathlib import Path                                                     # the test's files

import pytest                                                                # the umasks

from ade.adapters import client_launcher                                     # under test
from ade.cli import ade as client                                            # the client's exit codes

PRINTS_ARGS = "#!/bin/sh\nfor a in \"$@\"; do printf '<%s>\\n' \"$a\"; done\n"  # each argument, delimited
LINE = ("haides: the app that wrote this command is not running, or was moved or removed: start the app, then run "
        "the command again\n")                                               # the one line, as it must read


def stand_in(folder: Path) -> Path:
    """The stand-in program `folder/program`, made with its folder."""
    folder.mkdir(parents=True, exist_ok=True)                                # the test's own
    program = folder / "program"                                             # the client's place
    program.write_text(PRINTS_ARGS, encoding="utf-8")                        # prints what it got
    program.chmod(0o755)                                                     # runnable
    return program                                                           # its path


def ran(launcher: Path, *args: str) -> subprocess.CompletedProcess:
    """The launcher run by its path, with `args`; its result, whole."""
    return subprocess.run([str(launcher), *args], capture_output=True, text=True, timeout=30, check=False)


def leftovers(folder: Path) -> "list[str]":
    """The names in `folder` (none when it is not a folder)."""
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []  # temporary files show here


def test_the_launchers_text_is_the_fixed_form_with_every_word_quoted(tmp_path):
    # Catches: a word written unquoted (a path with a space or a quote would split or break the script), another
    # form than the module's, or the line or the code changed.
    folder = tmp_path / "bin"                                                # the launcher's folder
    made = client_launcher.write(folder, ["/opt/A Pp/it's/ade", "--a b"])    # a made-up program, never run
    assert made == client_launcher.Outcome("written")                        # written
    assert (folder / "haides").read_text(encoding="utf-8") == (
        "#!/bin/sh\n"
        "[ -e '/opt/A Pp/it'\"'\"'s/ade' ] || { printf '%s\\n' 'haides: the app that wrote this command is not running, "
        "or was moved or removed: start the app, then run the command again' >&2; exit 2; }\n"
        "exec '/opt/A Pp/it'\"'\"'s/ade' '--a b' \"$@\"\n")                   # the module's fixed form


def test_the_gone_code_is_the_clients_own_no_backend_code():
    # Catches: a «gone» launcher that ends with a code the client gives another meaning to.
    assert client_launcher.GONE_CODE == client.EXIT_NO_BACKEND == 2          # «no backend runs»


@pytest.mark.parametrize("args, printed", [
    (("a b", "it's", "", "-x"), "<a b>\n<it's>\n<>\n<-x>\n"),                # a space, a quote, empty, a dash
    ((), ""),                                                                # none at all
])
def test_the_arguments_arrive_unchanged(tmp_path, args, printed):
    # Catches: `$*` or an unquoted `$@` (a space splits, an empty argument vanishes), an argument taken for an option
    # of the script, or a stray argument added when there is none.
    program = stand_in(tmp_path / "app")                                     # prints its arguments
    assert client_launcher.write(tmp_path / "bin", [str(program)]).state == "written"
    done = ran(tmp_path / "bin" / "haides", *args)                              # by its path
    assert (done.returncode, done.stdout, done.stderr) == (0, printed, "")   # every argument as given


def test_a_program_path_with_a_space_and_a_quote_and_a_word_of_its_own(tmp_path):
    # Catches: the program's path or a word of the command line written unquoted.
    program = stand_in(tmp_path / "my app's folder")                         # a space and a single quote
    assert client_launcher.write(tmp_path / "bin", [str(program), "first word"]).state == "written"
    done = ran(tmp_path / "bin" / "haides", "then")                             # by its path
    assert (done.returncode, done.stdout, done.stderr) == (0, "<first word>\n<then>\n", "")


def test_the_program_gone_says_the_one_line_and_ends_with_two(tmp_path):
    # Catches: a launcher that runs a program that is gone (the shell's own «not found», 127, and no word of why).
    program = stand_in(tmp_path / "app")                                     # there when written
    client_launcher.write(tmp_path / "bin", [str(program)])                  # the launcher
    program.unlink()                                                         # the app gone (an AppImage closed)
    done = ran(tmp_path / "bin" / "haides", "state")                            # as a session runs it
    assert (done.returncode, done.stdout, done.stderr) == (2, "", LINE)      # the one line, the code, no output


@pytest.mark.parametrize("umask", [0o022, 0o077])
def test_the_modes_do_not_depend_on_the_umask(tmp_path, umask):
    # Catches: a mode left to the umask (a file made 0600 by `mkstemp`, or 0700 under 077), or a folder made 0755.
    old = os.umask(umask)                                                    # as a person's session may have it
    try:
        made = client_launcher.write(tmp_path / "data" / "bin", ["/opt/app/ade"])  # the folder made here
    finally:
        os.umask(old)                                                        # the test's own again
    mode = lambda p: stat.S_IMODE(p.stat().st_mode)                          # the permission bits
    assert made.state == "written"                                           # written
    assert (mode(tmp_path / "data" / "bin" / "haides"), mode(tmp_path / "data" / "bin")) == (0o755, 0o700)


def test_a_second_write_replaces_the_first_and_leaves_no_temporary_file(tmp_path):
    # Catches: a second start that appends, keeps the old program, or leaves its temporary file beside the launcher.
    folder = tmp_path / "bin"                                                # the launcher's folder
    first, second = stand_in(tmp_path / "one"), stand_in(tmp_path / "two")   # two programs
    client_launcher.write(folder, [str(first)])                              # the first start
    assert client_launcher.write(folder, [str(second)]).state == "written"   # the next start
    assert str(second) in (folder / "haides").read_text(encoding="utf-8")       # the new program
    assert str(first) not in (folder / "haides").read_text(encoding="utf-8")    # not the old one
    assert leftovers(folder) == ["haides"]                                      # nothing else


def test_a_failure_in_the_middle_keeps_the_old_launcher_whole(tmp_path, monkeypatch):
    # Catches: a write that truncates the launcher in place, or leaves its temporary file, when the rename fails.
    folder, program = tmp_path / "bin", stand_in(tmp_path / "app")           # the launcher's folder; a program
    client_launcher.write(folder, [str(program)])                            # the old launcher
    before = (folder / "haides").read_bytes()                                   # as it was

    def refused(_src, _dst):
        raise OSError("the rename failed")                                   # as a full disk would
    monkeypatch.setattr(client_launcher.os, "replace", refused)              # the rename replaced
    made = client_launcher.write(folder, ["/opt/other/ade"])                 # the next start
    assert made == client_launcher.Outcome("failed", "OSError")              # said by its type name
    assert (folder / "haides").read_bytes() == before and leftovers(folder) == ["haides"]  # whole; no temporary file
    assert ran(folder / "haides", "x").stdout == "<x>\n"                        # and still runs


@pytest.mark.parametrize("program, error", [
    ("", "no absolute program"),                                             # `sys.executable` may be empty
    ("bin/ade", "no absolute program"),                                      # or relative
])
def test_no_absolute_program_writes_nothing(tmp_path, program, error):
    # Catches: a launcher whose program is resolved from the session's working folder, or a script with no program.
    made = client_launcher.write(tmp_path / "bin", [program])                # refused before anything
    assert made == client_launcher.Outcome("failed", error) and not (tmp_path / "bin").exists()


def test_a_separator_in_the_folder_writes_nothing(tmp_path):
    # Catches: a folder that would become two bogus entries once put on the PATH.
    folder = tmp_path / "a:b" / "bin"                                        # a `:` in the path
    made = client_launcher.write(folder, ["/opt/app/ade"])                   # refused before anything
    assert made == client_launcher.Outcome("failed", "separator in folder") and not (tmp_path / "a:b").exists()


def test_a_file_where_the_folder_should_be(tmp_path):
    # Catches: an error raised into the backend's start, or a launcher written somewhere else.
    (tmp_path / "bin").write_text("a file", encoding="utf-8")                # where the folder should be
    made = client_launcher.write(tmp_path / "bin", ["/opt/app/ade"])         # cannot be made
    assert made == client_launcher.Outcome("failed", "NotADirectoryError")   # its type name, never its path
    assert leftovers(tmp_path) == ["bin"] and (tmp_path / "bin").read_text(encoding="utf-8") == "a file"


def test_a_folder_that_cannot_be_written(tmp_path):
    # Catches: an error raised into the backend's start when the folder's mode forbids the write.
    (tmp_path / "bin").mkdir(mode=0o500)                                     # read and enter only
    try:
        made = client_launcher.write(tmp_path / "bin", ["/opt/app/ade"])     # cannot be written
        assert made == client_launcher.Outcome("failed", "PermissionError") and leftovers(tmp_path / "bin") == []
    finally:
        (tmp_path / "bin").chmod(0o700)                                      # pytest may remove it again


def test_a_launcher_that_cannot_be_run_is_removed_and_said_noexec(tmp_path, monkeypatch):
    # Catches: a folder mounted noexec put on the PATH: the program search would skip it without a word and run the
    # NEXT `ade` it finds (for a deb or an rpm, the window program).
    monkeypatch.setattr(client_launcher.os, "access", lambda _path, _mode: False)  # as on a noexec mount
    made = client_launcher.write(tmp_path / "bin", ["/opt/app/ade"])         # written, then found not runnable
    assert made == client_launcher.Outcome("failed", "noexec") and leftovers(tmp_path / "bin") == []


def test_from_source_nothing_is_written(tmp_path):
    # Catches: a launcher written from source, where the client is the `ade` of whoever runs it.
    assert client_launcher.write(tmp_path / "bin", None) == client_launcher.Outcome("none")
    assert not (tmp_path / "bin").exists()                                   # not even the folder


def test_an_outcomes_fields_carry_the_error_with_a_failure_only():
    # Catches: an `error` field written on a success (the log's line would say `error: null`).
    assert client_launcher.Outcome("written").fields() == {"state": "written"}
    assert client_launcher.Outcome("none").fields() == {"state": "none"}
    assert client_launcher.Outcome("failed", "noexec").fields() == {"state": "failed", "error": "noexec"}
