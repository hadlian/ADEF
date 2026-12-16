#!/usr/bin/env python3
"""Extract a MaxxECU .MaxxECU-save calibration into readable files.

    python tools/maxxecu_extract.py CALIBRATION.MaxxECU-save --out FOLDER

Writes report.html, settings.csv, tables.csv, inputs.csv, logging.csv and
extraction.json. The file is read with Garage's unmodified parser
(vendor/garage-snapshot/parsers/maxxecu_save.py).

The file holds names and values only. Units, limits and channel names are read
at run time from the definition files of the user's own MaxxECU MTune. Screen
names, labels and the meaning of option numbers are not in those files. They
come from an optional labels file recorded from MTune's own screens (--labels),
which stays on the user's computer. Without it the report shows MTune's
internal setting names and bare option numbers.

Nothing here writes a calibration or talks to an ECU.
"""
import argparse
import hashlib
import html
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "vendor" / "garage-snapshot")]
from motec_m1_extract import write_csv  # noqa: E402
from parsers import maxxecu_save as garage  # noqa: E402

VERSION = "0.2.0"
FEATURE = "inferredFeatureStatus"        # the report template's "hide" filter
LABELS = ROOT / "local" / "maxxecu-save" / "mtune-labels.json"
# MTune names a unit class, not a unit; these are its metric units.
CLASS_UNIT = {"temp": "\u00b0C", "tempRel": "\u00b0C", "abspressure": "kPa", "relpressure": "kPa", "speed": "km/h",
              "flow": "cc/min", "volumeL": "L", "distanceKM": "km", "distanceM": "m", "kmhper1000rpm": "km/h per 1000 rpm",
              "pressureramp": "kPa/s", "pulseperKM": "pulses/km", "fuelCons": "L/100km"}
PRIVATE = re.compile(r"\b(PIN|Password|Passcode|Serial|MAC)\b|SSID|Lock ?code", re.I)
# Two lists that belong together: a sensor or correction curve.
CURVES = ((" Input Voltage", " Output Temperature", "V", "\u00b0C"), (" Table Voltage", " Table Value", "V", ""),
          (" BaroPT", " TrimPT", "kPa", "%"), (" VBattPt", " BattcorrPt", "V", "%"), (" MAPPt", " CorrPt", "kPa", "%"),
          (" BattVPt", " TimePt", "Battery voltage V", "ms"), (" CLTpt", " RPMpt", "Coolant temp \u00b0C", "rpm"),
          (" RPMPt", " FreqPt", "RPM rpm", "cycles/s"), (" RPMPt", " TrigVoltagePt", "RPM rpm", "V"),
          (" RPMPt", " HomeVoltagePt", "RPM rpm", "V"))
# Channels the user names: definition name -> settings holding the name and the unit.
USER_NAMES = ((r"User AIN(\d+) ", "USERAIN %s Name", "USERAIN %s Unit"), (r"User CAN(\d+) ", "CANInVal %s TextName", "CANInVal %s TextUnit"),
              (r"Math(?: channel)? ?(\d+) ", "Math %s TextName", "Math %s TextUnit"),
              (r"Rate of change ?(\d+) ", "RateOfChange %s TextName", "RateOfChange %s TextUnit"),
              (r"CAN AIN(\d+) ", "CANAIN %s Name", "CANAIN %s Unit"))
# MTune saves these as whole numbers ("noscalesave"). The real value depends on
# the channel chosen in a partner setting: 1020 is 102.0 for a channel stored in tenths.
PARTNER = ((r"(.* )(?:Compare|Hysteresis)$", r"\1ID"), (r"(WarnSys CH\d+ )Level\d$", r"\1Index"),
           (r"(\w+Monitor \d )M(?:in|ax)RTVal$", r"\1RT Index"), (r"(Trim .* [XY] )axis$", r"\1dataitem"))
# Settings of an add-on module matter only when the calibration says it is fitted.
MODULES = ((r"PDM1 |CANMOD PDM1 ", "HaveCAN PDM1"), (r"TracMod |CANMOD Trac", "HaveCAN TracMod"),
           (r"CAN ECU Keypad \d |Keypad\d ", "HaveCAN Keypad1"), (r"CANAIN |CANTEMP ", "HaveCAN Input1"),
           (r"EThrottleModAIN ", "HaveCAN DBW1"))
# Hardware versions on which MTune itself shows no GEN2 inputs. Any other version keeps them in the short view.
GEN1_HARDWARE = ("13",)
TOPICS = ("Configuration", "Tuning", "Fuel", "Ignition", "Inputs", "Outputs", "Limits")      # shown first


class Refusal(Exception):
    """The input is not something this tool can read correctly."""


class MTune:
    """What the installed MTune states openly: units, limits, channels and its default calibration."""

    def __init__(self, folder):
        self.settings, self.channels, self.default, self.hashes = {}, {}, {}, {}
        for name in ("ecuSettingsDefinitions.xml", "pdmSettingsDefinitions.xml"):
            for e in self._xml(folder / name).iter("ECUSetting"):
                self.settings.setdefault(e.get("name"), e.attrib)
        for e in self._xml(folder / "ecuRealtimeDataDefinitions.xml").iter("ECURealtimeDataItem"):
            self.channels[int(e.get("index"))] = e.attrib
        root = ET.fromstring(garage.read_text(folder / "default.MaxxECU-save"))
        self.default = {e.get("name"): (e.text or "").strip() for e in root.iter("ECUSettingsItem")}
        self.help = {e.get("name"): (e.text or "").strip() for e in self._xml(folder / "helpDef.eng.xml").iter("HelpDef")}

    def _xml(self, path):
        data = path.read_bytes()
        self.hashes[path.name] = hashlib.sha256(data).hexdigest()
        return ET.fromstring(data)

    def setting(self, name):
        d = self.settings.get(name)
        return d or self.settings.get(re.sub(r"^PDM\d+ ", "PDM1 ", name)) or {}


def screen_key(name):
    """Sorts page 2 before page 10."""
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", name)]


def shown(setting):
    """One readable text: the chosen option first, then its number; or the value with its unit."""
    value, meaning = setting["value"].replace(",", ", "), setting["meaning"]
    if meaning and "; the file holds " not in meaning:
        return "%s (%s)" % (meaning, value)
    text = ("%s %s" % (value, setting["unit"])).strip()
    return "%s (%s)" % (text, meaning.split("; the file")[0]) if meaning else text


def number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


class Calibration:
    def __init__(self, path, mtune, labels):
        raw = path.read_bytes()
        self.sha, self.m, self.labels, self.warnings = hashlib.sha256(raw).hexdigest(), mtune, labels, []
        try:
            root = ET.fromstring(garage.decode(raw))
            self.parsed = garage.parse_root(root, path.name)
        except (ET.ParseError, ValueError, AttributeError, TypeError) as e:
            raise Refusal("not a MaxxECU calibration (%s)" % e)
        # The file's own text, so a value is shown exactly as MTune wrote it.
        self.text, repeated = {}, []
        for e in root.iter("ECUSettingsItem"):
            if e.get("name") in self.text:
                repeated.append(e.get("name"))
            self.text[e.get("name")] = (e.text or "").strip()
        self.hardware = (root.findtext(".//ECUHWVersion") or "").strip()
        if repeated:
            self.warnings.append("%d settings appear twice; the last one is shown" % len(repeated))
        self._read_settings()
        self._read_tables()
        self._read_channels()

    def channel(self, index):
        """(name, unit) of a channel number, with the name the tuner gave it."""
        c = self.m.channels.get(index)
        if c is None:
            return "channel %d" % index, ""
        name, unit = c["name"], c.get("unit") or CLASS_UNIT.get(c.get("unitClass"), "")
        for pattern, n, u in USER_NAMES:
            m = re.match(pattern, name)
            if m and "{x}" in name:
                own = self.text.get(n % m[1], "")
                name, unit = name.replace("{x}", "(%s)" % own if own else ""), self.text.get(u % m[1], "")
        return re.sub(r"[ ,]*\{[xy]\}", "", name).strip(), "" if "{" in unit else unit

    def _fitted(self, name):
        """False for a setting that cannot act: module not fitted, GEN2 hardware only, or an unused log slot."""
        slot = re.match(r"LoggingV2 (?:RateLimit )?CH(\d+)$", name)
        if slot and int(slot[1]) > (number(self.text.get("Logging CH Count")) or 0):
            return False
        if self.m.setting(name).get("gen") == "2" and self.hardware in GEN1_HARDWARE:
            return False
        return not any(re.match(p, name) and self.text.get(have) == "0" for p, have in MODULES)

    def _help(self, name):
        """The first sentence of MTune's own help; numbered copies share the text of the first."""
        text = self.m.help.get(name) or self.m.help.get(re.sub(r"\d+", "1", name, count=1)) or ""
        return re.split(r"(?<=[.!?])\s|\n", text.strip())[0]

    def _scale(self, index):
        """What one step of a channel is worth, or None when its resolution option is not known."""
        c = self.m.channels.get(index, {})
        link = c.get("scaleLink")
        code = self.text.get(link, "0") if link else "0"
        option = self.labels["settings"].get(link, {}).get("options", {}).get(code)
        if option:
            return number(option.split(" ")[0])
        return number(c.get("scale")) if code == "0" and "scaleLinkRTSetting" not in c else None

    def _raw_value(self, name, text):
        """(real value, unit, channel name) of a threshold saved as whole numbers."""
        for pattern, partner in PARTNER:
            if re.match(pattern, name):
                index = number(self.text.get(re.sub(pattern, partner, name)))
                if index is None:
                    break
                channel, unit = self.channel(int(index))
                scale = self._scale(int(index))
                if scale is None:
                    break
                return ",".join("%.*f" % (decimals(scale), number(v) * scale) for v in text.split(",")), unit, channel
        return None

    def _meaning(self, name, text, label):
        options = label.get("options") or {}
        if text in options:
            return options[text]
        if label.get("kind") == "channel" or re.search(r" ID$|^LoggingV2 CH\d+$", name):
            value = number(text)
            return self.channel(int(value))[0] if value is not None else ""
        return ""

    def _read_settings(self):
        self.settings = []
        for name, text in self.text.items():
            d, label = self.m.setting(name), self.labels["settings"].get(name) or self._table_part(name)
            value, status = number(text), "plausible"
            lo, hi = number(d.get("minValue")), number(d.get("maxValue"))
            option = bool(label.get("options")) or (number(d.get("scale", 1)) == 1 and (hi or 0) <= 255)
            if not d:
                status = "no definition in this MTune"
            elif value is not None and not option and lo is not None and hi is not None and not lo <= value <= hi:
                status = "0, below MTune's stated range %g to %g (usually unused)" % (lo, hi) if value == 0 \
                    else "outside MTune's stated range %g to %g" % (lo, hi)
            if PRIVATE.search(name) and text not in ("", "0"):
                text = "(hidden: private)"
            unit, note = label.get("unit") or CLASS_UNIT.get(d.get("unitClass"), ""), self._meaning(name, text, label)
            default = self.m.default.get(name)
            same = default is None or (default == text or value is not None and number(default) == value)
            if d.get("spec") == "noscalesave" and (value or "," in text) and any(re.match(q, name) for q, _ in PARTNER):
                real = self._raw_value(name, text)
                if real:
                    text, unit, note = real[0], real[1], "%s; the file holds %s" % (real[2], text)
                else:
                    status, note = "unscaled number", "the file holds this without its scale"
            self.settings.append({
                "screen": label.get("screen", ""), "group": label.get("group", ""), "name": label.get("label") or name,
                "value": re.sub(r"\s*\n\s*", " / ", text), "unit": unit, "meaning": note, "status": status, "setting": name,
                "help": self._help(name),
                "link": label.get("evidence", ""), FEATURE: "off" if same or text == "" or not self._fitted(name) else "on"})
        # log slots go after everything with a page: they have a tab of their own
        self.settings.sort(key=lambda r: (r["setting"].startswith("LoggingV2 ") and len(TOPICS) + .5 or TOPICS.index(r["screen"].split(" > ")[0]) if r["screen"].split(" > ")[0] in TOPICS
                                          else len(TOPICS) + (r["screen"] == ""), screen_key(r["screen"])))

    def _table_part(self, name):
        """An axis or data list of a table with a known MTune title is named after that table."""
        tables = self.labels["tables"]
        part = re.match(r"(.* )(X|Y|Z) (axis|size|dataitem)$|(.* )(data|InterpolateMode)$", name)
        if part:
            stem, what = part[1] or part[4], part[5] or "%s axis" % part[2]
            what = {"InterpolateMode": "interpolation"}.get(what, what) + {"size": " size", "dataitem": " channel"}.get(part[3], "")
            label = tables.get(stem + "data")
        else:
            label = tables.get(name)
            what = "values"
            for x, y, _, _ in CURVES:
                if not label and name.endswith(x):
                    label, what = tables.get(name[:-len(x)] + y), "axis"
        if not label:
            return {}
        return {"screen": label["screen"], "label": "%s: %s" % (label["title"], what), "evidence": "part of a named table"}

    def _axis(self, values, name, unit):
        return {"sites": [garage_text(v) for v in values], "unit": ("%s %s" % (name, unit)).strip(),
                "channel": name, "disabled": len(values) < 2}

    def _read_tables(self):
        self.tables = []
        for t in self.parsed["tables"]:
            label = self.labels["tables"].get(t["name"], {})
            axes = {}
            for a, axis in t["axes"].items():
                if a != "Z" or axis["count"] > 1:
                    axes[a.lower()] = self._axis(axis["values"], *self.channel(axis["source"]))
            plain = re.sub(r"( Table)? data$", "", t["name"])
            title, page = label.get("title", ""), label.get("screen", "").split(" > ")[-1]
            if title and not set(re.findall(r"\w{4,}", title.lower())) & set(re.findall(r"\w{4,}", page.lower())):
                title = page + ": " + title
            entry = {"name": title or plain, "setting": t["name"], "unit": label.get("unit", ""),
                     "screen": label.get("screen", ""), "axes": axes, "cells": [], "shape": [t["x_size"], t["y_size"]],
                     "status": "plausible", FEATURE: "on" if self._fitted(t["name"]) and any(v for r in t["rows"] for v in r) else "off",
                     "note": " \u00b7 ".join(x for x in (label.get("screen", ""), "MTune name " + t["name"]) if x)}
            if not t["shape_ok"] or any(a["count"] != len(a["values"]) for a in t["axes"].values()):
                entry["status"] = "size in the file does not match its data"
                self.warnings.append("table %s is not readable" % t["name"])
            elif t["axes"].get("Z", {}).get("count", 1) > 1:
                entry["status"] = "three-axis table, not supported"
                self.warnings.append("table %s has three axes and is not shown" % t["name"])
            else:
                digits = decimals(self.m.setting(t["name"]).get("scale"))
                entry["cells"] = [[[garage_text(v, digits) for v in r] for r in t["rows"]]]
            self.tables.append(entry)
        known = {t["setting"] for t in self.tables}
        for name in self.text:                   # trims learned by the ECU are saved as plain settings, not as tables
            if re.match(r"Trim .* Table data$", name) and name not in known:
                stem, label, axes = name[:-len("data")], self.labels["tables"].get(name, {}), {}
                rows = [[number(v) for v in r.split(",")] for r in self.text[name].split("\n") if r.strip()]
                for a in "XY":
                    axis = stem + a + " axis"
                    channel = self.channel(int(number(self.text.get(stem + a + " dataitem")) or 0))
                    real = self._raw_value(axis, self.text.get(axis, ""))
                    axes[a.lower()] = {"sites": (real[0] if real else self.text.get(axis, "")).split(","),
                                       "unit": " ".join(channel).strip(), "channel": channel[0], "disabled": False}
                entry = {"name": label.get("title") or stem.strip(), "setting": name, "unit": label.get("unit", ""),
                         "screen": label.get("screen", ""), "axes": axes, "cells": [],
                         "shape": [len(axes["x"]["sites"]), len(axes["y"]["sites"])], "status": "plausible",
                         "note": " \u00b7 ".join(q for q in (label.get("screen", ""), "MTune name " + name) if q),
                         FEATURE: "on" if any(v for r in rows for v in r) else "off"}
                if len(rows) == entry["shape"][1] and all(len(r) == entry["shape"][0] for r in rows) and None not in sum(rows, []):
                    digits = decimals(self.m.setting(name).get("scale"))
                    entry["cells"] = [[[garage_text(v, digits) for v in r] for r in rows]]
                else:
                    entry["status"] = "size in the file does not match its data"
                    self.warnings.append("table %s is not readable" % name)
                self.tables.append(entry)
        for name in self.text:
            for x, y, xu, yu in CURVES:
                if not name.endswith(x) or name[:-len(x)] + y not in self.text:
                    continue
                stem = name[:-len(x)]
                a, b = self.text[name].split(","), self.text[stem + y].split(",")
                if len(a) == len(b) > 1:
                    own, label = self.text.get(stem + " Name", ""), self.labels["tables"].get(stem + y, {})
                    self.tables.append({
                        "name": label.get("title") or stem + (" (%s)" % own if own else "") + " curve",
                        "setting": stem + y, "screen": label.get("screen", ""),
                        "unit": yu or self.text.get(stem + " Unit", ""),
                        "axes": {"x": {"sites": a, "unit": xu, "channel": x.strip(), "disabled": False}}, "cells": [[b]],
                        "shape": [len(a), 1], "status": "plausible", "note": " \u00b7 ".join(
                            q for q in (label.get("screen", ""), "MTune lists %s and %s" % (name, stem + y)) if q),
                        FEATURE: "on" if self._fitted(stem + " ") and any(number(v) for v in b) else "off"})
        self.tables.sort(key=lambda t: (not re.match(r"(VE|Lambda|IgnAdv) Table \d data$", t["setting"]),
                                        not t["screen"].startswith("Tuning")))
        names = [t["name"] for t in self.tables]
        for t in self.tables:                    # names must differ: the report finds a table by name
            if names.count(t["name"]) > 1:
                t["name"] += " [%s]" % re.sub(r"( Table)? data$", "", t["setting"])

    def _read_channels(self):
        self.logging, self.inputs = [], []
        count = int(number(self.text.get("Logging CH Count")) or 0)
        for k in range(1, count + 1):
            source = number(self.text.get("LoggingV2 CH%d" % k))
            if source is not None:
                name, unit = self.channel(int(source))
                every = number(self.text.get("LoggingV2 RateLimit CH%d" % k))      # milliseconds; 0 is no limit
                self.logging.append({"slot": str(k), "channel": name, "unit": unit, "number": str(int(source)),
                                     "rate": "" if every is None else "limit to %g Hz" % (1000 / every) if every else "full"})
        value = self.text.get
        option = lambda s: self.labels["settings"].get(s, {}).get("options", {}).get(value(s, ""), value(s, ""))
        for k in range(1, 100):
            p = "USERAIN %d " % k
            if p + "Class" in self.text:
                volts = value(p + "Table Voltage", "").split(",")
                data = value(p + "Table Value", "").split(",")
                self.inputs.append({"input": "User analog %d" % k, "name": value(p + "Name", ""), "unit": value(p + "Unit", ""),
                                    "type": option(p + "Class"), "detail": "%s V to %s V = %s to %s" % (volts[0], volts[-1], data[0], data[-1]),
                                    FEATURE: "on" if value(p + "Class") not in ("0", "") else "off"})
        for k in range(1, 100):
            p = "CANInVal %d " % k
            if p + "Enable" in self.text:
                ident = int(number(value(p + "MsgID")) or 0)
                self.inputs.append({"input": "CAN input %d" % k, "name": value(p + "TextName", ""), "unit": value(p + "TextUnit", ""),
                                    "type": option(p + "ValueType"),
                                    "detail": "message 0x%X, byte %s, x %s / %s + %s" % (ident, value(p + "ByteOffset"), value(p + "ValMult"),
                                                                                         value(p + "ValDiv"), value(p + "ValOffset")),
                                    FEATURE: "on" if value(p + "Enable") not in ("0", "") else "off"})


def garage_text(v, digits=0):
    """A number as MTune writes it, with at least the decimals its step size calls for."""
    text = repr(v) if isinstance(v, float) else str(v)
    have = len(text.split(".")[1]) if "." in text else 0
    return "%.*f" % (digits, v) if have < digits and "e" not in text else text


def decimals(scale):
    return len(("%.6f" % (number(scale) or 1)).rstrip("0").split(".")[1])


def write_outputs(out, cal, source):
    out.mkdir(parents=True, exist_ok=True)
    rows = lambda file, cols, items: write_csv(out / file, cols, ([r[c] for c in cols] for r in items))
    cols = ["screen", "group", "name", "value", "unit", "meaning", "status", "setting", "help"]
    rows("settings.csv", cols, cal.settings)
    rows("inputs.csv", ["input", "name", "type", "detail", "unit"], cal.inputs)
    rows("logging.csv", ["slot", "channel", "unit", "number", "rate"], cal.logging)

    def cells():
        for t in cal.tables:
            for y, row in enumerate(t["cells"][0] if t["cells"] else []):
                for x, v in enumerate(row):
                    site = [t["axes"][r]["sites"][n] if r in t["axes"] else "" for r, n in (("x", x), ("y", y))]
                    unit = [t["axes"][r]["unit"] if r in t["axes"] else "" for r in "xy"]
                    yield [t["name"], x, y, site[0], unit[0], site[1], unit[1], v, t["unit"], t["setting"]]
    write_csv(out / "tables.csv", ["table", "xIndex", "yIndex", "x", "xUnit", "y", "yUnit", "value", "unit", "setting"], cells())
    p = cal.parsed
    facts = {"file": source.name, "sourceSha256": cal.sha, "firmware": p["firmware"], "savedBy": "MTune " + p["software"],
             "hardware": p["hw_type"], "edited": p["edit_time"], "toolVersion": VERSION, "definitionsSha256": cal.m.hashes,
             "labels": cal.labels.get("mtune", "none")}
    notes = cal.text.get("Tune Notes", "") or cal.text.get("Tune notes", "")
    doc = {"snapshot": facts, "warnings": cal.warnings, "settings": cal.settings, "tables": cal.tables,
           "inputs": cal.inputs, "logging": cal.logging}
    (out / "extraction.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    page = dict(doc)
    page["settings"] = [dict(x, shown=shown(x)) for x in cal.settings]
    page["ui"] = {
        "facts": " \u00b7 ".join(["MaxxECU %s calibration" % p["hw_type"], "firmware " + p["firmware"], "saved " + p["edit_time"],
                                  "file " + cal.sha[:16]] + cal.warnings),
        "note": notes, "hide": "Hide empty tables, unused inputs, modules not fitted, and settings MTune's default file has no different value for",
        "tabs": {"settings": ["Settings", ["screen", "group", "name", "shown", "help", "status", "setting"],
                              ["MTune page", "Section", "Setting", "Value", "What it does (MTune help)", "Check", "MTune name"]],
                 "tables": ["Tables"],
                 "inputs": ["Analog and CAN inputs", ["input", "name", "type", "detail", "unit"],
                            ["Input", "Name", "Type", "Details", "Unit"]],
                 "logging": ["Logged channels", ["slot", "channel", "unit", "rate"], ["Slot", "Channel", "Unit", "Log rate"]]}}
    data = json.dumps(page, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    tpl = (ROOT / "tools" / "motec_m1_report.html").read_text(encoding="utf-8")
    (out / "report.html").write_text(tpl.replace("@@TITLE@@", html.escape(source.name)).replace("@@DATA@@", data),
                                     encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Extract a MaxxECU calibration into readable files.")
    ap.add_argument("calibration")
    ap.add_argument("--out", required=True)
    ap.add_argument("--mtune", default="D:/Program Files (x86)/MaxxECU MTune", help="folder of the installed MaxxECU MTune")
    ap.add_argument("--labels", default=str(LABELS), help="screen labels recorded from MTune (optional)")
    a = ap.parse_args(argv)
    source, labels = pathlib.Path(a.calibration), {"settings": {}, "tables": {}}
    try:
        if pathlib.Path(a.labels).is_file():
            labels = json.loads(pathlib.Path(a.labels).read_text(encoding="utf-8"))
        cal = Calibration(source, MTune(pathlib.Path(a.mtune)), labels)
    except Refusal as e:
        print("Not extracted: %s" % e, file=sys.stderr)
        return 2
    except OSError as e:
        print("Cannot read %s: %s" % (e.filename, e.strerror), file=sys.stderr)
        return 2
    out = pathlib.Path(a.out)
    write_outputs(out, cal, source)
    print("%s: %d settings (%d with MTune page and label), %d tables and curves (%d with data), %d logged channels"
          % (source.name, len(cal.settings), sum(bool(s["screen"]) for s in cal.settings), len(cal.tables),
             sum(t[FEATURE] == "on" for t in cal.tables), len(cal.logging)))
    for w in cal.warnings:
        print("Warning: " + w)
    print("Report: %s" % (out / "report.html"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
