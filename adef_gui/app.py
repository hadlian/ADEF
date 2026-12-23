#!/usr/bin/env python3
"""ADEF as a Windows application.

    VENV/Scripts/pythonw.exe -I adef_gui/app.py [--config SETTINGS.json] [--create-shortcut]

Choose or drop calibration files, extract them, read the results, hand them to Claude. The formats come from the adapter
registry and the results from the accepted extraction (engine.py); no format is named in this program. The settings are those of
the MCP server; without --config, local/mcp/settings.json.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import pathlib
import sys
import time
import tkinter as tk
import traceback
from dataclasses import dataclass
from tkinter import filedialog, font, messagebox, ttk

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adef_gui import VERSION, claude_link, files, folders, windows  # noqa: E402
from adef_mcp import access  # noqa: E402
from adef_mcp.access import Refusal, SettingsError  # noqa: E402

try:
    from adef_gui.engine import Engine
except ModuleNotFoundError as missing:                           # without a console nobody would see it
    windows.tell("The Python module %s is not installed. ADEF needs the environment that adef_mcp/README.md describes." % missing.name)
    sys.exit(2)

UNSUPPORTED = json.loads(pathlib.Path(__file__).with_name("unsupported.json").read_text(encoding="utf-8"))["notes"]
TERMS = json.loads(pathlib.Path(__file__).with_name("terms.json").read_text(encoding="utf-8"))
INK, MUTED, LINE, PAPER, PANEL, ACCENT, ACCENT_DARK = "#1b2733", "#5d6b79", "#d5dce3", "#ffffff", "#f3f5f7", "#0a6690", "#084f70"
GOOD, CAUTION, BAD = "#1d7a46", "#9a5b00", "#b3261e"
FONT = "Segoe UI"
AT_ONCE = 400                                                    # rows put into a list before the window may breathe

WAITING, RUNNING, DONE, REFUSED, CANCELLED, UNSUPPORTED_STATE, OUTSIDE = "Ready", "Extracting", "Extracted", "Failed", "Cancelled", "Not supported", "Not authorized"


@dataclass
class Entry:
    path: str
    state: str = WAITING
    message: str = ""
    adapter: str = ""
    seconds: float = 0.0
    extracted: object = None

    @property
    def name(self):
        return os.path.basename(self.path)


@dataclass
class Batch:
    """The files of one press of Extract, for the bar and the words below it."""
    entries: list
    cancelled: bool = False

    def count(self, *states):
        return sum(e.state in states for e in self.entries)

    @property
    def ended(self):
        """Files whose extraction came to its own end. A cancelled or pending file is never among them."""
        return self.count(DONE, REFUSED)


def meaning(facet, term):
    """A class in plain words, or "" when there are none for it. The class itself is always shown too."""
    return TERMS["not stated"] if str(term).strip("()") == "not stated" else TERMS["facets"][facet]["terms"].get(str(term), "")


def number(v):
    """For the eye only. The complete number is under Complete record."""
    return "%.6g" % v if isinstance(v, float) else "" if v is None else str(v)


def short(v):
    if isinstance(v, list):
        rows = len(v)
        return "table %d × %d" % (rows, len(v[0])) if v and isinstance(v[0], list) else "%d values" % rows
    if isinstance(v, dict):
        return "%d fields" % len(v)
    text = number(v).replace("\n", " ")
    return text if len(text) <= 80 else text[:79] + "…"


def axis_values(item, name, length):
    axis = ((item.get("meta") or {}).get("axes") or {}) if isinstance(item.get("meta"), dict) else {}
    axis = axis.get(name) if isinstance(axis, dict) else None
    values = axis.get("values") if isinstance(axis, dict) else None
    return (values, axis.get("unit")) if isinstance(values, list) and len(values) == length else (None, None)


class App:
    def __init__(self, root, config, files=()):
        self.root, self.config = root, pathlib.Path(config)
        self.entries, self.formats, self.running, self.shown, self.item_rows = {}, [], None, None, 0
        self.cancel_run, self.open_dialog, self.batch, self.closing = None, None, None, None
        self.listing = 0                                         # grows with every new list, so that an old one stops filling
        self.px = max(1.0, root.winfo_fpixels("1i") / 96)
        self.style()
        self.build()
        folders.first_settings(self.config)
        self.memory = folders.Memory(self.config)
        self.engine = Engine()
        self.drop = windows.DropTarget(root)
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.after(50, self.tick)
        self.load(then=(lambda: self.add(files)) if files else None)

    # --- looks -------------------------------------------------------------------------

    def s(self, n):
        return round(n * self.px)

    def style(self):
        st = ttk.Style(self.root)
        st.theme_use("clam")
        self.root.configure(bg=PANEL)
        self.row_font, self.heading_font = font.Font(self.root, (FONT, 10)), font.Font(self.root, (FONT + " Semibold", 9))
        for kind in ("Text", "Listbox", "Menu", "TCombobox*Listbox"):
            self.root.option_add("*%s.font" % kind, (FONT, 10))
        st.configure(".", font=(FONT, 10), background=PANEL, foreground=INK, bordercolor=LINE, lightcolor=PANEL, darkcolor=PANEL, focuscolor=ACCENT)
        st.configure("Card.TFrame", background=PAPER)
        st.configure("Card.TLabel", background=PAPER)
        st.configure("Card.TCheckbutton", background=PAPER)
        st.configure("Muted.TLabel", background=PAPER, foreground=MUTED, font=(FONT, 9))
        st.configure("Foot.TLabel", foreground=MUTED, font=(FONT, 9))
        st.configure("Title.TLabel", background=PAPER, font=(FONT + " Semibold", 14))
        st.configure("Head.TLabel", background=PAPER, font=(FONT + " Semibold", 10))
        st.configure("TButton", padding=(self.s(12), self.s(5)), background=PAPER, bordercolor="#b9c3cd", lightcolor=PAPER, darkcolor=PAPER)
        st.map("TButton", background=[("disabled", PANEL), ("active", "#e8eef3")], foreground=[("disabled", "#a3adb7")])
        st.configure("Main.TButton", background=ACCENT, foreground="white", bordercolor=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT, font=(FONT + " Semibold", 10))
        st.map("Main.TButton", background=[("disabled", "#b8c6d0"), ("active", ACCENT_DARK)], foreground=[("disabled", "white")], bordercolor=[("disabled", "#b8c6d0")])
        st.configure("Treeview", background=PAPER, fieldbackground=PAPER, rowheight=self.s(27), borderwidth=0, bordercolor=LINE, lightcolor=PAPER, darkcolor=PAPER)
        st.configure("Treeview.Heading", background="#e9edf1", foreground=MUTED, relief="flat", font=(FONT + " Semibold", 9), padding=(self.s(6), self.s(4)))
        st.map("Treeview", background=[("selected", "#cfe4ef")], foreground=[("selected", INK)])
        st.configure("TNotebook", background=PAPER, borderwidth=0, tabmargins=0)
        st.configure("TNotebook.Tab", padding=(self.s(14), self.s(6)), background=PAPER, foreground=MUTED, borderwidth=0, lightcolor=PAPER)
        st.map("TNotebook.Tab", foreground=[("selected", ACCENT)], background=[("selected", "#e6f0f5")], padding=[("selected", (self.s(14), self.s(6)))])
        st.configure("TProgressbar", background=ACCENT, troughcolor=LINE, borderwidth=0, thickness=self.s(5))
        for kind in ("TEntry", "TCombobox"):
            st.configure(kind, fieldbackground=PAPER, background=PAPER, padding=self.s(4), arrowsize=self.s(13))
        st.map("TCombobox", fieldbackground=[("readonly", PAPER)], selectbackground=[("readonly", PAPER)], selectforeground=[("readonly", INK)])
        st.configure("TMenubutton", background=PAPER, bordercolor="#b9c3cd", lightcolor=PAPER, darkcolor=PAPER, padding=(self.s(12), self.s(5)), relief="raised", arrowcolor=MUTED)
        st.map("TMenubutton", background=[("disabled", PANEL), ("active", "#e8eef3")])
        st.configure("TPanedwindow", background=PANEL)
        for way in ("Vertical", "Horizontal"):
            st.configure(way + ".TScrollbar", background="#c3ccd4", troughcolor=PANEL, bordercolor=PANEL, lightcolor="#c3ccd4", darkcolor="#c3ccd4", arrowcolor=MUTED, gripcount=0, arrowsize=self.s(12))

    @staticmethod
    def when_needed(bar):
        """Shows a scrollbar only while there is something to scroll."""
        def set_(first, last):
            bar.set(first, last)
            if float(first) <= 0 and float(last) >= 1:
                bar.grid_remove()
            else:
                bar.grid()
        return set_

    def text(self, parent, **options):
        frame = ttk.Frame(parent, style="Card.TFrame")
        t = tk.Text(frame, wrap="word", relief="flat", bg=PAPER, fg=INK, padx=self.s(14), pady=self.s(10), borderwidth=0, highlightthickness=0, spacing3=self.s(3), state="disabled", **options)
        bar = ttk.Scrollbar(frame, command=t.yview)
        t.configure(yscrollcommand=self.when_needed(bar))
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        t.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        t.tag_configure("head", font=(FONT + " Semibold", 11), spacing1=self.s(10))
        t.tag_configure("name", foreground=MUTED)
        t.tag_configure("deep", lmargin1=self.s(16), lmargin2=self.s(16), font=(FONT, 9))
        t.tag_configure("list", lmargin1=self.s(8), lmargin2=self.s(22))
        for tag, color in (("good", GOOD), ("caution", CAUTION), ("bad", BAD)):
            t.tag_configure(tag, foreground=color)
        t.frame = frame
        return t

    @staticmethod
    def put(t, parts):
        t.configure(state="normal")
        t.delete("1.0", "end")
        for part in parts:
            t.insert("end", *(part if isinstance(part, tuple) else (part,)))
        t.configure(state="disabled")

    def tree(self, parent, columns, across=False, **options):
        frame = ttk.Frame(parent, style="Card.TFrame")
        tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings", **options)
        for name, title, width, stretch in columns:
            tree.heading(name, text=title, anchor="w")
            tree.column(name, width=self.s(width), minwidth=self.s(40), stretch=stretch, anchor="w")
        bar = ttk.Scrollbar(frame, command=tree.yview)
        tree.configure(yscrollcommand=self.when_needed(bar))
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        tree.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        if across:
            low = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
            tree.configure(xscrollcommand=self.when_needed(low))
            low.grid(row=1, column=0, sticky="ew")
        tree.frame = frame
        return tree

    def fit(self, tree, name, texts, most, least=60):
        """As wide as the longest text, up to `most`. The column that takes what is left of the window gets no narrower than this, so
        that a list too wide for the window is scrolled and not squeezed."""
        texts = sorted(set(texts), key=len)[-300:]
        wide = max([self.heading_font.measure(tree.heading(name)["text"]), *map(self.row_font.measure, texts)]) + self.s(22)
        wide = max(self.s(least), min(self.s(most), wide))
        if tree.column(name)["stretch"]:
            left = tree.winfo_width() - sum(tree.column(c)["width"] for c in tree["columns"] if c != name) - self.s(4)
            tree.column(name, width=max(wide, left), minwidth=wide)
        else:
            tree.column(name, width=wide, minwidth=self.s(40))

    def wrapped(self, label, inside):
        """Keeps a label's text within the width of `inside`, also after the window was resized."""
        inside.bind("<Configure>", lambda e: label.winfo_exists() and label.configure(wraplength=max(self.s(120), e.width - self.s(20))), add="+")

    # --- the window --------------------------------------------------------------------

    def build(self):
        r, s = self.root, self.s
        r.title("ADEF")
        r.minsize(s(1120), s(620))
        wide, high = min(s(1720), r.winfo_screenwidth() - s(60)), min(s(940), r.winfo_screenheight() - s(110))
        r.geometry("%dx%d+%d+%d" % (wide, high, (r.winfo_screenwidth() - wide) // 2, max(0, (r.winfo_screenheight() - high) // 2 - s(30))))
        try:
            r.iconbitmap(default=str(pathlib.Path(__file__).with_name("adef.ico")))
        except tk.TclError:
            pass

        top = tk.Frame(r, bg=INK)
        top.pack(fill="x")
        tk.Label(top, text="ADEF", bg=INK, fg="white", font=(FONT + " Semibold", 17)).pack(side="left", padx=(s(18), s(10)), pady=s(9))
        tk.Label(top, text="Automotive calibration extraction", bg=INK, fg="#aebbc7", font=(FONT, 10)).pack(side="left", pady=(s(6), 0))
        for title, do in (("Desktop shortcut", self.make_shortcut), ("Folders…", self.show_folders), ("Supported formats…", self.show_formats)):
            b = tk.Button(top, text=title, command=do, bg=INK, fg="white", activebackground="#33465a", activeforeground="white", relief="flat", borderwidth=0, padx=s(12), pady=s(5), cursor="hand2", font=(FONT, 10))
            b.pack(side="right", padx=(0, s(8)))

        foot = ttk.Frame(r)
        foot.pack(side="bottom", fill="x")
        self.foot = ttk.Label(foot, text="Starting…", style="Foot.TLabel")
        self.foot.pack(side="left", padx=s(18), pady=s(5))
        ttk.Label(foot, text="ADEF Desktop %s" % VERSION, style="Foot.TLabel").pack(side="right", padx=s(18))

        panes = ttk.Panedwindow(r, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=s(12), pady=(s(12), 0))
        left, right = ttk.Frame(panes, style="Card.TFrame", width=s(470)), ttk.Frame(panes, style="Card.TFrame")
        left.pack_propagate(False)
        panes.add(left, weight=0)
        panes.add(right, weight=1)
        self.build_files(left)
        self.build_result(right)
        r.bind("<Control-o>", lambda e: self.browse())
        self.files.bind("<Delete>", lambda e: self.remove())

    def build_files(self, left):
        s = self.s
        zone = tk.Frame(left, bg="#eef5f9", highlightbackground="#9cc3d6", highlightthickness=1)
        zone.pack(fill="x", padx=s(14), pady=(s(14), s(10)))
        tk.Label(zone, text="Drop calibration files here", bg="#eef5f9", fg=INK, font=(FONT + " Semibold", 12)).pack(pady=(s(16), s(2)))
        tk.Label(zone, text="ADEF detects the format. Your files are only read.", bg="#eef5f9", fg=MUTED, font=(FONT, 9)).pack()
        row = tk.Frame(zone, bg="#eef5f9")
        row.pack(pady=(s(10), s(16)))
        self.browse_button = ttk.Button(row, text="Browse files…", command=self.browse)
        self.browse_button.pack(side="left")
        self.places = ttk.Menubutton(row, text="Browse from")
        self.menu = self.places["menu"] = tk.Menu(self.places, tearoff=False, postcommand=self.fill_places)
        self.places.pack(side="left", padx=(s(8), 0))

        low = ttk.Frame(left, style="Card.TFrame")
        low.pack(side="bottom", fill="x", padx=s(14), pady=s(12))
        self.progress = ttk.Progressbar(low, mode="determinate")
        self.progress.pack(fill="x")
        self.doing = ttk.Label(low, text="No files yet", style="Muted.TLabel", wraplength=s(430), justify="left")
        self.doing.pack(fill="x", pady=(s(5), s(8)))
        self.extract_button = ttk.Button(low, text="Extract", style="Main.TButton", command=self.extract, state="disabled")
        self.extract_button.pack(side="left")
        self.cancel_button = ttk.Button(low, text="Cancel", command=self.cancel, state="disabled")
        self.cancel_button.pack(side="left", padx=s(8))
        self.clear_button = ttk.Button(low, text="Clear list", command=lambda: self.remove(everything=True))
        self.clear_button.pack(side="right")
        self.remove_button = ttk.Button(low, text="Remove", command=self.remove)
        self.remove_button.pack(side="right", padx=s(8))

        self.files = self.tree(left, (("state", "Status", 100, False), ("name", "File", 205, True), ("format", "Detected format", 125, False)), across=True, selectmode="extended")
        self.files.frame.pack(fill="both", expand=True, padx=s(14))
        for state, color in ((DONE, GOOD), (REFUSED, BAD), (CANCELLED, CAUTION), (UNSUPPORTED_STATE, CAUTION), (OUTSIDE, CAUTION), (RUNNING, ACCENT)):
            self.files.tag_configure(state, foreground=color)
        self.files.bind("<<TreeviewSelect>>", lambda e: self.show_selected())

    def build_result(self, right):
        s = self.s
        head = ttk.Frame(right, style="Card.TFrame")
        head.pack(fill="x", padx=s(16), pady=(s(14), s(8)))
        self.claude_button = ttk.Button(head, text="Analyze with Claude", style="Main.TButton", command=self.analyze, state="disabled")
        self.claude_button.pack(side="right", anchor="n")
        self.where_button = ttk.Button(head, text="Show result file", command=self.show_file, state="disabled")
        self.where_button.pack(side="right", anchor="n", padx=s(8))
        self.save_button = ttk.Button(head, text="Save copy…", command=self.save_copy, state="disabled")
        self.save_button.pack(side="right", anchor="n")
        names = ttk.Frame(head, style="Card.TFrame")
        names.pack(side="left", fill="x", expand=True)
        self.title = ttk.Label(names, text="No result selected", style="Title.TLabel")
        self.title.pack(anchor="w")
        self.subtitle = ttk.Label(names, text="", style="Muted.TLabel")
        self.subtitle.pack(anchor="w")
        self.wrapped(self.title, names)
        self.wrapped(self.subtitle, names)

        self.tabs = ttk.Notebook(right)
        self.tabs.pack(fill="both", expand=True, padx=s(8), pady=(0, s(8)))
        self.summary = self.text(self.tabs)
        self.tabs.add(self.summary.frame, text="Summary")

        items = ttk.Frame(self.tabs, style="Card.TFrame")
        self.tabs.add(items, text="All extracted items")
        find = ttk.Frame(items, style="Card.TFrame")
        find.pack(fill="x", padx=s(8), pady=s(8))
        ttk.Button(find, text="What the terms mean…", command=self.show_terms).pack(side="right")
        self.found = ttk.Label(find, text="", style="Muted.TLabel")
        self.found.pack(side="right", padx=s(8))
        ttk.Label(find, text="Find", style="Card.TLabel").pack(side="left", padx=(0, s(6)))
        self.words, self.kind = tk.StringVar(), tk.StringVar(value="All kinds")
        ttk.Entry(find, textvariable=self.words, width=14).pack(side="left", fill="x", expand=True)
        self.kinds = ttk.Combobox(find, textvariable=self.kind, state="readonly", width=16)
        self.kinds.pack(side="left", padx=s(8))
        self.words.trace_add("write", lambda *a: self.later("find", 250, self.list_items))
        self.kinds.bind("<<ComboboxSelected>>", lambda e: self.list_items())
        split = ttk.Panedwindow(items, orient="vertical")
        split.pack(fill="both", expand=True, padx=s(8), pady=(0, s(4)))
        self.items = self.tree(split, (("name", "Name", 260, True), ("value", "Value", 120, False), ("unit", "Unit", 70, False), ("kind", "Kind", 80, False), ("identity", "Name rests on", 210, False), ("checked", "Value check", 200, False)), across=True, selectmode="browse")
        split.add(self.items.frame, weight=3)
        self.items.bind("<<TreeviewSelect>>", lambda e: self.show_item())
        self.detail = ttk.Notebook(split)
        split.add(self.detail, weight=2)
        self.grid_place = ttk.Frame(self.detail, style="Card.TFrame")
        self.detail.add(self.grid_place, text="Value")
        self.about = self.text(self.detail, height=8)
        self.detail.add(self.about.frame, text="Name and value check")
        self.record = self.text(self.detail, height=8)
        self.record.configure(font=("Consolas", 10))
        self.detail.add(self.record.frame, text="Complete record")

        self.notes = self.text(self.tabs)
        self.tabs.add(self.notes.frame, text="Warnings and limitations")
        self.welcome()

    def later(self, name, ms, do):
        """Once, after the last of several calls."""
        waiting = self.__dict__.setdefault("waiting", {})
        if name in waiting:
            self.root.after_cancel(waiting[name])
        waiting[name] = self.root.after(ms, lambda: (waiting.pop(name, None), do()))

    # --- the engine --------------------------------------------------------------------

    def tick(self):
        while not self.engine.answers.empty():
            done, value, error = self.engine.answers.get()
            done(value, error)
        dropped = self.drop.take()
        if dropped:
            self.root.after_idle(self.add_dropped, dropped)
        if self.running:
            self.show_progress()
        elif self.closing:
            self.closing()
        self.root.after(50, self.tick)

    def load(self, then=None):
        """Reads the settings and the registry, at the start and after a change of the folders."""
        def done(formats, error):
            if error:
                self.foot.configure(text="ADEF is not ready: %s" % self.reason(error), foreground=BAD)
                self.buttons()
                return
            self.formats = formats
            self.foot.configure(text="Ready   ·   %d adapters   ·   %d authorized folder%s   ·   %s" % (len(formats), len(self.engine.settings.input_dirs), "s" * (len(self.engine.settings.input_dirs) != 1), {
                "connected": "Claude Desktop is set up with ADEF", "other-settings": "Claude Desktop uses other ADEF settings", "not-set-up": "Claude Desktop is not set up with ADEF"}[claude_link.connection(self.config)]), foreground=MUTED)
            for iid, e in self.entries.items():
                if e.state in (OUTSIDE, UNSUPPORTED_STATE):
                    self.judge(e)
                    self.refresh(iid)
            self.buttons()
            if then:
                then()
        self.engine.call(lambda: self.engine.open(self.config), done)

    @staticmethod
    def reason(error):
        text = str(error) if isinstance(error, (Refusal, SettingsError)) or type(error).__name__ == "NotReady" else ""
        return text or type(error).__name__

    @property
    def extensions(self):
        return sorted({x.lower() for f in self.formats for x in f["fileExtensions"]})

    # --- files -------------------------------------------------------------------------

    def fill_places(self):
        menu = self.menu
        menu.delete(0, "end")
        if self.memory.last_folder:
            menu.add_command(label="Last folder", command=self.browse)
            menu.add_separator()
        for d in self.engine.settings.input_dirs if self.engine.settings else ():
            menu.add_command(label=d if len(d) < 90 else d[:30] + " … " + d[-55:], command=lambda d=d: self.browse(d))
        menu.add_separator()
        for d in windows.drives():
            menu.add_command(label="Drive " + d, command=lambda d=d: self.browse(d))

    def file_types(self):
        return [("All supported files", " ".join("*" + x for x in self.extensions)), *((f["adapter"], " ".join("*" + x for x in f["fileExtensions"])) for f in self.formats), ("All files", "*.*")]

    def browse(self, folder=None):
        if not self.formats:
            return
        start = folder or self.memory.last_folder or self.engine.settings.input_dirs[0]
        chosen = filedialog.askopenfilenames(parent=self.root, title="Choose calibration files", initialdir=start, filetypes=self.file_types())
        if chosen:
            self.memory.last_folder = os.path.dirname(os.path.normpath(chosen[0]))
            self.add(chosen)

    def add_dropped(self, paths):
        files = []
        for p in paths:
            if os.path.isdir(p):                                 # the supported files directly in it
                files += sorted(e.path for e in os.scandir(p) if e.is_file() and e.name.lower().endswith(tuple(self.extensions)))
            else:
                files.append(p)
        if files and self.formats:
            self.memory.last_folder = os.path.dirname(files[0])
            self.add(files)
        elif self.formats:
            messagebox.showinfo("ADEF", "There is no supported file directly in the dropped folder.", parent=self.root)

    def judge(self, e):
        """What can be said before the extraction: whether any adapter lists the extension, and whether the file may be read."""
        e.message = ""
        if not e.name.lower().endswith(tuple(self.extensions)):
            ending = os.path.splitext(e.name)[1].lower()
            e.state = UNSUPPORTED_STATE
            e.message = UNSUPPORTED.get(ending) or "No registered adapter reads %s files. See Supported formats." % (ending or "such")
            return
        try:
            access.authorized_input(e.path, self.engine.settings)
            e.state = WAITING
        except Refusal as r:
            e.state, e.message = (OUTSIDE, "This file is outside the authorized folders.") if r.status == "access-denied" else (REFUSED, str(r))

    def add(self, paths):
        if not self.running:
            self.batch = None                                    # the bar tells of the last run; now the list is another
        known = {os.path.normcase(e.path): iid for iid, e in self.entries.items()}
        added = []
        for p in map(os.path.normpath, paths):
            if os.path.normcase(p) in known:
                added.append(known[os.path.normcase(p)])
                continue
            e = Entry(p)
            self.judge(e)
            iid = self.files.insert("", "end")
            self.entries[iid] = e
            known[os.path.normcase(p)] = iid
            self.refresh(iid)
            added.append(iid)
        self.files.selection_set(added)
        self.files.see(added[-1])
        self.buttons()
        outside = [iid for iid in added if self.entries[iid].state == OUTSIDE]
        if outside:
            self.offer_import(outside)

    def refresh(self, iid):
        e = self.entries[iid]
        self.files.item(iid, values=(e.state, e.name, e.adapter or ("none" if e.state == UNSUPPORTED_STATE else "–")), tags=(e.state,))
        self.fit_files()

    def fit_files(self):
        for name, texts, most in (("state", [x.state for x in self.entries.values()], 160), ("format", [x.adapter for x in self.entries.values()], 260), ("name", [x.name for x in self.entries.values()], 700)):
            self.fit(self.files, name, texts, most)

    def remove(self, everything=False):
        if self.running:
            return
        for iid in list(self.entries) if everything else self.files.selection():
            self.files.delete(iid)
            del self.entries[iid]
        self.fit_files()
        self.batch = None
        self.show_selected()
        self.buttons()

    def buttons(self):
        ready = sum(e.state in (WAITING, CANCELLED) for e in self.entries.values())
        on = lambda b, yes: b.configure(state="normal" if yes else "disabled")
        on(self.extract_button, ready and not self.running and self.engine.adef)
        self.extract_button.configure(text="Extract %d files" % ready if ready > 1 else "Extract")
        on(self.cancel_button, self.running)
        on(self.browse_button, self.formats)
        on(self.places, self.formats)
        on(self.remove_button, self.entries and not self.running)
        on(self.clear_button, self.entries and not self.running)
        self.show_progress()

    def show_progress(self):
        """The bar and the words below it. Both are counted from the states of the files, so they can never tell more than was done."""
        b = self.batch
        if not b:
            counts = [(sum(e.state == state for e in self.entries.values()), state) for state in (WAITING, DONE, REFUSED, CANCELLED, UNSUPPORTED_STATE, OUTSIDE)]
            self.progress.configure(maximum=1, value=0)
            self.doing.configure(text="   ".join("%d %s" % (n, state.lower()) for n, state in counts if n) or "No files yet")
            return
        total = len(b.entries)
        self.progress.configure(maximum=total, value=b.ended)
        if self.running:
            entry, started = self.running
            first = "%s %s, %d s   ·   %d of %d files finished" % ("Cancelling" if b.cancelled else "Extracting", entry.name, time.monotonic() - started, b.ended, total)
        else:
            first = "%s: %d of %d files finished" % ("Cancelled" if b.cancelled else "Finished", b.ended, total)
        counts = [(b.count(DONE), "extracted"), (b.count(REFUSED), "failed"), (b.count(CANCELLED), "cancelled"), (b.count(WAITING), "pending")]
        self.doing.configure(text=first + "\n" + "   ".join("%d %s" % c for c in counts if c[0]))

    # --- files outside the authorized folders -------------------------------------------

    def offer_import(self, iids, approved=None, told=()):
        """Shows what would be copied where. Nothing is copied, no folder is authorized and no file that another one names is opened
        without the user's choice. `approved` holds, for each file, what the user agreed to; `told` what a dialog has shown."""
        paths, settings = [self.entries[i].path for i in iids], self.engine.settings
        approved = approved or [set() for _ in iids]

        def done(plans, error):
            if error:
                messagebox.showerror("ADEF", "The import could not be prepared: " + self.reason(error), parent=self.root)
            elif any(i not in self.entries for i in iids):
                return
            elif told and all(p.told() <= t for p, t in zip(plans, told)):
                self.run_imports(iids, plans)                    # the files that were agreed to name nothing new
            else:
                self.import_dialog(iids, plans, approved, told)
        self.engine.call(lambda: asyncio.to_thread(lambda: [folders.plan_import(p, settings, a) for p, a in zip(paths, approved)]), done)

    def import_dialog(self, iids, plans, approved, told=()):
        s, target = self.s, folders.import_folder(self.config)
        d, body = self.dialog("Files outside the authorized folders", 780, 540)
        ttk.Label(body, text="These files name more files" if told else "Import a copy into ADEF?", style="Title.TLabel").pack(anchor="w")
        ttk.Label(body, style="Card.TLabel", wraplength=s(730), justify="left", text=(
            "ADEF has opened the files that you agreed to, and they name others, marked NEW. Nothing has been copied yet." if told else
            "ADEF may only read files in folders that you authorized. It can copy the files listed here, and no others, into its own import folder. The originals stay where they are and are not changed. "
            "To see what belongs together, ADEF has opened only the file you chose, and that only if it is a .json list.")).pack(anchor="w", pady=(s(4), s(8)))
        row = ttk.Frame(body, style="Card.TFrame")
        row.pack(side="bottom", fill="x", pady=(s(12), 0))
        t = self.text(body, height=8)
        t.frame.pack(fill="both", expand=True)
        self.put(t, [])
        t.configure(state="normal")
        say = lambda text, *tags: t.insert("end", text, tags)
        ticks = [{} for _ in plans]
        for n, p in enumerate(plans):
            known = told[n] if told else p.told()
            new = lambda kind, f: "" if (kind, os.path.normcase(f)) in known else "NEW  "
            say(os.path.basename(p.source) + "\n", "head")
            say("in %s\n" % p.folder, "name")
            if len(p.files) > 1:
                say("with %s:\n" % ("the companion file that belongs to it" if len(p.files) == 2 else "the %d companion files that belong to it" % (len(p.files) - 1)), "name")
                for original, _ in p.files[1:]:
                    say("•  %s%s\n" % (new("file", original), original), "list")
            if p.outside:
                say("It also names files in other folders. ADEF has not looked for them. Tick a folder to copy the files listed below it as well; without them the extraction may be refused or less complete:\n", "caution")
                for folder in sorted({os.path.dirname(f) for f in p.outside}):
                    ticks[n][folder] = tick = tk.BooleanVar(d, False)
                    t.window_create("end", window=ttk.Checkbutton(t, variable=tick, style="Card.TCheckbutton", text="Also copy these files from"))
                    say(" %s\n" % folder)
                    for f in p.outside:
                        if os.path.dirname(f) == folder:
                            say("•  %s%s\n" % (new("not copied", f), os.path.basename(f)), "list")
            if p.by_full_path:
                say("Not copied, because the file names them by their full path and a copy would not be found. ADEF has not looked at them. If they are needed, authorize their folders under Folders:\n", "caution")
                for f in p.by_full_path:
                    say("•  %s%s\n" % (new("not copied", f), f), "list")
            for f, why in p.left_out:
                say("•  %s %s.\n" % (f, why), "list", "caution")
        say("\nCopied to\n", "name")
        say(str(target) + "\n")
        if not self.may_read(target):
            say("This folder is not authorized yet. Import copy also authorizes it, for ADEF and for Claude through ADEF.\n", "caution")
        t.configure(state="disabled")

        def do_import():
            agreed, seen = [], []
            for p, before, tick in zip(plans, approved, ticks):
                more = {f for f in p.outside if tick[os.path.dirname(f)].get()}
                agreed.append(before | {f for f, _ in p.files[1:]} | more)
                seen.append(p.told() | {("file", os.path.normcase(f)) for f in more})
            d.close()
            if any(p.unread for p in plans) or agreed != [before | {f for f, _ in p.files[1:]} for p, before in zip(plans, approved)]:
                self.offer_import(iids, agreed, seen)            # look at what was agreed to, and ask again if that names more
            else:
                self.run_imports(iids, plans)

        def authorize():
            wanted = sorted({p.folder for p in plans})
            if messagebox.askyesno("Authorize folders", "ADEF, and Claude through ADEF, may then read every file in\n\n%s\n\nand in the folders below. Authorize?" % "\n".join(wanted), parent=d, icon="warning", default="no"):
                d.close()
                self.change(lambda: [folders.change_folders(self.config, "inputDirs", add=f) for f in wanted])
        ttk.Button(row, text="Import copy", style="Main.TButton", command=do_import).pack(side="right")
        ttk.Button(row, text="Not now", command=d.close).pack(side="right", padx=s(8))
        ttk.Button(row, text="Authorize the folder instead…", command=authorize).pack(side="left")

    def may_read(self, folder):
        return any(access.within(access.real(folder), f) for f in self.engine.settings.input_dirs)

    def run_imports(self, iids, plans):
        """Copies exactly what the plans list. The user has seen each of these files in a dialog and agreed."""
        target, largest, authorized = folders.import_folder(self.config), self.engine.settings.limits["maxInputBytes"], self.may_read(folders.import_folder(self.config))

        def copy():
            if not authorized:                                   # the dialog said so
                target.mkdir(parents=True, exist_ok=True)
                folders.change_folders(self.config, "inputDirs", add=str(target))
            return [folders.run_import(p, target, largest) for p in plans]

        def done(copies, error):
            if error:
                messagebox.showerror("ADEF", "Nothing was imported: " + self.reason(error), parent=self.root)
                self.load()
                return
            for iid, copied in zip(iids, copies):
                if iid in self.entries:
                    self.entries[iid] = Entry(copied, OUTSIDE)
            self.load(then=self.show_selected)
        self.engine.call(lambda: asyncio.to_thread(copy), done)

    def change(self, do, then=None):
        try:
            do()
        except (SettingsError, OSError) as e:
            messagebox.showerror("ADEF", "The folders were not changed: " + self.reason(e), parent=self.root)
        self.load(then)

    # --- extraction ----------------------------------------------------------------------

    def extract(self):
        if self.running or not self.engine.adef:
            return
        self.queue = [iid for iid, e in self.entries.items() if e.state in (WAITING, CANCELLED)]
        if self.queue:
            self.batch = Batch([self.entries[iid] for iid in self.queue])
            for iid in self.queue:
                self.entries[iid].state, self.entries[iid].message = WAITING, ""
                self.refresh(iid)
            self.next()

    def next(self):
        if not self.queue:
            self.running = None
            self.buttons()
            self.show_selected()
            return
        iid = self.queue.pop(0)
        e = self.entries[iid]
        e.state, started = RUNNING, time.monotonic()
        self.running = (e, started)
        self.refresh(iid)
        self.files.see(iid)

        def done(extracted, error):
            e.seconds = time.monotonic() - started
            if self.batch.cancelled and not isinstance(error, asyncio.CancelledError):
                e.state, e.message, self.queue = CANCELLED, "You cancelled while this extraction was just ending, so its outcome is not used. Press Extract to do it again.", []
            elif error is None:
                e.state, e.extracted, e.adapter, e.message = DONE, extracted, extracted.summary["adapter"], ""
            elif isinstance(error, asyncio.CancelledError):
                e.state, e.message, self.queue = CANCELLED, "This extraction was cancelled before it ended, so there is no result. Press Extract to start it again.", []
            else:
                by = getattr(error, "source", "")
                e.state, e.message = REFUSED, self.reason(error) + (" (%s, refused by %s)" % (error.status, "the extraction" if by == "adef" else "the access rules") if by else "")
            self.refresh(iid)
            if iid in self.files.selection() or not self.shown:
                self.files.selection_set(iid)
            self.next()
        self.buttons()
        self.cancel_run = self.engine.call(lambda: self.engine.extract(e.path), done)

    def cancel(self):
        if self.running and self.cancel_run:
            self.queue, self.batch.cancelled = [], True
            self.cancel_run()

    # --- results ---------------------------------------------------------------------------

    def welcome(self):
        self.put(self.summary, [("Start\n", "head"), "1.  Drop files on the left, or choose them with Browse files.\n2.  Press Extract. ADEF finds the format by itself.\n3.  Read the result here, or press Analyze with Claude.\n\n",
                                ("ADEF never changes a calibration file and never writes to an ECU.\n", "name")])

    def selected(self):
        return [self.entries[i] for i in self.files.selection() if i in self.entries]

    def show_selected(self):
        chosen = self.selected()
        results = [e for e in chosen if e.extracted]
        self.claude_button.configure(state="normal" if results else "disabled", text="Compare with Claude" if len(results) > 1 else "Analyze with Claude")
        e = results[0] if results else chosen[0] if chosen else None
        for b in (self.where_button, self.save_button):
            b.configure(state="normal" if results else "disabled")
        if e is not None and e is self.shown and e.extracted is getattr(self, "shown_result", None) and e.extracted:
            return
        self.shown, self.shown_result, self.result = e, e.extracted if e else None, None
        self.listing += 1
        self.items.delete(*self.items.get_children())
        self.clear_item()
        self.found.configure(text="")
        self.put(self.notes, [])
        if e is None:
            self.title.configure(text="No result selected")
            self.subtitle.configure(text="")
            self.welcome()
        elif e.extracted:
            self.show_result(e)
        else:
            self.title.configure(text=e.name)
            self.subtitle.configure(text=e.path)
            tag = {REFUSED: "bad", CANCELLED: "caution", UNSUPPORTED_STATE: "caution", OUTSIDE: "caution"}.get(e.state, "head")
            self.put(self.summary, [(e.state + "\n", ("head", tag)), e.message or "Press Extract. ADEF detects the format while it extracts."])
            self.tabs.select(0)

    def show_result(self, e):
        r = e.extracted.summary
        self.title.configure(text=e.name)
        self.subtitle.configure(text="%s %s   ·   %d items   ·   %.1f s%s" % (r["adapter"], r["adapterVersion"], r["itemCount"], e.seconds, "   ·   same content as an earlier result" if e.extracted.already_kept else ""))
        row = lambda name, value, tag=None: [("%s:  " % name, "name"), (str(value) + "\n", tag) if tag else str(value) + "\n"]
        scope = r["verification"].get("scope")
        why = lambda facet, term: [(meaning(facet, term) + "\n", ("name", "deep"))] if meaning(facet, term) else []
        parts = [("Extraction\n", "head"), *row("Status", r["extractionStatus"]), *why("status", r["extractionStatus"]), *row("Method", r["extractionMethod"])]
        for level, c in sorted(r["coverage"].items()):
            of = "%d of %d (%.1f %%)" % (c["extracted"], c["expected"], 100 * c["extractedOfExpected"]) if c["extractedOfExpected"] is not None and c["expected"] is not None else "%d, no independent count to compare with" % c["extracted"]
            parts += row("Coverage, " + level, of + (", %d unknown" % c["unknown"] if c["unknown"] else ""))
        parts += [("Verification of the values\n", "head"), *row("Scope", scope, "caution" if scope == "none-supplied" else None), *why("scope", scope)]
        if r["verification"].get("note"):
            parts.append(r["verification"]["note"] + "\n")
        parts.append(("Coverage tells how complete the extraction is, not whether the values are right. An established name does not confirm a value.\n", "name"))
        for facet, title in (("identity_class", "What the names rest on"), ("value_verification", "Check of the values"), ("kind", "Kinds of items")):
            parts.append((title + "\n", "head"))
            if facet in r["notStatedByThisAdapter"]:
                parts.append(("This adapter does not state it.\n", "caution"))
            for name, n in r["itemCounts"].get(facet, {}).items():
                parts += [*row(name, n), *(why(facet, name) if facet != "kind" else ())]
        parts += [("Attention\n", "head"), ("%d warning(s) and %d limitation(s); see the tab Warnings and limitations.\n" % (len(r["warnings"]), len(r["limitations"])), "caution" if r["warnings"] or r["limitations"] else "good"),
                  ("Record\n", "head"), *row("Source", e.path), *row("Source identity (SHA-256)", r["sourceSha256"]), *row("Content hash (SHA-256)", r["contentHash"]), *row("Result", r["resultId"]), *row("Complete result file", e.extracted.file)]
        self.put(self.summary, parts)
        bullets = lambda texts: [("•  %s\n" % (w if isinstance(w, str) else json.dumps(w, ensure_ascii=False)), "list") for w in texts] or [("None stated.\n", "name")]
        self.put(self.notes, [("Warnings (%d)\n" % len(r["warnings"]), "head"), *bullets(r["warnings"]), ("Limitations of this result (%d)\n" % len(r["limitations"]), "head"), *bullets(r["limitations"]),
                              ("Limits of this format\n", "head"), *bullets(next((f["limitations"] for f in self.formats if f["adapter"] == r["adapter"]), []))])
        self.kinds.configure(values=["All kinds", *r["itemCounts"].get("kind", {})])
        self.kind.set("All kinds")

        def done(result, error):
            if self.shown is not e:
                return
            if error:
                self.found.configure(text=self.reason(error))
                return
            self.result = result
            every = [result.entry(n) for n in range(len(result.items))]
            for name, texts, most in (("name", [x.get("name") or x["id"] for x in every], 760), ("unit", [x.get("unit") or "" for x in every], 140), ("kind", [x.get("kind") or "" for x in every], 170),
                                      ("identity", [x.get("identity_class", "not stated") for x in every], 420), ("checked", [x.get("value_verification", "not stated") for x in every], 420)):
                self.fit(self.items, name, texts, most)
            self.items.xview_moveto(0)
            self.list_items()
        self.engine.call(lambda: self.engine.result(r["resultId"]), done)

    def list_items(self):
        if not self.result:
            return
        self.listing += 1
        mine, result = self.listing, self.result
        kind = self.kind.get()
        numbers = list(result.matches(self.words.get(), {} if kind == "All kinds" else {"kind": kind}))
        self.items.delete(*self.items.get_children())
        self.clear_item()

        def fill(start):
            if mine != self.listing:
                return
            for n in numbers[start:start + AT_ONCE]:
                e, item = result.entry(n), result.items[n]
                self.items.insert("", "end", iid=str(n), values=(e.get("name") or e["id"], short(item["value"]), e.get("unit", ""), e.get("kind", ""), e.get("identity_class", "not stated"), e.get("value_verification", "not stated")))
            shown = min(len(numbers), start + AT_ONCE)
            self.found.configure(text="%d of %d items%s" % (len(numbers), len(result.items), "" if shown == len(numbers) else ", listing %d" % shown))
            if shown < len(numbers):
                self.root.after(1, fill, shown)
        fill(0)

    def clear_item(self):
        for w in self.grid_place.winfo_children():
            w.destroy()
        self.put(self.record, [])
        self.put(self.about, [])

    def show_item(self):
        chosen = self.items.selection()
        if not chosen or not self.result:
            return
        self.clear_item()
        item = self.result.items[int(chosen[0])]
        entry, v = self.result.entry(int(chosen[0])), item["value"]
        name = entry.get("name")
        head = ttk.Label(self.grid_place, style="Head.TLabel", justify="left",
                         text="%s%s%s" % (name + "\n" if name and name != item["id"] else "", item["id"], "   [%s]" % item["unit"] if item["unit"] else ""))
        head.pack(fill="x", padx=self.s(8), pady=self.s(6))
        self.wrapped(head, head)
        parts = [("%s\n" % (name or item["id"]), "head"), ("Id:  ", "name"), item["id"] + "\n"]
        for facet in ("identity_class", "value_verification", "provenance"):
            term = entry.get(facet, "not stated")
            parts += [("%s:  " % TERMS["facets"][facet]["title"], "name"), term + "\n", (meaning(facet, term) + "\n" if meaning(facet, term) else "", ("name", "deep"))]
        self.put(self.about, [*parts, *([("Warnings of this item\n", "head"), *(("•  %s\n" % w, "list") for w in item["warnings"])] if item["warnings"] else [])])
        if isinstance(v, list) and v:
            two = all(isinstance(r, list) for r in v)
            rows = v if two else [[x] for x in v]
            wide = max(map(len, rows))
            x, x_unit = axis_values(item, "x", wide) if two else (None, None)
            y, y_unit = axis_values(item, "y", len(rows))
            if not two and y is None:
                y, y_unit = axis_values(item, "x", len(rows))
            if x or y:
                units = ["%s: %s" % (a, u) for a, u in (("rows", y_unit), ("columns", x_unit)) if u]
                head.configure(text=head["text"] + ("   " + ", ".join(units) if units else ""))
            columns = [("row", "", 80, False)] + [("c%d" % n, number(x[n]) if x else str(n + 1) if two else "Value", 74, False) for n in range(wide)]
            grid = self.tree(self.grid_place, columns, across=True, selectmode="browse")
            for n, r in enumerate(rows):
                grid.insert("", "end", values=[number(y[n]) if y else n + 1, *(short(c) for c in r)])
            grid.frame.pack(fill="both", expand=True)
            ttk.Label(self.grid_place, style="Muted.TLabel", text="Shown to six digits; Complete record has the full numbers." + ("" if x or y else " Rows and columns are counted from 1; this item has no axis values of its own.")).pack(anchor="w", padx=self.s(8))
        else:
            t = self.text(self.grid_place, height=4)
            self.put(t, [json.dumps(v, indent=1, ensure_ascii=False) if isinstance(v, dict) else "" if v is None else str(v)])
            t.frame.pack(fill="both", expand=True)
        self.put(self.record, [json.dumps(item, indent=1, ensure_ascii=False)])

    def show_file(self):
        if self.shown and self.shown.extracted:
            windows.show_in_folder(self.shown.extracted.file)

    def save_copy(self):
        if not (self.shown and self.shown.extracted):
            return
        to = filedialog.asksaveasfilename(parent=self.root, title="Save a copy as a new file", defaultextension=".json", initialfile=pathlib.Path(self.shown.name).stem + ".adef.json", filetypes=[("ADEF result", "*.json")])
        if to:
            settings = self.engine.settings
            try:
                files.export_copy(self.shown.extracted.file, os.path.normpath(to), [settings.results_dir, self.config.parent, *settings.reference_dirs])
            except (SettingsError, OSError) as e:
                messagebox.showerror("ADEF", "The copy was not saved: " + self.reason(e) + ".", parent=self.root)

    # --- Claude ------------------------------------------------------------------------------

    def analyze(self):
        s, results = self.s, [e.extracted.summary for e in self.selected() if e.extracted]
        if not results:
            return
        d, body = self.dialog("Analyze with Claude", 760, 610)
        ttk.Label(body, text="Compare with Claude" if len(results) > 1 else "Analyze with Claude", style="Title.TLabel").pack(anchor="w")
        ttk.Label(body, style="Card.TLabel", wraplength=s(710), justify="left", text="Claude Desktop opens with this question in a new chat. Claude reads the result through the ADEF server. Nothing is sent until you press Enter there.").pack(anchor="w", pady=(s(4), s(8)))
        state = claude_link.connection(self.config)
        if state != "connected":
            ttk.Label(body, style="Card.TLabel", foreground=CAUTION, wraplength=s(710), justify="left", text={
                "other-settings": "Claude Desktop uses ADEF with other settings than this window, so it may not find this result.",
                "not-set-up": "ADEF is not set up in Claude Desktop, so Claude cannot read this result yet. See adef_mcp/README.md."}[state]).pack(anchor="w", pady=(0, s(8)))
        line = ttk.Frame(body, style="Card.TFrame")
        line.pack(fill="x", pady=(0, s(8)))
        ttk.Label(line, text="Topic", style="Card.TLabel").pack(side="left", padx=(0, s(8)))
        topic = tk.StringVar(value=next(iter(claude_link.TOPICS)))
        box = ttk.Combobox(line, textvariable=topic, values=list(claude_link.TOPICS), state="readonly", width=32)
        box.pack(side="left")
        row = ttk.Frame(body, style="Card.TFrame")
        row.pack(side="bottom", fill="x", pady=(s(12), 0))
        ttk.Label(body, style="Muted.TLabel", wraplength=s(710), justify="left", text="The question names the result, not the file. What Claude reads from the result goes to Anthropic. You can edit the question.").pack(side="bottom", anchor="w", pady=(s(6), 0))
        t = self.text(body, height=12)
        t.frame.pack(fill="both", expand=True)

        def fill(*_):
            self.put(t, [claude_link.prompt(results, topic.get())])
            t.configure(state="normal", bg="#fafbfc")

        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(t.get("1.0", "end").strip())

        def go():
            copy()
            link = claude_link.link(t.get("1.0", "end").strip())
            try:
                os.startfile(link or claude_link.LINK)
            except OSError:
                messagebox.showinfo("ADEF", "Claude Desktop could not be opened. The question is on the clipboard: paste it into a chat that has the ADEF server.", parent=d)
                return
            d.close()
            if link is None:
                messagebox.showinfo("ADEF", "The question is too long for a link. It is on the clipboard: press Ctrl+V in the new chat.", parent=self.root)
        box.bind("<<ComboboxSelected>>", fill)
        fill()
        ttk.Button(row, text="Open in Claude", style="Main.TButton", command=go).pack(side="right")
        ttk.Button(row, text="Copy question", command=copy).pack(side="right", padx=s(8))
        ttk.Button(row, text="Close", command=d.close).pack(side="left")

    # --- other windows --------------------------------------------------------------------------

    def dialog(self, title, wide, high):
        if self.open_dialog and self.open_dialog.winfo_exists():
            self.open_dialog.close()
        d = tk.Toplevel(self.root, bg=PAPER)
        d.withdraw()
        d.title(title)
        d.transient(self.root)
        wide, high = self.s(wide), self.s(high)
        d.geometry("%dx%d+%d+%d" % (wide, high, self.root.winfo_rootx() + max(0, (self.root.winfo_width() - wide) // 2), self.root.winfo_rooty() + max(0, (self.root.winfo_height() - high) // 3)))
        d.close = lambda: (d.grab_release(), d.destroy())
        d.protocol("WM_DELETE_WINDOW", d.close)
        d.bind("<Escape>", lambda e: d.close())
        body = ttk.Frame(d, style="Card.TFrame")
        body.pack(fill="both", expand=True, padx=self.s(20), pady=self.s(16))
        d.deiconify()
        d.grab_set()
        d.focus_set()
        self.open_dialog, d.body = d, body
        return d, body

    def show_formats(self):
        d, body = self.dialog("Supported formats", 820, 600)
        ttk.Label(body, text="Supported formats", style="Title.TLabel").pack(anchor="w")
        ttk.Label(body, style="Muted.TLabel", text="%d adapters, as registered in this installation of ADEF" % len(self.formats)).pack(anchor="w", pady=(0, self.s(8)))
        t = self.text(body)
        t.frame.pack(fill="both", expand=True)
        parts = []
        for f in self.formats:
            parts += [("%s   %s\n" % (f["adapter"], "  ".join(f["fileExtensions"])), "head"), ("Version %s, %s\n" % (f["version"], f["extractionMethod"]), "name")] + [("•  %s\n" % x, "list") for x in f["limitations"]]
        missing = {x: note for x, note in UNSUPPORTED.items() if x not in self.extensions}
        if missing:
            parts.append(("\nNot supported\n", ("head", "caution")))
            parts += [("•  %s   %s\n" % (x, note), "list") for x, note in missing.items()]
        self.put(t, parts)

    def show_terms(self):
        d, body = self.dialog("What the terms mean", 820, 620)
        ttk.Label(body, text="What the terms mean", style="Title.TLabel").pack(anchor="w")
        ttk.Label(body, style="Muted.TLabel", text="ADEF shows the classes that the adapter gave. This window only explains them.").pack(anchor="w", pady=(0, self.s(8)))
        t = self.text(body)
        t.frame.pack(fill="both", expand=True)
        parts = []
        for f in TERMS["facets"].values():
            parts += [(f["title"] + "\n", "head"), (f["about"] + "\n", "name")] + [("•  %s:  %s\n" % x, "list") for x in f["terms"].items()]
        self.put(t, [*parts, ("Not stated\n", "head"), TERMS["not stated"] + "\n"])

    def show_folders(self):
        if self.running:
            messagebox.showinfo("ADEF", "Please wait until the extraction has ended.", parent=self.root)
            return
        s = self.s
        d, body = self.dialog("Folders", 780, 590)
        try:
            settings = access.load_settings(self.config)
        except SettingsError as e:
            ttk.Label(body, style="Card.TLabel", foreground=BAD, wraplength=s(720), text="The settings file cannot be used: %s.\n\n%s" % (e, self.config)).pack(anchor="w")
            return
        for name, title, note, listed in (
                ("inputDirs", "Authorized input folders", "ADEF, and Claude through ADEF, may read calibration files here and in all folders below.", settings.input_dirs),
                ("referenceDirs", "Private definition folders", "Only for definitions and reference files that an adapter needs. Files directly in the folder; never offered as a source.", settings.reference_dirs)):
            ttk.Label(body, text=title, style="Head.TLabel").pack(anchor="w")
            ttk.Label(body, text=note, style="Muted.TLabel").pack(anchor="w", pady=(0, s(4)))
            box = tk.Listbox(body, height=7 if name == "inputDirs" else 3, relief="flat", highlightthickness=1, highlightbackground=LINE, selectbackground="#cfe4ef", selectforeground=INK, activestyle="none")
            box.insert("end", *listed)
            box.pack(fill="both", expand=True)
            row = ttk.Frame(body, style="Card.TFrame")
            row.pack(fill="x", pady=(s(6), s(14)))

            def add(name=name):
                folder = filedialog.askdirectory(parent=d, title="Choose a folder to authorize", mustexist=True, initialdir=self.memory.last_folder or os.path.expanduser("~"))
                if folder:
                    d.close()
                    self.change(lambda: folders.change_folders(self.config, name, add=folder), self.show_folders)

            def remove(name=name, box=box):
                if box.curselection():
                    folder = box.get(box.curselection()[0])
                    d.close()
                    self.change(lambda: folders.change_folders(self.config, name, remove=folder), self.show_folders)
            ttk.Button(row, text="Add folder…", command=add).pack(side="left")
            ttk.Button(row, text="Remove", command=remove).pack(side="left", padx=s(8))
        ttk.Label(body, style="Muted.TLabel", wraplength=s(730), justify="left", text="Results are kept in %s. Removing a folder deletes nothing. Claude Desktop uses a change after it is started again; results that are already extracted it can read at once." % settings.results_dir).pack(anchor="w")

    def make_shortcut(self):
        try:
            windows.create_shortcut(__file__, self.config)
            messagebox.showinfo("ADEF", "The shortcut ADEF is on your desktop.", parent=self.root)
        except Exception as e:
            messagebox.showerror("ADEF", "The shortcut was not created: " + type(e).__name__, parent=self.root)

    def quit(self):
        if not self.running:
            self.leave()
            return
        d, body = self.dialog("Close ADEF?", 520, 190)
        title = ttk.Label(body, text="An extraction is running", style="Title.TLabel")
        title.pack(anchor="w")
        text = ttk.Label(body, style="Card.TLabel", wraplength=self.s(470), justify="left", text="Stop it and close ADEF? The file that is being extracted gives no result. Finished results are kept.")
        text.pack(anchor="w", pady=(self.s(4), 0))
        row = ttk.Frame(body, style="Card.TFrame")
        row.pack(side="bottom", fill="x")
        stop = ttk.Button(row, text="Stop and close", style="Main.TButton", command=self.leave)
        stop.pack(side="right")
        keep = ttk.Button(row, text="Keep ADEF open", command=d.close)
        keep.pack(side="right", padx=self.s(8))
        keep.focus_set()

        def ended():
            """The extraction came to its end while the question was open, so the question is another one."""
            self.closing = None
            if d.winfo_exists():
                title.configure(text="The extraction has ended")
                text.configure(text="It ended while this question was open. Close ADEF?")
                stop.configure(text="Close ADEF")
        self.closing = ended

    def leave(self):
        """Stops the worker process, waits until it is gone, and closes."""
        self.root.withdraw()
        self.engine.close()
        self.drop.close()
        self.root.destroy()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="ADEF as a Windows application.")
    ap.add_argument("--config", default=str(ROOT / "local" / "mcp" / "settings.json"), metavar="SETTINGS.json", help="the settings of the ADEF MCP server")
    ap.add_argument("--create-shortcut", action="store_true", help="only put a shortcut on the desktop")
    ap.add_argument("files", nargs="*", metavar="FILE", help="files to put into the list")
    a = ap.parse_args(argv)
    if a.create_shortcut:
        windows.create_shortcut(__file__, a.config)
        return 0
    windows.before_the_window()
    root = tk.Tk()
    app = App(root, a.config, [os.path.abspath(f) for f in a.files])

    def failed(kind, error, trace):
        """A defect of this program: kept beside the settings, on this computer only."""
        try:
            with open(app.config.with_name("gui-errors.log"), "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S\n") + "".join(traceback.format_exception(kind, error, trace)) + "\n")
        except OSError:
            pass
        messagebox.showerror("ADEF", "Something went wrong in this window (%s). Details are in gui-errors.log beside the settings." % kind.__name__, parent=root)
    root.report_callback_exception = failed
    root.mainloop()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:                                   # without a console nobody would see it
        windows.tell("ADEF could not start: %s: %s" % (type(error).__name__, error))
        sys.exit(1)
