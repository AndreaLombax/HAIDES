"""Freeze the contracts: write `tests/contracts.lock` from the tree as it is.

    .venv/bin/python tools/freeze_contracts.py            # write the lock
    .venv/bin/python tools/freeze_contracts.py --check    # print what differs from the lock, write nothing

The lock holds every public name of every Python module of `ade/` with its signature, every export of every page
module, and every command of the table. `tests/test_contracts.py::test_lock_matches_package` fails when a frozen
name is removed or changed and lists added ones without failing. A contract is changed once, for everybody:
this tool is then run again and the new lock committed with the change.
"""
import argparse                                                              # --check
import json                                                                  # the lock's format
import sys                                                                   # the path, the exit code
from pathlib import Path                                                     # the root

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
sys.path.insert(0, str(REPO))                                                # `tests.guard` and `ade` import by name
from tests.guard import contracts                                            # noqa: E402  the reader the guard shares

LOCK = REPO / "tests" / "contracts.lock"                                     # committed


def main(argv: "list[str] | None" = None) -> int:
    """Write the lock, or with `--check` compare it with the tree and print the differences."""
    parser = argparse.ArgumentParser(description="freeze the contracts of ade into tests/contracts.lock")
    parser.add_argument("--check", action="store_true", help="compare with the lock, write nothing")  # read-only
    args = parser.parse_args(argv)                                           # the one option
    now = contracts.current(REPO)                                            # the tree as it is
    if not args.check:                                                       # freeze
        LOCK.write_text(json.dumps(now, indent=0, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"froze {len(now)} names into {LOCK.relative_to(REPO)}")       # how many
        return 0                                                             # written
    removed, changed, added = contracts.compare(json.loads(LOCK.read_text(encoding="utf-8")), now)  # against the lock
    for title, names in (("removed", removed), ("changed", changed), ("added", added)):  # each kind of difference
        print(f"{title}: {len(names)}")                                      # its count
        print("".join(f"  {name}\n" for name in names), end="")              # and its names
    return 1 if removed or changed else 0                                    # added names are allowed


if __name__ == "__main__":                                                   # run as a script
    sys.exit(main())                                                         # its exit code is the result
