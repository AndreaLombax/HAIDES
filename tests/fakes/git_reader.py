"""A git that answers from a table: a test scripts what each line prints; every call is recorded with its folder.
The real reader's own check refuses a subcommand outside the list, so a refused line is refused here too."""
from __future__ import annotations

from ade.adapters.git_reader import GitReader, GitResult, _argv              # the adapter it stands for; its check

NOT_A_REPOSITORY = GitResult(128, b"", "fatal: not a git repository (or any of the parent directories): .git\n",
                             False)                                          # git's own answer outside a checkout


class FakeGitReader:
    """`answers[(subcommand, *args)]` is what that call prints; anything unscripted answers `default` (not a
    repository). `calls` holds (cwd, subcommand, args) in order."""
    ADAPTER = GitReader                                                      # checked against it

    def __init__(self):
        """Nothing scripted: every folder is «not a git repository»."""
        self.answers: dict[tuple[str, ...], GitResult] = {}                  # scripted outputs
        self.default = NOT_A_REPOSITORY                                      # what an unscripted call prints
        self.calls: list[tuple[str, str, tuple[str, ...]]] = []              # what was run, and where

    def answer(self, subcommand: str, *args: str, stdout: bytes = b"", code: int | None = 0, stderr: str = "",
               cut: bool = False) -> None:
        """Script one call's output (for tests)."""
        self.answers[(subcommand, *args)] = GitResult(code, stdout, stderr, cut)  # kept

    async def run(self, cwd: str, subcommand: str, *args: str) -> GitResult:
        """The scripted output; `GitRefused` by the real check for anything outside the list."""
        _argv(subcommand, args)                                              # the real refusal, before recording
        self.calls.append((cwd, subcommand, tuple(args)))                    # recorded with its folder
        return self.answers.get((subcommand, *args), self.default)           # scripted, or not a repository
