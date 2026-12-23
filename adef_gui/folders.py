"""The authorized folders, the copying of a file into one of them, and what the window remembers. Standard library only.

The settings are the MCP server's own file, judged by its own access.load_settings, so the window can never authorize what the
server would refuse. An import copies; it never moves, changes or deletes an original.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
import stat
import uuid
from dataclasses import dataclass, field

from adef_gui.files import Linked, odd, open_plain, plain
from adef_mcp import access
from adef_mcp.access import SettingsError, _remote, real, within

# How far the search for companion files goes. MOST_DEEP and MOST_JSON end only the search, and that is told; the others end the import with a message.
MOST_FILES, MOST_NAMES, MOST_BYTES = 2000, 200_000, 1 << 30
MOST_DEEP, MOST_JSON, MOST_SEARCHED = 4, 32 << 20, 128 << 20
BESIDE = json.loads(pathlib.Path(__file__).with_name("companions.json").read_text(encoding="utf-8"))["beside"]


# --- settings and memory --------------------------------------------------------------

def _write(path, d):
    """Whole or not at all."""
    path = pathlib.Path(path)
    unfinished = path.with_name(".unfinished-" + uuid.uuid4().hex[:8])
    try:
        unfinished.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(unfinished, path)
    finally:
        unfinished.unlink(missing_ok=True)


def import_folder(config) -> pathlib.Path:
    """`inputs`, beside the folder that holds the settings: local/inputs for local/mcp/settings.json."""
    return pathlib.Path(config).resolve().parent.parent / "inputs"


def first_settings(config):
    """For an installation without settings: only ADEF's own folder for imports is authorized."""
    config = pathlib.Path(config)
    if not config.exists():
        inputs = import_folder(config)
        inputs.mkdir(parents=True, exist_ok=True)
        config.parent.mkdir(parents=True, exist_ok=True)
        _write(config, {"inputDirs": [str(inputs)], "referenceDirs": [], "resultsDir": str(config.resolve().parent / "results")})


def too_broad(folder) -> bool:
    """A drive, or a folder that holds the whole user folder or Windows."""
    folder = real(folder)
    if folder == os.path.dirname(folder):
        return True
    return any(within(real(p), folder) for p in (os.path.expanduser("~"), os.environ.get("SystemRoot", r"C:\Windows")))


def change_folders(config, name, add=None, remove=None):
    """Adds or removes one folder of inputDirs or referenceDirs. The new settings are checked before they replace the old."""
    config = pathlib.Path(config)
    access.load_settings(config)                                 # a damaged file is told, not written over
    d = json.loads(config.read_text(encoding="utf-8-sig"))
    folders = list(d.get(name, []))
    if add is not None:
        if too_broad(add):
            raise SettingsError("this folder is too broad: a whole drive, your whole user folder or Windows cannot be authorized. Choose the folder that holds your tunes")
        if real(add) not in map(real, folders):
            folders.append(os.path.normpath(add))
    if remove is not None:
        folders = [f for f in folders if real(f) != real(remove)]
    trial = config.with_name(".trial-" + uuid.uuid4().hex[:8])
    try:
        _write(trial, dict(d, **{name: folders}))
        access.load_settings(trial)
        os.replace(trial, config)
    finally:
        trial.unlink(missing_ok=True)


class Memory:
    """What the window remembers: the last browsed folder. Losing it does no harm, so no failure is told."""

    def __init__(self, config):
        self.path = pathlib.Path(config).with_name("gui-state.json")
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            self.d = d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            self.d = {}

    @property
    def last_folder(self):
        folder = self.d.get("lastFolder")
        return folder if isinstance(folder, str) and os.path.isdir(folder) else None

    @last_folder.setter
    def last_folder(self, folder):
        self.d["lastFolder"] = str(folder)
        try:
            _write(self.path, self.d)
        except OSError:
            pass


# --- importing ------------------------------------------------------------------------
#
# The boundary. Before the user agrees, ADEF opens one file: the one that the user chose. What that file names is judged by the text:
#   below the chosen file's own folder   looked for, never through a link; proposed if it is there; not opened
#   below an authorized folder           the same; ADEF may read there
#   anywhere else, by a relative path    not even looked for; the path is shown, and the user can add the files of a folder
#   by a full path                       not even looked for; the path is shown; never copied, because the copy would not be found
#   on a network                         left alone
# A companion is opened, to see what it names in turn, only when the user agreed to that very file or has authorized its folder.

@dataclass
class Plan:
    source: str
    files: list = field(default_factory=list)                    # (original, place in the import), the source first: exactly what is copied
    outside: list = field(default_factory=list)                  # named by a relative path that leaves the source's folder; not looked at
    by_full_path: list = field(default_factory=list)             # named by a full path; not looked at
    left_out: list = field(default_factory=list)                 # (path, why)
    unread: list = field(default_factory=list)                   # proposed .json files that were not opened yet

    @property
    def folder(self):
        return os.path.dirname(self.source)

    def told(self) -> set:
        """Everything of this plan that a user has to know before agreeing."""
        return {("file", os.path.normcase(p)) for p, _ in self.files} | {("not copied", os.path.normcase(p)) for p in [*self.outside, *self.by_full_path]} | set(self.left_out)


def _strings(v):
    left = [v]
    while left:
        v = left.pop()
        if isinstance(v, str):
            yield v
        left.extend(v.values() if isinstance(v, dict) else v if isinstance(v, list) else ())


def _names(path, root, spent):
    """Every text in a JSON file that could name a file; None if the file is too large to be searched. `spent` holds the bytes read so far."""
    try:
        with open_plain(path, root) as f:
            data = f.read(MOST_JSON + 1)
        if len(data) > MOST_JSON:
            return None
        spent[0] += len(data)
        if spent[0] > MOST_SEARCHED:
            raise SettingsError("the lists that this file leads to are together too large to search")
        names = {s for s in _strings(json.loads(data.decode("utf-8-sig"))) if 0 < len(s) < 400 and not any(ord(c) < 32 or c in '<>|?*"' for c in s)}
    except (OSError, ValueError, RecursionError):
        return set()                                             # the adapter says what is wrong with it
    if len(names) > MOST_NAMES:
        raise SettingsError("%s holds more than %d texts; ADEF does not search it for companion files" % (os.path.basename(path), MOST_NAMES))
    return names


def _authorized(path, settings) -> bool:
    """`path` is real, or is only told by its text."""
    return any(within(path, f) for f in settings.input_dirs) or os.path.normcase(os.path.dirname(path)) in map(os.path.normcase, settings.reference_dirs)


def plan_import(path, settings, approved=()) -> Plan:
    """What an import of `path` would copy. `approved` are files that the user has agreed to, from an earlier plan of the same source."""
    source = real(path)
    folder, approved = os.path.dirname(source), {os.path.normcase(p) for p in approved}
    files, outside, full, left_out, unread = {}, {}, {}, {}, []
    queue, spent = [(source, 0)], [0]
    root = lambda p: os.path.commonpath([folder, p])             # a folder above the real source, so it is real itself

    def look(found, deep, wanted):
        """Proposes `found` if it is a plain file."""
        key = os.path.normcase(found)
        if key in files or key in left_out or key == os.path.normcase(source):
            return
        try:
            if not stat.S_ISREG(plain(found, root(found)).st_mode):
                return
        except Linked:
            left_out[key] = (found, "is reached through a link, which ADEF does not follow")
            return
        except (OSError, ValueError):
            if wanted:
                left_out[key] = (found, "was not found")
            return
        files[key] = found
        queue.append((found, deep))
        if len(files) > MOST_FILES:
            raise SettingsError("this file names more than %d other files" % MOST_FILES)

    for ending in BESIDE.get(os.path.splitext(source)[1].lower(), ()):
        look(os.path.splitext(source)[0] + ending, 1, False)
    for here, deep in queue:                                     # grows while it is read
        if not here.lower().endswith(".json"):
            continue
        if here != source and os.path.normcase(here) not in approved and not _authorized(here, settings):
            unread.append(here)
            continue
        names = _names(here, root(here), spent)
        if names is None or (names and deep >= MOST_DEEP):
            left_out["search " + here] = (here, "is copied, but not searched for further files: it is " + ("too large" if names is None else "too many steps away"))
            continue
        for s in sorted(names):
            if _remote(s):
                continue                                         # a network path is not even looked at
            drive, rest = os.path.splitdrive(s)
            if drive or rest[:1] in ("/", "\\"):
                p = os.path.normpath(os.path.join(os.path.splitdrive(source)[0] + os.sep, s))
                if os.path.splitext(p)[1] and rest[:1] in ("/", "\\") and not odd(rest) and not _authorized(p, settings):
                    full[os.path.normcase(p)] = p
                continue
            found = os.path.normpath(os.path.join(os.path.dirname(here), s))
            if odd(os.path.splitdrive(found)[1]):
                continue
            if within(found, folder) or _authorized(found, settings):
                look(found, deep + 1, False)
            elif os.path.normcase(found) in approved:
                look(found, deep + 1, True)
            elif re.search(r"\.\w*[^\W\d]\w*$", s):               # not every text is a file: "Boost 1.5 bar" is not proposed
                outside[os.path.normcase(found)] = found
            if len(outside) + len(full) > MOST_FILES:
                raise SettingsError("this file names more than %d files in other folders" % MOST_FILES)
    every = [source, *sorted(files.values())]
    base = os.path.commonpath([os.path.dirname(p) for p in every])
    return Plan(source, [(p, os.path.relpath(p, base)) for p in every], sorted(outside.values()), sorted(full.values()), sorted(left_out.values()), unread)


def _digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _copy(f, to, most) -> str:
    """Copies an open file to a new one, and gives the SHA-256 of what was read. Stops at `most` bytes."""
    digest, left = hashlib.sha256(), most
    with open(to, "xb") as out:
        while block := f.read(1 << 20):
            left -= len(block)
            if left < 0:
                raise SettingsError("a file is larger than the limit; nothing was imported")
            digest.update(block)
            out.write(block)
    return digest.hexdigest()


def run_import(plan, folder, largest) -> str:
    """Copies the files of a plan, and no others, below `folder`, checks each copy, and returns the path of the copied source. The same
    content under the same names always gets the same place, so nothing is imported twice and nothing is replaced."""
    folder, home = pathlib.Path(folder), plan.folder
    if os.path.normcase(real(home)) != os.path.normcase(home):
        raise SettingsError("the folder of the file was exchanged; nothing was imported")
    root = lambda p: os.path.commonpath([home, p])
    try:
        sizes = [plain(p, root(p)).st_size for p, _ in plan.files]
    except Linked:
        raise SettingsError("a link took the place of a file or folder; nothing was imported") from None
    for (original, _), size in zip(plan.files, sizes):
        if size > largest:
            raise SettingsError("%s is larger than the limit of %d MB" % (os.path.basename(original), largest >> 20))
    if sum(sizes) > max(MOST_BYTES, largest):
        raise SettingsError("these files have more than %d MB together" % (max(MOST_BYTES, largest) >> 20))
    unfinished, digests = folder / (".unfinished-" + uuid.uuid4().hex[:8]), []
    whole = lambda at: all((at / p).is_file() and _digest(at / p) == d for d, (_, p) in zip(digests, plan.files))
    try:
        for original, p in plan.files:
            (unfinished / p).parent.mkdir(parents=True, exist_ok=True)
            with open_plain(original, root(original)) as f:
                before = os.fstat(f.fileno())
                digests.append(_copy(f, unfinished / p, largest))
                after = os.fstat(f.fileno())
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise SettingsError("a file changed while it was copied; nothing was imported")
            os.utime(unfinished / p, ns=(before.st_atime_ns, before.st_mtime_ns))
        if not whole(unfinished):
            raise SettingsError("a copy is not like its original; nothing was imported")
        name = re.sub(r"[^\w. -]", "_", pathlib.Path(plan.source).stem)[:40].strip(" .") or "file"
        key = hashlib.sha256("\n".join("%s %s" % (d, p) for d, (_, p) in zip(digests, plan.files)).encode("utf-8")).hexdigest()[:10]
        place = folder / ("%s-%s" % (name, key))
        if place.exists():
            if whole(place):
                return str(place / plan.files[0][1])
            place = folder / ("%s-%s-%s" % (name, key, uuid.uuid4().hex[:4]))      # the earlier copy was changed; it stays as it is
        os.rename(unfinished, place)
    except Linked:
        raise SettingsError("a link took the place of a file or folder; nothing was imported") from None
    finally:
        shutil.rmtree(unfinished, ignore_errors=True)
    return str(place / plan.files[0][1])
