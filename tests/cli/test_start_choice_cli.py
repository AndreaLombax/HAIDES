"""`ade start` with a model and an effort: the two arguments come after `select` in the command's spec,
so a line given by position keeps its meaning, and `--model`, `--effort` are read by name. The backend is served in
process over the fakes (`tests/cli/test_ade.py`'s helpers); what reaches the table is recorded. Expected values are
written out here.
"""
import asyncio                                                               # the in-process server

from ade.cli import ade as cli                                               # under test
from tests.cli.test_ade import recording, with_backend                       # the served backend, the record


def test_the_two_values_by_name_and_a_positional_line_unchanged(tmp_path):
    # Catches: `--model` and `--effort` dropped or sent under another name, or the two placed before `select` (then
    # `ade start <folder> <prompt> true` would send `true` as a model and the start would not select).
    def run(env, control, backend):
        """The command lines, as a calling session types them."""
        seen = recording(backend)                                            # what the table gets
        for argv in (["start", "/x", "--model", "haiku", "--effort", "low"], ["start", "/x", "made-up", "true"],
                     ["start", "/x", "made-up", "false", "opus", "max"]):    # by name; by position; all five
            cli.main(argv, env, control)                                     # each through the endpoint
        return [(name, args) for name, args, _caller in seen if name != "commands"]
    sent = asyncio.run(with_backend(tmp_path, run))                          # served, then asked
    assert sent == [("start", {"folder": "/x", "model": "haiku", "effort": "low"}),
                    ("start", {"folder": "/x", "prompt": "made-up", "select": True}),
                    ("start", {"folder": "/x", "prompt": "made-up", "select": False, "model": "opus", "effort": "max"})]
