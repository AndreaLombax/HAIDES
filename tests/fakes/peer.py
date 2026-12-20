"""The reader of the TCP tables, made up: it answers what a check tells it, for any connection, and records every
connection it was asked about. It stands only for another account's client and for a table that cannot be read;
the rigs run the real reader (`tests/fakes/app.py`)."""
from __future__ import annotations

from ade.adapters.peer import Owner, PeerReader                              # the adapter it stands for; its answer

OWN_UID = 4242                                                               # the backend's made-up account


class FakePeerReader:
    """`answers` are given first, one per read, in order; then `Owner(uid, error)` for every read. `asked` records
    the four values of each read, in order; `own()` answers `own_uid`."""
    ADAPTER = PeerReader                                                     # checked against it

    def __init__(self, uid: int | None = OWN_UID, error: str | None = None, answers: list[Owner] | None = None,
                 own_uid: int = OWN_UID):
        """By default every client is the backend's own account."""
        self.uid, self.error, self.own_uid = uid, error, own_uid             # the answer after the scripted ones
        self.answers = list(answers or [])                                   # answered first, in order
        self.asked: list[tuple[str, int, str, int]] = []                     # every read asked for

    def own(self) -> int:
        """The backend's made-up account."""
        return self.own_uid                                                  # as told

    async def owner(self, client_host: str, client_port: int, server_host: str, server_port: int) -> Owner:
        """Recorded; then the next scripted answer, or the standing one."""
        self.asked.append((client_host, client_port, server_host, server_port))  # recorded first
        return self.answers.pop(0) if self.answers else Owner(uid=self.uid, error=self.error)  # as scripted
