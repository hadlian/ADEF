"""Extract a MoTeC M800-family calibration (.e35) into files a person can read.

    python -I tools/motec_m800_extract.py FILE.e35 --out DIR
        [--ecu-manager "C:/MoTeC/M800-v35"]

An .e35 file holds only numbers. The names, units, scales, table layouts and help
text are in MoTeC's ECU Manager program, so this tool reads them from the copy
installed on this computer (WinEMP.exe 3.5.4.2 and empv.hlp). Nothing from MoTeC is
stored in this repository. Both the calibration and the program are only read.

Writes to DIR:
    report.html       searchable view: settings, tables, sensor inputs, pins
    settings.csv      one row per setting, grouped by ECU Manager screen
    tables.csv        one row per used table cell, with its axis values
    inputs.csv        one row per sensor channel that has an input pin
    pins.csv          one row per output pin and digital/switch input
    logging.csv       one row per channel the ECU logs
    extraction.json   everything above, with stored values and file addresses
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import pathlib
import re
import struct
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from motec_m1_extract import write_csv  # noqa: E402

VERSION = "0.2.0"
E35_SIZE = 73728
FEATURE = "inferredFeatureStatus"        # the report template's "hide" filter
OFF = -32768, 32767

# Addresses in WinEMP.exe 3.5.4.2 (file offsets).
DELTA = 0x401600                         # virtual address - file offset, data section
DATA = range(0x2ECA00, 0x3EDA00)
TABLE_RECORDS = 0x325B64                 # 24 bytes per table or axis
SETUP_RECORDS = 0x32C2DC                 # 16 bytes per setting
FUNCTION_RECORDS = 0x32B3DC              # 12 bytes per pin-function setting
SCREENS, SCREEN_ROWS = 0x2FB100, 446     # 44 bytes per Adjust-menu entry
CHANNELS, CHANNEL_COUNT = 0x33265C, 439  # 36 bytes per channel
INPUT_PINS = 0x32E498
LOG_RATES = 0x325808
SENSOR_CALS, CUSTOM_CALS = 0x33146C, 0x331D54
AXIS_CODE = range(0x515B2, 0x62799)      # code that attaches axes to tables

# Addresses in the .e35 file.
CAL, PIN, FILTER, DEFAULT = 0x88F2, 0x8932, 0x8972, 0x89B4
WARN_HI, WARN_LO, DIAG_LO, DIAG_HI = 0x8A34, 0x8AB4, 0x8B34, 0x8BB4
AXIS_X_CHANNEL, AXIS_Y_CHANNEL = 0x8C34, 0x8F54
USER_NAMES, COMMENTS, USER_SHORT = 0x8002, 0x80F2, 0xD82E
FIRING_ORDER, LOG_RATE = 0x2CB9, 0x6FC7

# 4D main tables, one table per Z site: setting, its sign, table numbers of the levels,
# table number of the Z sites.
FOUR_D = (("SET_e4d", 1, range(3, 14), 14), ("SET_l4d", 1, range(245, 256), 262),
          ("SET_l4d", -1, range(256, 262), 263), ("SET_d4d", 1, range(274, 280), 280))
LEVELS = {n for f in FOUR_D for n in f[2]}
INTERNAL = 58, 59                        # battery voltage and ECU temperature: no input pin


class Refusal(Exception):
    """The input is not something this tool can read correctly."""


class Program:
    """ECU Manager's own definitions."""

    def __init__(self, folder):
        self.x = (folder / "WinEMP.exe").read_bytes()
        self.sha = hashlib.sha256(self.x).hexdigest()
        if self.sha != SUPPORTED_WINEMP:
            raise Refusal("WinEMP.exe is not the supported version (3.5.4.2); its tables would be misread")
        h, self.help = (folder / "empv.hlp").read_bytes(), {}
        for m in re.finditer(rb"IDHDR\0", h):
            i = m.start()
            n, t = struct.unpack_from("<II", h, i + 48)
            self.help[cstr(h, i + 16)] = (h[i + 56:i + 56 + n].decode("cp437").strip(" \0"),
                                          h[i + 56 + n:i + 56 + n + t].decode("cp437").strip("\0"))
        self.axes = self._axis_links()

    def u32(self, a):
        return struct.unpack_from("<I", self.x, a)[0]

    def at(self, va):
        a = va - DELTA
        return a if a in DATA else None

    def text(self, va):
        a = self.at(va)
        return None if a is None else cstr(self.x, a, "cp1252").replace("\u00f8", "\u00b0")

    def _axis_links(self):
        """{(table number, "x" or "y"): file address of the axis sites}.

        The program fills these pointers in with straight-line code, so this follows
        the few instructions used: load the file's base address, add, store.
        """
        x, i, reg, out = self.x, AXIS_CODE.start, {}, {}
        base = TABLE_RECORDS + DELTA
        imm = lambda a: struct.unpack_from("<I", x, a)[0]
        add = lambda r, v: reg.__setitem__(r, None if reg.get(r) is None else reg[r] + v)
        while i < AXIS_CODE.stop:
            b, n = x[i], x[i + 1]
            dst, src = (n >> 3) & 7, n & 7
            if b == 0x8B and n in (0x03, 0x0B, 0x13):
                reg[dst] = 0
                i += 2
            elif b == 0x8B and n >= 0xC0:
                reg[dst] = reg.get(src)
                i += 2
            elif b == 0x81 and 0xC0 <= n <= 0xC7:
                add(src, imm(i + 2))
                i += 6
            elif b == 0x83 and 0xC0 <= n <= 0xC7:
                add(src, x[i + 2])
                i += 3
            elif b == 0x05:
                add(0, imm(i + 1))
                i += 5
            elif b == 0xA3 or (b == 0x89 and n & 0xC7 == 0x05):
                r, a, size = (0, imm(i + 1), 5) if b == 0xA3 else (dst, imm(i + 2), 6)
                number, field = divmod(a - base, 24)
                if 0 <= number < 289 and field in (16, 20) and reg.get(r) is not None:
                    out[number, "x" if field == 16 else "y"] = reg[r]
                i += size
            elif 0xB8 <= b <= 0xBF:
                reg[b & 7] = None
                i += 5
            elif b == 0x8B and n & 0xC7 == 0x05:
                reg[dst] = None
                i += 6
            elif b == 0x33:
                reg[dst] = None
                i += 2
            elif b == 0xFF and n == 0x45:
                i += 3
            else:
                raise Refusal("unexpected code at %#x while reading the axis list" % i)
        return out

    def screen(self, va):
        """(title, first setting number, variants) of one setup screen."""
        a = self.at(va)
        title, first, _, variants, n = struct.unpack_from("<5I", self.x, a)
        v = self.at(variants)
        out = []
        for k in range(n):
            name, items, count = struct.unpack_from("<3I", self.x, v + 12 * k)
            p = self.at(items)
            out.append((self.text(name) if name else "",
                        [struct.unpack_from("<2I", self.x, p + 16 * j) for j in range(count)] if p else []))
        return self.text(title), first, out

    def label(self, name):
        """(label, unit, {value: meaning}, help) for a setting's internal name."""
        topic = "$" + name.split("$")[1] if "$" in name else name
        label, body = self.help.get(topic) or self.help.get("$" + topic) or (None, "")
        unit = re.search(r"Units?\s*:\s*(?:0\.01 )?(\S[^\n]*(?<! per)|[^\n]* per\n[^\n]+)", body)
        unit = re.sub(r"\s+", " ", unit.group(1)).strip() if unit else ""
        if unit.endswith((".", ":")):               # a remark, not a unit
            unit = ""
        options = {int(v): t.strip() for v, t in re.findall(r"^\s*(-?\d+)\s*[:=]\s*(\S[^\n]*)$", body, re.M)}
        label = re.sub(r"\s+", " ", label).strip() if label else name
        return label, unit, options, body.strip()

    def channel(self, i):
        """(name, short name, unit, decimals); decimals None = set by the sensor calibration."""
        a = CHANNELS + 36 * i
        unit = cstr(self.x, a - 16, "cp1252")[:6].replace("\u00f8", "\u00b0")
        d = struct.unpack_from("<b", self.x, a - 27)[0]
        return self.text(self.u32(a)), cstr(self.x, a - 10, "cp1252").strip(), unit, None if d < 0 else d

    def channel_scale(self, i):
        up, down = struct.unpack_from("<2H", self.x, CHANNELS + 36 * i - 24)
        return (up, down) if up and down else (1, 1)

    def sensor_cal(self, code):
        """(description, unit, decimals, custom table?)"""
        custom = code >= 128
        for k in range(120):
            a = (CUSTOM_CALS if custom else SENSOR_CALS) + 20 * k
            if struct.unpack_from("<i", self.x, a)[0] == (code - 256 if custom else code):
                return re.sub(r"\$\((.*?)\)", r"\1", self.text(self.u32(a + 16))), self.text(self.u32(a + 4)), self.u32(a + 8), custom
        return "calibration %d" % code, "", 0, True


SUPPORTED_WINEMP = "7200eb72adbce1909cb3630de3406abaddec1780f0fa8a6730caa6b149a2493a"


def cstr(b, a, enc="latin-1"):
    return b[a:b.index(b"\0", a)].decode(enc, "replace")


def fixed(v, decimals):
    return "%.*f" % (decimals, v / 10 ** decimals)


def stored(d, off, size, signed):
    return struct.unpack_from("<" + {(1, 0): "B", (1, 1): "b", (2, 0): "H", (2, 1): "h"}[size, int(signed)], d, off)[0]


def ascending(d, off, limit):
    """The used sites of an axis: they always increase; the rest is unused."""
    s = struct.unpack_from("<%dh" % limit, d, off)
    n = 1
    while n < limit and s[n] > s[n - 1]:
        n += 1
    return list(s[:n])


class Calibration:
    def __init__(self, path, program):
        self.d, self.p = path.read_bytes(), program
        # ECU Manager tells file versions apart by the extension alone (.e10 to .e35).
        if re.fullmatch(r"\.[ef]\d\d", path.suffix.lower()) and path.suffix.lower() != ".e35":
            raise Refusal("%s files are not version 3.5; convert the file with File > Convert Old Files in ECU "
                          "Manager, then extract the .e35 file it writes" % path.suffix)
        if len(self.d) != E35_SIZE or self.d[2:4] == b"\0\0":
            raise Refusal("not an M800-family .e35 calibration file")
        self.sha = hashlib.sha256(self.d).hexdigest()
        self.settings, self.by_name, self.tables = [], {}, []
        self.inputs, self.pins, self.warnings = [], [], []
        self._read_inputs()
        self._read_screens()
        self._read_tables()
        self.logging = self._read_logging()

    # ------------------------------------------------------------ settings

    def _setting(self, screen, name, off, rec, options_list, number):
        lo, hi, mult, decimals, size = rec
        raw = stored(self.d, off, size, lo < 0)
        label, unit, options, text = self.p.label(name)
        v, shown = raw * mult, None
        if options_list is not None and 0 <= raw < 64:
            v = struct.unpack_from("<h", self.p.x, options_list + 2 * raw)[0]
            shown = str(v)
        shown = shown or fixed(v, decimals)
        meaning = options.get(v, "") if decimals == 0 else ""
        in_range = options_list is not None or lo >= hi or lo * 1 <= raw <= hi
        row = {"screen": screen, "name": label, "value": shown, "unit": unit, "meaning": meaning,
               "stored": raw, "address": "0x%04X" % off, "item": name, "number": number,
               "status": "plausible" if in_range else "outside MoTeC's limits", "help": text}
        self.settings.append(row)
        self.by_name.setdefault(name.split("$")[-1], row)
        return v

    def _setup(self, screen, name, number):
        off, lo, hi, _, mult, dec, size, _, opts = struct.unpack_from("<HhhBBBBhI", self.p.x, SETUP_RECORDS + 16 * number)
        if size not in (1, 2):
            return None
        return self._setting(screen, name, off, (lo, hi, mult, dec, size), self.p.at(opts) if opts else None, number)

    def _read_screens(self):
        functions, x = {}, self.p.x
        rows = [struct.unpack_from("<11i", x, SCREENS + 44 * i) for i in range(SCREEN_ROWS)]
        for kind in (22, 21):                       # 22 = settings, 21 = settings of a pin's function
            done = set()
            for r in rows:
                if r[6] != kind or r[7] in done or self.p.at(r[7]) is None:
                    continue
                done.add(r[7])
                title, first, variants = self.p.screen(r[7])
                if kind == 22:
                    for name_va, item in variants[0][1]:
                        name = self.p.text(name_va)
                        self._setup(title, name, first + item)
                        if name in ("$AUX_FUNC", "$IN_FUNC"):
                            functions[title] = self.settings.pop()["stored"]   # shown on the pins page
                    continue
                f = functions.get(title)
                if f is None or not 0 <= f < len(variants):
                    self.warnings.append("%s: function %s is not in ECU Manager's list" % (title, f))
                    continue
                self._pin(title, first, f, variants[f])

    def _cylinder(self, title):
        """The cylinder an output fires when no auxiliary function is set on it (sequential engines)."""
        m = re.match(r"(Ignition|Injector) Out (\d+)$", title.strip())
        n = int(float(self._value("SET_cyls", 0)))
        if not m or int(m[2]) > n or m[1] == "Ignition" and int(float(self._value("SET_coil", 0))) != n:
            return None
        return "%s Cyl %d" % ("Ign" if m[1] == "Ignition" else "Fuel", self.d[FIRING_ORDER + int(m[2]) - 1])

    def _pin(self, title, first, f, variant):
        name, items = variant
        name = (self._cylinder(title) if f == 0 else None) or name
        digital = title.startswith(("Dig", "Sw"))
        limits = self.p.at(self.p.u32(FUNCTION_RECORDS + 12 * first + 8))
        details = []
        for name_va, item in items:
            key = self.p.text(name_va)
            if key in ("axNU", "axOFF", "inOFF_off", "axISL_nu"):
                continue
            off = struct.unpack_from("<H", self.p.x, FUNCTION_RECORDS + 12 * (first + item))[0]
            lo, hi, _, mult, dec, _ = struct.unpack_from("<hhBBBB", self.p.x, limits + 80 * f + 8 * item)
            self._setting("%s - %s" % (title.strip(), name), key, off, (lo, hi, mult, dec, 2), None, first + item)
            s = self.settings[-1]
            details.append("%s %s%s" % (s["name"], s["value"], " " + s["unit"] if s["unit"] else ""))
        self.pins.append({"pin": title.strip(), "kind": "Digital or switch input" if digital else "Output",
                          "function": name, "details": "; ".join(details), "number": f,
                          FEATURE: "off" if name == "Off" else "on"})

    # -------------------------------------------------------------- inputs

    def _user_name(self, i):
        if 34 <= i < 42:
            return (cstr(self.d, USER_NAMES + 30 * (i - 34)).strip(), cstr(self.d, USER_SHORT + 8 * (i - 34)).strip())
        return "", ""

    def channel(self, i):
        """(name, short name, unit, decimals) as this file uses the channel."""
        name, short, unit, dec = self.p.channel(i)
        own = self._user_name(i)
        name, short = own[0] or name, own[1] or short
        if dec is None:
            code = self.d[CAL + i] if i < 64 else 0
            _, unit, dec, _ = self.p.sensor_cal(code) if code else ("", unit, 0, 0)
        if i == 0:
            unit, dec = "", 0
        return name, short, unit or "", dec

    def _read_inputs(self):
        d, h = self.d, lambda base, i: struct.unpack_from("<h", self.d, base + 2 * i)[0]
        for i in range(1, 64):
            pin, code = d[PIN + i], d[CAL + i]
            if not pin and i not in INTERNAL:
                continue
            name, short, unit, dec = self.channel(i)
            cal, cal_unit, _, custom = self.p.sensor_cal(code)
            unit = unit or cal_unit
            lo, hi, wl, wh = h(DIAG_LO, i), h(DIAG_HI, i), h(WARN_LO, i), h(WARN_HI, i)
            from_pins = i in (1, 29, 30, 31)        # throttle sensors use their Hi/Lo settings
            none = (wl, wh) == (0, 0)
            warn = {"warnLo": "off" if none or wl == OFF[0] else fixed(wl, dec),
                    "warnHi": "off" if none or wh == OFF[1] else fixed(wh, dec)}
            if not pin:
                self.inputs.append({"channel": "%s (%s)" % (name, short), "pin": "none (internal)", "calibration": "Internal",
                                    "unit": unit, "default": "not used", "diagLo": "not used", "diagHi": "not used",
                                    "filter": "not used", **warn, "number": i, FEATURE: "on"})
                continue
            pin = self.p.text(self.p.u32(INPUT_PINS + 4 * (pin - 1)))
            counts = pin.startswith("Dig")          # digital inputs measure counts, not volts
            volts = lambda v: "not used" if from_pins else str(v) if counts or v in OFF else fixed(v, 3)
            self.inputs.append({
                "channel": "%s (%s)" % (name, short), "pin": pin,
                "calibration": ("" if not custom else "1-to-1: " if self._pass_through(i) else "Custom: ") + cal, "unit": unit,
                "default": fixed(h(DEFAULT, i), dec), "diagLo": volts(lo), "diagHi": volts(hi),
                "filter": d[FILTER + i], **warn, "number": i, FEATURE: "on"})
            if not from_pins:
                self._curve(i, name, unit, dec)

    def _pass_through(self, i):
        off = struct.unpack_from("<H", self.p.x, TABLE_RECORDS + 24 * (147 + i))[0]
        ends = struct.pack("<2h", -20000, 20000)
        return self.d[off:off + 4] == ends == self.d[self.p.axes[147 + i, "x"]:][:4]

    def _curve(self, i, name, unit, dec):
        r = struct.unpack_from("<HHH", self.p.x, TABLE_RECORDS + 24 * (147 + i))
        off, axis = r[0], self.p.axes[147 + i, "x"]
        sites = ascending(self.d, axis, r[1])
        raw = list(struct.unpack_from("<%dh" % len(sites), self.d, off))
        if raw == sites:                            # passed through unchanged
            return
        self.tables.append({"name": "Sensor calibration - " + name, "group": "sensor", "unit": unit, "status": "plausible",
                "shape": [len(sites), 1, 1], "number": 147 + i, "address": "0x%04X" % off, FEATURE: "on",
                "axes": {"x": {"sites": [fixed(v, 3) for v in sites], "unit": "Sensor V", "disabled": False,
                               "address": "0x%04X" % axis}},
                "cells": [[[fixed(v, dec) for v in raw]]], "stored": [[raw]]})

    # -------------------------------------------------------------- tables

    def _read_tables(self):
        x, n = self.p.x, int(float(self._value("SET_cyls", 12)))
        levels, hidden = self._levels()
        running = {p["pin"]: p["function"] for p in self.pins}
        aux = [("Auxiliary Out %d" % k) for k in range(1, 9)] + [("Ignition Out %d" % k) for k in range(1, 7)] + \
              [("Injector Out %d" % k) for k in range(1, 9)]
        seen, found = set(), []
        for i in range(SCREEN_ROWS):
            r = struct.unpack_from("<11i", x, SCREENS + 44 * i)
            t, p = self.p.at(r[4]), r[6]
            if t is None or p in seen or not 0 < p < 289:
                continue
            if p in hidden or p in LEVELS and p not in levels:
                continue
            title, unit = (self.p.text(self.p.u32(t)) or "").strip(), (self.p.text(self.p.u32(t + 4)) or "").strip(" ()")
            if "Z Sites" in title or p in (22, 21, 23, 26):
                continue
            seen.add(p)
            if p in levels:
                z, source = levels[p]
                title = ("" if title.startswith("4D") else "4D ") + title.replace("<unassigned>", z)
                found.append(self._table(p, title, unit, abs(n)))
                found[-1]["z"], found[-1]["zSource"] = z, source
                continue
            if 36 <= p <= 47 or 64 <= p <= 75:
                cyl = p - 35 if p <= 47 else p - 63
                if cyl > abs(n):
                    continue
                title = "%s Cyl %d Trim" % ("Fuel" if p <= 47 else "Ign", cyl)
            if p == 76 and n > 0:                   # rotary engines only; shares cylinder 12's cells
                continue
            if 119 <= p <= 140 and not str(running.get(aux[p - 119], "")).startswith("Aux Table"):
                continue                            # shares cylinder trim cells unless the pin uses it
            found.append(self._table(p, title, unit, abs(n)))
        self.tables = [t for t in found if t] + self.tables

    def _levels(self):
        """({table number: (Z site, what Z is)} in use, table numbers the program hides).

        4D tables share their cells with the ordinary main tables, so only one kind is real.
        """
        out, hidden = {}, set()
        on = {k: int(float(self._value(k, 0))) for k in ("SET_e4d", "SET_l4d", "SET_d4d")}
        for key, sign, numbers, z in FOUR_D:
            if on[key] * sign > 0:
                off, limit = struct.unpack_from("<HH", self.p.x, TABLE_RECORDS + 24 * z)
                body = self.p.help.get(key, ("", ""))[1]
                m = re.search(r"^\s*%d\s*:\s*(\S[^\n]*)" % abs(on[key]), body, re.M)
                source = re.sub(r"\s+", " ", m[1]).strip() if m else "method %d" % on[key]
                for number, site in zip(numbers, ascending(self.d, off, limit)):
                    out[number] = fixed(site, 1), source
        if on["SET_e4d"]:
            hidden.add(2)
        if on["SET_l4d"]:
            hidden |= {17, 273}
        else:
            hidden.add(17 if on["SET_d4d"] else 273)
        return out, hidden

    def _value(self, name, default):
        row = self.by_name.get(name)
        return row["value"] if row else default

    def _table(self, p, title, unit, cylinders):
        d = self.d
        off, cols, rows, lo, hi, _, mult, dec, size = struct.unpack_from("<HHHhhBBBB", self.p.x, TABLE_RECORDS + 24 * p)
        if size not in (1, 2) or not cols:
            return None
        axes, used = {}, {}
        for r, limit, base in (("x", cols, AXIS_X_CHANNEL), ("y", rows, AXIS_Y_CHANNEL)):
            a = self.p.axes.get((p, r))
            if a is None:
                limit = min(limit, cylinders) if limit == 12 else limit      # one cell per cylinder
                used[r] = limit
                if limit > 1:
                    axes[r] = {"sites": [str(k + 1) for k in range(limit)], "unit": "No.", "disabled": False}
                continue
            sites = ascending(d, a, limit)
            used[r] = len(sites)
            if len(sites) == 1:
                continue
            c = struct.unpack_from("<H", d, base + 2 * p)[0]
            name, short, u, places = self.channel(c) if c < CHANNEL_COUNT else ("channel %d" % c, "ch %d" % c, "", 0)
            up, down = self.p.channel_scale(c) if c < CHANNEL_COUNT else (1, 1)
            label = short if u and short.endswith(" " + u) else (short + " " + u).strip()
            axes[r] = {"sites": [fixed(v * up / down, places) for v in sites], "unit": label, "channel": name,
                       "disabled": False, "address": "0x%04X" % a}
        raw = [[stored(d, off + (y * cols + c) * size, size, lo < 0) for c in range(used["x"])] for y in range(used["y"])]
        zero = not any(any(r) for r in raw)
        return {"name": title, "group": "table", "unit": unit, "status": "plausible", "shape": [used["x"], used["y"], 1],
                "number": p, "address": "0x%04X" % off, "axes": axes, FEATURE: "off" if zero else "on",
                "cells": [[[fixed(v * mult, dec) for v in r] for r in raw]], "stored": [raw]}

    def _read_logging(self):
        out = []
        for i in range(CHANNEL_COUNT):
            code = self.d[LOG_RATE + i]
            if code:
                rate = struct.unpack_from("<h", self.p.x, LOG_RATES + 2 * code)[0] if code <= 8 else "code %d" % code
                name, short, unit, _ = self.channel(i)
                out.append({"channel": "%s (%s)" % (name, short), "rate": rate, "unit": unit, "number": i, FEATURE: "on"})
        return out

    def comments(self):
        return re.sub(r"\s*[\r\n\0]+\s*", " / ", self.d[COMMENTS:COMMENTS + 168].split(b"\0\0")[0].decode("latin-1")).strip(" /")


def write_outputs(out, cal, source):
    out.mkdir(parents=True, exist_ok=True)

    def rows(name, cols, data):
        write_csv(out / name, cols, ([r[c] for c in cols] for r in data))
    rows("settings.csv", ["screen", "name", "value", "unit", "meaning", "stored", "address", "status", "item"], cal.settings)
    rows("inputs.csv", ["channel", "pin", "calibration", "unit", "default", "diagLo", "diagHi", "filter", "warnLo",
                        "warnHi"], cal.inputs)
    rows("logging.csv", ["channel", "rate", "unit"], cal.logging)
    rows("pins.csv", ["pin", "kind", "function", "details"], cal.pins)

    def cells():
        for t in cal.tables:
            for y, row in enumerate(t["cells"][0]):
                for x, v in enumerate(row):
                    site = [t["axes"][r]["sites"][n] if r in t["axes"] else "" for r, n in (("x", x), ("y", y))]
                    unit = [t["axes"][r]["unit"] if r in t["axes"] else "" for r in "xy"]
                    yield [t["name"], x, y, site[0], unit[0], site[1], unit[1], v, t["unit"], t["stored"][0][y][x]]
    write_csv(out / "tables.csv", ["table", "xIndex", "yIndex", "x", "xUnit", "y", "yUnit", "value", "unit", "stored"], cells())
    facts = {"file": source.name, "sourceSha256": cal.sha, "comments": cal.comments(), "toolVersion": VERSION,
             "definitions": "ECU Manager 3.5.4.2", "definitionsSha256": cal.p.sha}
    doc = {"snapshot": facts, "warnings": cal.warnings, "settings": cal.settings, "tables": cal.tables,
           "inputs": cal.inputs, "pins": cal.pins, "logging": cal.logging}
    (out / "extraction.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    for t in cal.tables:
        t["note"] = ("Z is %s \u00b7 " % t["zSource"] if "z" in t else "") + "file address " + t["address"]
    page = dict(doc)
    page["tables"] = [{k: v for k, v in t.items() if k != "stored"} for t in cal.tables]
    page["settings"] = [{k: v for k, v in r.items() if k != "help"} for r in cal.settings]
    page["ui"] = {
        "facts": " \u00b7 ".join(["MoTeC M800 calibration", "names and units from ECU Manager 3.5.4.2",
                                  "file " + cal.sha[:16]] + cal.warnings),
        "note": cal.comments(), "hide": "Hide empty tables and unused pins",
        "tabs": {"settings": ["Settings", ["screen", "name", "value", "unit", "meaning", "status"],
                              ["Screen", "Setting", "Value", "Unit", "Meaning", "Check"]],
                 "tables": ["Tables"],
                 "inputs": ["Sensor inputs", ["channel", "pin", "calibration", "unit", "default", "diagLo", "diagHi",
                                              "filter", "warnLo", "warnHi"],
                            ["Channel", "Pin", "Calibration", "Unit", "Default", "Diag low V", "Diag high V", "Filter",
                             "Warn low", "Warn high"]],
                 "pins": ["Outputs and digital inputs", ["pin", "function", "details"],
                          ["Pin", "Function", "Its settings"]],
                 "logging": ["Logged channels", ["channel", "rate", "unit"], ["Channel", "Samples per second", "Unit"]]}}
    data = json.dumps(page, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    tpl = (pathlib.Path(__file__).resolve().parent / "motec_m1_report.html").read_text(encoding="utf-8")
    (out / "report.html").write_text(tpl.replace("@@TITLE@@", html.escape(source.name)).replace("@@DATA@@", data),
                                     encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Extract a MoTeC M800 .e35 calibration into readable files.")
    ap.add_argument("calibration")
    ap.add_argument("--out", required=True)
    ap.add_argument("--ecu-manager", default="C:/MoTeC/M800-v35", help="folder of the installed MoTeC ECU Manager")
    a = ap.parse_args(argv)
    source = pathlib.Path(a.calibration)
    try:
        cal = Calibration(source, Program(pathlib.Path(a.ecu_manager)))
    except Refusal as e:
        print("Not extracted: %s" % e, file=sys.stderr)
        return 2
    except OSError as e:
        print("Cannot read %s: %s" % (e.filename, e.strerror), file=sys.stderr)
        return 2
    out = pathlib.Path(a.out)
    write_outputs(out, cal, source)
    print("%s: %d settings, %d tables (%d with data), %d sensor inputs, %d pins in use, %d logged channels"
          % (source.name, len(cal.settings), len(cal.tables), sum(t[FEATURE] == "on" for t in cal.tables),
             sum(i["number"] not in INTERNAL for i in cal.inputs), sum(p[FEATURE] == "on" for p in cal.pins), len(cal.logging)))
    for w in cal.warnings:
        print("Warning: " + w)
    print("Report: %s" % (out / "report.html"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
