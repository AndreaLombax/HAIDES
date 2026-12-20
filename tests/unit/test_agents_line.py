"""The agent view's command line and its kind of pty: `ClaudeCli.agents_argv` builds `claude agents --settings <json>
[--model <m>] [--effort <e>]` in the folder, with the checks a launch line makes, and its fake builds the same line;
`PtyKind.AGENTS` takes no outside keys, refused with the words of a pty that is not an attach. Nothing is run.
"""
import pytest                                                                # a refusal

from ade.adapters.claude_cli import ClaudeCli, CommandLine                   # the line's builder
from ade.model import driving                                                # who may type
from ade.model.driving import KeysFacts, PtyKind, Refusal                    # the facts, the reasons
from ade.model.view import Tab                                               # the centre's tab
from tests.fakes.claude_cli import FakeClaudeCli                             # the twin

DARK = {"worktree": {"bgIsolation": "none"}, "theme": "dark-ansi"}           # a start's settings, dark palette
INLINE = '{"worktree":{"bgIsolation":"none"},"theme":"dark-ansi"}'           # as one argument, compact
FOLDER = "/home/user/project-1"                                              # a made-up folder


def test_the_line_names_the_view_its_settings_and_only_the_flags_given():
    # Catches: a prompt, `--cwd` (which limits the view to one folder), `--json` (which prints and exits), a flag
    # written for a value left out, or a line apart from its folder.
    cli = ClaudeCli(env=None)                                                # it reads no env to build a line
    assert cli.agents_argv(FOLDER, DARK) == CommandLine(("claude", "agents", "--settings", INLINE), FOLDER)
    assert cli.agents_argv(FOLDER, DARK, "opus", "high").argv[4:] == ("--model", "opus", "--effort", "high")
    assert cli.agents_argv(FOLDER, DARK, None, "low").argv[4:] == ("--effort", "low")  # the effort alone
    assert cli.agents_argv(FOLDER, DARK, "haiku").argv[4:] == ("--model", "haiku")      # the model alone


@pytest.mark.parametrize("args, words", [
    (("", DARK), "a claude command line needs its working directory"),      # no folder
    ((FOLDER, DARK, "--made-up"), "the model must be one of"),              # not one of the four aliases
    ((FOLDER, DARK, "opus", "huge"), "the effort must be one of"),          # not one of the five levels
])
def test_the_line_makes_the_checks_a_launch_line_makes(args, words):
    # Catches: a made-up value or a missing folder reaching Claude Code, read there as a flag or another folder.
    with pytest.raises(ValueError, match=words):                             # refused before a line exists
        ClaudeCli(env=None).agents_argv(*args)                               # nothing built


def test_the_fake_builds_the_real_line():
    # Catches: a fake line that differs from the real one, so that a use-case test passes on a line never run.
    assert FakeClaudeCli().agents_argv(FOLDER, DARK, "sonnet", "max") == ClaudeCli(env=None).agents_argv(
        FOLDER, DARK, "sonnet", "max")                                       # built by the same code


def test_the_view_takes_no_outside_keys():
    # Catches: `ade keys` typed into Claude Code's agent view (it dispatches sessions), or a refusal with new words.
    on = driving.switch_keys(driving.Driving(), True, 100.0, 1_800_000_000.0, 3600.0)  # switched on for an hour
    facts = KeysFacts(target="00000001", selected="00000001", attached=None, pty=PtyKind.AGENTS, tab=Tab.SESSION,
                      subagent=None, on_screen=True)                         # every other fact holds
    assert PtyKind.AGENTS.value == "agents"                                  # what the pushed state carries
    assert driving.keys_allowed(on, facts, 160.0, 5.0) is Refusal.LAUNCH     # refused
    assert Refusal.LAUNCH.value == "the pane shows a launch, not a session"  # the words that exist
