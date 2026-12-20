"""The system's folder dialog, for `adapters.folder_dialog`. Run by the Python the app's own
environment was made from (`sys._base_executable`: on the machine it is built for, the system's, which has the
desktop's GTK 4 through `gi`; the app's environment has not), isolated (`-I`), by its path, as a file:

    <base python> -I _folder_dialog_gtk.py --check     exit 0 when GTK 4 and its folder dialog can be used, else 1;
                                                      no window is opened
    <base python> -I _folder_dialog_gtk.py <folder>    the folder dialog, opened at <folder>: the chosen folder's
                                                      absolute path on one line and exit 0; cancelled, nothing and
                                                      exit 1; any failure, its words on standard error and exit 2

It imports nothing of `ade` and nothing outside the standard library and `gi`, and `gi` only inside its functions (the
app's own interpreter can read this file without having `gi`). It ends when its standard input closes (the backend
ended, or its bound was reached): the dialog is closed with it.
"""
from __future__ import annotations

import os                                                                    # a folder; the path's bytes
import sys                                                                   # the arguments, the pipes, the exit code
import threading                                                             # the watch on standard input

CHOSEN, CANCELLED, FAILED = 0, 1, 2                                          # the exit codes the adapter reads
TITLE = "Choose a folder"                                                    # the dialog's title
CLOSE_GRACE_MS = 500                                                         # a cancelled dialog's close goes out first
DIALOG_ERRORS = "gtk-dialog-error-quark"                                     # the domain of GtkDialogError


def _gtk():
    """GTK 4 through `gi`: (Gio, GLib, Gtk). Raises when it cannot be had (no `gi`, no GTK 4, no display)."""
    import gi                                                                # the desktop's bindings
    gi.require_version("Gtk", "4.0")                                         # GTK 4, never another
    from gi.repository import Gio, GLib, Gtk                                 # loading Gtk connects to the display
    if not hasattr(Gtk, "FileDialog"):                                       # GTK 4.10 and later
        raise ImportError("this GTK 4 has no FileDialog")                    # said by the check
    return Gio, GLib, Gtk                                                    # the three modules used


def check() -> int:
    """`--check`: whether the dialog can be used here; nothing is opened."""
    try:
        _gtk()                                                               # imported, required, connected
    except Exception as error:                                               # noqa: BLE001 — any reason means «none»
        print(f"no folder dialog: {error}", file=sys.stderr)                 # the adapter logs it once
        return CANCELLED                                                     # 1: not available
    return CHOSEN                                                            # 0: available


def _on_input_end(stop) -> None:
    """Read standard input until it closes (nothing is ever sent), then call `stop` on the dialog's loop. The
    descriptor is read itself, never `sys.stdin`'s buffer: a thread blocked in a buffered read holds the buffer's
    lock, and the interpreter then aborts at its shutdown instead of giving the exit code (Python 3.14: «could not
    acquire lock for <_io.BufferedReader name='<stdin>'> at interpreter shutdown», and the chosen folder is
    lost)."""
    try:
        while os.read(0, 4096):                                              # only the end matters
            pass                                                             # ignored
    except OSError:                                                          # closed under the read, or unreadable
        pass                                                                 # the same end
    finally:                                                                 # closed, or unreadable
        stop()                                                               # the dialog goes


def _leave(code: int) -> None:
    """End the process with `code`, now: what was printed is flushed, then the interpreter's shutdown is skipped
    (the watcher thread may still be blocked in its read, and nothing else is left to close)."""
    for stream in (sys.stdout, sys.stderr):                                  # the path's line, a failure's words
        try:
            stream.flush()                                                   # read by the adapter before the code
        except (OSError, ValueError):                                        # a pipe already closed by the backend
            pass                                                             # nothing left to say
    os._exit(code)                                                           # the exit code the adapter reads


def _said(path: str) -> int:
    """Print the chosen folder's path on one line; a path holding a line end cannot be said so."""
    data = os.fsencode(path)                                                 # its bytes, as the disk has them
    if b"\n" in data or not data.startswith(b"/"):                           # not one absolute line
        print("the chosen folder's path cannot be given on one line", file=sys.stderr)  # said
        return FAILED                                                        # the adapter: could not open
    sys.stdout.buffer.write(data + b"\n")                                    # the one line
    sys.stdout.buffer.flush()                                                # read at once
    return CHOSEN                                                            # 0


def choose(start: str) -> int:
    """Open the folder dialog at `start` and wait for it on a GLib loop; the exit code."""
    Gio, GLib, Gtk = _gtk()                                                  # raises when GTK 4 is not there
    loop, cancel, outcome = GLib.MainLoop(), Gio.Cancellable(), {"code": CANCELLED, "path": None}
    dialog = Gtk.FileDialog(title=TITLE, modal=True)                         # the system's own (the portal's)
    if os.path.isdir(start):                                                 # where it opens
        dialog.set_initial_folder(Gio.File.new_for_path(start))              # the field's folder, or the home

    def done(_source, result) -> None:
        """The dialog answered: a folder, a cancel, or a failure."""
        try:
            folder = dialog.select_folder_finish(result)                     # raises on cancel and failure
            outcome["path"] = folder.get_path() if folder is not None else None  # a local folder's path
            outcome["code"] = CHOSEN if outcome["path"] else FAILED          # a folder with no local path: failed
        except GLib.Error as error:                                          # dismissed, cancelled, failed
            dismissed = error.domain == DIALOG_ERRORS and error.code == int(Gtk.DialogError.DISMISSED)  # the person's
            gone = dismissed or cancel.is_cancelled()                        # or the backend's
            outcome["code"] = CANCELLED if gone else FAILED                  # a cancel says nothing
            if not gone:                                                     # a failure is said
                print(f"the folder dialog failed: {error.message}", file=sys.stderr)
        finally:
            loop.quit()                                                      # whatever happened

    def stop() -> None:
        """Standard input closed: close the dialog, then end the loop shortly after."""
        GLib.idle_add(lambda: (cancel.cancel(), GLib.timeout_add(CLOSE_GRACE_MS, loop.quit), False)[-1])

    dialog.select_folder(None, cancel, done)                                 # no parent window: the desktop's own
    threading.Thread(target=_on_input_end, args=(stop,), daemon=True).start()  # the backend's end ends it
    loop.run()                                                               # until answered or stopped
    return _said(outcome["path"]) if outcome["code"] == CHOSEN else outcome["code"]


def main(argv: list[str]) -> int:
    """`--check`, or one folder; any failure is said on standard error with exit code 2."""
    try:
        if argv == ["--check"]:                                              # the start's one bounded check
            return check()                                                   # 0 or 1
        if len(argv) != 1:                                                   # one folder, nothing else
            print("usage: _folder_dialog_gtk.py --check | <folder>", file=sys.stderr)
            return FAILED                                                    # refused
        return choose(argv[0])                                               # 0, 1 or 2
    except Exception as error:                                               # noqa: BLE001 — never read as a cancel
        print(f"the folder dialog could not open: {type(error).__name__}: {error}", file=sys.stderr)
        return FAILED                                                        # 2


if __name__ == "__main__":                                                   # run by its path, as a file
    _leave(main(sys.argv[1:]))                                               # its exit code, whatever a thread does
