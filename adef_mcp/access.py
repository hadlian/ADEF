"""Settings, and which files may be touched. Used by the server before a run and by the worker during it.

A path is judged by where it really is: symbolic links and junctions are followed first, then the result must lie in an
authorized folder. A refusal never repeats a path, and never tells whether a file outside the folders exists.
"""
from __future__ import annotations

import json
import ntpath
import os
import pathlib
from dataclasses import dataclass

ROOT = pathlib.Path(__file__).resolve().parents[1]

# name in the settings file -> (default, least, most)
LIMITS = {"maxInputBytes": (256 << 20, 1, 4 << 30), "maxResultBytes": (512 << 20, 1 << 10, 4 << 30), "maxStoreBytes": (10 << 30, 1 << 10, 1 << 40),
          "timeoutSeconds": (300, 1, 3600), "maxResponseCharacters": (24_000, 4_000, 200_000)}


class Refusal(Exception):
    """A structured refusal: `status` for a program, the message for a reader. Neither holds a path. `source` tells who refused:
    "mcp-server", or "adef" when the extraction itself did."""

    def __init__(self, status, message, source="mcp-server"):
        super().__init__(message)
        self.status, self.source = status, source


class SettingsError(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    input_dirs: tuple
    reference_dirs: tuple
    results_dir: str
    limits: dict


def real(path) -> str:
    return os.path.realpath(path)


def within(path, folder) -> bool:
    """Both already real."""
    path, folder = os.path.normcase(path), os.path.normcase(folder)
    try:
        return os.path.commonpath([path, folder]) == os.path.commonpath([folder])
    except ValueError:                                           # another drive
        return False


def _remote(text) -> bool:
    """A network or device path. Told from the text alone: only looking at a network path would already contact its host."""
    return text.replace("/", "\\").startswith("\\\\")


def _folder(value, name) -> str:
    if not isinstance(value, str) or _remote(value) or not os.path.isabs(value):
        raise SettingsError("%s: give full local paths" % name)
    folder = real(value)
    if folder == os.path.dirname(folder):
        raise SettingsError("%s: a whole drive cannot be authorized" % name)
    return folder


def load_settings(path) -> Settings:
    try:
        d = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    except OSError:
        raise SettingsError("the settings file cannot be read") from None
    except ValueError:
        raise SettingsError("the settings file is not valid JSON; in JSON, write each \\ of a path as \\\\") from None
    if not isinstance(d, dict) or not d.keys() <= {"inputDirs", "referenceDirs", "resultsDir", "limits"}:
        raise SettingsError("the settings are inputDirs, referenceDirs, resultsDir and limits")
    lists = {}
    for name in ("inputDirs", "referenceDirs"):
        given = d.get(name, [])
        if not isinstance(given, list):
            raise SettingsError("%s: give a list of folders" % name)
        lists[name] = tuple(_folder(v, name) for v in given)
        if not all(map(os.path.isdir, lists[name])):
            raise SettingsError("%s: folder %d does not exist" % (name, 1 + [os.path.isdir(f) for f in lists[name]].index(False)))
    if not lists["inputDirs"]:
        raise SettingsError("inputDirs: name at least one folder")
    results = _folder(d.get("resultsDir", str(ROOT / "local" / "mcp" / "results")), "resultsDir")
    if any(within(results, f) or within(f, results) for f in lists["inputDirs"] + lists["referenceDirs"]):
        raise SettingsError("resultsDir: it may not hold, or lie in, an input or reference folder")
    given = d.get("limits", {})
    if not isinstance(given, dict) or not given.keys() <= LIMITS.keys():
        raise SettingsError("limits: the names are " + ", ".join(LIMITS))
    limits = {name: given.get(name, default) for name, (default, _, _) in LIMITS.items()}
    for name, (_, least, most) in LIMITS.items():
        if type(limits[name]) is not int or not least <= limits[name] <= most:
            raise SettingsError("limits.%s: a whole number from %d to %d" % (name, least, most))
    return Settings(lists["inputDirs"], lists["referenceDirs"], results, limits)


def _reserved(text) -> bool:
    """A device name such as NUL, or a name that Windows changes, such as one that ends in a dot."""
    if hasattr(ntpath, "isreserved"):                            # Python 3.13
        return ntpath.isreserved(text)
    return pathlib.PureWindowsPath(text).is_reserved()


def authorized_input(text, settings) -> str:
    """The real path of a source file that may be read, or a Refusal."""
    denied = Refusal("access-denied", "this path is not in a folder that this server may read; the owner sets the folders in the server's settings file")
    if any(ord(c) < 32 for c in text) or _remote(text):
        raise denied
    drive, rest = os.path.splitdrive(text)
    if not os.path.isabs(text):
        raise Refusal("access-denied", "give the full path of the file, from the drive on")
    if ":" in rest or ".." in rest.replace("\\", "/").split("/") or (os.name == "nt" and _reserved(rest)):
        raise denied
    path = real(text)
    if _remote(path) or not any(within(path, folder) for folder in settings.input_dirs):
        raise denied
    if not os.path.isfile(path):
        raise Refusal("file-not-found", "there is no such file in the authorized folders")
    if os.stat(path).st_size > settings.limits["maxInputBytes"]:
        raise Refusal("input-too-large", "the file is larger than maxInputBytes, %d bytes" % settings.limits["maxInputBytes"])
    return path
