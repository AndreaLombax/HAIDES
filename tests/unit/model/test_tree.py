"""`model/tree`: directory entries → nodes, change events → the listing to read again, marks (a rename
arrives as one `added` and one `deleted`)."""
import pytest                                                                # tables of cases

from ade.model import tree                                                   # under test
from ade.model.changes import FileEntry, Status                              # what the status call gives
from ade.model.settings import HIDDEN_FOLDERS                                # the folders hidden from the start
from ade.model.tree import DIR, FILE, LINK, DirEntry, FsEvent, Listing, Node  # the records

ROOT = "/home/user/project-1"                                                # the tree's root, made up
LISTED = {"", "src", "src/deep"}                                             # what the tree has listed so far


def test_nodes_sorted_hidden_left_out():
    """Directories first, then files and links, by name without regard to case; hidden folders left out."""
    entries = [DirEntry("b.py", FILE), DirEntry(".git", DIR), DirEntry("Zeta", DIR), DirEntry("alpha", DIR),
               DirEntry("A.md", FILE), DirEntry("node_modules", DIR), DirEntry("link", LINK, outside=True),
               DirEntry(".claude", DIR)]                                     # one level of a checkout
    assert tree.nodes_from_listing("", entries, HIDDEN_FOLDERS, 500) == Listing((
        Node(".claude", ".claude", DIR), Node("alpha", "alpha", DIR), Node("Zeta", "Zeta", DIR),
        Node("A.md", "A.md", FILE), Node("b.py", "b.py", FILE), Node("link", "link", LINK, outside=True)), 0)


def test_hidden_by_path_and_by_name_at_any_depth():
    """`.claude/worktrees` hides that path only; `node_modules` hides the name in any folder."""
    inside = [DirEntry("worktrees", DIR), DirEntry("settings.json", FILE)]   # the folder `.claude`
    assert [n.path for n in tree.nodes_from_listing(".claude", inside, HIDDEN_FOLDERS, 500).nodes] == [
        ".claude/settings.json"]                                             # the worktrees folder left out
    deep = [DirEntry("worktrees", DIR), DirEntry("node_modules", DIR), DirEntry("x.py", FILE)]  # `src/`
    assert [n.path for n in tree.nodes_from_listing("src/", deep, HIDDEN_FOLDERS, 500).nodes] == [
        "src/worktrees", "src/x.py"]                                         # `worktrees` is hidden only under .claude


def test_cap_counts_the_rest():
    """Cut at the cap after sorting; how many more there are is counted."""
    entries = [DirEntry(f"f{i:02d}", FILE) for i in range(7)] + [DirEntry("d", DIR)]  # eight names
    listing = tree.nodes_from_listing("x", entries, (), 3)                   # a cap of three
    assert [n.path for n in listing.nodes] == ["x/d", "x/f00", "x/f01"] and listing.more == 5  # the rest counted
    assert tree.nodes_from_listing("x", entries, (), 0) == Listing((), 8)    # nothing listed, all counted
    assert tree.nodes_from_listing("x", [], (), 3) == Listing((), 0)         # an empty folder


@pytest.mark.parametrize("event, expected", [
    (FsEvent("added", ROOT + "/new.py"), ""),                                # a create at the root
    (FsEvent("added", ROOT + "/src/deep/new.py"), "src/deep"),               # a create deeper down
    (FsEvent("deleted", ROOT + "/src/old.py"), "src"),                       # a delete
    (FsEvent("deleted", ROOT + "/src/deep"), "src"),                         # a folder deleted: its parent
    (FsEvent("added", ROOT + "/other/x.py"), None),                          # a folder never listed
    (FsEvent("modified", ROOT + "/src/a.py"), None),                         # a modify changes no listing
    (FsEvent("added", "/home/user/project-10/x.py"), None),                  # a sibling with the same prefix
    (FsEvent("deleted", "/tmp/x.py"), None),                                 # outside the root
    (FsEvent("deleted", ROOT), ""),                                          # the root itself
    (FsEvent("added", ROOT + "/src/../src/n.py"), "src"),                    # `..` folded
])
def test_apply_event_names_the_listing_to_read_again(event, expected):
    """The listed parent of an added or deleted path; None for a modify, an unlisted folder or outside the root."""
    # Catches: a create or a delete that leaves the tree stale, or a re-read of a folder outside the checkout.
    assert tree.apply_event(LISTED, ROOT, event) == expected                 # written out above


def test_a_rename_is_one_added_and_one_deleted():
    """A rename across folders reads both folders again."""
    # Catches: a rename that updates only one side (the old name lingers or the new one never shows).
    events = [FsEvent("deleted", ROOT + "/src/a.py"), FsEvent("added", ROOT + "/src/deep/a.py")]  # src → src/deep
    assert [tree.apply_event(LISTED, ROOT, e) for e in events] == ["src", "src/deep"]  # both read again


def test_unknown_event_kind_raises():
    """An event outside the vocabulary is a broken adapter, said so."""
    with pytest.raises(ValueError):                                          # never ignored
        tree.apply_event(LISTED, ROOT, FsEvent("renamed", ROOT + "/a.py"))   # not one of the three


def test_mark_changes():
    """Each changed file its mark, a folder `modified` when something under it changed; the cut count kept."""
    listing = Listing((Node("src", "src", DIR), Node("docs", "docs", DIR), Node("sub", "sub", DIR),
                       Node("new", "new", DIR), Node("a.py", "a.py", FILE), Node("b.py", "b.py", FILE),
                       Node("c.py", "c.py", FILE), Node("r.py", "r.py", FILE), Node("q.py", "q.py", FILE)), 4)
    entries = [FileEntry("a.py", Status.MODIFIED), FileEntry("b.py", Status.UNTRACKED),
               FileEntry("src/x.py", Status.DELETED), FileEntry("r.py", Status.RENAMED, old_path="docs/r.py"),
               FileEntry("sub", Status.SUBMODULE, drawable=False), FileEntry("new/", Status.UNTRACKED),
               FileEntry("q.py", Status.CONFLICT, drawable=False)]           # one of each kind
    marked = tree.mark_changes(listing, entries)                             # the same nodes, marked
    assert [(n.path, n.mark) for n in marked.nodes] == [
        ("src", "modified"), ("docs", "modified"), ("sub", "modified"), ("new", "added"), ("a.py", "modified"),
        ("b.py", "added"), ("c.py", None), ("r.py", "added"), ("q.py", "modified")]  # written out
    assert marked.more == 4                                                  # unchanged
    inner = Listing((Node("f.py", "new/f.py", FILE), Node("g", "new/g", DIR)), 0)  # inside the untracked folder
    assert [n.mark for n in tree.mark_changes(inner, entries).nodes] == ["added", "added"]  # all of it new
