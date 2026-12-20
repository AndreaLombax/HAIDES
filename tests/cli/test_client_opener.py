"""The client's one opener stays its own: `ade <command>` sends its
request through an opener with no proxy and no redirect, local to that one call, and installs nothing for the rest
of the process. The backend is served in process; the client runs in a thread, as in `tests/cli/test_ade.py`.
"""
import asyncio                                                               # the in-process server
import urllib.request                                                        # what the client must leave alone

from tests.cli.test_ade import with_backend                                  # a served backend and its control file


def test_the_client_installs_no_opener_for_the_process(tmp_path, monkeypatch):
    # Catches: a client that replaces the process's default opener (another caller in the same process would then
    # lose its proxy settings or its redirects without knowing why).
    installed = []                                                           # each opener installed
    monkeypatch.setattr(urllib.request, "install_opener", installed.append)  # recorded, not installed

    def run(env, control, _backend):
        """`ade commands`, then `ade state`, as the client runs them."""
        from ade.cli import ade as cli                                       # the client, in its thread
        return [cli.main(["commands"], env, control), cli.main(["state"], env, control)]
    codes = asyncio.run(with_backend(tmp_path, run))                         # served, then asked twice
    assert codes == [0, 0] and installed == []                               # answered; nothing installed
