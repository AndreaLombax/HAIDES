"""The real-session harness's private words: `tests/e2e/private_words.private_words` gives
the optional package's own tuple of words (what is never typed into a session, how a guard's prompt is recognised)
when the package can be imported, and nothing when it cannot; the interlock and the dialog rule read them from
there, so that no public file holds them. Packages are planted under made-up names.
"""
from tests.e2e import dialogs                                                # the dialog rule
from tests.e2e.private_words import private_words                            # under test
from tests.layer.planted import plant                                        # a made-up package


def test_no_package_no_words(tmp_path, monkeypatch):
    # Catches: words made up by the harness itself when no package gives any (they would be the public tree's).
    assert private_words("made_up_absent_words_layer") == ()                 # not importable: none


def test_the_package_s_own_words_when_it_can_be_imported(tmp_path, monkeypatch):
    # Catches: the package's words ignored, or another attribute's read.
    plant(tmp_path, monkeypatch, "made_up_words_layer", "PRIVATE_WORDS = ('made-up-word', '[made-up]')\n")
    plant(tmp_path, monkeypatch, "made_up_wordless_layer", "OTHER = ('made-up-other',)\n")
    assert private_words("made_up_words_layer") == ("made-up-word", "[made-up]")  # its tuple, as given
    assert private_words("made_up_wordless_layer") == ()                    # a package that gives none


def test_a_guard_s_prompt_is_recognised_by_its_word_or_by_a_private_word(monkeypatch):
    # Catches: the dialog rule blind to the words the package gives, or recognising them with none given.
    screen = "Do you want to proceed? [made-up] blocked this command"        # a made-up prompt's text
    monkeypatch.setattr(dialogs, "private_words", lambda: ())                # no package
    assert dialogs.prompt_kinds(screen)["guard"] is False and dialogs.prompt_kinds("the guard asks")["guard"] is True
    monkeypatch.setattr(dialogs, "private_words", lambda: ("[made-up]",))    # a package's word
    assert dialogs.prompt_kinds(screen)["guard"] is True                     # recognised by it
