"""The second host's reader of who owns a connection's client end: no way that fits the code is known there yet, so it
reads nothing and answers with the refusal as the owner's error. The page's guard (`api.access.same_account`) refuses
an owner with no account, so every connection is refused, said in the log with this sentence."""
from __future__ import annotations

from ade.adapters.macos.refusal import refused                               # the one sentence
from ade.adapters.peer import Owner, PeerReader                              # the first host's reader; the answer


class MacPeerReader(PeerReader):
    """`PeerReader` whose `owner` reads no table: `own` is the first host's (the effective uid)."""

    async def owner(self, client_host: str, client_port: int, server_host: str, server_port: int) -> Owner:
        """No account, and the refusal as the reason."""
        return Owner(error=refused("the owner of a connection"))             # nothing read
