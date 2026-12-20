"""A log that keeps its events in memory, and refuses what the real one refuses: the same check is called."""
from __future__ import annotations

from ade.adapters.log import Log, _validated                                 # the adapter it stands for; its one check


class FakeLog:
    """`events` holds every (kind, fields) in order, the fields as they were given."""
    ADAPTER = Log                                                            # checked against it

    def __init__(self):
        """Empty."""
        self.events: list[tuple[str, dict[str, object]]] = []                # what was logged

    def event(self, kind: str, **fields: object) -> None:
        """Keep the event; a field outside the closed list, bytes, an object or an unredacted prompt is refused
        with `LogFieldError`, by the real log's own check, so the two cannot drift."""
        _validated(kind, fields)                                             # raises as the real log raises
        self.events.append((kind, dict(fields)))                             # kept
