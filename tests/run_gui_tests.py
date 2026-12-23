#!/usr/bin/env python3
"""Tests for ADEF's Windows application (adef_gui/).

    VENV/Scripts/python.exe tests/run_gui_tests.py [NAME ...]

The Python that runs them needs adef_mcp/requirements.txt. Every test opens the real window, beyond the edge of the screen, in a
process of its own, and works it as a user does: with its buttons, its lists and real Windows drop messages. Only what would stop
a test is replaced: the file picker of Windows, message boxes, and the start of Claude. Tests that need the private files under
local/ or the Garage snapshot are reported as NOT RUN when they are absent.
"""
import asyncio
import contextlib
import ctypes
import hashlib
import json
import os
import pathlib
import re
import shutil
import struct
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parents[1]
ROOT = pathlib.Path(os.environ.get("ADEF_TEST_ROOT", HERE))      # a copy of the tree with one more adapter, for some tests
sys.path.insert(0, str(ROOT))
LOCAL, CARS = HERE / "local", HERE / "vendor" / "garage-snapshot" / "cars"
FLASH, M1 = LOCAL / "gm-e92" / "Source" / "bin", LOCAL / "motec-m1" / "baseline" / "store-backup-M1" / "Packages"
MAXX, M800, NSP = LOCAL / "maxxecu-save" / "ref", CARS / "z4" / "source" / "m800-tunes", LOCAL / "haltech-nsp"
WIDGETS = "WIDGETS=2\nwidget alpha 1.5\nwidget beta -2.25\nDIALS=2\ndial d1 7\ndial d2 ?\n"
PROBE = '''
import pathlib, time
from adef.core.envelope import CanonicalItem
from adef.core.registry import AdapterManifest, register
def extract(path):
    text = pathlib.Path(path).read_text()
    if text.startswith("sleep"): time.sleep(float(text[5:] or 120))
    if text == "bad": raise ValueError("made up")
    return [CanonicalItem(id="one", level="made-up", kind="probe", provenance="named", value=1.0, meta={"name": "A made-up setting with a name as long as the longest ones that real calibrations have",
            "identityClass": "hp-tuners-by-firmware-code", "valueVerification": "identical-to-compared-data"})], {"made-up": {"expected": 1, "extracted": 1, "unknown": 0}}, ["made-up warning"], None
register(AdapterManifest(adapter_id="a-probe", adapter_version="9.9", formats=(".probe",), method="made up", read_only=True, detect=lambda p: p.endswith(".probe"), extract=extract))
'''
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


class Bench:
    def __init__(self, folder):
        self.folder = pathlib.Path(os.path.realpath(folder))
        self.inputs, self.elsewhere, self.results = self.folder / "local" / "inputs", self.folder / "elsewhere", self.folder / "local" / "mcp" / "results"
        self.config = self.folder / "local" / "mcp" / "settings.json"
        for d in (self.inputs, self.elsewhere, self.config.parent):
            d.mkdir(parents=True)
        self.app, self.said, self.answer = None, [], True

    def settings(self, inputs=(), references=(), **limits):
        self.config.write_text(json.dumps({"inputDirs": [str(self.inputs), *map(str, inputs)], "referenceDirs": list(map(str, references)), "resultsDir": str(self.results), "limits": limits}), encoding="utf-8")

    def write(self, name, text, folder=None):
        path = (folder or self.inputs) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
        return str(path)

    def open(self, wait=True):
        import tkinter as tk
        from adef_gui import app as module
        self.m = module
        def say(name):
            def f(title, text, **o):
                self.said.append(text)
                return self.answer
            return f
        for name in ("showinfo", "showerror", "askyesno"):
            setattr(module.messagebox, name, say(name))
        root = tk.Tk()
        self.errors = []
        root.report_callback_exception = lambda kind, error, trace: self.errors.append(error)
        self.app = module.App(root, self.config)
        root.geometry("+9000+9000")
        if wait:
            self.until(lambda: self.app.formats)
        return self.app

    def until(self, true, seconds=60):
        end = time.monotonic() + seconds
        while not true():
            self.app.root.update()
            if self.errors:
                raise self.errors[0]
            assert time.monotonic() < end, "waited in vain"
            time.sleep(0.005)
        self.app.root.update()
        if self.errors:
            raise self.errors[0]

    def rest(self, seconds=0.3):
        end = time.monotonic() + seconds
        self.until(lambda: time.monotonic() > end)

    def extract(self, *paths):
        """As a user does it; gives the entries."""
        if paths:
            self.app.add(paths)
        self.app.root.update()
        assert str(self.app.extract_button["state"]) == "normal"
        self.app.extract_button.invoke()
        self.until(lambda: not self.app.running, 200)
        return list(self.app.entries.values())

    def tick(self, d):
        """Agrees to every folder that a dialog offers."""
        for w in d.body.winfo_children():
            left = [w]
            while left:
                x = left.pop()
                left += x.winfo_children()
                if x.winfo_class() == "TCheckbutton":
                    x.invoke()

    def agree(self, tick=False):
        """Presses Import copy until nothing more is asked. Gives what each dialog said."""
        texts = []
        while True:
            d = self.dialog()
            texts.append(self.text(d))
            if tick:
                self.tick(d)
            self.press("Import copy", d)
            self.until(lambda: (self.app.open_dialog is not d and self.app.open_dialog.winfo_exists()) or not any(e.state == "Not authorized" for e in self.app.entries.values()))
            if self.app.open_dialog is d:
                return texts

    def dialog(self):
        self.until(lambda: self.app.open_dialog and self.app.open_dialog.winfo_exists())
        return self.app.open_dialog

    def text(self, widget=None):
        """Every text below a widget."""
        import tkinter as tk
        out, left = [], [widget or self.app.root]
        while left:
            w = left.pop()
            left += w.winfo_children()
            if isinstance(w, tk.Text):
                out.append(w.get("1.0", "end"))
            elif isinstance(w, tk.Listbox):
                out += w.get(0, "end")
            else:
                with contextlib.suppress(tk.TclError):
                    out.append(str(w["text"]))
        return "\n".join(out)

    def press(self, title, widget=None):
        left = [widget or self.app.root]
        while left:
            w = left.pop()
            left += w.winfo_children()
            if w.winfo_class() in ("TButton", "Button") and w["text"] == title:
                w.invoke()
                return
        raise AssertionError("no button " + title)

    def close(self):
        if self.app:
            with contextlib.suppress(Exception):
                self.app.running = None
                self.app.quit()
            self.app = None

    def state_of_disk(self, *but):
        """Every file below the test's folder with its content and time, links not followed."""
        out = {}
        for at, folders, names in os.walk(self.folder):
            for n in names:
                p = os.path.join(at, n)
                if p not in but:
                    out[p] = (os.lstat(p).st_mtime_ns, os.lstat(p).st_reparse_tag or pathlib.Path(p).read_bytes())
            out[at] = sorted(folders)
        return out

    def show(self, entry):
        """Selects a file and waits until all its items are listed."""
        iid = next(i for i, e in self.app.entries.items() if e is entry)
        self.app.files.selection_set(iid)
        self.until(lambda: self.app.shown is entry and self.app.result is not None and len(self.app.items.get_children()) == len(self.app.result.items))


def common(path):
    from adef import extract as x
    return x.extract_file(path)


def same(entry, own):
    """The GUI's result against the common command's: the hash, and the stored bytes."""
    from adef.core.envelope import canonical_bytes
    assert entry.state == "Extracted", entry.message
    stored = json.loads(entry.extracted.file.read_bytes())
    assert entry.extracted.summary["contentHash"] == own["runMetadata"]["contentHash"] and canonical_bytes(stored["content"]) == canonical_bytes(own["content"])


# --- the window ----------------------------------------------------------------------------

def formats_come_from_the_registry(b):
    from adef import extract as x
    b.settings()
    app = b.open()
    assert [(f["adapter"], f["version"]) for f in app.formats] == [(f["adapter"], f["version"]) for f in x.formats()]
    every = {e.lower() for f in x.formats() for e in f["formats"]}
    assert app.file_types()[0] == ("All supported files", " ".join("*" + e for e in sorted(every))) and app.file_types()[-1][1] == "*.*"
    b.press("Supported formats…")
    text = b.text(b.dialog())
    assert all(f["adapter"] in text and all(e in text for e in f["formats"]) for f in x.formats())
    below = text.split("Not supported")[1]
    assert ".nexmap" in below and ".hpt" in below and "%d adapters" % len(x.formats()) in text and "%d adapters" % len(x.formats()) in app.foot["text"]


def a_new_adapter_needs_no_change(b):
    b.settings()
    app = b.open()
    assert ("a-probe", "*.probe") in app.file_types()
    [e] = b.extract(b.write("x.probe", "go"))
    assert (e.state, e.adapter) == ("Extracted", "a-probe") and "made-up warning" in app.notes.get("1.0", "end")


def the_picker_and_the_last_folder(b):
    b.settings()
    one, two = b.write("a/one.synthwidget", WIDGETS), b.write("a/two.synthwidget", WIDGETS.replace("1.5", "3.5"))
    app, asked = b.open(), []
    def picker(**o):
        asked.append(o)
        return (one.replace("\\", "/"), two.replace("\\", "/"))
    b.m.filedialog.askopenfilenames = picker
    app.browse_button.invoke()
    assert asked[0]["initialdir"] == str(b.inputs) and [e.path for e in app.entries.values()] == [one, two]
    assert app.extract_button["text"] == "Extract 2 files"
    app.browse_button.invoke()
    assert asked[1]["initialdir"] == os.path.dirname(one) and len(app.entries) == 2                 # not listed twice
    b.close()
    app = b.open()
    b.m.filedialog.askopenfilenames = picker
    app.browse_button.invoke()
    assert asked[2]["initialdir"] == os.path.dirname(one)
    app.fill_places()
    labels = [app.menu.entrycget(n, "label") for n in range(app.menu.index("end") + 1) if app.menu.type(n) == "command"]
    assert "Last folder" in labels and str(b.inputs) in labels and any(x.startswith("Drive C:") for x in labels)
    b.config.with_name("gui-state.json").write_text("{damaged")
    b.close()
    assert b.open().memory.last_folder is None


def drop(app, paths):
    """Posts what Windows posts when files are dropped."""
    data = struct.pack("<IiiII", 20, 5, 5, 0, 1) + ("\0".join(paths) + "\0\0").encode("utf-16-le")
    k, u = ctypes.WinDLL("kernel32"), ctypes.WinDLL("user32")
    k.GlobalAlloc.restype = k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = [ctypes.c_void_p]
    h = k.GlobalAlloc(0x42, ctypes.c_size_t(len(data)))
    ctypes.memmove(k.GlobalLock(h), data, len(data))
    k.GlobalUnlock(h)
    u.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
    assert u.PostMessageW(app.drop.window, 0x233, h, None)


def files_are_dropped(b):
    b.settings()
    one, two = b.write("eins ü.synthwidget", WIDGETS), b.write("d/two.synthwidget", WIDGETS)
    b.write("d/readme.txt", "no"), b.write("d/below/three.synthwidget", WIDGETS)
    app = b.open()
    drop(app, [one])
    b.until(lambda: len(app.entries) == 1)
    drop(app, [str(b.inputs / "d")])
    b.until(lambda: len(app.entries) == 2)
    assert [e.path for e in app.entries.values()] == [one, two] and app.memory.last_folder == os.path.dirname(two)
    assert all(e.state == "Extracted" for e in b.extract())


def unsupported_files_are_named_so(b):
    b.settings()
    app = b.open()
    app.add([b.write("a.nexmap", "x"), b.write("b.HPT", "x"), b.write("c.xyz", "x"), b.write("d.nexmap", "x", b.elsewhere)])
    entries = list(app.entries.values())
    assert {e.state for e in entries} == {"Not supported"} and "Haltech" in entries[0].message and "HP Tuners" in entries[1].message and ".xyz" in entries[2].message
    assert str(app.extract_button["state"]) == "disabled" and app.open_dialog is None               # no import of what cannot be read
    app.files.selection_set(list(app.entries)[1])
    b.until(lambda: "HP Tuners VCM Editor" in app.summary.get("1.0", "end"))
    [*_, e] = b.extract(b.write("renamed.bin", "HP Tuners content"))
    assert e.state == "Failed" and "no-adapter-detected" in e.message and not e.adapter


def refusals_are_shown(b):
    b.settings()
    app = b.open()
    path = b.write("gone.synthwidget", WIDGETS)
    app.add([path])
    os.remove(path)
    [e] = b.extract()
    assert e.state == "Failed" and "file-not-found" in e.message and e.message in app.summary.get("1.0", "end")
    assert str(app.claude_button["state"]) == str(app.where_button["state"]) == "disabled"
    b.close()
    b.config.write_text("{damaged")
    b.open(wait=False)
    b.until(lambda: "not valid JSON" in b.app.foot["text"])
    b.app.change(lambda: b.m.folders.change_folders(b.config, "inputDirs", add=str(b.elsewhere)))
    assert b.config.read_text() == "{damaged"                                                       # never written over


def an_extraction_can_be_stopped(b):
    b.settings()
    app = b.open()
    app.add([b.write("slow.probe", "sleep"), b.write("next.probe", "go")])
    app.root.update()
    app.extract_button.invoke()
    b.until(lambda: any(b.results.glob(".work-*")))
    b.rest(1)
    assert "slow.probe" in app.doing["text"] and str(app.extract_button["state"]) == "disabled"
    app.cancel_button.invoke()
    b.until(lambda: not app.running, 15)
    assert [e.state for e in app.entries.values()] == ["Cancelled", "Ready"] and not list(b.results.glob(".work-*")) and not descendants()
    app.extract_button.invoke()                                                                      # a cancelled file can be started again
    b.until(lambda: any(b.results.glob(".work-*")))
    b.rest(1.5)
    working = descendants()
    assert any("worker.py" in line for line in working.values()), working                            # the extraction runs in a process of its own
    app.quit()                                                                                       # the window closes during a run
    d = b.dialog()
    assert "An extraction is running" in b.text(d) and app.running and descendants().keys() >= working.keys()
    b.press("Keep ADEF open", d)
    b.rest()
    assert app.running and app.root.winfo_exists()
    app.quit()
    closing = time.monotonic()
    b.press("Stop and close", b.dialog())
    b.app = None
    assert time.monotonic() - closing < 8 and not list(b.results.glob(".work-*"))
    assert not working.keys() & descendants().keys(), "the worker lives on after the window closed"


def descendants():
    """The processes below this one: number -> command line. The Python of an environment starts the real one below itself."""
    ask = "Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,CommandLine | ConvertTo-Json -Compress"
    p = subprocess.Popen(["powershell", "-NoProfile", "-Command", ask], stdout=subprocess.PIPE)
    every, out, grown = json.loads(p.communicate()[0].decode("utf-8", "replace")), {os.getpid(): ""}, True
    while grown:
        new = {x["ProcessId"]: x["CommandLine"] or "" for x in every if x["ParentProcessId"] in out and x["ProcessId"] not in out and x["ProcessId"] != p.pid}
        out.update({k: v for k, v in new.items() if "conhost" not in v})
        grown = any("conhost" not in v for v in new.values())
    del out[os.getpid()]
    return out


def progress_tells_what_was_done(b):
    """PI04-R03: what Codex saw was a full bar after two of five files, and a full bar beside an empty list."""
    b.settings()
    app = b.open()
    bar = lambda: (float(app.progress["value"]), float(app.progress["maximum"]))
    files = [b.write(n + ".probe", c) for n, c in (("a", "go"), ("b", "bad"), ("c", "sleep"), ("d", "go"), ("e", "go"))]
    app.add(files)
    app.root.update()
    seen = []
    app.extract_button.invoke()
    b.until(lambda: seen.append(bar()) or [e.state for e in app.entries.values()][:3] == ["Extracted", "Failed", "Extracting"])
    b.rest()
    assert {v for v, _ in seen} <= {0, 1, 2} and bar() == (2, 5) and "2 of 5" in app.doing["text"] and "1 extracted   1 failed   2 pending" in app.doing["text"], app.doing["text"]
    app.cancel_button.invoke()
    b.until(lambda: not app.running, 15)
    b.rest()
    assert [e.state for e in app.entries.values()] == ["Extracted", "Failed", "Cancelled", "Ready", "Ready"] and bar() == (2, 5)
    assert app.doing["text"].startswith("Cancelled: 2 of 5") and "1 extracted   1 failed   1 cancelled   2 pending" in app.doing["text"], app.doing["text"]
    assert [app.files.item(i)["values"][0] for i in app.files.get_children()] == [e.state for e in app.entries.values()] and app.extract_button["text"] == "Extract 3 files"
    pathlib.Path(files[2]).write_text("go")
    app.extract_button.invoke()
    b.until(lambda: not app.running, 60)
    assert bar() == (3, 3) and app.doing["text"].startswith("Finished: 3 of 3") and [e.state for e in app.entries.values()] == ["Extracted", "Failed"] + ["Extracted"] * 3
    b.press("Clear list")
    b.rest()
    assert bar()[0] == 0 and app.doing["text"] == "No files yet" and not app.entries
    app.add([files[0]])
    assert bar()[0] == 0 and app.doing["text"] == "1 ready"


def a_late_cancel_is_no_success(b):
    """PI04-R03: the extraction ends in the moment in which Cancel is pressed. It may not turn up as extracted afterwards."""
    b.settings()
    app = b.open()
    app.add([b.write("a.synthwidget", WIDGETS), b.write("b.synthwidget", WIDGETS + "\n")])
    app.root.update()
    app.extract_button.invoke()
    end = time.monotonic() + 60
    while app.engine.answers.empty():                                                                # the result is there; the window has not seen it yet
        assert time.monotonic() < end
        time.sleep(0.01)
    app.cancel_button.invoke()
    b.until(lambda: not app.running)
    b.rest()
    first, second = app.entries.values()
    assert (first.state, second.state, first.extracted) == ("Cancelled", "Ready", None) and float(app.progress["value"]) == 0, (first.state, second.state)
    assert "extracted" not in app.doing["text"].lower() and str(app.claude_button["state"]) == "disabled"
    assert [e.state for e in b.extract()] == ["Extracted", "Extracted"]


def a_stop_is_never_lost(b):
    """PI04-R03: Cancel and closing also hold when they come before the extraction has begun to run in its thread."""
    import asyncio
    from adef_gui.engine import Engine
    b.settings()
    app = b.open()
    for close in (False, True):
        engine, ran, gate = Engine(), [], threading.Event()
        engine.loop.call_soon_threadsafe(gate.wait)                                                  # the thread is busy
        async def job():
            ran.append("begun")
            await asyncio.sleep(1.5)
            ran.append("ended")
        cancel = engine.call(job, "done")
        if close:
            threading.Timer(0.3, gate.set).start()
            engine.close()
        else:
            cancel()
            gate.set()
        done, value, error = engine.answers.get(timeout=5)
        time.sleep(0.2)
        assert isinstance(error, asyncio.CancelledError) and "ended" not in ran, (close, error, ran)


def real_extractions_are_stopped(b):
    """PI04-R03 with real calibrations and the real extractor: Cancel, then closing the window, while a GM E92 file is being extracted."""
    b.settings([FLASH], [LOCAL / "gm-e92"])
    app, sources = b.open(), sorted(FLASH.glob("*.bin"))[:3]
    before, kept = list(map(sha, sources)), lambda: sorted(p.name for p in b.results.iterdir() if not p.name.startswith("."))
    app.add(list(map(str, sources)))
    app.root.update()
    entries = list(app.entries.values())
    working = lambda: any(b.results.glob(".work-*")) and app.running
    app.extract_button.invoke()
    b.until(lambda: entries[0].state == "Extracted" and entries[1].state == "Extracting" and working())
    b.rest(0.8)
    assert any("worker.py" in line for line in descendants().values()) and app.running
    app.cancel_button.invoke()
    b.until(lambda: not app.running, 15)
    assert [e.state for e in entries] == ["Extracted", "Cancelled", "Ready"] and not descendants() and not list(b.results.glob(".work-*"))
    assert kept() == [entries[0].extracted.result_id] and (float(app.progress["value"]), float(app.progress["maximum"])) == (1, 3)
    b.rest(4)                                                                                        # longer than the extraction would have taken
    assert [e.state for e in entries] == ["Extracted", "Cancelled", "Ready"] and len(kept()) == 1
    app.extract_button.invoke()
    b.until(working)
    b.rest(0.8)
    workers = descendants()
    assert any("worker.py" in line for line in workers.values()) and app.running
    app.quit()
    b.press("Stop and close", b.dialog())
    b.app = None
    assert not workers.keys() & descendants().keys() and not list(b.results.glob(".work-*")) and len(kept()) == 1 and before == list(map(sha, sources))


def the_question_at_closing_stays_true(b):
    b.settings()
    app = b.open()
    app.add([b.write("short.probe", "sleep4")])
    app.root.update()
    app.extract_button.invoke()
    b.rest(0.5)
    app.quit()
    d = b.dialog()
    assert "Stop it and close ADEF?" in b.text(d)
    b.until(lambda: not app.running, 60)
    b.rest()
    text = b.text(d)
    assert "The extraction has ended" in text and "Stop" not in text and "Close ADEF" in text and [e.state for e in app.entries.values()] == ["Extracted"]
    b.press("Close ADEF", d)
    b.app = None


def the_first_start(b):
    app = b.open()
    d = json.loads(b.config.read_text(encoding="utf-8"))
    assert d["inputDirs"] == [str(b.inputs)] and d["referenceDirs"] == [] and app.extensions


# --- folders and importing -------------------------------------------------------------------

def an_outside_file_is_imported(b):
    b.settings()
    path = b.write("tune.synthwidget", WIDGETS, b.elsewhere)
    before, stat, settings = sha(path), os.stat(path), b.config.read_bytes()
    app = b.open()
    app.add([path])
    d = b.dialog()
    assert path in b.text(d).replace("\nin ", "\n") or str(b.elsewhere) in b.text(d)
    assert not list(b.inputs.iterdir()) and app.entries[app.files.get_children()[0]].state == "Not authorized"
    b.press("Not now", d)
    b.rest()
    assert not list(b.inputs.iterdir()) and b.config.read_bytes() == settings and str(app.extract_button["state"]) == "disabled"
    app.offer_import(list(app.entries))
    b.rest()
    assert len(b.agree()) == 1 and [e.state for e in app.entries.values()] == ["Ready"]
    [e] = b.extract()
    copied = pathlib.Path(e.path)
    assert copied.is_relative_to(b.inputs) and sha(copied) == sha(path) == before and os.stat(path).st_mtime_ns == stat.st_mtime_ns
    assert b.config.read_bytes() == settings                                                        # nothing more is authorized
    same(e, common(path))


def a_folder_is_authorized_only_when_asked(b):
    b.settings()
    path = b.write("t/tune.synthwidget", WIDGETS, b.elsewhere)
    app = b.open()
    app.add([path])
    b.answer = False
    b.press("Authorize the folder instead…", b.dialog())
    b.rest()
    assert len(json.loads(b.config.read_text())["inputDirs"]) == 1 and str(b.elsewhere / "t") in b.said[-1]
    b.answer = True
    b.press("Authorize the folder instead…", b.dialog())
    b.until(lambda: [e.state for e in app.entries.values()] == ["Ready"])
    assert json.loads(b.config.read_text())["inputDirs"] == [str(b.inputs), str(b.elsewhere / "t")] and not list(b.inputs.iterdir())


def folders_are_checked(b):
    from adef_gui import folders
    from adef_mcp import access
    b.settings(maxInputBytes=12345)
    before = b.config.read_bytes()
    for bad in ("C:\\", os.path.expanduser("~"), os.path.dirname(os.path.expanduser("~")), os.environ["SystemRoot"], str(b.results.parent), "\\\\host\\share\\x"):
        if bad.startswith("\\\\"):
            folders.too_broad, kept = (lambda f: False), folders.too_broad                          # the server's own rule alone
        try:
            folders.change_folders(b.config, "inputDirs", add=bad)
            raise AssertionError("authorized: " + bad)
        except access.SettingsError:
            pass
        finally:
            if bad.startswith("\\\\"):
                folders.too_broad = kept
        assert b.config.read_bytes() == before, bad
    try:
        folders.change_folders(b.config, "inputDirs", remove=str(b.inputs))                         # the last one
        raise AssertionError
    except access.SettingsError:
        assert b.config.read_bytes() == before
    app = b.open()
    b.m.filedialog.askdirectory = lambda **o: str(b.elsewhere).replace("\\", "/")
    b.press("Folders…")
    b.press("Add folder…", b.dialog().body)
    b.until(lambda: len(app.engine.settings.input_dirs) + len(app.engine.settings.reference_dirs) == 2)
    d = json.loads(b.config.read_text())
    assert d["limits"] == {"maxInputBytes": 12345} and d["resultsDir"] == str(b.results) and not list(b.config.parent.glob(".*"))
    assert str(b.elsewhere) in b.text(b.dialog())
    folders.change_folders(b.config, "inputDirs", remove=str(b.elsewhere))
    folders.change_folders(b.config, "referenceDirs", remove=str(b.elsewhere))
    assert json.loads(b.config.read_text())["inputDirs"] == [str(b.inputs)] and b.elsewhere.is_dir()


def junction(target, link):
    import _winapi
    _winapi.CreateJunction(str(target), str(link))


def symbolic_link(target, link):
    """A symbolic link of Windows. Where the account may not make one, the link that Linux makes on the same disk, which needs no right:
    another tag, but like the first a reparse point that stands for another name."""
    try:
        os.symlink(target, link)
        return
    except OSError:
        print("NOTE: this Windows account may not make Windows' own symbolic links; a Linux symbolic link was used")
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype, k.CreateFileW.argtypes = w.HANDLE, [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.LPVOID]
    k.CloseHandle.argtypes = [w.HANDLE]
    data = struct.pack("<I", 2) + str(target).encode("utf-8")
    data = struct.pack("<IHH", 0xA000001D, len(data), 0) + data
    h = k.CreateFileW(str(link), 0x40000000, 0, None, 1, 0x02200000, None)                           # a new file, opened as itself
    done = k.DeviceIoControl(h, 0x900A4, data, len(data), None, 0, ctypes.byref(w.DWORD()), None)    # set the reparse point
    error = ctypes.get_last_error()
    k.CloseHandle(h)
    assert done and os.lstat(link).st_reparse_tag == 0xA000001D, error


@contextlib.contextmanager
def watched(folder):
    """Notes every path below `folder` that is opened, and every one that is only asked for."""
    opened, asked, on = set(), set(), [True]
    def hook(event, args):
        if on and event in ("open", "os.scandir", "os.listdir") and isinstance(args[0], (str, os.PathLike)):
            p = os.path.normcase(os.path.abspath(args[0]))
            if p.startswith(os.path.normcase(str(folder))):
                opened.add(p)
    sys.addaudithook(hook)
    kept = {n: getattr(os, n) for n in ("stat", "lstat")}
    for n, f in kept.items():
        setattr(os, n, lambda p, *a, f=f, **k: (asked.add(os.path.normcase(str(p))), f(p, *a, **k))[1])
    try:
        yield opened, asked
    finally:
        on.clear()
        for n, f in kept.items():
            setattr(os, n, f)


def an_unauthorized_reference_stays_closed(b):
    """PI04-R02, as Codex reproduced it: a chosen file names an outside .json by its full path, and that one names a file beside itself."""
    b.settings()
    leaf = b.write("leaf.txt", "leaf", b.elsewhere / "referenced")
    external = b.write("external.json", json.dumps({"file": "leaf.txt"}), b.elsewhere / "referenced")
    source = b.write("source.json", json.dumps({"other": external}), b.elsewhere / "chosen")
    settings, app, low = b.config.read_bytes(), b.open(), lambda p: os.path.normcase(p)
    with watched(b.elsewhere) as (opened, asked):
        app.add([source])
        text = b.text(b.dialog())
        assert opened == {low(source)}, opened
        assert external in text and "leaf.txt" not in text and "Not copied" in text
        b.agree()
        assert low(external) not in opened | asked and low(leaf) not in opened | asked and low(os.path.dirname(leaf)) not in opened
    copied = [p for p in b.inputs.rglob("*") if p.is_file()]
    assert [p.name for p in copied] == ["source.json"] and b.config.read_bytes() == settings
    plan = b.m.folders.plan_import(source, app.engine.settings, [external, leaf])                    # not even if someone claims consent
    assert [p for p, _ in plan.files] == [source] and plan.by_full_path == [external]


def companions_need_their_own_consent(b):
    """Relative names: below the source's folder proposed but not opened; elsewhere only shown, not looked for."""
    b.settings()
    e, low = b.elsewhere / "car" / "tune", os.path.normcase
    b.write("pages/list.json", json.dumps({"more": ["deep.txt", "../../../secret/evil.json", "../tune.json"]}), e), b.write("pages/deep.txt", "deep", e), b.write("p1.txt", "p1", e)
    shared, evil, tail = b.write("shared/map.xml", "map", b.elsewhere / "car"), b.write("secret/evil.json", json.dumps({"x": "tail.txt", "title": "Synthetic Table", "note": "Boost 1.5 bar", "v": "1.05"}), b.elsewhere), b.write("secret/tail.txt", "t", b.elsewhere)
    source = b.write("tune.json", json.dumps({"a": "pages/list.json", "b": "p1.txt", "c": "../shared/map.xml", "d": "\\\\host\\share\\x.txt", "e": "../shared/gone.xml", "f": "no such file"}), e)
    app = b.open()
    with watched(b.elsewhere) as (opened, asked):
        app.add([source])
        first = b.dialog()
        text = b.text(first)
        assert opened == {low(source)} and not any("shared" in p or "secret" in p or p.startswith("\\\\") for p in asked)
        assert "pages" + os.sep + "list.json" in text and "p1.txt" in text and "map.xml" in text and "gone.xml" in text and "deep.txt" not in text and "host" not in text
        b.press("Import copy", first)                                                                # nothing ticked: only list.json is opened now
        b.until(lambda: app.open_dialog is not first and app.open_dialog.winfo_exists())
        second = b.dialog()
        text = b.text(second)
        assert "NEW  " + str(e / "pages" / "deep.txt") in text and "NEW  evil.json" in text and "NEW  map.xml" not in text and "tail.txt" not in text
        assert opened == {low(source), low(str(e / "pages" / "list.json"))} and not list(b.inputs.iterdir())
        b.press("Not now", second)
        b.rest()
        assert not list(b.inputs.iterdir())
        app.offer_import(list(app.entries))
        texts = b.agree(tick=True)
    assert len(texts) == 3 and "gone.xml was not found" in texts[1].replace("\n", " ") and "NEW  tail.txt" in texts[2] and "Synthetic" not in texts[2] and "1.05" not in texts[2] and "Boost" not in texts[2]
    copied = {p.name for p in b.inputs.rglob("*") if p.is_file()}
    assert copied == {"tune.json", "list.json", "p1.txt", "deep.txt", "map.xml", "evil.json", "tail.txt"}
    [entry] = app.entries.values()
    at = pathlib.Path(entry.path).parent
    assert (at / ".." / "shared" / "map.xml").read_text() == "map" and (at / "pages" / "deep.txt").read_text() == "deep" and json.loads(b.config.read_text())["inputDirs"] == [str(b.inputs)]


def links_are_not_followed(b):
    """PI04-R02: a junction or link inside the source's folder leads out of it."""
    from adef_gui import folders
    from adef_mcp import access
    b.settings()
    s, e, low = access.load_settings(b.config), b.elsewhere / "car", os.path.normcase
    secret = b.write("secret/x.json", json.dumps({"n": "y.txt"}), b.elsewhere)
    b.write("secret/y.txt", "y", b.elsewhere), b.write("real/z.txt", "z", e)
    names = ["linked/x.json", "real/z.txt"]
    source = b.write("tune.json", json.dumps(names + ["single.json"]), e)
    junction(b.elsewhere / "secret", e / "linked")
    symbolic_link(secret, e / "single.json")
    with watched(b.elsewhere) as (opened, asked):
        plan = folders.plan_import(source, s, [str(e / "linked" / "x.json"), str(e / "single.json")])
        assert opened == {low(source)} and not any("secret" in p or p.endswith("x.json") for p in asked)
    assert {p for _, p in plan.files} == {"tune.json", os.path.join("real", "z.txt")} and len(plan.left_out) == 2 and "link" in plan.left_out[0][1]
    os.rename(e / "real", e / "was real")                                                            # exchanged between the question and the copy
    junction(b.elsewhere / "secret", e / "real")
    b.write("secret/z.txt", "SECRET", b.elsewhere)
    refused(lambda: folders.run_import(plan, b.inputs, 1000), "link")
    assert not list(b.inputs.iterdir())
    os.rename(b.elsewhere / "car", b.elsewhere / "car2")
    junction(b.elsewhere / "secret", b.elsewhere / "car")                                            # the folder of the source itself
    refused(lambda: folders.run_import(plan, b.inputs, 1000), "exchanged")
    assert not list(b.inputs.iterdir())
    through = b.elsewhere / "door"
    junction(b.elsewhere / "car2", through)                                                          # a file chosen through a link is told where it really is
    assert folders.plan_import(str(through / "tune.json"), s).source == str(b.elsewhere / "car2" / "tune.json")


def refused(do, text):
    from adef_mcp import access
    try:
        do()
    except access.SettingsError as e:
        assert text in str(e), str(e)
        return
    raise AssertionError("not refused: " + text)


def similar_names_are_not_companions(b):
    """PI04-R02: only the exact names that an accepted adapter looks for are offered."""
    from adef_gui import folders
    from adef_mcp import access
    b.settings()
    s, e = access.load_settings(b.config), b.elsewhere
    for n in ("tune-names.csv", "tune-private.docx", "tune_2.txt", "tune-names.csv.bak", "tune-other.csv"):
        b.write(n, n, e)
    named = lambda source: {os.path.basename(p) for p, _ in folders.plan_import(b.write(source, "x", e), s).files}
    assert named("tune.htt") == {"tune.htt", "tune-names.csv"} and named("tune.bin") == {"tune.bin"} and named("tune.synthwidget") == {"tune.synthwidget"}


def the_search_is_bounded(b):
    from adef_gui import folders as f
    from adef_mcp import access
    b.settings()
    s, e = access.load_settings(b.config), b.elsewhere
    for n in range(8):
        b.write("c%d.json" % n, json.dumps({"next": "c%d.json" % (n + 1), "back": "c0.json"}), e)     # a chain that also goes round
    first, agreed, rounds = str(e / "c0.json"), set(), 0
    while (plan := f.plan_import(first, s, agreed)).unread:
        agreed |= {p for p, _ in plan.files}
        rounds += 1
    assert len(plan.files) == f.MOST_DEEP + 1 and rounds == f.MOST_DEEP and any("too many steps" in why for _, why in plan.left_out)
    many = b.write("many.json", json.dumps(["c%d.json" % n for n in range(8)]), e)
    elsewhere = b.write("elsewhere.json", json.dumps(["../up%d.txt" % n for n in range(8)]), e)
    for name, source, text in (("MOST_FILES", many, "more than 5 other files"), ("MOST_FILES", elsewhere, "more than 5 files in other folders"), ("MOST_NAMES", many, "more than 5 texts")):
        kept = getattr(f, name)
        setattr(f, name, 5)
        try:
            refused(lambda: f.plan_import(source, s), text)
        finally:
            setattr(f, name, kept)
    kept, f.MOST_JSON = f.MOST_JSON, 20
    plan, f.MOST_JSON = f.plan_import(many, s), kept
    assert len(plan.files) == 1 and "too large" in plan.left_out[0][1]
    plan = f.plan_import(many, s)
    kept, f.MOST_SEARCHED = f.MOST_SEARCHED, os.path.getsize(first) + 5                              # all lists together
    try:
        refused(lambda: f.plan_import(first, s, {str(e / "c1.json"), str(e / "c2.json")}), "to search")
    finally:
        f.MOST_SEARCHED = kept
    kept, f.MOST_BYTES = f.MOST_BYTES, 100
    refused(lambda: f.run_import(plan, b.inputs, 250), "together")
    f.MOST_BYTES = kept
    refused(lambda: f.run_import(plan, b.inputs, 50), "larger than the limit")
    assert not list(b.inputs.iterdir())


def the_import_folder_is_not_authorized_silently(b):
    other = b.folder / "other"
    other.mkdir()
    b.config.write_text(json.dumps({"inputDirs": [str(other)], "referenceDirs": [], "resultsDir": str(b.results)}))
    before, app = b.config.read_bytes(), b.open()
    app.add([b.write("t.synthwidget", WIDGETS, b.elsewhere)])
    d = b.dialog()
    assert "This folder is not authorized yet. Import copy also authorizes it" in b.text(d)
    b.press("Not now", d)
    b.rest()
    assert b.config.read_bytes() == before
    app.offer_import(list(app.entries))
    b.agree()
    assert json.loads(b.config.read_text())["inputDirs"] == [str(other), str(b.inputs)]


def companions_go_with_their_file(b):
    from adef_gui import folders
    from adef_mcp import access
    b.settings(maxInputBytes=1000)
    s, e = access.load_settings(b.config), b.elsewhere
    b.write("shared/deep.txt", "deep", e), b.write("car/pages/p1.txt", "p1", e)
    listed = b.write("car/list.json", json.dumps({"more": ["../shared/deep.txt", "tune.json"]}), e)
    source = b.write("car/tune.json", json.dumps({"pages": [{"file": "pages/p1.txt"}], "list": "list.json", "note": "no file", "gone": "gone.txt"}), e)
    plan = folders.plan_import(source, s, [listed, str(e / "shared" / "deep.txt")])
    assert plan.files[0] == (source, os.path.join("car", "tune.json")) and {p.replace("\\", "/") for _, p in plan.files} == {"car/tune.json", "car/list.json", "car/pages/p1.txt", "shared/deep.txt"}
    before = {p: (sha(p), os.stat(p).st_mtime_ns) for p, _ in plan.files}
    copied = folders.run_import(plan, b.inputs, 1000)
    base = pathlib.Path(copied).parents[1]
    assert all(sha(base / place) == before[p][0] and (sha(p), os.stat(p).st_mtime_ns) == before[p] for p, place in plan.files) and folders.run_import(plan, b.inputs, 1000) == copied
    pathlib.Path(copied).write_text("changed by someone")
    again = folders.run_import(plan, b.inputs, 1000)
    assert again != copied and sha(again) == before[source][0] and pathlib.Path(copied).read_text() == "changed by someone"
    count = len(list(b.inputs.iterdir()))
    refused(lambda: folders.run_import(folders.plan_import(b.write("big.synthwidget", "x" * 1001, e), s), b.inputs, 1000), "larger than the limit")
    copy = folders._copy
    folders._copy = lambda f, to, most: (copy(f, to, most), pathlib.Path(to).write_text("wrong"))[0]
    try:
        refused(lambda: folders.run_import(folders.plan_import(b.write("w.synthwidget", WIDGETS, e), s), b.inputs, 1000), "not like its original")
    finally:
        folders._copy = copy
    assert len(list(b.inputs.iterdir())) == count                                                    # a wrong copy never stays


# --- saving a copy ----------------------------------------------------------------------------

def an_export_never_replaces(b):
    """PI04-R01. The file dialog is replaced by one that answers as Windows does after "Yes, replace it"."""
    references = b.folder / "definitions"
    references.mkdir()
    b.settings(references=[references])
    source = b.write("tune.synthwidget", WIDGETS)
    app = b.open()
    [entry] = b.extract(source)
    out = b.folder / "out"
    keep = {n: b.write(n, "KEEP " + n, out) for n in ("tune.bin", "manifest.json", "UPPER.JSON", "notes.txt")}
    (out / "folder.json").mkdir()
    reference, original = b.write("reference.json", "{}", references), b.write("original.bin", "CALIBRATION", b.elsewhere)
    os.link(source, out / "hard.json"), os.link(original, out / "hard2.json")
    junction(b.results, out / "to results"), junction(b.config.parent, out / "to settings"), junction(b.inputs, out / "to inputs")
    symbolic_link(original, out / "soft.json"), symbolic_link(b.elsewhere / "not there.json", out / "dangling.json")
    soft = [str(out / "soft.json"), str(out / "dangling.json")]
    app.memory.last_folder = str(b.inputs)
    result, before = str(entry.extracted.file), b.state_of_disk()
    cases = {"the selected source": source, "another original": original, "the settings": str(b.config), "what the window remembers": str(b.config.with_name("gui-state.json")), "a reference file": reference,
             "an existing result": result, "an existing .json": keep["manifest.json"], "the same in other letters": str(out / "MANIFEST.json"), "another .json": str(out / "upper.json"), "a file of another kind": keep["notes.txt"], "a tune": keep["tune.bin"],
             "a hard link to the source": str(out / "hard.json"), "a hard link to an original": str(out / "hard2.json"), "a folder of that name": str(out / "folder.json"),
             "the settings through a junction": str(out / "to settings" / "settings.json"), "a new file in the results": str(b.results / "new.json"), "a new file in the results through a junction": str(out / "to results" / "new.json"),
             "a new file beside the settings": str(b.config.parent / "new.json"), "a new file beside the definitions": str(references / "new.json"), "a stream of an original": original + ":copy.json", "a stream of a .json": keep["manifest.json"] + ":copy.json",
             "a name that Windows shortens": str(out / "manifest.json."), "another way to a file": str(out / "folder.json" / ".." / "manifest.json"), "not a .json": str(out / "new.txt"), "no ending": str(out / "new"), "a device": str(out / "NUL.json"),
             "a network path": "\\\\localhost\\C$\\new.json", "a device path": "\\\\?\\" + str(out / "new.json"), "a folder that is not there": str(out / "gone" / "new.json"), **{"a symbolic link, %d" % n: p for n, p in enumerate(soft)}}
    for case, to in cases.items():
        for way in (to, to.replace("\\", "/")):                                                      # Tk gives forward slashes
            b.said.clear()
            b.m.filedialog.asksaveasfilename = lambda **o: way
            app.save_button.invoke()
            assert b.said and "not saved" in b.said[-1], (case, b.said)
            assert b.state_of_disk() == before, case
    new = [out / "new.json", out / "to inputs" / "beside.json", out / "Ü name.JSON"]
    b.said.clear()
    for to in new:
        b.m.filedialog.asksaveasfilename = lambda **o: str(to).replace("\\", "/")
        app.save_button.invoke()
        assert to.read_bytes() == entry.extracted.file.read_bytes() and not b.said
    after = b.state_of_disk(*map(str, [*new, b.inputs / "beside.json"]))
    assert after == before, [k for k in after.keys() | before.keys() if after.get(k) != before.get(k)]


def an_export_is_whole_or_absent(b):
    """PI04-R01: a full disk, a wrong read-back, a file that comes in the last moment, and two exports at once."""
    from adef_gui import files
    folder = b.elsewhere
    source, to = b.write("result.json", "RESULT" * 50000), str(folder / "copy.json")
    fsync, read = files.os.fsync, files.pathlib.Path.read_bytes
    def full(fd):
        raise OSError(28, "no space")
    files.os.fsync = full
    try:
        files.export_copy(source, to, [])
        raise AssertionError
    except OSError:
        assert not list(folder.iterdir())
    files.os.fsync = lambda fd: (fsync(fd), pathlib.Path(to).write_text("SOMEONE ELSE"))
    refused(lambda: files.export_copy(source, to, []), "already something")
    files.os.fsync = fsync
    assert [p.name for p in folder.iterdir()] == ["copy.json"] and pathlib.Path(to).read_text() == "SOMEONE ELSE"
    files.pathlib.Path.read_bytes = lambda p: read(p) + (b"x" if "unfinished" in p.name else b"")
    refused(lambda: files.export_copy(source, str(folder / "two.json"), []), "read back")
    files.pathlib.Path.read_bytes = read
    assert len(list(folder.iterdir())) == 1
    outcomes, start = [], threading.Barrier(12)
    sources = [b.write("r%d.json" % n, str(n) * 100000) for n in range(12)]
    def one(n):
        start.wait()
        try:
            files.export_copy(sources[n], str(folder / "race.json"), [])
            outcomes.append(n)
        except files.NotSaved:
            pass
    threads = [threading.Thread(target=one, args=(n,)) for n in range(12)]
    [x.start() for x in threads], [x.join() for x in threads]
    assert len(outcomes) == 1 and (folder / "race.json").read_text() == str(outcomes[0]) * 100000 and len(list(folder.iterdir())) == 2


# --- results and Claude -----------------------------------------------------------------------

def the_question_for_claude(b):
    from adef_gui import claude_link as c
    b.settings()
    app = b.open()
    entries = b.extract(b.write("SECRETNAME1.synthwidget", WIDGETS), b.write("SECRETNAME2.synthwidget", WIDGETS.replace("1.5", "9")))
    app.files.selection_set(list(app.entries)[:1])
    app.root.update()
    b.press("Analyze with Claude")
    d, started = b.dialog(), []
    question = c.prompt([entries[0].extracted.summary], "Overview")
    assert question.strip() in b.text(d) and entries[0].extracted.result_id in question and "do not state" not in question
    b.m.os.startfile = started.append
    b.press("Open in Claude", d)
    got = urllib.parse.urlparse(started[0])
    assert started[0].startswith("claude://claude.ai/new?q=") and urllib.parse.parse_qs(got.query)["q"] == [question] and app.root.clipboard_get() == question
    app.files.selection_set(list(app.entries))
    app.root.update()
    b.press("Compare with Claude")
    both = b.text(b.dialog())
    assert all(e.extracted.result_id in both for e in entries) and "Compare these results" in both
    for text in (question, both, started[0]):
        assert "SECRETNAME" not in text and "Users" not in text and str(b.folder) not in text
    assert all(len(c.link(c.prompt([entries[0].extracted.summary], t))) <= c.LONGEST_LINK for t in c.TOPICS) and c.link("ü" * 2000) is None
    file = b.folder / "claude.json"
    def state(*args):
        file.write_text(json.dumps({"mcpServers": {"x": {"command": "p", "args": list(args)}}}))
        return c.connection(b.config, [file])
    assert state("-I", "C:\\a\\adef_mcp\\server.py", "--config", str(b.config).upper()) == "connected"
    assert state("C:\\a\\adef_mcp\\server.py", "--config", "C:\\other.json") == "other-settings" and state("other.py") == "not-set-up" and c.connection(b.config, [b.folder / "none"]) == "not-set-up"


def claude_finds_the_result(b):
    """The accepted MCP server, started as Claude Desktop starts it, reads what this window extracted."""
    from mcp import Client, StdioServerParameters
    from mcp.client.stdio import stdio_client
    b.settings()
    b.open()
    [e] = b.extract(b.write("w.synthwidget", WIDGETS))
    b.close()
    async def ask():
        async with Client(stdio_client(StdioServerParameters(command=sys.executable, args=["-I", str(ROOT / "adef_mcp" / "server.py"), "--config", str(b.config)]))) as client:
            r = await client.call_tool("get_result_summary", {"result_id": e.extracted.result_id})
            return json.loads(r.content[0].text)
    got = asyncio.run(ask())
    assert got["contentHash"] == e.extracted.summary["contentHash"] and got["itemCount"] == e.extracted.summary["itemCount"]


def the_whole_result_is_shown(b):
    b.settings()
    app = b.open()
    [e] = b.extract(b.write("w.synthwidget", WIDGETS))
    b.show(e)
    for n, item in enumerate(app.result.items):
        app.items.selection_set(str(n))
        b.until(lambda: app.record.get("1.0", "end").strip())
        assert json.loads(app.record.get("1.0", "end")) == item
        assert app.items.item(str(n))["values"][-2:] == [item["meta"].get("identityClass", "not stated"), item["meta"].get("valueVerification", "not stated")]
    app.words.set("alpha")
    b.rest(0.5)
    assert len(app.items.get_children()) == 1 and "1 of" in app.found["text"]
    s, text = e.extracted.summary, app.summary.get("1.0", "end") + app.notes.get("1.0", "end")
    assert s["extractionStatus"] in text and s["verification"]["scope"] in text and s["contentHash"] in text and str(e.extracted.file) in text
    assert "This adapter does not state it." in text and all(w in text for w in s["warnings"] + s["limitations"])
    to = b.folder / "copy.json"
    b.m.filedialog.asksaveasfilename = lambda **o: str(to)
    app.save_button.invoke()
    assert to.read_bytes() == e.extracted.file.read_bytes()
    e2 = b.extract(b.write("same.synthwidget", WIDGETS))[1]
    assert e2.extracted.already_kept and e2.extracted.result_id == e.extracted.result_id


def columns_and_terms_can_be_read(b):
    """PI04-R04: long names and classes are not cut, a list too wide is scrolled, and every class is shown as it is and explained."""
    from adef.adapters import gm_e92_adapter as gm
    b.settings()
    app = b.open()
    [e] = b.extract(b.write("a file name that is much longer than the column for it would be at the start.probe", "go"))
    b.show(e)
    app.root.geometry("%dx%d" % app.root.minsize())
    app.tabs.select(1)
    b.rest()
    for tree in (app.items, app.files):
        row = tree.item(tree.get_children()[0])["values"]
        for column, text in zip(tree["columns"], row):
            assert tree.column(column)["width"] >= app.row_font.measure(str(text)), (column, text)
        first, last = tree.xview()
        assert first == 0 and last < 1, (first, last)
        tree.xview_moveto(1 - last)
        b.rest(0.1)
        assert tree.xview()[0] > 0 and tree.xview()[1] > 0.99, tree.xview()                          # the last column can be brought into view
    app.tabs.select(1)
    inside = lambda w: w.winfo_width() >= w.winfo_reqwidth() and w.winfo_rootx() + w.winfo_width() <= app.root.winfo_rootx() + app.root.winfo_width()
    assert inside(app.found) and inside(app.title) and inside(app.subtitle) and inside(app.save_button) and app.title["text"] == e.name and "items" in app.found["text"]
    assert app.files.bbox(app.files.get_children()[0], "state") and app.files["columns"][0] == "state"
    app.items.selection_set("0")
    b.rest()
    row, about = app.items.item("0")["values"], app.about.get("1.0", "end")
    terms = b.m.TERMS["facets"]
    assert row[-2:] == ["hp-tuners-by-firmware-code", "identical-to-compared-data"]                    # the class itself, not other words for it
    assert all(x in about for x in ("one", *row[-2:], "named", terms["identity_class"]["terms"][row[-2]], terms["value_verification"]["terms"][row[-1]], terms["provenance"]["terms"]["named"]))
    assert json.loads(app.record.get("1.0", "end"))["meta"]["identityClass"] == row[-2] and row[-2] + ":  1" in app.summary.get("1.0", "end")
    assert set(terms["identity_class"]["terms"]) == {*gm._IDENTITIES, "not-extracted"} and set(terms["value_verification"]["terms"]) == {*gm._CHECKS, "not-extracted"}
    assert b.m.meaning("identity_class", "a class of a later adapter") == "" and "confirm" in b.m.meaning("value_verification", "not stated")
    b.press("What the terms mean…")
    text = b.text(b.dialog())
    assert all(k in text and v in text for f in terms.values() for k, v in f["terms"].items())


def the_window_is_only_an_interface(b):
    from adef import extract as x
    source = {p.name: p.read_text(encoding="utf-8") for p in (HERE / "adef_gui").glob("*.py")}
    code = "\n".join(source.values())
    for name in [f["adapter"] for f in x.formats()] + [e for f in x.formats() for e in f["formats"] if e != ".json"] + ["haltech", "maxxecu", "motec", "e92", "hp tuners", "nexmap", ".hpt"]:
        assert not re.search(re.escape(name.lower()) + r"(?![a-z])", code.lower()), name
    assert not re.search(r"(?m)^\s*(from|import) (adef\b(?!_)|parsers|formats)|garage", code)
    before = subprocess.run([sys.executable, "-I", "-c", "import sys;sys.path.insert(0,sys.argv[1]);import adef.extract;print([m for m in sys.modules if 'gui' in m or 'tkinter' in m])", str(HERE)], capture_output=True, text=True).stdout.strip()
    assert before == "[]", before


def the_shortcut(b):
    import win32com.client
    from adef_gui import app, windows
    path = windows.create_shortcut(app.__file__, b.config, str(b.folder))
    s = win32com.client.Dispatch("WScript.Shell").CreateShortcut(path)
    assert os.path.basename(path) == "ADEF.lnk" and s.TargetPath.lower().endswith("pythonw.exe") and os.path.isfile(s.TargetPath)
    assert s.Arguments == '-I "%s" --config "%s"' % (pathlib.Path(app.__file__).resolve(), b.config) and os.path.isfile(s.IconLocation.rsplit(",", 1)[0])


# --- real files -------------------------------------------------------------------------------

def gm_e92_files(b):
    b.settings([FLASH], [LOCAL / "gm-e92"])
    app = b.open()
    sources = sorted(FLASH.glob("*.bin"))[:2]
    before = list(map(sha, sources))
    for e, p in zip(b.extract(*map(str, sources)), sources):
        same(e, common(p))
    assert before == list(map(sha, sources))
    b.show(e)
    n, item = next((n, i) for n, i in enumerate(app.result.items) if i["id"] == "calibration/fuel_open_loop_eq_ratio_pn")
    app.items.selection_set(str(n))
    b.until(lambda: any(w.winfo_class() == "TFrame" for w in app.grid_place.winfo_children()))
    grid = next(w for f in app.grid_place.winfo_children() for w in f.winfo_children() if w.winfo_class() == "Treeview")
    axes = item["meta"]["axes"]
    assert [grid.heading(c)["text"] for c in grid["columns"]][1:] == ["%.6g" % v for v in axes["x"]["values"]]
    for row, y, values in zip(grid.get_children(), axes["y"]["values"], item["value"], strict=True):
        assert list(map(float, grid.item(row)["values"])) == [float("%.6g" % v) for v in [y, *values]]
    text = app.summary.get("1.0", "end")
    assert "firmware-only:  32" in text and "not-proven:  30" in text
    b.settings([FLASH])                                                                              # without the private definitions
    app.load()
    b.rest(1.5)
    app.remove(everything=True)
    [e] = b.extract(str(sources[0]))
    assert e.state == "Failed" and "reference folder" in e.message


def motec_m1_files(b):
    lock = json.loads((ROOT / "adef" / "adapters" / "motec_m1_holdout_lock.json").read_text(encoding="utf-8"))["sha256"]
    packages = sorted(M1.glob("*.m1pkg"), key=lambda p: p.stat().st_size)
    open_, locked = [p for p in packages if sha(p) not in lock], [p for p in packages if sha(p) in lock]
    b.settings([M1])
    b.open()
    one, two, held = b.extract(str(open_[0]), str(open_[-1]), str(locked[0]))
    same(one, common(open_[0])), same(two, common(open_[-1]))
    assert held.state == "Failed" and "lock:holdout_locked" in held.message and "refused by the extraction" in held.message
    b.show(one)
    assert "none-supplied" in b.app.summary.get("1.0", "end")


def motec_m800_files(b):
    b.settings()
    app = b.open()
    sources = sorted(M800.glob("*.e35"))[:3]
    app.add(list(map(str, sources)))                                                                 # outside: imported
    b.agree()
    for e, p in zip(b.extract(), sources):
        same(e, common(p))


def maxxecu_files(b):
    b.settings([MAXX])
    b.open()
    sources = sorted(MAXX.glob("*.MaxxECU-save"))
    for e, p in zip(b.extract(*map(str, sources)), sources, strict=True):
        same(e, common(p))
    b.show(e)


def real_companions(b):
    """A real .htt with its names file, and real manifests that name files outside their own folder: the copy gives the same result."""
    b.settings()
    app = b.open()
    sources = [str(p) for p in sorted(CARS.rglob("*.htt"))] + [str(p) for p in sorted(NSP.rglob("*.nsp-*.json")) if "definition-extraction" not in p.name][:4]
    app.add(sources)
    b.until(lambda: app.open_dialog and app.open_dialog.winfo_exists())
    assert "companion file" in b.text(b.dialog())
    b.agree(tick=True)
    for e, p in zip(b.extract(), sources, strict=True):
        same(e, common(p))


PROBED = {a_new_adapter_needs_no_change, an_extraction_can_be_stopped, progress_tells_what_was_done, the_question_at_closing_stays_true, columns_and_terms_can_be_read}
TESTS = {t.__name__: (t, need) for t, need in [(t, HERE / "vendor") for t in (
    formats_come_from_the_registry, a_new_adapter_needs_no_change, the_picker_and_the_last_folder, files_are_dropped, unsupported_files_are_named_so, refusals_are_shown, an_extraction_can_be_stopped,
    progress_tells_what_was_done, a_late_cancel_is_no_success, a_stop_is_never_lost, the_question_at_closing_stays_true, columns_and_terms_can_be_read, the_first_start, an_outside_file_is_imported, a_folder_is_authorized_only_when_asked, folders_are_checked, an_unauthorized_reference_stays_closed, companions_need_their_own_consent, links_are_not_followed,
    similar_names_are_not_companions, the_search_is_bounded, the_import_folder_is_not_authorized_silently, companions_go_with_their_file, an_export_never_replaces, an_export_is_whole_or_absent, the_question_for_claude, claude_finds_the_result,
    the_whole_result_is_shown, the_window_is_only_an_interface, the_shortcut)] + [(gm_e92_files, FLASH), (real_extractions_are_stopped, FLASH), (motec_m1_files, M1), (motec_m800_files, M800), (maxxecu_files, MAXX), (real_companions, NSP)]}


@contextlib.contextmanager
def tree(test):
    """The tree itself, or a copy with one more registered adapter."""
    if test not in PROBED:
        yield ROOT
        return
    import _winapi
    with tempfile.TemporaryDirectory(prefix="adef-gui-copy-") as folder:
        root = pathlib.Path(folder)
        for part in ("adef", "adef_mcp", "adef_gui"):
            shutil.copytree(HERE / part, root / part, ignore=shutil.ignore_patterns("__pycache__"))
        (root / "tools").mkdir()
        shutil.copy(HERE / "tools" / "gm_e92_extract.py", root / "tools")
        (root / "adef" / "adapters" / "probe_adapter.py").write_text(PROBE, encoding="utf-8")
        with open(root / "adef" / "adapters" / "__init__.py", "a", encoding="utf-8") as f:
            f.write("\nfrom adef.adapters import probe_adapter  # noqa\n")
        (root / "vendor").mkdir()
        _winapi.CreateJunction(os.path.realpath(HERE / "vendor" / "garage-snapshot"), str(root / "vendor" / "garage-snapshot"))
        try:
            yield root
        finally:
            os.rmdir(root / "vendor" / "garage-snapshot")         # the link only


async def every(names):
    side_by_side, counts = asyncio.Semaphore(6), {"PASSED": 0, "FAILED": 0, "NOT RUN": 0}

    async def one(name):
        test, need = TESTS[name]
        async with side_by_side:
            started, outcome, why = time.monotonic(), "NOT RUN", ""
            if need.is_dir():
                with tree(test) as root:
                    p = await asyncio.create_subprocess_exec(sys.executable, "-X", "utf8", "-B", __file__, "--one", name, env=dict(os.environ, ADEF_TEST_ROOT=str(root)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                    try:
                        out = (await asyncio.wait_for(p.communicate(), 240))[0].decode("utf-8", "replace")
                    except TimeoutError:
                        p.kill()
                        out = "took too long"
                outcome = "PASSED" if p.returncode == 0 else "FAILED"
                why = "".join("\n         " + x for x in out.splitlines() if x.startswith("NOTE")) if p.returncode == 0 else "\n" + out[-2500:]
            counts[outcome] += 1
            print("%-8s %5.1f s  %s%s" % (outcome, time.monotonic() - started, name, why), flush=True)
    await asyncio.gather(*map(one, names))
    print("%d passed, %d failed%s" % (counts["PASSED"], counts["FAILED"], ", %d NOT RUN" % counts["NOT RUN"] if counts["NOT RUN"] else ""))
    return 1 if counts["FAILED"] or not counts["PASSED"] else 0


def main():
    if sys.argv[1:2] == ["--one"]:
        with tempfile.TemporaryDirectory(prefix="adef-gui-", ignore_cleanup_errors=True) as folder:
            b = Bench(folder)
            try:
                TESTS[sys.argv[2]][0](b)
            finally:
                b.close()
        return 0
    try:
        import mcp  # noqa: F401
    except ModuleNotFoundError:
        sys.exit("NOT RUN: this Python has no MCP SDK; use the one with adef_mcp/requirements.txt installed")
    return asyncio.run(every(sys.argv[1:] or list(TESTS)))


if __name__ == "__main__":
    sys.exit(main())
