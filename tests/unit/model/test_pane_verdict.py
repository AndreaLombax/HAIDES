"""The pane's card of Claude Code's verdict (`model.pane.verdict_card`): the verdict's own kind, title and
lines, as `model.supported` words them; no click opens anything, no control. `pane.card` keeps its own table."""
from ade.model import pane                                                   # under test
from ade.model.supported import Verdict                                      # what it is given


def test_a_verdict_s_card_is_its_kind_title_and_lines_as_json():
    # Catches: a card that rewords the verdict (the page draws what it is given), one that a click would «open» with
    # nothing selected, or lines left as a tuple the state socket cannot carry.
    said = Verdict(kind="claude-too-old", line="made-up line", title="Made-up title", lines=("one", "two"))
    assert pane.verdict_card(said) == {"kind": "claude-too-old", "title": "Made-up title", "lines": ["one", "two"],
                                       "opens": False, "control": None}      # written out


def test_the_card_table_is_unchanged():
    # Catches: the three verdicts added to `pane.card`'s table, where `none` and the others keep their own words.
    assert pane.card(pane.NONE)["title"] == "No session selected"            # today's
    for kind in ("claude-absent", "claude-too-old", "claude-not-logged-in"):  # the verdicts' kinds
        try:
            pane.card(kind)                                                  # not a kind of the table
        except ValueError:                                                   # refused, as any unknown kind
            continue                                                         # the next
        raise AssertionError(f"{kind} is in pane.card's table")              # it must not be
