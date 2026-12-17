#!/usr/bin/env python3
"""Extract GM E92 calibrations from a full flash .bin into readable files.

    python tools/gm_e92_extract.py FLASH.bin --out FOLDER

Writes report.html, calibrations.csv, tables.csv, axes.csv and extraction.json, plus
trouble-codes.csv and coverage.csv when the supplied files support them.

The table addresses and scaling come from a definitions file made by reverse
engineering one operating system (--definitions). An optional reference file
(--reference) holds tables copied out of HP Tuners VCM Editor for one or
more calibrations, with the corrections they support. The two kinds of support are
reported separately: "firmware" is how sure the reverse engineering is,
"hpTuners" is the result of comparing every value and axis site. Where HP Tuners
shows other axis sites than the firmware uses, the output holds those of the
firmware and names the others. Both files are private and stay under local/.

VINs are removed from everything written. Nothing here writes a calibration or
talks to an ECU.
"""
import argparse
import collections
import csv
import hashlib
import html
import itertools
import json
import pathlib
import re
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCAL = ROOT / "local" / "gm-e92"
VERSION = "0.5.0"
GAP, FULL = 0x3FFFF0, 0x400000           # a raw readout leaves out 16 empty bytes below 0x040000
SEGMENTS = ((2, "System", 0x040000, 0x043000), (3, "Diagnostics", 0x043000, 0x048000), (4, "Fuel system", 0x048000, 0x04A000),
            (5, "Engine operation", 0x04A000, 0x060000), (6, "Engine calibration", 0x060000, 0x0C0000))
TYPES = {"uint8": "B", "int8": "b", "uint16": "H", "int16": "h", "uint32": "I", "int32": "i", "float32": "f"}
HEADERS = {"none": "", "u16_len": "H", "u16_nx_ny": "HH", "u8_nx_ny_shift": "BBB", "stacked_u16_len_per_row": "H"}
VIN = re.compile(r"(?<![A-Z0-9])(?=[A-Z]*\d)[A-HJ-NPR-Z0-9]{17}(?![A-Z0-9])")
UNITS = {"degC": "°C", "deg": "°", "deg BTDC": "° BTDC", "RPM": "rpm", "Nm": "N·m", "EQ Ratio": "EQ ratio",
         "bool": "", "multiplier": "", "enum_bitfield": "", "choice": "", "label": ""}
# HP Tuners display unit -> (factor, offset) to the unit used here.
TO_OURS = {"°F": (1 / 1.8, -32 / 1.8), "lb·ft": (1.3558179483, 0), "lb/h": (453.59237 / 3600, 0), "g": (1000, 0),
           "mph": (1.609344, 0), "lb·ft/s": (1.3558179483, 0), "gal": (3.785411784, 0), "mi⁻¹": (1 / 1.609344, 0)}
CONFIRMED, CORRECTED = "confirmed", "confirmed after correction"
AGREES, DIFFERS, ABSENT = "agrees, not proven", "different from HP Tuners", "firmware only, not found in HP Tuners"
SHARED = "confirmed, same data as another setting"
IDENTICAL, UNREAD = "identical to confirmed stock data", "confirmed on the stock file, not compared here"
UNPROVEN = "not proven, not compared here"
BY_CODE, BY_CODE_UNREAD = "agrees, identified by firmware code", "identified by firmware code, not compared here"
# where the sites of an axis come from; the definitions file may name another basis
READ, SHOWN, EVEN, FIXED = "read from the file", "as shown in HP Tuners", "even grid, inferred", "fixed labels"
MODES = ("No Error Reported", "MIL on First Error", "MIL on Second Error", "No MIL Light")


class Refusal(Exception):
    pass


class Flash:
    def __init__(self, data):
        if len(data) not in (GAP, FULL):
            raise Refusal("this is not a full E92 flash file (%d bytes; expected %d or %d)" % (len(data), GAP, FULL))
        self.data, self.sha = data, hashlib.sha256(data).hexdigest()
        self.os = str(self.read(0x0C0105, "I")[0])
        self.segments = []
        for ident, name, start, end in SEGMENTS:
            words = self.read(start, "%dH" % ((end - start) // 2))
            self.segments.append({"segment": str(ident), "name": name, "start": "0x%06X" % start, "end": "0x%06X" % (end - 1),
                                  "partNumber": str(self.read(start + 5, "I")[0]),
                                  "checksum": "valid" if sum(words) & 0xFFFF == 0 else "not valid"})

    def offset(self, address):
        return address - 0x10 if len(self.data) == GAP and address >= 0x10000 else address

    def read(self, address, fmt):
        at = self.offset(address)
        return struct.unpack(">" + fmt, self.data[at:at + struct.calcsize(">" + fmt)])


def number(v):
    return "%.7g" % v if isinstance(v, float) else str(v)


def tidy(v):
    """Drops float noise without losing small values such as coefficients."""
    return round(v, 6) if not v or abs(v) >= 0.01 else float("%.7g" % v)


def trouble_code(word):
    """SAE J2012: two bits for the letter, two for the first digit, then three hexadecimal digits."""
    return "%s%d%03X" % ("PCBU"[word >> 14], word >> 12 & 3, word & 0xFFF)


def by_flag(flash, d):
    """Some names and units depend on a flag stored in the same file."""
    if "by_flag" in d:
        d = {**d, **d["by_flag"]["when"][str(flash.read(int(d["by_flag"]["cpu_address"], 16), "B")[0])]}
    return d


def axis(flash, d):
    d = by_flag(flash, d)
    out = {"name": d["name"], "unit": UNITS.get(d["units"], d["units"]), "source": d.get("source", "firmware")}
    out["basis"] = d.get("basis") or (READ if d["kind"] in ("memory", "dtc_code_table_u16") else SHOWN if out["source"] == "HP Tuners" else
                                      EVEN if d["kind"] == "uniform" else FIXED)
    if d["kind"] == "uniform":
        step = (d["max"] - d["min"]) / (d["length"] - 1)
        out["values"] = [round(d["min"] + i * step, 6) for i in range(d["length"])]
    elif d["kind"] == "explicit_labels":
        out["values"] = d["labels"]
    elif d["kind"] == "dtc_code_table_u16":
        out.update(address=d["cpu_address"], values=[trouble_code(w) for w in flash.read(int(d["cpu_address"], 16), "%dH" % d["length"])])
    else:
        at = int(d["cpu_address"], 16)
        if d.get("header_bytes") and flash.read(at, "H")[0] != d["length"]:
            raise Refusal("axis at %s does not have %d sites" % (d["cpu_address"], d["length"]))
        raw = flash.read(at + d.get("header_bytes", 0), "%d%s" % (d["length"], TYPES[d["data_type"]]))
        out.update(address=d["cpu_address"], values=[tidy(v * d.get("scale", 1) + d.get("offset", 0)) for v in raw])
    return out


def merged(d, fix):
    """The definition with the reference file's corrections put in."""
    d = dict(d, axes=dict(d.get("axes") or {}))
    d.update({k: fix[k] for k in ("name", "category", "units", "dimensions", "scaling_formula", "cpu_address", "scale", "offset", "data_type",
                                     "by_flag") if k in fix})
    for role, new in (fix.get("axes") or {}).items():
        if new:
            d["axes"][role] = new
    for role in "xy":
        if role + "name" in fix:
            d["axes"][role] = dict(d["axes"][role], name=fix[role + "name"])
    return d


def extract(flash, d):
    d = by_flag(flash, d)
    dims, at = d["dimensions"], int(d["cpu_address"], 16)
    nz, ny, nx = ([1, 1, 1] + dims)[-3:]
    head, row = HEADERS[d.get("header_format", "none")], "%d%s" % (nx, TYPES[d["data_type"]])
    if d.get("row_stride_bytes"):                                  # every row has its own length in front of it
        raw = []
        for y in range(ny):
            n, *values = flash.read(at + y * d["row_stride_bytes"], head + row)
            if n != nx:
                raise Refusal("%s: row %d holds %d values, the definition says %d" % (d["id"], y, n, nx))
            raw += values
        at += struct.calcsize(">" + head)
    elif head:
        got = flash.read(at, head)
        if list(got[:len(dims)]) != dims[::-1]:
            raise Refusal("%s: the file says size %s, the definition %s" % (d["id"], got, dims))
        at += struct.calcsize(">" + head)
    if not d.get("row_stride_bytes"):
        raw = flash.read(at, "%d%s" % (nz * ny * nx, TYPES[d["data_type"]]))
    values = [tidy(v * d["scale"] + d.get("offset", 0)) for v in raw]
    axes = {r: axis(flash, a) for r, a in d["axes"].items()}
    size = dict(x=nx, y=ny, z=nz)
    axes = {r: a for r, a in axes.items() if len(a["values"]) == size[r]}       # an axis that does not fit the table is left out
    fold = lambda v: [[list(v[(z * ny + y) * nx:(z * ny + y + 1) * nx]) for y in range(ny)] for z in range(nz)]
    return {"id": d["id"], "name": d["name"], "category": d["category"].replace("_", " "),
            "unit": UNITS.get(d["units"], d["units"]), "address": d["cpu_address"], "dataAddress": "0x%06X" % at,
            "fileOffset": "0x%06X" % flash.offset(at), "definedIn": d.get("defined_in", ""), "storedType": d["data_type"], "scaling": d["scaling_formula"],
            "size": " x ".join(map(str, dims)) or "1", "axes": axes,
            "stored": fold(raw), "values": fold(values), "firmware": d["confidence"],
            "firmwareEvidence": d["evidence"], "firmwareLimits": d.get("limitations", "")}


def parse(text):
    """One table as VCM Editor copies it: unit, x sites, x unit / y site, values / y unit."""
    if not isinstance(text, str):
        return text
    rows = [r.split("\t") for r in text.strip("\r\n").split("\r\n")]
    unit, top = rows[0][0], rows[0][1:]
    x_unit = top.pop() if len(top) > len(rows[1]) - 1 else ""
    y_unit = rows.pop()[0] if len(rows[-1]) == 1 else ""
    return {"unit": unit, "x": top, "xUnit": x_unit, "yUnit": y_unit, "y": [r[0] for r in rows[1:]],
            "cells": [[float(v) if v else None for v in r[1:]] for r in rows[1:]]}      # empty: not shown by HP Tuners


def same(ours, theirs, unit, slack=0):
    factor, plus = TO_OURS.get(unit, (1, 0))
    theirs = float(theirs) * factor + plus
    return abs(ours - theirs) <= max(2e-6 * abs(theirs), 2e-5 if plus or abs(theirs) >= 0.01 else 1e-9, slack)


def as_row(table, ours):
    """HP Tuners shows some curves as one column; here every curve is one row."""
    cells = table["cells"]
    if len(ours) == 1 and len(cells) == len(ours[0]) and len(cells[0]) == 1:
        return dict(table, cells=[[r[0] for r in cells]], x=table["y"], xUnit="", y=[], yUnit="")
    return table


def as_shown(item, fix):
    """The item laid out as in HP Tuners, where that is not how the firmware reads it. The stored order of the values is the same."""
    show = fix.get("display")
    if not show:
        return item
    values = item["values"]
    if "size" in show:
        (_, nx), flat = show["size"], [v for r in values[0] for v in r]
        values = [[flat[n:n + nx] for n in range(0, len(flat), nx)]]
    return dict(item, values=values, axes={**item["axes"], **show["axes"]})


def compare(item, table, z=0, slack=0, value_slack=0):
    """What differs between one extracted layer and one HP Tuners table."""
    ours, axes, found = item["values"][z], item["axes"], []
    table = as_row(table, ours)
    cells = table["cells"]
    if [len(ours), len(ours[0])] != [len(cells), len(cells[0])]:
        return ["size %d x %d, HP Tuners %d x %d" % (len(ours), len(ours[0]), len(cells), len(cells[0]))]
    bad = sum(b is not None and not same(a, b, table["unit"], value_slack) for r, s in zip(ours, cells) for a, b in zip(r, s))
    if bad:
        found.append("%d of %d values differ" % (bad, len(ours) * len(ours[0])))
    for role, sites, unit in (("x", table["x"], table["xUnit"]), ("y", table["y"], table["yUnit"])):
        if role not in axes:
            continue
        mine = axes[role]["values"]
        if isinstance(mine[0], str):
            bad = [a for a, b in zip(mine, sites) if a != (b if isinstance(b, str) else number(b)) and b != "??"]
        else:
            bad = len(mine) != len(sites) or [a for a, b in zip(mine, sites) if not same(a, b, unit, slack)]
        if bad:
            found.append("%s axis differs" % role)
    return found


def digest(item):
    """Identifies the stored values and the axes, to recognise unchanged data in another file."""
    return hashlib.sha256(json.dumps([item["stored"], [a["values"] for a in item["axes"].values()]]).encode()).hexdigest()


def chosen(table, fix):
    """The rows of an HP Tuners table that this item holds; by default all of them."""
    if "rows" not in fix:
        return table
    return dict(table, y=[table["y"][n] for n in fix["rows"]], cells=[table["cells"][n] for n in fix["rows"]])


def against_hpt(item, supplied, fix, ref, seen):
    """Compare with what HP Tuners showed for this very file ("seen": its tables and single values)."""
    ids = fix["hpt"] if isinstance(fix["hpt"], list) else [fix["hpt"]] if fix["hpt"] else []
    names = [fix.get("hpt_name") or ref["tables"][i]["name"] for i in ids]
    item.update(hptId=", ".join(ids), hptName="; ".join(names), correction=fix.get("correction", ""), limit=fix.get("limit", ""),
                history=fix.get("history", ""), compared="", suppliedResult="", suppliedName=supplied["name"] if supplied else "")
    for r, a in fix.get("display", {}).get("axes", {}).items():
        item["axes"][r]["hpTunersAxis"] = "%s, %s to %s %s" % (a["name"], a["values"][0], a["values"][-1], a["unit"])
    if not ids or "status" in fix:
        item["hpTuners"] = {"agrees": AGREES, "differs": DIFFERS}.get(fix.get("status"), ABSENT)
        return
    good = {"shared": SHARED, "weak": AGREES, "firmware": BY_CODE}.get(fix.get("identity")) or (CORRECTED if fix.get("correction") else CONFIRMED)
    if "hpt_value" in fix and item["id"] in seen["values"]:
        shown, (factor, plus) = seen["values"][item["id"]], TO_OURS.get(fix.get("hpt_unit"), (1, 0))
        off = abs((item["values"][0][0][0] - plus) / factor - shown)
        item["hpTuners"] = good if off <= fix["tolerance"] else DIFFERS
        item["compared"] = "HP Tuners shows %s%s" % (fix.get("hpt_text", {}).get(str(shown)) or number(shown),
                                                        " " + fix["hpt_unit"] if "hpt_unit" in fix else "")
    elif "codes" in item and "codes" in seen:
        ours = {c["code"]: [c["serviceEngineSoon"], c["mode"]] for c in item["codes"]}
        bad = sum(ours.get(k) != v for k, v in seen["codes"].items()) + len(ours.keys() - seen["codes"].keys())
        item["hpTuners"] = DIFFERS if bad else good
        item["compared"] = "%d of %d codes differ" % (bad, len(ours)) if bad else "all %d codes, error modes and lamp settings agree" % len(ours)
    elif "hpt_value" not in fix and all(i in seen["tables"] for i in ids):
        tables = [chosen(parse(seen["tables"][i]["text"]), fix) for i in ids]
        laid = as_shown(item, fix)
        problems = sorted({p for z, t in enumerate(tables) for p in compare(laid, t, z, fix.get("axis_tolerance", 0), fix.get("value_tolerance", 0))})
        first = as_row(tables[0], laid["values"][0])
        for r, a in item["axes"].items():                        # keep the sites HP Tuners shows wherever they are not exactly those of the firmware
            sites, unit = first.get(r) or [], first.get(r + "Unit", "")
            factor, plus = TO_OURS.get(unit, (1, 0))
            if sites and not isinstance(a["values"][0], str) and "rows" not in fix and \
                    (len(sites) != len(a["values"]) or not all(same(v, t, unit) for v, t in zip(a["values"], sites))):
                a["hpTunersSites"] = [round(tidy(float(t) * factor + plus), 9) + 0.0 for t in sites]
        if len(item["values"]) != len(tables):
            problems.append("not every layer compared")
        n = sum(v is not None for t in tables for r in t["cells"] for v in r)
        taken = [r for r, a in item["axes"].items() if a["source"] == "HP Tuners"]
        need = [r for r, k in zip("xyz", item["size"].split(" x ")[::-1]) if int(k) > 1]
        axes = "" if item["size"] == "1" else " and the axes" if not set(need) - item["axes"].keys() else \
            " (%s axis unknown)" % ", ".join(r for r in need if r not in item["axes"])
        axes = " (%s axis sites as shown in HP Tuners)" % " and ".join(sorted(taken)) if taken and axes == " and the axes" else axes
        item["hpTuners"] = DIFFERS if problems else good
        if fix.get("display") and not problems:
            axes = ", HP Tuners shows other axes than the firmware uses"
        item["compared"] = "; ".join(problems) or ("all %d values agree%s" if fix.get("display") else "all %d values%s agree") % (n, axes) \
            if n > 1 else "the value agrees"
        if supplied:
            found = sorted({p for z, t in enumerate(tables[:len(supplied["values"])]) for p in compare(supplied, t, z, fix.get("axis_tolerance", 0))})
            item["suppliedResult"] = "; ".join(found) or "agreed"
    else:
        same_data = ref.get("digests", {}).get(item["id"], {}).get(digest(item))
        item["hpTuners"] = IDENTICAL if same_data else UNREAD
        item["compared"] = "stored data is identical to the %s, where it was compared" % same_data if same_data else \
            "the definition was compared on other calibrations; this file holds other values"
        if good in (AGREES, BY_CODE):                                                  # the values prove it in no file, so not here either
            item["hpTuners"] = UNPROVEN if good == AGREES else BY_CODE_UNREAD
            item["compared"] = "the definition agrees with HP Tuners on other files, but " + \
                ("is not proven" if good == AGREES else "the values alone do not identify it")


def run(flash, defs, ref):
    if flash.os != str(defs["target_os"]):
        raise Refusal("this file holds operating system %s; the definitions are for %s" % (flash.os, defs["target_os"]))
    items = []
    seen = (ref["files"].get(flash.sha) or {"tables": {}, "values": {}}) if ref else {}
    for d in defs["parameters"] + (ref["extra"] if ref else []):
        fix = ref["parameters"].get(d["id"], {"hpt": None}) if ref else {}
        item = extract(flash, merged(d, fix))
        if "display" in fix:                                       # axes HP Tuners shows in place of those the firmware uses
            fix = dict(fix, display=dict(fix["display"], axes={r: axis(flash, a) for r, a in fix["display"]["axes"].items()}))
        if "dtc_code_table_u16" in (a.get("kind") for a in d["axes"].values()):
            about = (ref or {}).get("code_names", {})
            item["codes"] = [{"code": c, "description": about.get(c, ""), "mode": MODES[b & 3], "serviceEngineSoon": bool(b >> 2 & 1), "stored": b}
                             for c, b in zip(item["axes"]["x"]["values"], item["stored"][0][0])]
        item["identifiedBy"] = fix.get("support", "")
        if ref:
            new = d in ref["extra"] or d.get("defined_in") in ("Round 3", "Round 4", "Round 5")
            against_hpt(item, None if new else extract(flash, d), fix, ref, seen)
            item["firstName"] = ref["round1"].get(d["id"], "")
            item["definedIn"] = item["definedIn"] or ("Round 1" if d["id"] in ref["round1"] else "Round 2")
        else:
            item.update(dict.fromkeys(("hptId", "hptName", "correction", "limit", "history", "compared", "suppliedResult", "suppliedName",
                                       "firstName"), ""), hpTuners="not compared")
        flat = [v for p in item["values"] for r in p for v in r]
        item["shown"] = number(flat[0]) if len(flat) == 1 else number(min(flat)) if min(flat) == max(flat) else \
            "%s to %s" % (number(min(flat)), number(max(flat)))
        item["inferredFeatureStatus"] = "on" if any(flat) else "off"     # the report template's "hide" filter
        items.append(item)
    return items


def private(v):
    if isinstance(v, str):
        return VIN.sub("[VIN removed]", v)
    if isinstance(v, dict):
        return {k: private(x) for k, x in v.items()}
    return [private(x) for x in v] if isinstance(v, (list, tuple)) else v


def write_csv(path, head, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)


def cells(items):
    for t in items:
        for z, layer in enumerate(t["values"]):
            for y, x in itertools.product(range(len(layer)), range(len(layer[0]))):
                site = [v for role, n in (("x", x), ("y", y), ("z", z))
                        for v in ((t["axes"][role]["values"][n], t["axes"][role]["unit"]) if role in t["axes"] else ("", ""))]
                yield [t["id"], t["name"], x, y, z, *site, t["stored"][z][y][x], layer[y][x], t["unit"]]


def write_outputs(out, flash, items, defs, ref):
    out.mkdir(parents=True, exist_ok=True)
    items = private(items)
    cols = ["id", "name", "category", "shown", "unit", "size", "address", "dataAddress", "fileOffset", "storedType", "scaling", "firmware",
            "hpTuners", "identifiedBy", "hptId", "hptName", "compared", "correction", "limit", "definedIn", "firstName", "suppliedName", "suppliedResult", "history", "firmwareEvidence",
            "firmwareLimits"]
    write_csv(out / "calibrations.csv", cols, ([i[c] for c in cols] for i in items))
    write_csv(out / "tables.csv", ["id", "name", "xIndex", "yIndex", "zIndex", "x", "xUnit", "y", "yUnit", "z", "zUnit",
                                   "stored", "value", "unit"], cells(items))
    write_csv(out / "axes.csv", ["id", "name", "axis", "axisName", "unit", "sites", "basis", "address", "first", "last", "values",
                                 "hpTunersAxis", "hpTunersSitesWhereDifferent"],
              ([i["id"], i["name"], r, a["name"], a["unit"], len(a["values"]), a["basis"], a.get("address", ""), a["values"][0], a["values"][-1],
                " ".join(map(str, a["values"])), a.get("hpTunersAxis", ""), " ".join(map(str, a.get("hpTunersSites", [])))]
               for i in items for r, a in i["axes"].items()))
    codes = [c for i in items for c in i.get("codes", [])]
    coverage = [dict(c, extractedAs=c["extractedAs"] or "not extracted") for c in (ref or {}).get("coverage", [])]
    if codes:
        write_csv(out / "trouble-codes.csv", list(codes[0]), (c.values() for c in codes))
    if coverage:
        write_csv(out / "coverage.csv", list(coverage[0]), (c.values() for c in coverage))
    bad = [s["name"] for s in flash.segments if s["checksum"] != "valid"]
    warnings = ["checksum not valid: " + ", ".join(bad)] if bad else []
    facts = {"sourceSha256": flash.sha, "operatingSystem": flash.os, "ecu": defs["ecm_family"], "toolVersion": VERSION,
             "calibration": ref["files"].get(flash.sha, {}).get("calibration", "") if ref else "",
             "hpTunersSource": ref["source"] if ref else "none"}
    doc = {"snapshot": facts, "warnings": warnings, "segments": flash.segments, "calibrations": items, "coverage": coverage}
    (out / "extraction.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    tables = []
    for i in items:
        if i["size"] == "1" or "codes" in i:
            continue
        axes = {r: {"sites": [number(v) for v in a["values"]], "unit": " ".join(filter(None, [a["name"], a["unit"]])),
                    "channel": a["name"]} for r, a in i["axes"].items()}
        note = ["stored at " + i["address"], "firmware confidence: " + i["firmware"]]
        note += ["HP Tuners %s %s" % (i["hptId"], i["hptName"])] if i["hptId"] else []
        note += ["%s axis: %s%s" % (r, a["basis"], " (HP Tuners shows %s)" % a["hpTunersAxis"].strip() if "hpTunersAxis" in a else "")
                 for r, a in i["axes"].items()]
        note += [s for s in (i["compared"], i["correction"], i["limit"]) if s]
        tables.append({"name": i["name"], "unit": i["unit"], "axes": axes, "status": i["hpTuners"], "note": " · ".join(note),
                       "cells": [[[number(v) for v in r] for r in p] for p in i["values"]], "setting": i["id"],
                       "shape": ([int(n) for n in i["size"].split(" x ")][::-1] + [1, 1])[:3],
                       "inferredFeatureStatus": i["inferredFeatureStatus"]})
    count = collections.Counter(i["hpTuners"] for i in items)
    brief = [{k: v for k, v in i.items() if k not in ("values", "stored", "axes", "codes")} for i in items]
    page = {"snapshot": facts, "calibrations": brief, "tables": tables, "codes": [dict(c, lamp="yes" if c["serviceEngineSoon"] else "no") for c in codes],
            "coverage": coverage, "corrections": [i for i in brief if i["correction"] or i["history"]], "segments": flash.segments}
    page["ui"] = {
        "facts": " · ".join(filter(None, ["GM E92", facts["calibration"], "operating system " + flash.os, "file " + flash.sha[:16],
                                               "calibration checksums valid" if not bad else warnings[0]])),
        "note": "Firmware confidence says how well reverse engineering supports an item. HP Tuners result is a separate, cell by cell "
                "comparison with VCM Editor: " + ", ".join("%d %s" % (n, k) for k, n in count.most_common()) + ". The firmware evidence for each item is in calibrations.csv."
                if ref else "Not compared with HP Tuners.",
        "hide": "Hide items that hold only zeros",
        "tabs": {"calibrations": ["Calibrations", ["name", "shown", "unit", "size", "hpTuners", "hptId", "hptName", "identifiedBy", "firmware", "address",
                                                   "storedType", "scaling", "limit"],
                                  ["Calibration", "Value or range", "Unit", "Size", "HP Tuners result", "HP Tuners ID", "HP Tuners name",
                                   "Identified by", "Firmware confidence", "Address", "Stored as", "Scaling", "What is open"]],
                 "tables": ["Tables"],
                 "codes": ["Trouble codes", ["code", "description", "mode", "lamp"], ["Code", "HP Tuners description", "Error mode", "Service engine soon"]],
                 "coverage": ["HP Tuners coverage", ["id", "name", "category", "size", "unit", "extractedAs", "state", "tuned"],
                              ["HP Tuners ID", "HP Tuners name", "Category", "Size", "Unit", "Extracted as", "State", "Changed in tuned files"]],
                 "corrections": ["Corrections", ["name", "definedIn", "firstName", "suppliedName", "correction", "history", "suppliedResult",
                                                 "compared"],
                                 ["Calibration", "First defined in", "Round 1 name", "Round 2 name", "Corrected here",
                                  "Already corrected in Round 2", "Round 2 as supplied against HP Tuners", "Result now"]],
                 "segments": ["File segments", ["segment", "name", "start", "end", "partNumber", "checksum"],
                              ["Segment", "Contents", "Start", "End", "Part number", "Checksum"]]}}
    page["ui"]["tabs"] = {k: v for k, v in page["ui"]["tabs"].items() if page[k]}
    data = json.dumps(page, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    tpl = (ROOT / "tools" / "motec_m1_report.html").read_text(encoding="utf-8")
    title = "GM E92 calibration" + (", " + facts["calibration"] if facts["calibration"] else "")
    (out / "report.html").write_text(tpl.replace("@@TITLE@@", html.escape(title)).replace("@@DATA@@", data), encoding="utf-8")
    return count, warnings


def main(argv=None):
    ap = argparse.ArgumentParser(description="Extract GM E92 calibrations into readable files.")
    ap.add_argument("flash")
    ap.add_argument("--out", required=True)
    ap.add_argument("--definitions", default=str(LOCAL / "definitions-r5.json"))
    ap.add_argument("--reference", default=str(LOCAL / "hpt-reference-r5.json"), help="HP Tuners tables and corrections (optional)")
    a = ap.parse_args(argv)
    try:
        flash = Flash(pathlib.Path(a.flash).read_bytes())
        defs = json.loads(pathlib.Path(a.definitions).read_text(encoding="utf-8"))
        ref = pathlib.Path(a.reference)
        ref = json.loads(ref.read_text(encoding="utf-8")) if ref.is_file() else None
        items = run(flash, defs, ref)
    except Refusal as e:
        print("Not extracted: %s" % e, file=sys.stderr)
        return 2
    except OSError as e:
        print(private("Cannot read %s: %s" % (e.filename, e.strerror)), file=sys.stderr)
        return 2
    count, warnings = write_outputs(pathlib.Path(a.out), flash, items, defs, ref)
    print("%d calibrations from operating system %s" % (len(items), flash.os))
    for k, n in count.most_common():
        print("  %3d %s" % (n, k))
    for w in warnings:
        print("Warning: " + w)
    print("Report: %s" % (pathlib.Path(a.out) / "report.html"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
