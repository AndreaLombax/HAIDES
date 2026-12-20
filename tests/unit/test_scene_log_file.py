"""The scene `log_file` (and `kept_tab_diff` before it): every event in a file too, its path said first, and a start
«as left» to read. In process: nothing is served, no pty is opened."""
import json                                                                  # the file's lines

import pytest                                                                # an expected refusal

from ade.adapters.log import LogFieldError                                   # the real log's refusal
from tests.fakes import app                                                  # the fake composition
from tests.fakes.scenes import kept_tab_diff, log_file, terminal_stream      # under test; a scene it composes with


def prepared(tmp_path, *scenes):
    """The fake app's adapters, with the scenes' changes in the order given."""
    tmp_path.mkdir(parents=True, exist_ok=True)                              # the fake app's folder
    adapters = app.fake_adapters(tmp_path, home=app.FIXTURE_HOME)            # the app's fakes
    for scene in scenes:                                                     # in order
        scene.prepare(adapters, tmp_path)                                    # each scene
    return adapters                                                          # changed


def test_each_event_is_a_line_with_its_wall_instant_and_the_path_is_said_first(tmp_path, capsys):
    # Catches: a log a check cannot read from outside the fake app's process, or one on another clock than the page's.
    adapters = prepared(tmp_path, log_file)                                  # the scene alone
    assert capsys.readouterr().out == f"EVENTS {tmp_path / log_file.FILE}\n"  # said first, before any address
    adapters.log.event("terminal.join", page=1, count=1, state="waited")     # one event
    with pytest.raises(LogFieldError):                                       # refused as the real log refuses it
        adapters.log.event("terminal.join", words="made-up text")            # a field outside the closed list
    lines = [json.loads(line) for line in (tmp_path / log_file.FILE).read_text().splitlines()]
    assert [{k: v for k, v in line.items() if k != "t"} for line in lines] == [
        {"kind": "terminal.join", "page": 1, "count": 1, "state": "waited"}]  # the refused one never written
    assert lines[0]["t"] > 1.7e12 and adapters.log.events == [("terminal.join", {"page": 1, "count": 1, "state": "waited"})]


def test_the_layout_kept_selects_a_running_row_with_a_dragged_bar(tmp_path):
    # Catches: a start that is not «as left» (nothing selected, the sheet's widths), so it never meets the case.
    alone = prepared(tmp_path / "alone", log_file).store.layout              # over the default fixture
    stream = prepared(tmp_path / "stream", terminal_stream, log_file).store.layout  # over the stream's rows
    diff = prepared(tmp_path / "diff", terminal_stream, kept_tab_diff, log_file).store.layout  # the Diff tab kept
    assert alone["selected"] == log_file.first_running(app.fake_adapters(tmp_path / "x"))  # the fixture's first live row
    assert (stream["selected"], stream["tab"], diff["selected"], diff["tab"]) == (terminal_stream.ROW, "session",
                                                                                  terminal_stream.ROW, "diff")
    assert stream["widths"]["bar"] == log_file.BAR_WIDTH and stream["wings"] == ["bar", "menu"]  # dragged; both shown
