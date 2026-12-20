"""The model and the effort the starts of the tests pass (a start may also name neither: Claude Code's own default).

One constant, so that the starts written when every start had to name both keep their meaning: they pass
`**CHOICE` to `start_for_person` and `start_for_caller`, or add it to the arguments of the command `start`. The values
are a real run's (its sessions are on Haiku) and are made up for nothing else.
"""
from __future__ import annotations

from typing import Mapping                                                   # read-only

CHOICE: Mapping[str, str] = {"model": "haiku", "effort": "low"}              # what a test's start runs with
LINE = ("--model", "haiku", "--effort", "low")                               # how the launch line writes them
