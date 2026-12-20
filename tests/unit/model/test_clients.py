"""Other attach clients of a session (`model/clients`): tested on made-up process lists only."""
from ade.model.clients import attach_clients                                # under test

LISTING = """\
    1 /usr/lib/systemd/systemd --user
  700 claude attach 0000000a
  701 /home/user/.local/bin/claude attach 0000000a
  702 claude attach Made-Up Session Name
  703 claude attach made-up session name
  704 claude attach made-up session
  705 claude attach 0000000a0
  706 claude attach 0000000b
  707 notclaude attach 0000000a
  708 claude logs 0000000a
  709 claude attach
  710 bash -c claude attach 0000000a
 garbage line
"""                                                                          # made up: one shape per line


def test_the_id_and_the_whole_name_whatever_the_case_other_than_the_own_client():
    # Catches: the pane's own client counted as another (the note would never go), a client by name missed.
    assert attach_clients(LISTING, "claude", 700, "0000000a", "made-up session name") == [701, 702, 703]


def test_a_part_of_a_name_a_longer_id_another_session_or_another_verb_is_not_matched():
    # Catches: `made-up session` (a part of the name, it could name another session), an id that merely starts like
    # this one, `claude logs`, another program, or a shell line that only mentions it, read as a second client.
    assert attach_clients(LISTING, "claude", None, "0000000a", None) == [700, 701]
    assert attach_clients(LISTING, "claude", None, "0000000b", "") == [706]


def test_nothing_listed_or_nothing_matching_is_none():
    # Catches: an empty or failed listing read as a client.
    assert attach_clients("", "claude", 1, "0000000a", "x") == []
    assert attach_clients("  12 claude attach other\n", "claude", 1, "0000000a", "made-up") == []
