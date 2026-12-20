"""The one-page site in `site/`, read as files (no browser): every local address it names exists, nothing loads from a
host the project does not own (the research section's source links lead away when pressed, and load nothing), the
media stay within their budget, the content security policy is the page's own line, every picture says what it shows,
the two films keep their decisions (the first screen's muted in markup, the tour's with controls) and every time the
page names lies inside its film, the first screen moves with the page and its film's controls rest with the pointer,
and nothing inline needs the policy loosened. The page is served under `/HAIDES/`, so
every local address is relative.
"""
import math                                                                  # a second, floored
import re                                                                    # the addresses' forms
import struct                                                                # an mp4's boxes, read with no library
from html.parser import HTMLParser                                           # the page's tags, read with no library
from pathlib import Path                                                     # files
from urllib.parse import urlsplit                                            # an address's scheme and host

from tests.guard.jswalk import JsFile                                        # the page script, parsed

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SITE = REPO / "site"                                                         # the site's folder, served as it is
PAGE = SITE / "index.html"                                                   # its one page
SCRIPT, STYLE = SITE / "site.js", SITE / "site.css"                          # its one script, its one style sheet
TEXT_KINDS = (".html", ".css", ".js", ".svg")                                # the files that can name an address
ALLOWED = (re.compile(r"^https://github\.com/Asynchronousx/HAIDES(?:[/?#].*)?$"),  # the repository and its pages
           re.compile(r"^https://asynchronousx\.github\.io/HAIDES/.*$"))     # the site itself (the og: tags)
CITED = frozenset({"doi.org", "developer.apple.com", "developer.chrome.com", "developer.gnome.org",
                   "www.nngroup.com", "www.w3.org"})                         # the research section's sources' hosts
ABSOLUTE = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)")                   # a scheme, or a host with no scheme
URL_IN_TEXT = re.compile(r"(?:https?:)?//[\w.-]+\.[a-z]{2,}[^\s\"'<>)]*")    # an address written anywhere in a text
CSS_URL = re.compile(r"url\(\s*[\"']?([^\"')]+)[\"']?\s*\)")                 # an address of the style sheet
XMLNS = re.compile(r"\sxmlns(?::\w+)?=\"[^\"]*\"")                           # a drawing's namespace: a name, never fetched
REFERENCING = {"href", "src", "poster", "srcset"}                            # the attributes that load or link
# The budgets. The tour film, with its music, is about 26.6 MB and the first screen's about 9.6 MB: GitHub Pages serves
# a film by byte ranges, and the tour's loads only its header (`preload="metadata"`) until it is played, so a visitor
# downloads what is watched, not the whole file. One file may reach 28 MB for the tour; the whole site, both films in
# two encodings (WebM first, MP4 where a browser has no VP9: a visitor fetches one), the pictures and the font, stays
# under 64 MB.
SITE_BYTES, FILE_BYTES = 64_000_000, 28_000_000                              # the budgets: the whole site, one file
SCRIPT_LINES, FUNCTION_LINES = 400, 50                                       # the page script's budgets
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}  # no end tag
POLICED = ("default-src", "img-src", "media-src", "style-src", "script-src")  # each `'self'` and nothing else
TIMED = re.compile(r"<(button|article)\b[^>]*\sdata-t=\"([\d.]+)\"[^>]*>(.*?)</\1>", re.S)  # a jump into the tour
SHOWN = re.compile(r"\b(\d+):([0-5]\d)\b")                                   # a time as the page shows it, m:ss
CSS_RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")                               # a rule: its selectors, its body
SAID = re.compile(r"\b(\d+) minutes? (\d+)\b")                               # a length as a label says it
OPEN_AT = re.compile(r"\bconst OPEN_AT = ([\d.]+);")                         # the second the first screen's film opens at


class Page(HTMLParser):
    """Every start tag of a page as (tag, attributes, the roles of the open elements around it), and the text of each
    `<script>` and `<style>` element."""

    def __init__(self):
        """Nothing read yet."""
        super().__init__(convert_charrefs=True)                              # entities read as text
        self.tags: "list[tuple[str, dict, tuple]]" = []                      # (tag, attributes, roles around it)
        self.open: "list[tuple[str, str]]" = []                              # (tag, role) of the open elements
        self.bodies: "dict[str, str]" = {"script": "", "style": ""}          # the text inside each kind

    def handle_starttag(self, tag, attrs):
        """One tag: kept with the roles of the elements around it."""
        found = {name: (value if value is not None else "") for name, value in attrs}  # a bare attribute is ""
        self.tags.append((tag, found, tuple(role for _, role in self.open if role)))  # with what holds it
        if tag not in VOID:                                                  # an element that has an end
            self.open.append((tag, found.get("role", "")))                   # now open

    def handle_endtag(self, tag):
        """The innermost open element of that name closes."""
        for i in range(len(self.open) - 1, -1, -1):                          # from the innermost
            if self.open[i][0] == tag:                                       # this one
                del self.open[i:]                                            # closed, with what it held
                break                                                        # done

    def handle_data(self, data):
        """Text inside a `<script>` or `<style>` is kept."""
        if self.open and self.open[-1][0] in self.bodies:                    # inside one of the two
            self.bodies[self.open[-1][0]] += data                            # its body



def page() -> Page:
    """The page, read."""
    parsed = Page()                                                          # a new reader
    parsed.feed(PAGE.read_text(encoding="utf-8"))                            # the whole page
    return parsed                                                            # its tags and bodies


def addresses(parsed: Page) -> "list[tuple[str, str, str]]":
    """Every address an attribute of the page names, as (tag, attribute, address): each of a `srcset` without its
    size, and the `content` of the `og:` and `twitter:` tags too."""
    out = []                                                                 # in the page's order
    for tag, attrs, _ in parsed.tags:                                        # each tag
        for name, value in attrs.items():                                    # each attribute
            if name == "srcset":                                             # several, with sizes
                out += [(tag, name, part.split()[0]) for part in value.split(",") if part.strip()]  # each address
            elif name in REFERENCING:                                        # one address
                out.append((tag, name, value))                               # kept
        if tag == "meta" and attrs.get("property", attrs.get("name", "")).startswith(("og:", "twitter:")):
            content = attrs.get("content", "")                               # what the tag says
            out += [(tag, "content", content)] if ABSOLUTE.match(content) else []  # an image's address
    return out                                                               # every one


def references(parsed: Page) -> "list[str]":
    """Every address an attribute of the page names, its tag and attribute left out."""
    return [address for _, _, address in addresses(parsed)]                  # the addresses alone


def local(address: str) -> "Path | None":
    """The file a relative address names, its query and fragment dropped; None for a fragment alone or an absolute
    address."""
    if ABSOLUTE.match(address) or address.startswith("#"):                   # elsewhere, or a place on the page
        return None                                                          # not a file of the site
    return SITE / address.split("#")[0].split("?")[0]                        # the file


def allowed(address: str) -> bool:
    """True for an address under the repository or the site itself."""
    return any(form.match(address) for form in ALLOWED)                      # one of the two


def cited(address: str) -> bool:
    """True for an `https` address on one of the research section's source hosts, the host compared whole."""
    parts = urlsplit(address)                                                # scheme, host, path
    return parts.scheme == "https" and parts.hostname in CITED and parts.port is None  # a source, as written


def policy(parsed: Page) -> "dict[str, list[str]]":
    """The page's content security policy, directive → sources; empty when the page has none."""
    metas = [a for t, a, _ in parsed.tags if t == "meta" and a.get("http-equiv", "").lower() == "content-security-policy"]
    if len(metas) != 1:                                                      # none, or two that would combine
        return {}                                                            # no single policy
    directives = [d.split() for d in metas[0].get("content", "").split(";") if d.split()]  # each, as words
    return {d[0]: d[1:] for d in directives}                                 # name → its sources


def film_seconds(path: Path) -> float:
    """A film's length in seconds, from the `mvhd` box inside its `moov` box (version 0 or 1); `ValueError` when the
    file has none."""
    data, at = path.read_bytes(), 0                                          # the whole file; the first top-level box
    while at + 8 <= len(data):                                               # each top-level box
        size, kind = struct.unpack(">I4s", data[at:at + 8])                  # its size and its kind
        head = 16 if size == 1 else 8                                        # a 64-bit size follows the kind
        size = struct.unpack(">Q", data[at + 8:at + 16])[0] if size == 1 else (size or len(data) - at)  # 0: to the end
        if kind == b"moov":                                                  # the film's description
            inner = at + head                                                # its first child
            while inner + 8 <= at + size:                                    # each child
                length, child = struct.unpack(">I4s", data[inner:inner + 8])  # its size and kind
                if child == b"mvhd":                                         # the film's header
                    wide = data[inner + 8] == 1                              # version 1: 64-bit times
                    scale, units = (struct.unpack(">IQ", data[inner + 28:inner + 40]) if wide
                                    else struct.unpack(">II", data[inner + 20:inner + 28]))  # units a second, units
                    return units / scale                                     # seconds
                inner += max(length, 8)                                      # the next child
        at += max(size, 8)                                                   # the next box
    raise ValueError(f"{path.name}: no mvhd box")                            # not a film this reader knows


def video(parsed: Page, ident: str) -> dict:
    """The attributes of the page's `<video>` of that id."""
    return next(a for t, a, _ in parsed.tags if t == "video" and a.get("id") == ident)  # the one


def said(label: str) -> int:
    """The seconds a label's «N minute(s) SS» says."""
    found = SAID.search(label)                                               # the length's words
    assert found, label                                                      # a label that says none fails here
    return int(found.group(1)) * 60 + int(found.group(2))                    # minutes and seconds


def test_every_local_address_of_the_page_exists():
    # Catches: a picture, film, poster, icon, font, style sheet or script named by the page or its style sheet but not
    # shipped in `site/`. The page names 25 local addresses (22 files, the mark three times, the poster twice).
    named = [address for address in references(page()) if local(address) is not None]  # the relative ones
    named += [a for a in CSS_URL.findall(STYLE.read_text(encoding="utf-8")) if local(a) is not None]  # the font
    assert len(named) >= 26                                                  # the films, posters, pictures and font read
    assert [a for a in named if not local(a).is_file()] == []                # each one a file of the site
    assert [a for a in named if a.startswith("/")] == []                     # relative: the site lives under /HAIDES/


def test_no_address_leaves_for_another_host():
    # Catches: a font, a script, an analytics call, a picture or a link pointing to a host the project does not own.
    # A source of the research section may be a link (`<a href>`) to its publisher's host: following a link is a
    # navigation the reader asks for, not a load, so viewing the page still fetches nothing from that host. Every
    # other attribute, the style sheet's `url()` and the script stay on the site.
    parsed = page()                                                          # the page
    outside = [f"<{tag} {name}>: {a}" for tag, name, a in addresses(parsed)  # the page's attributes
               if ABSOLUTE.match(a) and not allowed(a) and not (tag == "a" and name == "href" and cited(a))]
    for file in sorted(SITE.rglob("*")):                                     # every text file of the site
        if file.suffix in TEXT_KINDS:                                        # one that can name an address
            text = XMLNS.sub("", file.read_text(encoding="utf-8"))           # a drawing's namespace is no request
            outside += [f"{file.name}: {a}" for a in URL_IN_TEXT.findall(text)  # written anywhere
                        if not allowed(a) and not (file == PAGE and cited(a))]  # a source's link, in the page alone
    assert outside == []                                                     # the repository, the site, the sources


def test_the_allowed_forms_refuse_a_lookalike():
    # Catches: an allow-list that a longer owner name or another site's path would pass.
    assert allowed("https://github.com/Asynchronousx/HAIDES/releases/latest")  # a path under the repository
    assert allowed("https://asynchronousx.github.io/HAIDES/social-preview.png")  # the site's own picture
    assert not allowed("https://github.com/Asynchronousx/HAIDES-fork")      # another repository
    assert not allowed("https://github.com/Asynchronousx")                   # the owner's page
    assert not allowed("https://fonts.googleapis.com/css2?family=Hack")      # an outside font


def test_the_cited_hosts_are_exactly_the_sources_of_the_page():
    # Catches: a source host listed but no longer linked (the list grows stale), a link to a host not listed, or a
    # host test that a longer name, a plain-http link or a host named only in the path would pass.
    linked = {urlsplit(a).hostname for tag, name, a in addresses(page())     # the hosts the page's links name
              if tag == "a" and name == "href" and ABSOLUTE.match(a) and not allowed(a)}  # outside the project's own
    assert linked == CITED                                                   # each one listed, each listed one used
    assert cited("https://doi.org/10.1145/1357054.1357072")                  # a source as the page writes it
    assert not cited("http://doi.org/10.1145/1357054.1357072")               # not over plain http
    assert not cited("https://doi.org.example.com/")                         # a longer host
    assert not cited("https://example.com/?to=https://doi.org/")             # the host named only in the query


def test_the_site_stays_within_its_size_budget():
    # Catches: a film or picture swapped for a larger one that GitHub Pages would serve slowly to every visitor.
    files = [f for f in SITE.rglob("*") if f.is_file()]                      # everything published
    assert sum(f.stat().st_size for f in files) <= SITE_BYTES                # the whole site
    assert [f.name for f in files if f.stat().st_size > FILE_BYTES] == []    # no single file over its share


def test_the_content_security_policy_keeps_every_load_on_the_site():
    # Catches: a page with no policy, two policies, or one that lets a style, script, picture or film load elsewhere.
    found = policy(page())                                                   # directive → sources
    assert found.get("default-src") == ["'self'"]                            # the default: the site alone
    assert {name: found[name] for name in POLICED if name in found and found[name] != ["'self'"]} == {}  # none wider


def test_nothing_inline_needs_the_policy_loosened():
    # Catches: a `style=` attribute, a `<style>` or `<script>` body, or an `on…=` handler the policy would refuse.
    parsed = page()                                                          # the page
    inline = [(t, n) for t, a, _ in parsed.tags for n in a if n == "style" or n.startswith("on")]  # attributes
    assert inline == []                                                      # none
    assert parsed.bodies["style"].strip() == "" and parsed.bodies["script"].strip() == ""  # no body
    assert [a.get("src") for t, a, _ in parsed.tags if t == "script"] == ["site.js"]  # the one script, a file


def test_every_picture_says_what_it_shows():
    # Catches: an `<img>` with no `alt`, which a screen reader would read as its file name.
    images = [a for t, a, _ in page().tags if t == "img"]                    # every picture
    assert len(images) >= 10 and [a.get("src") for a in images if "alt" not in a] == []  # each has one


def test_the_first_screen_film_is_muted_in_markup():
    # Catches: a first screen's film that would start with sound on its own. Browsers let a film play by itself only
    # while it is muted (Chrome's autoplay policy: sound needs a click, tap or key on the page first), so the markup
    # says `muted`; the script asks for sound when it starts the film and falls back to muted when the browser refuses.
    parsed = page()                                                          # the page
    assert [a.get("id") for t, a, _ in parsed.tags if t == "video"] == ["film", "tour-film"]  # the two films
    # each film offered as WebM (VP9) first, then MP4 (H.264): a browser with no H.264 decoder (Firefox on a Fedora
    # without the full codecs) said «the file is corrupt» to the MP4 alone
    sources = [a.get("src") for t, a, _ in parsed.tags if t == "source"]   # in the page's order
    assert sources == ["media/haides.webm", "media/haides.mp4", "media/haides-long.webm", "media/haides-long.mp4"]
    hero = video(parsed, "film")                                             # the first screen's
    assert {"muted", "playsinline"} <= hero.keys() and "autoplay" not in hero  # silent; started by the script
    script = SCRIPT.read_text(encoding="utf-8")                              # the script, as text
    assert "film.muted = false" in script and "film.muted = true" in script  # sound asked for; muted when refused


def test_the_tour_film_has_controls_and_loads_only_its_header():
    # Catches: a tour film with no controls of its own, one that downloads whole on every visit, or one that starts on
    # its own.
    tour = video(page(), "tour-film")                                        # the long film
    assert "controls" in tour and tour.get("preload") == "metadata"          # its own controls; its header only
    assert "autoplay" not in tour                                            # played by the person


def rules(selector: str) -> "list[str]":
    """The bodies of the style sheet's rules that name `selector` as one of their selectors (media rules included)."""
    css = re.sub(r"/\*.*?\*/", "", STYLE.read_text(encoding="utf-8"), flags=re.S)  # the sheet, its comments dropped
    return [body for names, body in CSS_RULE.findall(css) if selector in [n.strip() for n in names.split(",")]]


def test_the_first_screen_moves_with_the_page_from_its_first_pixel():
    # Catches: the first screen held in place while the page scrolls (a sticky first screen over a taller room), or
    # its words folded away by the scroll: the page moves at once, the words always above the film.
    assert [b for b in rules(".hero") if "sticky" in b] == []                 # never held in place
    assert [b for b in rules(".run") if re.search(r"(?<![-\w])height\s*:", b)] == []  # as tall as its content
    assert "--p" not in SCRIPT.read_text(encoding="utf-8")                    # the words never fold with the scroll


def test_the_first_screen_film_has_minimal_controls_that_rest_with_the_pointer():
    # Catches: a film the person cannot pause; a control drawn as a bordered box, or an icon over 16 px; controls
    # that never hide while the pointer rests, or that hide while the film is paused.
    controls = [a for t, a, _ in page().tags if t == "button" and "ctl" in a.get("class", "").split()]  # the film's
    assert [a.get("id") for a in controls] == ["mute", "pause", "again", "grow"]  # sound, pause/play, back to the start, enlarge
    assert all(a.get("aria-label") for a in controls)                         # each says what it does
    assert [b for b in rules(".ctl") if re.search(r"(?<![-\w])border\s*:(?!\s*0\b)", b)] == []  # no box drawn
    assert any("width: 16px" in b and "height: 16px" in b for b in rules(".ctl svg"))  # the icon alone, 16 px
    assert any("opacity: 1" in b for b in rules(".frame.paused .ctl"))        # a paused film keeps them in sight
    script = SCRIPT.read_text(encoding="utf-8")                              # the script, as text
    assert "const SHOWN_MOVE = 2000, SHOWN_TAP = 3000, HELD_SHOWN = 4000;" in script  # after a move, a tap; the cue
    assert 'film.addEventListener("click"' in script                          # a press on the film pauses it



def test_the_first_screen_film_can_be_taken_back_and_moved_through():
    # Catches: a film that starts and can only go forwards: no way back to its start and no bar to move through it,
    # or a bar the keyboard and a screen reader cannot use; the bar hidden while the buttons show (or the reverse).
    tags = page().tags                                                       # the page's tags
    seek = [a for t, a, _ in tags if t == "input" and a.get("id") == "seek"]  # the seek bar
    assert seek and seek[0].get("type") == "range" and seek[0].get("aria-label")  # a range, named
    assert any("opacity: 1" in b for b in rules(".frame.paused .seek"))  # shown with the buttons
    script = SCRIPT.read_text(encoding="utf-8")                              # the script, as text
    assert 'again.addEventListener("click"' in script and "goTo(0)" in script  # the circle arrow: from the start
    assert "if (!calm) setTimeout(start, BY_ITSELF);" in script              # it starts by itself, less motion aside
    assert 'seek.addEventListener("keydown"' in script and "aria-valuetext" in script  # arrows move it; said as a time


def test_the_one_place_section_comes_before_the_tour():
    # Catches: the story of loose terminals gathered in one window missing, after the tour, or its picture unnamed.
    text = PAGE.read_text(encoding="utf-8")                                  # the page, as text
    assert text.index('id="hero"') < text.index('id="one-place"') < text.index('id="tour"')  # the second screen
    imgs = [a for t, a, _ in page().tags if t == "img" and a.get("src") == "media2/converge.jpg"]  # its picture
    assert imgs and imgs[0].get("alt")                                       # described
    assert '<span class="hl">all in one app</span>' in text                  # the key words in the accent


def test_each_panel_s_tour_link_sits_on_its_title_line():
    # Catches: a «Watch it in the tour» pushed under a panel's words (under f1's legend it stood alone on a third
    # line): in each of the five feature panels it shares the title's line, after the title.
    text = PAGE.read_text(encoding="utf-8")                                  # the page, as text
    panels = re.findall(r'<article class="panel" id="f[0-4]"[^>]*>(.*?)</article>', text, re.S)  # the five panels
    line = re.compile(r'<div class="panel-title"><h3>[^<]+</h3><button type="button" class="watch">Watch it in the tour')
    assert len(panels) == 5 and [i for i, body in enumerate(panels) if not line.search(body)] == []  # each on its line
    assert all(body.count('class="watch"') == 1 for body in panels)         # and nowhere else in the panel


def test_the_full_notes_are_always_shown():
    # Catches: the privacy notes folded behind a toggle again: they open under their own heading, with no button.
    text = PAGE.read_text(encoding="utf-8")                                  # the page, as text
    assert '<div class="trust-more">\n    <h3 class="facts-head notes-head">The full notes</h3>' in text  # shown, headed
    assert re.findall(r'<details class="([^"]*)"', text) == ["more"] * text.count("<details")  # only the sources fold
    assert ".trust-more summary" not in STYLE.read_text(encoding="utf-8")   # no style left for it


def test_every_time_the_page_names_lies_inside_its_film():
    # Catches: a chapter, a «Watch it in the tour» button or a small card that jumps past the tour's end, or shows a
    # time other than the second it jumps to; a first screen's film shorter than the second it opens at; a label that
    # says a length the film no longer has, after a film is swapped. The lengths come from each film's `mvhd` box.
    parsed = page()                                                          # the page
    hero, tour = video(parsed, "film"), video(parsed, "tour-film")           # the two films
    long = film_seconds(local("media/haides-long.mp4"))                                  # the tour's length
    short = film_seconds(local("media/haides.mp4"))                                 # the first screen's
    text = PAGE.read_text(encoding="utf-8")                                  # the page, as text
    jumps = [(float(t), SHOWN.findall(inner)) for _, t, inner in TIMED.findall(text)]  # (second, times shown)
    assert len(jumps) == text.count(' data-t="') >= 25                       # every jump read: chapters, panels, cards
    assert [t for t, _ in jumps if not 0 <= t < long] == []                  # each inside the tour
    assert [t for t, times in jumps if not times] == []                      # each shows a time
    shown = [(t, times[-1]) for t, times in jumps]                           # each jump's own time, its last m:ss
    assert [t for t, (m, s) in shown if int(m) * 60 + int(s) != math.floor(t)] == []  # the time it jumps to
    assert 0 <= float(OPEN_AT.search(SCRIPT.read_text(encoding="utf-8")).group(1)) < short  # opens inside the film
    assert said(hero["aria-label"]) == round(short) and said(tour["aria-label"]) == round(long)  # each says its length
    lengths = {int(m) * 60 + int(s) for m, s in SAID.findall(text)}          # every length the page's words say
    assert lengths == {round(short), round(long)}                            # each one a film's, the prose too


def test_the_page_script_stays_within_its_budgets():
    # Catches: the page's one script grown past its size, or a function grown past what a reader holds at once.
    script = JsFile(REPO, SCRIPT)                                            # parsed with the guard's reader
    assert script.lines <= SCRIPT_LINES                                      # the module's budget
    assert [(n, b - a + 1) for n, a, b in script.functions() if b - a + 1 > FUNCTION_LINES] == []  # each function
