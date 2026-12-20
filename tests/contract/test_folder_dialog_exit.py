"""The real folder dialog's helper ends with its exit code while its watcher thread still reads standard input
(a helper that aborts at the interpreter's shutdown loses the chosen folder).
The helper's file is loaded as a module by an isolated child of this interpreter and only two of its functions are
called (`_on_input_end`, `_leave`): nothing of GTK is imported, no window is opened. Standard input is a pipe this
test keeps open, as the backend keeps it while a dialog is shown.
"""
import subprocess                                                            # the child, its exit code
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the helper's file

import pytest                                                                # the two ways out

from ade.adapters import _folder_dialog_gtk                                  # where the helper's file is

HELPER = str(Path(_folder_dialog_gtk.__file__).resolve())                    # run by its path, as the adapter runs it
CHILD = """import importlib.util, sys, threading, time
spec = importlib.util.spec_from_file_location("helper", sys.argv[1])
helper = importlib.util.module_from_spec(spec); spec.loader.exec_module(helper)
threading.Thread(target=helper._on_input_end, args=(lambda: None,), daemon=True).start()
time.sleep(0.3)
print("made-up/chosen")
{leave}
"""                                                                          # the watcher blocked in its read, then the end


@pytest.mark.parametrize("leave", ["helper._leave(3)", "sys.exit(3)"])       # the helper's way out; the interpreter's own
def test_the_helper_gives_its_exit_code_while_its_watcher_still_reads(leave):
    child = subprocess.Popen([sys.executable, "-I", "-c", CHILD.format(leave=leave), HELPER],  # isolated, as the adapter
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        code = child.wait(timeout=30)                                        # standard input stays open meanwhile
        said, errors = child.stdout.read().decode(), child.stderr.read().decode()  # the line; nothing else
    finally:
        if child.poll() is None:                                             # it never ended
            child.kill()                                                     # ended by the test
            child.wait()                                                     # and reaped
        for pipe in (child.stdin, child.stdout, child.stderr):               # the three pipes
            pipe.close()                                                     # closed
    assert code == 3, errors                                                 # the code, never an abort (-6)
    assert said == "made-up/chosen\n"                                        # what was printed arrived
    assert "Fatal Python error" not in errors                                # no abort at the shutdown
