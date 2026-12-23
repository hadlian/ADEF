"""What a path really names, and the writing of a new file that never replaces one. Standard library only.

Two rules hold here for every caller. No link is followed on the way to a file that someone else named. And a file is written only
where there is none, by calls that fail when there is one, whatever a dialog has asked or the user has confirmed.
"""
from __future__ import annotations

import contextlib
import os
import pathlib
import stat
import uuid

from adef_mcp.access import SettingsError, _remote, _reserved, real, within

LEADS_ELSEWHERE = 0x20000000                                     # the bit of a reparse tag that symbolic links and junctions have, and files in the cloud have not


class Linked(OSError):
    """A step of the path is a symbolic link or a junction."""


class NotSaved(SettingsError):
    """The message is for the user."""


def odd(rest) -> bool:
    """The part of a path after the drive names a stream of a file (a:b), a device, or something that Windows would change."""
    return ":" in rest or (os.name == "nt" and _reserved(rest))


def plain(path, root):
    """The os.lstat of `path`. Every step below `root` is looked at before the next one, so nothing behind a link is even asked for."""
    here = root
    for step in os.path.relpath(path, root).split(os.sep):
        here = os.path.join(here, step)
        at = os.lstat(here)
        if stat.S_ISLNK(at.st_mode) or getattr(at, "st_reparse_tag", 0) & LEADS_ELSEWHERE:
            raise Linked("a link")
    return at


@contextlib.contextmanager
def open_plain(path, root):
    """Opens a regular file for reading, without links. The path is judged again while the file is open: Windows lets nobody move an
    open file or a folder above it, so what was judged is what is read."""
    before = plain(path, root)
    if not stat.S_ISREG(before.st_mode):
        raise OSError("not a file")
    with open(path, "rb") as f:
        now, opened = plain(path, root), os.fstat(f.fileno())
        if not before.st_ino == now.st_ino == opened.st_ino:
            raise OSError("the file was exchanged")
        yield f


def _publish(unfinished, place):
    """Gives the finished file its name. Fails if anything has that name, also when it came a moment ago."""
    if os.name == "nt":
        os.rename(unfinished, place)                             # Windows: never replaces
    else:
        os.link(unfinished, place)
        os.unlink(unfinished)


def export_copy(source, to, closed):
    """Writes the bytes of `source` to a new .json file `to`, whole or not at all. `closed` are folders where nothing may be put."""
    exists = NotSaved("there is already something with this name. ADEF never replaces a file, even if Windows asked and you agreed. Choose a new name")
    if any(ord(c) < 32 for c in to) or _remote(to) or not os.path.isabs(to):
        raise NotSaved("choose a folder on this computer")
    if odd(os.path.splitdrive(to)[1]):
        raise NotSaved("Windows does not take this as a plain file name")
    if not to.lower().endswith(".json"):
        raise NotSaved("a copy is always a new .json file")
    folder = real(os.path.dirname(os.path.normpath(to)))         # links in the folder's own path end here: what follows is about the real place
    if _remote(folder) or not os.path.isdir(folder):
        raise NotSaved("choose a folder on this computer")
    if any(within(folder, real(c)) for c in closed):
        raise NotSaved("this folder belongs to ADEF: its settings, its results or its private definitions. Choose another folder")
    place = os.path.join(folder, os.path.basename(to))
    if os.path.lexists(place):                                   # only to say it early; _publish is what protects
        raise exists
    content = pathlib.Path(source).read_bytes()
    unfinished, mine = os.path.join(folder, ".adef-unfinished-" + uuid.uuid4().hex), False
    try:
        with open(unfinished, "xb") as f:
            mine = True
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        if pathlib.Path(unfinished).read_bytes() != content:
            raise NotSaved("the copy did not read back as it was written")
        _publish(unfinished, place)
        mine = False
    except FileExistsError:
        raise exists from None
    finally:
        if mine:
            with contextlib.suppress(OSError):
                os.unlink(unfinished)
