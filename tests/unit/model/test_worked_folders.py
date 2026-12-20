"""Which folders a session's worked paths are looked for checkouts in (`model.worked_folders.candidates`), and which
checkouts are listed (`keep`). Pure. Every expected value is written out here."""
from ade.model.worked_folders import TEMP_FOLDERS, WORKED_FOLDERS_MAX, candidates, keep  # under test

CONFIG = "/home/u/.claude-made-up"                                           # a made-up config folder
IGNORED = (f"{CONFIG}/projects",)                                            # its transcripts and memory


def test_candidates_in_order_without_temp_and_transcripts():
    # Catches: folders out of the order of first work, a scratch file under `/tmp` (or `/var/tmp`, `/dev/shm`) or a
    # memory file under `<config>/projects` making a folder a candidate, a repository under the config folder
    # dropped with it, a `..` left unfolded, or a prefix compared as text (`/u/p-10` read as under `/u/p-1`).
    paths = ["/home/u/clone-1/src/a.py", "/home/u/clone-1/src/b.py", "/tmp/claude-1000/x/plan.md",
             "/var/tmp/y.txt", "/dev/shm/z", f"{CONFIG}/projects/-home-u-p/memory/m.md", f"{CONFIG}/repo-1/src/c.py",
             "/home/u/p-1/sub/../d.py", "/tmp/../home/u/lifted/e.py", "/tmpx/f.py", "relative/g.py", ""]
    assert candidates(paths, IGNORED) == ("/home/u/clone-1/src", f"{CONFIG}/repo-1/src", "/home/u/p-1",
                                          "/home/u/lifted", "/tmpx")
    assert candidates(["/u/p-10/a.py", "/u/p-1/b.py", "/u/p-1/c/d.py"], ("/u/p-1",)) == ("/u/p-10",)
    assert TEMP_FOLDERS == ("/tmp", "/var/tmp", "/dev/shm")


def test_keep_lists_other_checkouts_only_the_first_five():
    # Catches: the session's own checkout or one of its worktrees listed as a folder worked in, a checkout listed
    # twice, or more than five listed (the list shows eight rows).
    tops = ["/r/own", "/r/side", "/c/1", "/c/1", "/c/2", "/c/3", "/c/4", "/c/5", "/c/6"]
    assert keep(tops, "/r/own", ("/r/own", "/r/side")) == ("/c/1", "/c/2", "/c/3", "/c/4", "/c/5")
    assert keep(["/r/own/vendor/lib"], "/r/own", ()) == ("/r/own/vendor/lib",)  # nested in the start folder: listed
    assert WORKED_FOLDERS_MAX == 5
