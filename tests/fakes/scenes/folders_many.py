"""The scene `folders_many` (`--scene folders_many`): one own session in each of eight made-up folders, so that the
filter's line offers six folders and the line `2 more folders` (`folders_offer.prepare_many`)."""
from __future__ import annotations

from tests.fakes.scenes.folders_offer import prepare_many as prepare        # the scene's one step

__all__ = ["prepare"]                                                        # what the fake app calls
