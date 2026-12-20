"""`adapters.host`: the interpreter's word for the system, given as one of the two hosts' names; any word that is not
the second host's is the first host's."""
import sys                                                                   # this interpreter's own word

import pytest                                                                # one case per word

from ade.adapters import host                                                # under test


@pytest.mark.parametrize("word, name", [("linux", host.LINUX), ("darwin", host.MACOS), ("freebsd", host.LINUX),
                                        ("", host.LINUX)])
def test_named_gives_the_second_host_for_darwin_alone(word, name):
    # Catches: a system that is neither host (or an empty word) taken for the second one, so that today's behaviour
    # changes on it; or the second host's word not recognised.
    assert host.named(word) == name                                          # one word is the second host's


def test_the_two_names_are_distinct_plain_words():
    # Catches: the two hosts given one name, so that no half could ever be chosen.
    assert (host.LINUX, host.MACOS) == ("linux", "macos")                    # as the shell's twin names them


def test_host_is_the_interpreters_word_named():
    # Catches: a host read from anywhere but the interpreter's word, or kept from an earlier read.
    assert host.host() == host.named(sys.platform)                           # this process's own
