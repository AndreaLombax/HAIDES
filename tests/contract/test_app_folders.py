"""The app's own folders by the backend's rule, on the cases both copies of the rule share
(`tests/fixtures/app_folders.json`; the shell runs the same file in `shell/test/unit/paths.test.js`): what the shell
calls `app` is the backend's `data`, so the window's files and the backend's never part. Every case gives an absolute
`HOME`: nothing here reads the account that runs the checks."""
import json                                                                  # the shared cases
from pathlib import Path                                                     # their file; the folders

import pytest                                                                # one test per case

from ade.adapters.env import APP_NAME, AppDirs, Env                          # under test

FIXTURE = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "app_folders.json").read_text(encoding="utf-8"))
LINUX_CASES = [case for case in FIXTURE["cases"] if case["host"] == "linux"]  # today's host's cases


def folders_of(want: "dict[str, str]") -> AppDirs:
    """A case's four folders as the backend names them."""
    return AppDirs(**{name: Path(value) for name, value in want.items()})    # config, data, runtime, home


def test_the_cases_name_the_backends_own_segment():
    # Catches: a shared file whose slug is not the backend's folder name, so that both copies agree on another app.
    assert FIXTURE["slug"] == APP_NAME                                       # one segment for both copies


@pytest.mark.parametrize("case", LINUX_CASES, ids=[case["name"] for case in LINUX_CASES])
def test_env_gives_each_cases_folders(case):
    # Catches: the backend's folders moving away from the shell's copy of the rule (the window's files, its lock and
    # its logs would land where the backend never looks), or a case that no longer matches the backend's reading.
    assert Env(case["environ"]).app_dirs() == folders_of(case["want"])       # the backend's own reading
