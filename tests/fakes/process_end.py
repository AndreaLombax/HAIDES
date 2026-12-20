"""The hang-up, made up: no process is signalled. Each pid asked for is recorded; the fake is scripted to
end the entry (the fake list no longer lists that pid), to leave it running, or to raise."""
from __future__ import annotations

from ade.adapters.process_end import ProcessEnd                              # the adapter it stands for

END, STAY = "end", "stay"                                                    # the two scripted ends that are not errors


class FakeProcessEnd:
    """`outcome` is `END` (the entry with that pid leaves `cli.entries`), `STAY` (it stays listed) or an exception to
    raise (the adapter's refusal, the system's); `asked` records every (pid, key), in order. `cli` is the fake list a
    hang-up ends an entry of; None ends nothing."""
    ADAPTER = ProcessEnd                                                     # checked against it

    def __init__(self, cli=None):
        """Nothing asked yet; a hang-up ends its entry."""
        self.cli, self.outcome = cli, END                                    # the list; what a hang-up does
        self.asked: list[tuple[int, str]] = []                               # every hang-up asked for

    async def hang_up(self, pid: int, key: str) -> bool:
        """Recorded; then as scripted."""
        self.asked.append((pid, key))                                        # recorded first
        if isinstance(self.outcome, BaseException):                          # a refusal, or the system's error
            raise self.outcome                                               # as the adapter raises it
        if self.outcome == END and self.cli is not None:                     # the process ends
            self.cli.entries = [e for e in self.cli.entries if e.get("pid") != pid]  # no longer listed
        return True                                                          # sent
