"""`usecases/folders.FolderPicker`, the use case of `pick-folder`: where the system's folder dialog
opens, and what it answers. Over the fake dialog and the fake disk; no helper runs, no window opens. Expected values
are written out here, never produced by the code under test.
"""
import asyncio                                                               # the use case is async
from pathlib import Path                                                     # the fake environment's folders

import pytest                                                                # an expected refusal

from ade.adapters.folder_dialog import COULD_NOT_OPEN, FolderDialogError     # the refusal's type and words
from ade.usecases.folders import FolderPicker                                # under test
from tests.fakes.env import FakeEnv                                          # the home
from tests.fakes.folder_dialog import FakeFolderDialog                       # the dialog, made up
from tests.fakes.fs_reader import FakeFsReader                               # a disk in memory

HOME = "/home/user"                                                          # the made-up home


def picker(tmp_path, outcomes=((0.0, None, None),)):
    """A picker over a home holding `work/kiln`, its dialog answering `outcomes` in turn."""
    dialog, fs = FakeFolderDialog(), FakeFsReader(HOME)                      # the fakes
    fs.add_dir("work/kiln")                                                  # a folder under the home
    dialog.outcomes = list(outcomes)                                         # what each opening does
    return FolderPicker(dialog, fs, FakeEnv(tmp_path, home=Path(HOME))), dialog


def test_where_the_dialog_opens(tmp_path):
    # Catches: the dialog opened at a text that is no folder (the system's dialog would fall back anywhere), `~` not
    # read against the home, or a relative text read against the backend's own folder.
    p, dialog = picker(tmp_path)                                             # cancels each time
    for typed in (None, "", "~/work/", "~/work/kiln", "~/work/ki", "/home/user/work", "relative/x", "~/nowhere/x"):
        asyncio.run(p.pick(typed))                                           # one opening each
    assert dialog.asked == [HOME, HOME, "/home/user/work", "/home/user/work/kiln", "/home/user/work",
                            "/home/user/work", HOME, HOME]


def test_a_chosen_folder_absolute_and_as_read_a_cancel_and_a_refusal(tmp_path):
    # Catches: a folder handed to the page without the form the field draws (`~/…`), a cancel read as a folder, or the
    # dialog's refusal swallowed.
    p, _dialog = picker(tmp_path, [(0.0, "/home/user/work/kiln", None), (0.0, None, None),
                                   (0.0, None, COULD_NOT_OPEN)])             # chosen, cancelled, failed
    assert asyncio.run(p.pick("~/")) == {"path": "/home/user/work/kiln", "shown": "~/work/kiln"}
    assert asyncio.run(p.pick(None)) == {"path": None}                       # cancelled: nothing
    with pytest.raises(FolderDialogError, match="^the folder dialog could not open$"):  # the words, as given
        asyncio.run(p.pick(None))
