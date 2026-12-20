"""Every command of the table is entered, in its family and with its kind; names are frozen."""
from ade.model.command import ARG_TYPES, Kind                                # the kinds, the argument types
from ade.usecases.commands import FAMILIES, account, arrange, keys, person, run, see  # the registration list

EXPECTED = {                                                                 # family → its commands, in order
    "see": ["state", "commands", "diff", "file-diff", "ls", "file", "artifacts", "subagents", "subagent-items",
            "logs", "themes", "profiles", "fonts", "folded-file",           # the settings' reads; the edge peek's file
            "worktrees", "history", "link", "elsewhere", "about"],                                   # worktrees, hidden ones, a link, outside ones; About
    "arrange": ["select", "tab", "open-file", "open-link", "reveal-link",
                "reveal-file", "open-default",                               # a Files row's two acts on its path
                "close-file", "wing", "fold", "unfold",
                "collapse",
                "show-subagent", "toggle-branch", "widths", "centre", "palette", "font", "size", "corners",
                "colours",                                                   # the coloured labels
                "edge-peek",                                                 # the edge peek
                "zoom", "zoom-in", "zoom-out", "zoom-reset", "import-palette", "open-window", "redraw",  # the zoom; a window; the pane redrawn
                "next-waiting",                                              # `w`: the next row that waits
                "diff-unfold",                                               # one file of the Diff tab
                "worktree", "rename", "pin", "filter",                       # a pick; the label; the pin; the filter
                "filter-folder"],                                            # the filter's one folder
    "run": ["start", "stop", "restart", "delete", "hide", "hide-all", "restore", "adopt", "forget",  # the hide, all of
                                                                             # them, the restore; `adopt`
            "forget-all",                                                    # the history cleared in one go
            "resumable", "resume", "trust", "agent-view",                    # the panel's past conversations, last row
            "agent-view-close"],                                             # the view's row in the list
    "keys": ["keys"],
    "person": ["keys-switch", "setting", "folders", "pick-folder", "bring", "shell", "open-shell", "end-shell"],
    "account": ["account", "account-login"],                                 # the account's menu
}
CHANGES_VIEW = ["select", "tab", "open-file", "open-link", "reveal-link", "reveal-file", "close-file", "wing", "fold",
                "unfold",
                "collapse",
                "show-subagent", "toggle-branch", "widths", "centre", "next-waiting", "diff-unfold",
                "worktree", "rename", "pin", "filter", "filter-folder", "hide", "hide-all", "restore", "adopt", "resume", "trust", "shell", "open-shell",
                "end-shell", "account-login"]                               # refused to
                                                                             # callers in the
                                                                             # quiet period


def test_the_five_families_in_the_order_of_the_design():
    """See, arrange, run sessions, keys, person only."""
    assert [family.FAMILY for family in FAMILIES] == ["see", "arrange", "run", "keys", "person", "account"]
    assert FAMILIES == (see, arrange, run, keys, person, account)            # the registration list itself


def test_every_command_is_entered_in_its_family():
    """The eighty names, family by family."""
    assert {family.FAMILY: [spec.name for spec in family.SPECS] for family in FAMILIES} == EXPECTED
    names = [spec.name for family in FAMILIES for spec in family.SPECS]      # the whole table
    assert len(names) == len(set(names)) == 81                               # no name twice


def test_kinds_and_what_changes_the_view():
    """`keys` is of the keys kind, nineteen commands are a person's alone, the rest are open; thirty-one change the view,
    and a start changes it only when it is asked to select."""
    kinds = {spec.name: spec.kind for family in FAMILIES for spec in family.SPECS}  # name → kind
    assert [n for n, k in kinds.items() if k is Kind.KEYS] == ["keys"]
    assert [n for n, k in kinds.items() if k is Kind.PERSON] == ["open-default",  # a Files row's file, by the desktop
                                                                 "hide-all", "forget", "forget-all", "resumable", "resume", "trust", "agent-view",
                                                                 "agent-view-close", "keys-switch", "setting", "folders", "pick-folder",
                                                                 "bring", "shell", "open-shell", "end-shell",
                                                                 "account", "account-login"]  # the panel's three, the drawer's three; the account row's two
    assert sum(k is Kind.OPEN for k in kinds.values()) == 61                 # `reveal-file`, `redraw`, `next-waiting`, `edge-peek`, `about`,
                                                                             # `link`, `elsewhere`, `adopt`,
                                                                             # `folded-file`, `worktrees`, `worktree`, `colours`,
                                                                             # `hide`, `restore`, `rename`, `pin`, `history`, `filter`, `filter-folder`: open to all
    specs = {spec.name: spec for family in FAMILIES for spec in family.SPECS}  # name → spec
    assert [n for n, s in specs.items() if s.changes_view] == CHANGES_VIEW
    assert [n for n, s in specs.items() if s.view_if] == ["start"] and specs["start"].view_if == "select"


def test_every_spec_is_well_formed_and_has_a_stage():
    """One line of help, arguments of a known type, a choice with its choices, and a stage for each handler."""
    for family in FAMILIES:                                                  # each family
        assert set(family.STAGE) == {spec.name for spec in family.SPECS}     # a stage per command, no stray one
        assert set(family.STAGE.values()) <= {"3", "4C", "4D", "4E", "4F", "4G"}  # one of the build's labels
        for spec in family.SPECS:                                            # each command
            assert spec.help and "\n" not in spec.help, spec.name            # one line
            assert all(arg.type in ARG_TYPES for arg in spec.args), spec.name  # a known type
            assert all(bool(arg.choices) == (arg.type == "choice") for arg in spec.args), spec.name


def test_the_keys_command_names_its_session_and_the_named_keys():
    """`keys` takes the session it is meant for first; a named key is the bytes a terminal sends."""
    spec = keys.SPECS[0]                                                     # the one command of the family
    assert [(a.name, a.type, a.required) for a in spec.args] == [("session", "session", True), ("text", "str", False),
                                                                 ("keys", "names", False)]
    assert keys.NAMED_KEYS["enter"] == b"\r" and keys.NAMED_KEYS["newline"] == b"\n"  # Enter; Shift+Enter's line feed
    assert keys.NAMED_KEYS["esc"] == b"\x1b" and keys.NAMED_KEYS["shift-tab"] == b"\x1b[Z" and keys.NAMED_KEYS["ctrl-c"] == b"\x03"
