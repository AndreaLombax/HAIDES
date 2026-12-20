"""The guard's rule on build tags: the prose of the public tree says why a line exists, never when it was written.

A build tag points into the history of the build, which a reader of the tree cannot open: a task's id, a pointer
into the design, the plan or the list of questions, a review's finding, a stage or a phase of the build, a task, a
worker or a decision named by a letter, a date of the build, a pointer to the build's diary or task files. A date
beside a measurement, a probe or a snapshot is a fact about it and is not a tag.

The rule reads only what a person reads as prose: Python comments (through `tokenize`) and docstrings (through
`ast`), JavaScript comment nodes (through `jswalk`), the comments of a style sheet and of a page, the `#` comments of
the configuration files, and any other text file whole (Markdown, licences). Code and data are never read, so a
pattern below, or a line planted by a test, may hold a tag. JSON, locks and binary files hold no comment.
`build_tags(root)` is the rule; `scan(root, every=True)` counts every tag, the listed folders and files included.
"""
import ast                                                                   # docstrings
import io                                                                    # a source as a stream of lines
import re                                                                    # the forms
import tokenize                                                              # Python comments
from dataclasses import dataclass                                            # one finding
from pathlib import Path                                                     # the root

from tests.guard.exceptions import excepted                                  # what is listed, with its reason
from tests.guard.jswalk import JsFile                                        # JavaScript, parsed
from tests.guard.listing import tracked                                      # the files of git's index, never a walk
from tests.guard.pywalk import DOC_OWNERS                                    # what may start with a docstring

RULE = "build-tag"                                                           # its name in the guard and the exceptions
FORMS = (                                                                    # (form, pattern), each told from plain words
    ("task id", re.compile(r"(?<![\w#])(?=[0-9a-f]{0,5}\d)(?=[0-9a-f]{0,5}[a-f])[0-9a-f]{6}(?!\w)"
                           r"|\b(?i:task)\s+\d{6}\b")),                      # six hex characters, both kinds; or digits after «task»
    ("design pointer", re.compile(r"\bD§|\b(?i:plan|design)(?:'s)?\s+(?:§\s*)?\d+(?:\.\d+)*\b"
                                  r"|§\s*\d+(?:\.\d+)*\s+of\s+the\s+(?:design|plan)\b"
                                  r"|\bdesign\s+of\s+(?:the\s+)?(?:\d{1,2}\s+[A-Z][a-z]+|\d{4}-\d\d-\d\d)"
                                  r"|\bQ-\d{2,3}\b")),                       # a section, a dated design, a question
    ("review finding", re.compile(r"\b(?i:review)(?:'s)?\s+(?:[A-Z]-)?[HML]\d+\b"
                                  r"|\b(?:[A-Z]-)?[HML]\d+\s+of\s+the\s+review\b"
                                  r"|\b[A-Z]-[HML]\d+\b|\b(?i:findings?)\s+\d+\b")),  # high, medium, low, numbered
    ("build stage", re.compile(r"\b(?i:stage|phase)s?\s+\d+[a-z]?\b")),       # a stage or a phase by its number
    ("letter-named part", re.compile(r"\b(?i:task|worker|decision|remark|defect)s?\s+[A-HJ-Z]\d{0,2}\b")),  # not «I»
    ("build file", re.compile(r"\bdocs/(?:diary/[\w./-]*|(?:decisions|contracts|followup|look|gates|manual-gates"
                              r"|spike-findings)\.md)|(?<![\w./-])Task/"     # the diary, the build's notes, its tasks
                              r"|(?<![\w-])(?:live|session|corrections|review)_[\w<>-]+\.md\b")),  # a task's own files
)
DATE = re.compile(r"\b20\d\d-[01]\d-[0-3]\d\b")                              # a day of the build
MEASURED = re.compile(r"(?i)measur|probe|snapshot")                          # the words that keep a date beside them
PY_KINDS, JS_KINDS = frozenset({".py", ".spec"}), frozenset({".js", ".mjs", ".cjs"})  # parsed languages
CSS_COMMENT, HTML_COMMENT = re.compile(r"/\*.*?\*/", re.S), re.compile(r"<!--.*?-->", re.S)  # as `rules_page` reads them
HASH_NAMES = frozenset({".gitignore", ".containerignore", "Containerfile"})  # `#` comments, by file name
HASH_KINDS = frozenset({".toml", ".in", ".txt"})                             # `#` comments, by suffix
SILENT_KINDS = frozenset({".json", ".lock", ".png", ".ico", ".icns", ".woff2"})  # no comment in these


@dataclass(frozen=True)
class Tag:
    """One tag found: the file, the line, the form, and the text that matched."""
    rel: str                                                                 # from the root, forward slashes
    line: int                                                                # 1-based
    form: str                                                                # one of `FORMS`, or «build date»
    text: str                                                                # what matched


def _python(text: str) -> "list[tuple[int, str]]":
    """(line, text) of every comment and every docstring line of a Python source."""
    found = [(t.start[0], t.string) for t in tokenize.generate_tokens(io.StringIO(text).readline)
             if t.type == tokenize.COMMENT]                                  # each `#` comment
    for node in ast.walk(ast.parse(text)):                                   # each module, class and function
        body = getattr(node, "body", None) if isinstance(node, DOC_OWNERS) else None  # its statements
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                and isinstance(body[0].value.value, str):                    # it starts with a docstring
            doc = body[0].value                                              # the literal, quotes and all
            found += [(doc.lineno + i, line) for i, line in enumerate(ast.get_source_segment(text, doc).splitlines())]
    return found                                                             # comments first, then docstrings


def _blocks(pattern: "re.Pattern", text: str) -> "list[tuple[int, str]]":
    """(line, text) of every line of every block comment `pattern` finds."""
    return [(text.count("\n", 0, m.start()) + 1 + i, line)                   # the block's first line, then on
            for m in pattern.finditer(text) for i, line in enumerate(m.group(0).splitlines())]


def prose(root: Path, rel: str) -> "list[tuple[int, str]]":
    """(line, text) of what a person reads as prose in one file, chosen by the file's kind."""
    path = root / rel                                                        # on disk
    if path.suffix in SILENT_KINDS:                                          # data or binary by kind
        return []                                                            # nothing to read
    data = path.read_bytes()                                                 # the bytes
    if b"\0" in data:                                                        # binary, whatever its name
        return []                                                            # nothing to read
    text = data.decode("utf-8", "replace")                                   # the text
    if path.suffix in PY_KINDS:                                              # Python, and the packager's spec
        return _python(text)                                                 # comments and docstrings
    if path.suffix in JS_KINDS:                                              # JavaScript
        return [(n.start_point.row + 1 + i, line) for n in JsFile(root, path).nodes() if n.type == "comment"
                for i, line in enumerate(n.text.decode("utf-8", "replace").splitlines())]  # comment nodes only
    if path.suffix == ".css":                                                # a style sheet
        return _blocks(CSS_COMMENT, text)                                    # `/* … */`
    if path.suffix in (".html", ".svg"):                                     # a page or a drawing
        return _blocks(HTML_COMMENT, text)                                   # `<!-- … -->`
    lines = list(enumerate(text.splitlines(), 1))                            # numbered from 1
    if path.name in HASH_NAMES or path.suffix in HASH_KINDS:                 # a configuration file
        return [(n, line[line.index("#"):]) for n, line in lines if "#" in line]  # from `#` to the end
    return lines                                                             # Markdown and any other text: whole


def tags_in(line: str) -> "list[tuple[str, str]]":
    """(form, text) of every build tag in one line of prose."""
    found = [(form, m.group(0)) for form, pattern in FORMS for m in pattern.finditer(line)]  # the six patterns
    if not MEASURED.search(line):                                            # no measurement beside the date
        found += [("build date", m.group(0)) for m in DATE.finditer(line)]   # a day of the build
    return found                                                             # in the order of the forms


def scan(root: Path, every: bool = False) -> "list[Tag]":
    """Every tag in the prose of the files git tracks under `root`; the entries of `exceptions.ALLOWED` are passed
    over unless `every` is set (the census)."""
    out = []                                                                 # findings
    for rel in tracked(root):                                                # every tracked path
        if (not every and excepted(RULE, rel)) or not (root / rel).is_file():  # listed; deleted, not staged
            continue                                                         # not read
        out += [Tag(rel, n, form, text) for n, line in prose(root, rel) for form, text in tags_in(line)]
    return out                                                               # in git's order, then by line


def build_tags(root: Path) -> "list[str]":
    """No build tag in the prose of a tracked file outside the listed ones: each found is `path:line: <form> <text>`."""
    return [f"{t.rel}:{t.line}: {t.form} {t.text!r}: a comment says why the line exists, not when it was written"
            for t in scan(root)]                                             # empty when the prose is clean
