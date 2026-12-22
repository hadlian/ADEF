"""One extraction in a process of its own. Standard library only; started by server.py, never by hand.

It calls adef.extract, the common command, and nothing else of ADEF. It reads one request from stdin and writes its answer to
answer.json in the work folder of the request, so no print of a parser can be taken for an answer.

A source can name companion files, and an adapter opens them. No path that the client gave tells which. So every file that is
opened in this process is checked where it is opened (sys.addaudithook), whatever the format: code and its data tables, the
authorized input folders, the files directly in a reference folder, and the work folder. Everything else is refused, and one
refusal refuses the whole run, even if the adapter would have gone on without the file. Only the work folder can be changed,
and no process or connection can be started. This keeps an untrusted source file from pointing somewhere else. It is not a
sandbox against ADEF's own code, which is trusted.
"""
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adef_mcp.access import real, within  # noqa: E402

SNAPSHOT = ROOT / "vendor" / "garage-snapshot"
CODE = [ROOT / "adef", ROOT / "adef_mcp", ROOT / "tools", SNAPSHOT / "parsers", SNAPSHOT / "formats", sys.base_prefix, os.path.dirname(os.__file__)]
WRITING = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
CHANGES = {"os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.link", "os.symlink", "os.truncate", "os.chmod", "os.utime", "shutil.rmtree"}
FORBIDDEN = ("subprocess.", "socket.", "os.system", "os.startfile", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "_winapi.Create",
             "winreg.", "webbrowser.", "urllib.", "ftplib.", "smtplib.", "http.")


class Denied(Exception):
    public_message = "the extraction needed a file outside the folders this server may read"


class Guard:
    def __init__(self, request):
        self.work = real(request["work"])
        self.code = [real(p) for p in CODE]
        self.inputs, self.references = request["inputDirs"], request["referenceDirs"]
        self.largest = request["maxInputBytes"]
        self.refused = None
        self.looked_at = set()

    def refuse(self, message):
        self.refused = self.refused or message
        raise Denied

    def __call__(self, event, args):
        if event == "open":
            self.opened(*args)
        elif event in CHANGES:
            for path in args[:2]:
                if isinstance(path, (str, bytes, os.PathLike)) and not within(real(os.fsdecode(path)), self.work):
                    self.refuse("the extraction tried to change a file outside its own work folder")
        elif event.startswith(FORBIDDEN):
            self.refuse("the extraction tried to start a process or a connection")

    def opened(self, path, mode, flags):
        if isinstance(path, int):                                # a file that is already open
            return
        path = real(os.fsdecode(path))
        if within(path, self.work):
            return
        if (flags or 0) & WRITING or set(mode or "") & set("wax+"):
            self.refuse("the extraction tried to change a file outside its own work folder")
        if any(within(path, f) for f in self.code) or os.path.dirname(path) in self.references:
            return
        if not any(within(path, f) for f in self.inputs):
            self.refuse("the extraction needed a file outside the folders this server may read. A companion file must be in an authorized input "
                        "folder, and private definitions or reference files directly in a configured reference folder")
        if path not in self.looked_at:
            self.looked_at.add(path)
            if os.path.exists(path) and os.path.getsize(path) > self.largest:
                self.refuse("a companion file is larger than maxInputBytes")
            if path.lower().endswith(".json"):
                self.names_no_host(path)

    def names_no_host(self, path):
        """Only asking whether a network path exists contacts its host, and no event tells of that. So a list of companion files
        that names one is refused before an adapter reads it."""
        try:
            with open(path, encoding="utf-8-sig") as f:
                left = [json.load(f)]
        except (OSError, ValueError, RecursionError):
            return                                               # the adapter says what is wrong with it
        while left:
            v = left.pop()
            if isinstance(v, str) and v.replace("/", "\\").startswith("\\\\"):
                self.refuse("the file names a network path")
            left.extend(v.values() if isinstance(v, dict) else v if isinstance(v, list) else ())


def _command():
    """The common command with every registered adapter, or what is missing."""
    try:
        from adef import extract
        return extract, None
    except ModuleNotFoundError as e:
        return None, "the Python module %s is not installed" % e.name
    except OSError as e:
        return None, "a data table of the parsers cannot be read (%s)" % type(e).__name__


def answer(request, guard):
    extract, missing = _command()
    if missing:
        return {"status": "setup-incomplete", "message": missing + "; ADEF needs the Garage snapshot in vendor/garage-snapshot, see adef_mcp/README.md"}
    if request["do"] == "formats":
        return {"formats": extract.formats()}
    try:
        envelope = extract.extract_file(request["path"])
    except extract.ExtractionError as e:
        return {"status": e.status, "message": str(e), "source": "adef"}
    path = extract.save(envelope, os.path.join(guard.work, "result"))
    size = path.stat().st_size
    if size > request["maxResultBytes"]:
        return {"status": "result-too-large", "message": "the result has %d bytes, more than maxResultBytes" % size}
    content = json.loads(path.read_bytes())["content"]           # what a later question will read must be what was extracted
    digest = extract.sha256_hex(extract.canonical_bytes(content))
    if digest != envelope["runMetadata"]["contentHash"]:
        return {"status": "result-not-preserved", "message": "the stored result does not read back as it was extracted"}
    return {"contentHash": digest}


def main():
    request = json.loads(sys.stdin.buffer.read())
    guard = Guard(request)
    os.chdir(guard.work)
    sys.addaudithook(guard)
    try:
        out = answer(request, guard)
    except Exception as e:
        out = {"status": "worker-failed", "message": "the extraction process failed (%s)" % type(e).__name__}
    if guard.refused:
        out = {"status": "companion-refused", "message": guard.refused}
    pathlib.Path(guard.work, "answer.json").write_text(json.dumps(out), encoding="utf-8")


if __name__ == "__main__":
    main()
