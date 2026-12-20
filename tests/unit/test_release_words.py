"""The words a person reads about HAIDES (the README, `docs/*.md`, `NOTICE`, the third-party notices, the product's
two files) keep to the rules for naming Claude Code: plain and accurate, never part of a name HAIDES owns, never
«official» or «by Anthropic», no trademark symbol, no install piped to a shell, no Anthropic colour; the README and the
guide carry the independence line and the trademark sentence; the README says what HAIDES does with your sign-in and
how it is installed; every picture a document shows exists and every picture is shown. Expected words written out.
"""
import json                                                                  # product.json
import re                                                                    # headings, pictures
import tomllib                                                               # pyproject.toml
from pathlib import Path                                                     # files

from tests.guard.rules_tags import tags_in                                   # the guard's build tags, one line

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
INDEPENDENCE = ("HAIDES is an independent open-source project. It is not affiliated with, endorsed by or sponsored by "
                "Anthropic.")                                                # the depiction rules' line, verbatim
TRADEMARK = "Claude and Claude Code are trademarks of Anthropic, PBC."       # their sentence, verbatim
SIGN_IN = ("HAIDES starts your own, unmodified `claude` in a terminal.",     # the program is the person's own
           "It has no login form and asks for no password, key or token.",   # nothing of a sign-in is asked for
           "HAIDES never opens Claude Code's login file.")                    # and its file is never opened
UNPROVEN = ("never reads, stores or relays", "The only request HAIDES makes",  # what the code does not prove:
            "No model call, no telemetry")                                    # each was said once, and replaced
NEVER = ("official", "by anthropic", "anthropic-approved", "powered by claude", "claude-certified", "curl", "| sh",
         "d97757")                                                           # words that stay out, as words
MARKS = ("™", "®")                                                           # marks that stay out, wherever they stand
NAMING = ("New Claude Code session",)                                        # a guide heading may name what it starts
PICTURE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)|<img\b[^>]*\bsrc=\"([^\"]+)\"")  # Markdown's or HTML's picture


def read(rel: str) -> str:
    """A file of the tree, as text."""
    return (REPO / rel).read_text(encoding="utf-8")                          # UTF-8 everywhere


def documents() -> "list[str]":
    """What W1 reads: the README, the public documents, the notice, the third-party notices, the product's files."""
    docs = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "docs").glob("*.md"))  # never the diary
    return ["README.md", *docs, "NOTICE", "THIRD_PARTY_NOTICES.md", "product.json", "pyproject.toml"]


def words_wrong(rel: str, text: str) -> "list[str]":
    """Each rule a text breaks: a word or a mark of `NEVER` (the two sentences, which must be there, set aside), or a
    Markdown heading that names Claude or Anthropic (the products' names, capitalised; the command `claude` is a
    command's name)."""
    low = text.replace(INDEPENDENCE, "").replace(TRADEMARK, "").lower()      # compared without case
    wrong = [f"{rel}: {word!r}" for word in NEVER if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", low)]
    wrong += [f"{rel}: {mark!r}" for mark in MARKS if mark in low]           # glued to a word or not
    heads = [line for line in text.splitlines() if line.startswith("#")] if rel.endswith(".md") else []  # headings
    return wrong + [f"{rel}: heading {h!r}" for h in heads if re.search(r"Claude|Anthropic", h)
                    and not (rel == "docs/guide.md" and h.lstrip("# ").strip() in NAMING)]


def test_no_word_or_mark_that_suggests_anthropic_made_haides():
    # Catches: «official», «by Anthropic», «Powered by Claude», a ™ or ® beside Anthropic's names, Claude in a heading,
    # an install piped to a shell, or the Claude colour, in anything a person reads about HAIDES.
    found = [w for rel in documents() for w in words_wrong(rel, read(rel))]  # every breach
    assert found == []
    product, project = json.loads(read("product.json")), tomllib.loads(read("pyproject.toml"))["project"]
    names = [product["name"], product["slug"], product["appId"], project["name"]]  # every name HAIDES owns
    assert not [n for n in names if re.search(r"claude|anthropic", n, re.I)], names


def test_no_build_tag_in_what_the_public_reads():
    # Catches: a question, gate, stage, task or plan named in the README, the documents, the notice or the changelog
    # (a reader of the public repository cannot open them).
    rels = ["README.md", "NOTICE", "CHANGELOG.md", *documents()[1:-4]]       # the guard's forms, line by line
    found = [f"{rel}:{n}: {tags}" for rel in rels for n, line in enumerate(read(rel).splitlines(), 1)
             if (tags := tags_in(line))]
    assert found == []


def test_the_two_sentences_in_the_licence_section_and_at_the_guides_foot():
    # Catches: the independence line or the trademark sentence missing from the README's licence section or from the
    # guide's foot. (Since 20 Dec they stand at the end only, with the licence: the README opens on the product.)
    readme = read("README.md")                                               # the README
    licence = readme.split("\n## Licence\n", 1)[1]                           # the licence section, to the end
    assert INDEPENDENCE in licence and TRADEMARK in licence
    foot = "\n".join(read("docs/guide.md").rstrip().splitlines()[-6:])       # the guide's last lines
    assert INDEPENDENCE in foot and TRADEMARK in foot


def test_the_readme_says_what_haides_does_with_the_sign_in_and_how_it_installs():
    # Catches: a sentence on the sign-in dropped or reworded, one the code does not prove back in the README, an
    # install that names no package or no releases page, the later systems promised a date, or a sentence that has
    # become false kept.
    readme = read("README.md")                                               # the README
    flat = " ".join(readme.split())                                          # its words, whatever the line breaks
    for sentence in SIGN_IN:                                                 # each sentence on the sign-in
        assert sentence in flat, sentence                                    # word for word
    for words in UNPROVEN:                                                   # a sentence the code does not prove
        assert words not in flat, words                                      # stays out
    for word in ("AppImage", "deb", "rpm", "releases page", "macOS and Windows: later"):  # the install's words
        assert word in readme, word
    assert "No licence" not in readme and "beyond the loopback" not in readme


def test_every_picture_shown_exists_and_every_picture_is_shown():
    # Catches: a document that shows a picture that is gone, or a picture made and shown nowhere.
    shown = set()                                                            # every picture, from the root
    for rel in ["README.md", *(p.relative_to(REPO).as_posix() for p in sorted((REPO / "docs").glob("*.md")))]:
        base = (REPO / rel).parent                                           # a document's links are relative to it
        for match in PICTURE.finditer(read(rel)):                            # each picture it shows
            path = (match.group(1) or match.group(2)).split("#", 1)[0]     # GitHub's #gh-…-mode-only is no part of the file
            target = (base / path).resolve()                                # where it points
            assert target.is_file(), (rel, match.group(0))                   # there
            shown.add(target.relative_to(REPO).as_posix())                   # counted
    made = {p.relative_to(REPO).as_posix() for p in (REPO / "docs" / "images").glob("*.png")}  # every picture made
    assert len(made) == 11 and made <= shown, sorted(made - shown)


def test_the_licence_is_named_in_full_with_its_id_and_apache_nowhere():
    # Catches: a document that still names the old licence, one that names the new licence without its id or its full
    # name, or an id stated in a second place that disagrees with pyproject.toml's.
    licence = tomllib.loads(read("pyproject.toml"))["project"]["license"]    # the one place it is stated
    assert licence == "AGPL-3.0-only"                                        # the id, written out
    for rel in ("README.md", "CHANGELOG.md", "NOTICE"):                      # the three that name the licence
        text = " ".join(read(rel).split())                                   # wrapping ignored
        assert "GNU Affero General Public License" in text and licence in text, rel  # in full, with the id
    for rel in ["README.md", "CHANGELOG.md", "NOTICE", *documents()[1:-4]]:  # and every public document
        assert "Apache" not in read(rel), rel                                # the old licence named nowhere
