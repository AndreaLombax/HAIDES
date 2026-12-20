"""The scene `diff` (`--scene diff`): the look's eight rows (`tests/fixtures/look-sessions.json`), and the
folder of the third, «write the api guide» (`~/guide`), a git checkout with changes. The session edited seven files
(changed, added, deleted); two more changed without it (one binary). Git answers from a table, only in that folder
(every other folder is «not a git repository»); the files are on the fake disk; the session's transcript holds its
edit calls in the recorded shape. Every name and line is made up here.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.adapters.git_reader import GitResult                                # what git prints
from tests.fakes.git_reader import NOT_A_REPOSITORY                          # git's answer elsewhere
from tests.fakes.scenes import look                                          # the eight rows
from tests.usecases.changes_rig import (DIFF, NUMSTAT, REV_PARSE, STATUS, edit, jsonl, located, ordinary,  # git's
                                        status, untracked)                   # lines, as the use case runs them

GUIDE = "/home/user/guide"                                                   # the third row's folder
SESSION = "00000000-0000-4000-8000-00000000000d"                             # its conversation (the look fixture)
BRANCH = b"guide-links"                                                      # the branch it works on
BUILD = [(" ", 14, 14, "import pathlib"), ("-", 15, None, "def render(page):"),
         ("-", 16, None, "    text = page.read_text()"), ("-", 17, None, "    html = markdown(text)"),
         ("+", None, 15, "def render(page: pathlib.Path) -> str:"),
         ("+", None, 16, "    html = markdown(page.read_text())"), (" ", 18, 17, "    return wrap(html)")]


def _made_up(count: int, word: str) -> list[str]:
    """`count` lines of made-up Python, numbered so that no two are alike."""
    shapes = ["def {w}_{n}(page):", "    \"\"\"Step {n} of the {w}.\"\"\"", "    found = scan(page, {n})",
              "    return found", ""]                                     # a small function, then a blank line
    return [shapes[n % len(shapes)].format(w=word, n=n // len(shapes) + 1) for n in range(count)]


def _hunk(lines: list[tuple[str, int | None, int | None, str]]) -> bytes:
    """One file's `git diff HEAD` output: its header and one hunk whose counts its lines give."""
    old = [n for kind, n, _, _ in lines if kind != "+"]                      # the old side's numbers
    new = [n for kind, _, n, _ in lines if kind != "-"]                      # the new side's numbers
    head = f"@@ -{old[0] if old else 0},{len(old)} +{new[0] if new else 0},{len(new)} @@\n"  # the counts git prints
    return ("diff --git a/x b/x\n" + head + "".join(f"{kind}{text}\n" for kind, _, _, text in lines)).encode()


def _changed(removed: int, added: int, word: str) -> list[tuple[str, int | None, int | None, str]]:
    """A hunk at line 1: one context line, `removed` lines out, `added` lines in, one context line."""
    out = [(" ", 1, 1, f"# the {word}")]                                     # context
    out += [("-", 2 + i, None, text) for i, text in enumerate(_made_up(removed, f"old_{word}"))]  # out
    out += [("+", None, 2 + i, text) for i, text in enumerate(_made_up(added, word))]  # in
    return out + [(" ", 2 + removed, 2 + added, "# end")]                    # context


FILES = {                                                                    # path → (record, numstat, diff lines)
    "docs/style.md": (ordinary(b"docs/style.md"), (6, 1), _changed(1, 6, "style")),
    "guide/__init__.py": (ordinary(b"guide/__init__.py"), (1, 1), _changed(1, 1, "package")),
    "guide/build.py": (ordinary(b"guide/build.py"), (2, 3), BUILD),
    "guide/old_menu.py": (ordinary(b"guide/old_menu.py", b".D"), (0, 41),
                          [("-", n, None, t) for n, t in enumerate(_made_up(41, "menu"), 1)]),
    "tests/test_build.py": (ordinary(b"tests/test_build.py"), (9, 2), _changed(2, 9, "test_build")),
    "README.md": (ordinary(b"README.md"), (3, 0), _changed(0, 3, "readme")),
    "assets/logo.png": (ordinary(b"assets/logo.png"), None, None),
}
NEW = {"guide/links.py": _made_up(38, "links"), "tests/test_links.py": _made_up(24, "test_links")}  # untracked
TOUCHED = ("docs/style.md", "guide/__init__.py", "guide/build.py", "guide/old_menu.py", "tests/test_build.py",
           "guide/links.py", "tests/test_links.py")                         # what the session edited


def _answers() -> dict[tuple[str, ...], GitResult]:
    """Every git line the use case runs in the guide's checkout, with what git would print."""
    ok = lambda out: GitResult(0, out, "", False)                            # a clean answer
    order = ["README.md", "assets/logo.png", "docs/style.md", "guide/__init__.py", "guide/build.py",
             "guide/old_menu.py", "tests/test_build.py"]                     # git's order: by path
    records = [FILES[p][0] for p in order] + [untracked(p.encode()) for p in NEW]  # then the untracked
    numbers = b"".join(b"-\t-\t" + p.encode() + b"\0" if FILES[p][1] is None else
                       f"{FILES[p][1][0]}\t{FILES[p][1][1]}\t{p}\0".encode() for p in order)
    out = {REV_PARSE: ok(located(GUIDE)), STATUS: ok(status(*records, branch=BRANCH)), NUMSTAT: ok(numbers)}
    for path, (record, _numbers, lines) in FILES.items():                    # each tracked file
        out[(*STATUS, "--", f":(literal){path}")] = ok(status(record, branch=BRANCH))  # what git says of it
        binary = b"diff --git a/x b/x\nBinary files a/x and b/x differ\n"    # git's words for a binary file
        out[(*DIFF, f":(literal){path}")] = ok(binary if lines is None else _hunk(lines))  # its lines
    for path in NEW:                                                         # each untracked file
        out[(*STATUS, "--", f":(literal){path}")] = ok(status(untracked(path.encode()), branch=BRANCH))
    return out                                                               # the table


def prepare(adapters, root: Path) -> None:
    """The look's rows; the guide's checkout on the fake disk, its git and its session's transcript."""
    look.prepare(adapters, root)                                             # the eight rows
    fs, git, answers = adapters.fs, adapters.git, _answers()                 # the fakes the backend is built on
    for path, lines in NEW.items():                                          # the untracked files' text
        fs.add_file(f"{GUIDE}/{path}", "".join(f"{line}\n" for line in lines))
    for path, (_record, _numbers, lines) in FILES.items():                   # the tracked files that remain
        if path != "guide/old_menu.py":                                      # the deleted one is gone
            fs.add_file(f"{GUIDE}/{path}", "made-up\n")                      # on disk
    adapters.transcripts.write(SESSION, jsonl(*(edit(f"{GUIDE}/{p}", GUIDE) for p in TOUCHED)), "-home-user-guide")
    git.answers.update(answers)                                              # the guide's table
    scripted = git.run                                                       # the fake's own: its refusal, its record

    async def run(cwd: str, subcommand: str, *args: str) -> GitResult:
        """The table's answer in the guide's checkout; «not a git repository» anywhere else."""
        result = await scripted(cwd, subcommand, *args)                      # refused or recorded as the fake does
        inside = cwd == GUIDE or cwd.startswith(GUIDE + "/")                 # the one checkout of the scene
        return result if inside else NOT_A_REPOSITORY                        # git's own answer elsewhere
    git.run = run                                                            # the use case calls it by attribute
