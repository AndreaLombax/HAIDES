"""Which Claude Code the app was built for, and the three verdicts (`model/supported`, the first-run
words). Every expected value is written out here: the version tuples, each combination's verdict and
every word a person reads."""
import pytest                                                                # one case per combination

from ade.model import supported                                              # under test
from ade.model.supported import (ABSENT, FLOOR, NOT_LOGGED_IN, TESTED_UP_TO, TOO_OLD, Verdict,  # the names
                                 beyond_tested, parse_version, verdict)

INSTALL = "curl -fsSL https://claude.ai/install.sh | bash"                   # quoted from code.claude.com/docs/en/setup
OLD = (2, 1, 300)                                                            # a made-up version below the floor
NEW = (2, 1, 400)                                                            # a made-up version above «tested up to»


def test_the_floor_and_tested_up_to_are_f1_s_versions():
    # Catches: a floor or a «tested up to» that drifted from the probe of 2026-11-29.
    assert (FLOOR, TESTED_UP_TO) == ((2, 1, 317), (2, 1, 332))              # written out


@pytest.mark.parametrize("line, expected", [
    ("2.1.332 (Claude Code)", (2, 1, 332)),                                  # as `claude --version` prints it
    ("2.1.332", (2, 1, 332)),                                                # the number alone
    ("10.20.300 (Claude Code)", (10, 20, 300)),                              # numbers of any width
    ("Claude Code", None),                                                   # a line with no number
    ("", None),                                                              # an empty line
    ("v2.1.332 (Claude Code)", None),                                        # another shape
    ("2.1 (Claude Code)", None),                                             # two parts only
    ("2.1.332-beta (Claude Code)", None),                                    # a suffix glued to the number
])
def test_parse_version_reads_only_the_printed_shape(line, expected):
    # Catches: a guessed version from a line of another shape (a too-old verdict made up from it).
    assert parse_version(line) == expected                                   # the tuple, or None


@pytest.mark.parametrize("found, version, logged_in, expected", [
    (False, None, None, ABSENT), (False, OLD, False, ABSENT), (False, NEW, True, ABSENT),  # not found: whatever else
    (True, OLD, True, TOO_OLD), (True, OLD, False, TOO_OLD), (True, OLD, None, TOO_OLD),  # older than the floor
    (True, (2, 1, 316), True, TOO_OLD),                                      # one below the floor
    (True, FLOOR, False, NOT_LOGGED_IN), (True, TESTED_UP_TO, False, NOT_LOGGED_IN),  # fine, signed out
    (True, NEW, False, NOT_LOGGED_IN), (True, None, False, NOT_LOGGED_IN),   # newer, or unreadable, signed out
    (True, FLOOR, None, None), (True, NEW, None, None), (True, None, None, None),  # sign-in unknown: no verdict
    (True, FLOOR, True, None), (True, TESTED_UP_TO, True, None), (True, NEW, True, None), (True, None, True, None),
])
def test_every_combination_has_its_verdict(found, version, logged_in, expected):
    # Catches: a precedence turned around (a not-logged-in verdict over an absent Claude Code), a verdict made from
    # an unknown sign-in, or a version at the floor judged too old.
    said = verdict(found, version, logged_in)                                # the rule
    assert (None if said is None else said.kind) == expected                 # the kind, or none


def test_absent_says_where_and_the_install_command_quoted():
    # Catches: words that blame the person's install when only the PATH is wrong, or an install command made up.
    assert verdict(False, None, None) == Verdict(
        kind="claude-absent",
        line=f"Claude Code is not installed, or not on the PATH this app sees · to install it: {INSTALL}",
        title="Claude Code was not found",
        lines=("It is not installed, or it is not on the PATH this app sees.", "To install it, run this in a terminal:",
               INSTALL))


def test_too_old_names_both_versions_and_both_ways_to_update():
    # Catches: a too-old line that does not say which version was found, or tells a package manager's user to run a
    # command that does not update their install.
    assert verdict(True, OLD, True) == Verdict(
        kind="claude-too-old",
        line="Claude Code 2.1.300 is older than 2.1.317, the oldest this app supports · to update it: claude update",
        title="Claude Code is too old",
        lines=("Claude Code 2.1.300 was found; this app needs 2.1.317 or newer.",
               "Installed with a package manager? Update it there. Otherwise run this in a terminal:", "claude update"))


def test_not_logged_in_gives_the_one_command_that_logs_in():
    # Catches: words that send the person somewhere else than `claude auth login` (`claude auth --help`).
    assert verdict(True, TESTED_UP_TO, False) == Verdict(
        kind="claude-not-logged-in",
        line="Claude Code is not logged in · to log in: Sign in… in the account's menu, or claude auth login",
        title="Claude Code is not logged in",
        lines=("No account is logged in to Claude Code here.", "To log in, press Sign in… in the account's menu (the person icon, top right), or run this in a terminal:",
               "claude auth login"))


def test_each_card_ends_with_its_command_and_each_line_is_one_line():
    # Catches: a command that is not the card's last line (the person copies the last line), or a bar line that
    # breaks in two.
    for said in (verdict(False, None, None), verdict(True, OLD, None), verdict(True, None, False)):  # the three
        assert said.lines[-1] in said.line and "\n" not in said.line         # the bar's line holds it too


@pytest.mark.parametrize("version, expected", [(None, False), (OLD, False), (FLOOR, False), (TESTED_UP_TO, False),
                                               ((2, 1, 333), True), (NEW, True), ((3, 0, 0), True)])
def test_beyond_tested_is_only_a_version_newer_than_tested_up_to(version, expected):
    # Catches: the version this was built on read as untested, or an unreadable line read as newer.
    assert beyond_tested(version) is expected                                # a log line, nothing in the window


def test_the_read_interval_is_thirty_seconds():
    # Catches: a check of Claude Code run more often than once in 30 s (it touches Claude Code's own config file).
    assert supported.READ_EVERY_S == 30.0                                    # written out
