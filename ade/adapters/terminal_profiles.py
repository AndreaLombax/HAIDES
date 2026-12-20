"""The only module that runs `dconf` (guard), with `dump` and nothing else: the colour profiles of GNOME
Terminal. Parsing is `model.palette_import.parse_profiles`.

A missing `dconf`, or a dump that prints nothing (no profile stored), is None; a `dconf` that fails, hangs or
prints something unreadable is a `ProfilesError` with its raw output, never an empty answer.
"""
from __future__ import annotations

from ade.adapters import _process                                            # bounded runs, always reaped

EXECUTABLE = "dconf"                                                         # found on the PATH, or absent
ARGS = ("dump", "/org/gnome/terminal/legacy/profiles:/")                     # read-only
_TIMEOUT_S, _MAX_BYTES = 10.0, 1024 * 1024                                   # seven profiles are a few kilobytes


class ProfilesError(RuntimeError):
    """`dconf dump` ran and gave no readable answer; `raw` is what it printed, shown as written."""

    def __init__(self, message: str, raw: str):
        """`message` says what failed; `raw` is the output."""
        super().__init__(message)                                            # the message
        self.raw = raw                                                       # never hidden


class TerminalProfiles:
    """Reads the terminal's profiles; changes none."""

    async def dump_raw(self) -> str | None:
        """What `dconf dump` printed for the profiles, or None when `dconf` is missing or prints nothing. Raises
        `ProfilesError` when it fails, hangs or prints something that is not UTF-8."""
        try:
            text = await _process.output_text((EXECUTABLE, *ARGS), _TIMEOUT_S, _MAX_BYTES)  # `dump` only
        except _process.Failed as failed:                                    # ran, and gave no readable answer
            raise ProfilesError(str(failed), failed.raw) from failed         # typed, with the raw output
        return text if text and text.strip() else None                       # nothing stored: None
