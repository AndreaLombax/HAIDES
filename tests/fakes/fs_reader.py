"""A checkout in memory: files, folders and links under absolute made-up paths; nothing touches the disk. Links
resolve segment by segment as `os.path.realpath` does, and the real reader's own rules decide what is text and what
lies outside the root, so the fake cannot drift from it."""
from __future__ import annotations

import errno                                                                 # the system's error numbers
import posixpath                                                             # path arithmetic only

from ade.adapters.fs_reader import FsReader, _decoded, _inside               # the adapter it stands for; its rules
from ade.model.tree import DIR, FILE, LINK, DirEntry                         # what a listing holds

_MAX_HOPS = 40                                                               # links followed before «too many levels»


class FakeFsReader:
    """`files`, `dirs` and `links` (path → target as written) are the whole disk; `root` is the checkout; `programs`
    (pid → program) is what `program_of` reads, empty until a test or a scene fills it."""
    ADAPTER = FsReader                                                       # checked against it

    def __init__(self, root: str):
        """An empty checkout at `root` (its parent folders exist)."""
        self.root = posixpath.normpath(root)                                 # absolute
        self.files: dict[str, bytes] = {}                                    # path → content
        self.dirs: set[str] = set()                                          # every folder
        self.links: dict[str, str] = {}                                      # path → target, as written
        self.programs: dict[int, str] = {}                                   # pid → its program, as its link writes it
        self._folder(self.root)                                              # the checkout and its parents

    def add_file(self, path: str, data: bytes | str = b"") -> str:
        """A file at `path` (relative to the root, or absolute), its folders created; its absolute path."""
        full = self._abs(path)                                               # where it goes
        self._folder(posixpath.dirname(full))                                # its folders
        self.files[full] = data.encode("utf-8") if isinstance(data, str) else bytes(data)  # as on disk
        return full                                                          # for the test

    def add_dir(self, path: str) -> str:
        """A folder at `path`; its absolute path."""
        full = self._abs(path)                                               # where it goes
        self._folder(full)                                                   # it and its parents
        return full                                                          # for the test

    def add_link(self, path: str, target: str) -> str:
        """A link at `path` to `target` (absolute, or relative to the link's folder, as `ln -s` writes it)."""
        full = self._abs(path)                                               # where it goes
        self._folder(posixpath.dirname(full))                                # its folder
        self.links[full] = target                                            # as written
        return full                                                          # for the test

    async def list_dir(self, path: str, root: str) -> list[DirEntry]:
        """The names directly in `path`, a link listed (never followed) with `outside` as the real one sets it."""
        folder = self._real(path, strict=True)                               # a link to a folder lists the folder
        if folder not in self.dirs:                                          # a file
            raise NotADirectoryError(errno.ENOTDIR, "Not a directory", path)  # as `os.scandir` says
        real_root = self._real(root, strict=False)                           # the checkout, links resolved
        names = {p for p in (*self.files, *self.dirs, *self.links) if posixpath.dirname(p) == folder and p != folder}
        return [DirEntry(posixpath.basename(p), LINK, outside=not _inside(self._real(p, strict=False), real_root))
                if p in self.links else DirEntry(posixpath.basename(p), DIR if p in self.dirs else FILE)
                for p in names]                                              # unsorted, uncapped

    async def list_folders(self, path: str) -> list[str]:
        """The folders' names directly in `path`, a link counted when it leads to a folder."""
        folder = self._real(path, strict=True)                               # a link to a folder lists the folder
        if folder not in self.dirs:                                          # a file
            raise NotADirectoryError(errno.ENOTDIR, "Not a directory", path)  # as `os.scandir` says
        names = [p for p in (*self.files, *self.dirs, *self.links) if posixpath.dirname(p) == folder and p != folder]
        return [posixpath.basename(p) for p in names if self._leads_to_folder(p)]  # unsorted, uncapped

    async def folders_holding(self, folder: str, path: str, most: int) -> list[tuple[str, str]] | None:
        """The folders directly in `folder` (dot names skipped, a link to a folder counted; None past `most`) under
        which `path` exists, with where it leads, in name order, as the real one answers it."""
        real = self._real(folder, strict=True)                               # a link to a folder looks in the folder
        if real not in self.dirs:                                            # a file
            raise NotADirectoryError(errno.ENOTDIR, "Not a directory", folder)  # as `os.scandir` says
        inside = [p for p in (*self.files, *self.dirs, *self.links) if posixpath.dirname(p) == real and p != real]
        names = sorted(posixpath.basename(p) for p in inside                 # in name order
                       if not posixpath.basename(p).startswith(".") and self._leads_to_folder(p))  # folders only
        if len(names) > most:                                                # past the cap
            return None                                                      # too many
        found = []                                                           # (name, where it leads)
        for name in names:                                                   # each folder
            try:
                found.append((name, self._real(posixpath.join(folder, name, path), strict=True)))  # links followed
            except OSError:                                                  # not there, a loop
                continue                                                     # not a holder
        return found                                                         # as the real one

    def _leads_to_folder(self, path: str) -> bool:
        """True for a folder, or a link that resolves to one; a broken link is no folder."""
        try:
            return self._real(path, strict=True) in self.dirs                # followed, as `is_dir()` follows
        except OSError:                                                      # a link to nowhere, a loop
            return False                                                     # not a folder

    async def read_text(self, path: str, max_bytes: int) -> tuple[str, bool]:
        """The text up to `max_bytes` and whether it was cut, by the real reader's rule."""
        real = self._real(path, strict=True)                                 # links followed
        if real in self.dirs:                                                # a folder is no text
            raise IsADirectoryError(errno.EISDIR, "Is a directory", path)    # as the real one says
        data = self.files[real][:max_bytes + 1]                              # bounded
        return _decoded(path, data[:max_bytes], len(data) > max_bytes), len(data) > max_bytes

    async def resolve(self, path: str) -> str:
        """The path with every link followed; `FileNotFoundError` when it does not exist."""
        return self._real(path, strict=True)                                 # as `realpath(strict=True)`

    async def program_of(self, pid: int, root: str = "/proc") -> str | None:
        """The program `programs` gives the pid (empty by default: no pid has one), or None; never the real `/proc`."""
        return self.programs.get(pid)                                        # from the table only

    def _abs(self, path: str) -> str:
        """`path` made absolute against the root."""
        return posixpath.normpath(posixpath.join(self.root, path))           # an absolute path stays

    def _folder(self, path: str) -> None:
        """`path` and every parent of it are folders."""
        while path not in self.dirs:                                         # up to one already known
            self.dirs.add(path)                                              # a folder
            if path == "/":                                                  # the top
                break                                                        # done
            path = posixpath.dirname(path)                                   # its parent

    def _real(self, path: str, strict: bool, hops: int = 0) -> str:
        """`os.path.realpath`: segment by segment, `..` after the links before it; with `strict`, the result
        must exist."""
        current = "/"                                                        # from the top
        for part in path.split("/"):                                         # each segment as written
            if part in ("", "."):                                            # nothing to do
                continue                                                     # the next one
            if part == "..":                                                 # up from where the links led
                current = posixpath.dirname(current)                         # the parent
                continue                                                     # the next one
            current = posixpath.join(current, part)                          # one step down
            if current in self.links:                                        # a link: follow it
                if hops >= _MAX_HOPS:                                        # a loop of links
                    raise OSError(errno.ELOOP, "Too many levels of symbolic links", path)
                current = self._real(posixpath.join(posixpath.dirname(current), self.links[current]), False, hops + 1)
        if strict and current not in self.files and current not in self.dirs:  # nothing there
            raise FileNotFoundError(errno.ENOENT, "No such file or directory", path)
        return current                                                       # absolute
