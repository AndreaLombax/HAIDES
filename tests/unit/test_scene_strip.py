"""The scene `strip`: three running background rows in one folder, one with a subagent, one with 207
of which three are still written and the rest ended hours ago with no flag, one that ended its turn with a question.
In process: nothing is served. Every value is written out here, never taken from the scene's code.
"""
import asyncio                                                               # the fakes' coroutines
import json                                                                  # the conversation's lines

from tests.fakes import app                                                  # the fake composition
from tests.fakes.scenes import strip                                         # under test

HOURS_S = 3 * 3600                                                           # three hours, written out


def prepared(tmp_path):
    """The fake app's adapters, with the scene's changes."""
    adapters = app.fake_adapters(tmp_path, home=app.FIXTURE_HOME)            # the app's fakes
    strip.prepare(adapters, tmp_path)                                        # the scene
    return adapters                                                          # changed


def test_three_running_background_rows_one_asks(tmp_path):
    # Catches: a scene whose rows with subagents show a card instead of a terminal (interactive, or no process), or
    # whose question is a pending dialog (`waitingFor` set) rather than the end of a turn.
    adapters = prepared(tmp_path)                                            # the scene's fakes
    listed = asyncio.run(adapters.cli.list_raw("/home/user"))                # one read
    assert [e["id"] for e in listed] == ["00000021", "00000022", "00000023"]  # in this order
    assert all(e["kind"] == "background" and "pid" in e and e["cwd"] == "/home/user/strip" for e in listed)
    asks = listed[2]                                                         # the question
    assert (asks["state"], asks["status"], "waitingFor" in asks) == ("blocked", "idle", False)
    assert asyncio.run(adapters.fs.resolve("/home/user/strip")) == "/home/user/strip"  # its folder exists
    assert adapters.store.settings == {"poll_visible_s": 1.0}                # read every second


def test_one_subagent_and_207_three_still_written(tmp_path):
    # Catches: a strip scene too small to fill a line, or whose ended subagents carry the flag (the defect was 204
    # subagents with no flag shown running for days).
    adapters = prepared(tmp_path)
    reader, now = adapters.transcripts, adapters.clock.now()                 # the fake reader; the app's clock

    async def body():
        one = await reader.find_transcript("00000000-0000-4000-8000-000000000021")
        many = await reader.find_transcript("00000000-0000-4000-8000-000000000022")
        return await reader.subagent_files(one), await reader.subagent_files(many)
    one, many = asyncio.run(body())
    assert [s.agent for s in one] == ["a0000000000000001"] and reader.written_at[one[0].transcript] is None
    assert len(many) == 207 and not any("finished" in s.meta for s in many)  # no flag on any of them
    still = [s.agent for s in many if reader.written_at[s.transcript] is None]  # written now
    assert still == ["a0000000000000032", "a0000000000000078", "a00000000000000c8"]  # 50, 120, 200
    ago = {s.agent: now - reader.written_at[s.transcript] for s in many if s.agent not in still}
    assert len(ago) == 204 and ago["a0000000000000000"] == HOURS_S and ago["a00000000000000ce"] == HOURS_S + 206


def test_the_question_is_a_prompt_then_an_answer(tmp_path):
    # Catches: a «question» row with no prompt (it would read «waiting for your first prompt», not «needs you»).
    adapters = prepared(tmp_path)
    path = asyncio.run(adapters.transcripts.find_transcript("00000000-0000-4000-8000-000000000023"))
    lines = [json.loads(raw) for raw in adapters.transcripts.files[path].splitlines()]
    assert [line["type"] for line in lines] == ["user", "assistant"]         # one turn each
    assert lines[0]["message"]["content"] == "made-up prompt that gets a question back"
    assert lines[1]["message"]["content"] == [{"type": "text",
                                               "text": "made-up question: which of the two files should I keep?"}]
