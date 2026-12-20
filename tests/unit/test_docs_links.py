"""The documents point at nothing that is gone: every file path a document names inside backticks exists in this tree.

The documents are the root's `*.md` (the README, the changelog), the public documents `docs/*.md` and, when the
folder exists, the build's diary (`DIARY`, its `*.md`); the public tree holds no diary, and the check then reads the
others alone. A public document's path is checked when it begins with `ade/`, `tests/`, `tools/`, `docs/`, `shell/`
or `packaging/`, or is one of the root files a document names (`product.json`, `pyproject.toml`, `CHANGELOG.md`,
`README.md`). The diary is checked on its own four trees (`ade/`, `tests/`, `tools/`, `docs/`), and inside it a
`docs/<name>.md` that names one of its seven files means that file in the diary's folder: the diary was written before it
moved there, and it is never edited.

The path is the backticked text up to the first space, `::` (a test's id follows), `:` before a digit (a line
number follows) or `#`; a trailing `.`, `,`, `;` or `)` is dropped. A folder counts when it exists. **A path given as
an example or a pattern is marked by a placeholder and skipped**: it holds `<` (`tests/fakes/scenes/<name>.py`), `*`
(a glob), `…` or `{`. A file that is gone is named in words, not as a backticked path.
"""
import re                                                                    # backticks and the path's end
from pathlib import Path                                                     # files

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
DIARY = "docs/diary"                                                         # the build's diary, when the tree holds it
DIARY_TREES = ("ade/", "tests/", "tools/", "docs/")                          # the trees the diary points into
PUBLIC_TREES = DIARY_TREES + ("shell/", "packaging/", "extras/")             # the trees a public document points into
ROOT_FILES = frozenset({"product.json", "pyproject.toml", "CHANGELOG.md", "README.md"})  # root files, by name
DIARY_FILES = frozenset({"decisions", "contracts", "followup", "look", "spike-findings", "gates", "manual-gates"})
OLD_PATH = re.compile(r"docs/([\w-]+)\.md")                                  # a diary file by the path it had before
TICKED = re.compile(r"`([^`\n]+)`")                                          # one backticked text, on one line
EXAMPLE = re.compile(r"[<*…{]")                                              # a placeholder: an example or a pattern
END = re.compile(r"\s|::|:(?=\d)|#")                                         # where the path itself ends


def public_documents(root: Path) -> "list[Path]":
    """The root's `*.md` and every `docs/*.md`, in a stable order: what the public tree holds."""
    return sorted(root.glob("*.md")) + sorted((root / "docs").glob("*.md"))  # never deeper than `docs/`


def diary(root: Path) -> "list[Path]":
    """Every `*.md` of the diary (`DIARY`), in a stable order; none when the tree holds no diary."""
    folder = root / DIARY                                                    # where the diary lives
    return sorted(folder.glob("*.md")) if folder.is_dir() else []            # absent: nothing of it to read


def documents(root: Path) -> "list[Path]":
    """The documents under the rule: the public ones, then the diary's when the tree holds it."""
    return public_documents(root) + diary(root)                              # the diary last


def path_of(ticked: str, in_diary: bool = False) -> "str | None":
    """The path a backticked text names, or None when it names none the rule checks or is an example; inside the
    diary, one of its seven files named by its old path is that file in the diary's folder."""
    if EXAMPLE.search(ticked):                                               # a placeholder
        return None                                                          # nothing to check
    path = END.split(ticked, maxsplit=1)[0].rstrip(".,;)")                   # the path alone
    if in_diary:                                                             # a line of the diary
        old = OLD_PATH.fullmatch(path)                                       # a document by its old path, maybe
        if old and old.group(1) in DIARY_FILES:                              # one of the seven
            return f"{DIARY}/{old.group(1)}.md"                              # where it lives now
        return path if path.startswith(DIARY_TREES) else None                # its own four trees only
    return path if path.startswith(PUBLIC_TREES) or path in ROOT_FILES else None  # a tree, or a root file


def gone(root: Path, files: "list[Path]") -> "list[str]":
    """`<document>:<line>: <path>` for each named path that does not exist under `root`."""
    out = []                                                                 # what points at nothing
    for doc in files:                                                        # each document
        rel = doc.relative_to(root).as_posix()                               # its path from the root
        in_diary = rel.startswith(DIARY + "/")                               # read by the diary's rule
        for number, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):  # each line
            for ticked in TICKED.findall(line):                              # each backticked text
                path = path_of(ticked, in_diary)                             # the path it names, if any
                if path and not (root / path).exists():                      # named, and not there
                    out.append(f"{rel}:{number}: {path}")                    # the document, the line, the path
    return out                                                               # empty when every path exists


def plant(root: Path, rel: str, text: str = "") -> None:
    """A made-up file at `rel` under `root`, its folders made."""
    path = root / rel                                                        # where it goes
    path.parent.mkdir(parents=True, exist_ok=True)                           # its folders
    path.write_text(text, encoding="utf-8")                                  # its text


def test_every_path_the_documents_name_exists():
    # Catches: a document that sends the reader to a file renamed, moved or removed, the diary's own included, or
    # a rule that reads neither the public documents nor the diary it finds.
    read = documents(REPO)                                                   # what the rule reads here
    public = {"README.md", "CHANGELOG.md", "docs/architecture.md", "docs/sessions.md", "docs/development.md"}
    assert {REPO / rel for rel in public} <= set(read)                       # the public documents are under the rule
    assert set(diary(REPO)) <= set(read)                                     # and the diary, when the tree holds it
    assert gone(REPO, read) == []                                            # nothing named is gone


def test_the_rule_reads_ids_lines_folders_and_skips_examples(tmp_path):
    # Catches: a rule that never fires, one that fires on a test's id, a line number, a folder or an example, or
    # one that checks words outside the trees.
    plant(tmp_path, "tools/here.py")                                         # one file that exists
    plant(tmp_path, "README.md", "`tools/here.py`, `tools/` and `tools/here.py:12`.\n")
    plant(tmp_path, "docs/a.md",
          "`tools/here.py::test_x[a-b]` and `tools/here.py#top`;\n"          # line 1: an id, an anchor: exist
          "`tools/gone.py` is named\n"                                       # line 2: gone
          "`tests/fakes/scenes/<name>.py`, `ade/web/*.css`, `docs/…`, `ade/{a,b}.py`\n"  # line 3: examples
          "`designs/made-up.md`, `.venv/bin/ade`, `git show`\n"              # line 4: outside the trees
          "(`docs/gone.md`).\n")                                             # line 5: gone, punctuation dropped
    assert gone(tmp_path, documents(tmp_path)) == ["docs/a.md:2: tools/gone.py", "docs/a.md:5: docs/gone.md"]


def test_a_public_document_is_checked_in_the_shell_the_packaging_and_the_root_files(tmp_path):
    # Catches: a public document that names a missing file of `shell/` or `packaging/`, or a missing root file, and
    # passes because the rule does not look there.
    for rel in ("README.md", "shell/main.js", "packaging/build.py", "product.json"):  # the files that exist
        plant(tmp_path, rel)                                                 # made up, empty
    plant(tmp_path, "docs/a.md",
          "`shell/main.js`, `packaging/build.py`, `product.json`, `README.md`\n"  # line 1: all there
          "`shell/gone.js` and `packaging/gone.py`\n"                        # line 2: two trees, both gone
          "`pyproject.toml:12`, `CHANGELOG.md`\n"                            # line 3: two root files, both gone
          "`site/index.html`, `notes.md`\n")                                 # line 4: neither a tree nor a root file
    assert gone(tmp_path, documents(tmp_path)) == [
        "docs/a.md:2: shell/gone.js", "docs/a.md:2: packaging/gone.py",
        "docs/a.md:3: pyproject.toml", "docs/a.md:3: CHANGELOG.md"]          # these four only


def test_inside_the_diary_its_old_paths_mean_the_diary_and_nowhere_else(tmp_path):
    # Catches: a rule that reads the diary's own old paths as gone (the diary is never edited), one that resolves
    # them in a public document too (where the old path is gone), one that resolves a name the diary never had, or
    # one that holds the diary to the public documents' trees.
    plant(tmp_path, "README.md")                                             # the README, empty
    plant(tmp_path, "docs/diary/decisions.md")                               # one diary file, moved
    plant(tmp_path, "docs/diary/followup.md",
          "`docs/decisions.md` and `docs/decisions.md:12`\n"                 # line 1: the moved file: there
          "`docs/look.md`\n"                                                 # line 2: one of the seven, not there
          "`docs/made-up.md`\n"                                              # line 3: not one of the seven: as named
          "`shell/never-built.js`, `packaging/out/x`, `CHANGELOG.md`\n")     # line 4: not the diary's trees
    plant(tmp_path, "docs/public.md", "`docs/decisions.md`\n")               # the old path in a public document
    assert gone(tmp_path, documents(tmp_path)) == [
        "docs/public.md:1: docs/decisions.md",                               # gone there: the file moved
        "docs/diary/followup.md:2: docs/diary/look.md",                      # resolved, and missing
        "docs/diary/followup.md:3: docs/made-up.md"]                         # read as written


def test_without_the_diary_the_public_documents_alone_are_read(tmp_path):
    # Catches: a check that needs the diary (it would fail on the public tree), or one that passes there by
    # reading nothing.
    plant(tmp_path, "tools/here.py")                                         # one file that exists
    plant(tmp_path, "README.md", "`tools/here.py`\n")                        # the README
    plant(tmp_path, "docs/a.md", "`tools/here.py`\n")                        # one public document
    assert documents(tmp_path) == [tmp_path / "README.md", tmp_path / "docs" / "a.md"]  # read, and nothing else
    assert gone(tmp_path, documents(tmp_path)) == []                         # the check passes
    plant(tmp_path, "docs/a.md", "`tools/here.py`\n`tools/gone.py`\n")       # a path that is gone
    assert gone(tmp_path, documents(tmp_path)) == ["docs/a.md:2: tools/gone.py"]  # still caught
