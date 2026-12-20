"""`Env.environment()`: the whole mapping an `Env` reads, copied, for the shell's mode to merge with
the login shell's. On made-up mappings only: no value of the real environment is read or shown."""
from ade.adapters.env import Env                                             # under test
from tests.fakes.env import FakeEnv                                          # its fake


def test_the_whole_mapping_is_handed_out_as_a_copy():
    # Catches: a filtered mapping (the pty's: terminal and session names dropped, TERM added) taken for the process's
    # own, or the source changed through the copy.
    source = {"PATH": "/made-up/bin", "CLAUDECODE": "1", "VTE_VERSION": "7", "A": "b"}  # odd names kept too
    whole = Env(source).environment()                                        # under test
    assert whole == {"PATH": "/made-up/bin", "CLAUDECODE": "1", "VTE_VERSION": "7", "A": "b"} and whole is not source
    whole["A"] = "changed"                                                   # the copy changed
    assert source["A"] == "b"                                                # the source not


def test_an_env_over_a_merged_mapping_reads_it():
    # Catches: the merged mapping handed to `Env` and then not read (the knob that changes nothing).
    env = Env({"PATH": "/made-up/login/bin:/usr/bin", "HOME": "/made-up/home"})  # as the shell's mode builds it
    assert env.pty_environment()["PATH"] == "/made-up/login/bin:/usr/bin" and str(env.home()) == "/made-up/home"


def test_the_fake_hands_out_its_made_up_environment(tmp_path):
    # Catches: a fake that reads the real process.
    assert FakeEnv(tmp_path).environment() == {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path / "home")}
