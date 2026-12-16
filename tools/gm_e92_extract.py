#!/usr/bin/env python3
"""Extract GM E92 calibrations from a full flash .bin into readable files.

    python tools/gm_e92_extract.py FLASH.bin --out FOLDER

Writes report.html, calibrations.csv, tables.csv and extraction.json.

The table addresses and scaling come from a definitions file made by reverse
engineering one operating system (--definitions). An optional reference file
(--reference) holds tables copied out of HP Tuners VCM Editor for one
calibration, with the corrections they support. The two kinds of support are
reported separately: "firmware" is how sure the reverse engineering is,
"hpTuners" is the result of comparing every value and axis site. Both files are
private and stay under local/.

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
VERSION = "0.1.0"
GAP, FULL = 0x3FFFF0, 0x400000           # a raw readout leaves out 16 empty bytes below 0x040000
SEGMENTS = ((2, "System", 0x040000, 0x043000), (3, "Diagnostics", 0x043000, 0x048000), (4, "Fuel system", 0x048000, 0x04A000),
            (5, "Engine operation", 0x04A000, 0x060000), (6, "Engine calibration", 0x060000, 0x0C0000))
TYPES = {"uint8": "B", "int8": "b", "uint16": "H", "int16": "h", "uint32": "I", "int32": "i", "float32": "f"}
HEADERS = {"none": "", "u16_len": "H", "u16_nx_ny": "HH", "u8_nx_ny_shift": "BBB"}
VIN = re.compile(r"(?<![A-Z0-9])(?=[A-Z]*\d)[A-HJ-NPR-Z0-9]{17}(?![A-Z0-9])")
UNITS = {"degC": "°C", "deg": "°", "deg BTDC": "° BTDC", "RPM": "rpm", "Nm": "N·m", "EQ Ratio": "EQ ratio",
         "bool": "", "multiplier": "", "enum_bitfield": ""}
# HP Tuners display unit -> (factor, offset) to the unit used here.
TO_OURS = {"°F": (1 / 1.8, -32 / 1.8), "lb·ft": (1.3558179483, 0), "lb/h": (453.59237 / 3600, 0), "g": (1000, 0)}
CONFIRMED, CORRECTED = "confirmed", "confirmed after correction"
AGREES, DIFFERS, ABSENT = "agrees, not proven", "different from HP Tuners", "not found in HP Tuners"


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


def axis(flash, d):
    out = {"name": d["name"], "unit": UNITS.get(d["units"], d["units"]), "source": d.get("source", "firmware")}
    if d["kind"] == "uniform":
        step = (d["max"] - d["min"]) / (d["length"] - 1)
        out["values"] = [round(d["min"] + i * step, 6) for i in range(d["length"])]
    elif d["kind"] == "explicit_labels":
        out["values"] = d["labels"]
    else:
        at = int(d["cpu_address"], 16)
        if d.get("header_bytes") and flash.read(at, "H")[0] != d["length"]:
            raise Refusal("axis at %s does not have %d sites" % (d["cpu_address"], d["length"]))
        raw = flash.read(at + d.get("header_bytes", 0), "%d%s" % (d["length"], TYPES[d["data_type"]]))
        out.update(address=d["cpu_address"], values=[round(v * d.get("scale", 1) + d.get("offset", 0), 6) for v in raw])
    return out


def merged(d, fix):
    """The definition with the reference file's corrections put in."""
    d = dict(d, axes=dict(d.get("axes") or {}))
    d.update({k: fix[k] for k in ("name", "category", "units", "dimensions") if k in fix})
    for role, new in (fix.get("axes") or {}).items():
        if new:
            d["axes"][role] = new
    for role in "xy":
        if role + "name" in fix:
            d["axes"][role] = dict(d["axes"][role], name=fix[role + "name"])
    return d


def extract(flash, d):
    dims, at = d["dimensions"], int(d["cpu_address"], 16)
    head = HEADERS[d.get("header_format", "none")]
    if head:
        got = flash.read(at, head)
        if list(got[:len(dims)]) != dims[::-1]:
            raise Refusal("%s: the file says size %s, the definition %s" % (d["id"], got, dims))
        at += struct.calcsize(">" + head)
    nz, ny, nx = ([1, 1, 1] + dims)[-3:]
    raw = flash.read(at, "%d%s" % (nz * ny * nx, TYPES[d["data_type"]]))
    values = [round(v * d["scale"] + d.get("offset", 0), 6) for v in raw]
    fold = lambda v: [[list(v[(z * ny + y) * nx:(z * ny + y + 1) * nx]) for y in range(ny)] for z in range(nz)]
    return {"id": d["id"], "name": d["name"], "category": d["category"].replace("_", " "),
            "unit": UNITS.get(d["units"], d["units"]), "address": d["cpu_address"], "dataAddress": "0x%06X" % at,
            "fileOffset": "0x%06X" % flash.offset(at), "storedType": d["data_type"], "scaling": d["scaling_formula"],
            "size": " x ".join(map(str, dims)) or "1", "axes": {r: axis(flash, a) for r, a in d["axes"].items()},
            "stored": fold(raw), "values": fold(values), "firmware": d["confidence"],
            "firmwareEvidence": d["evidence"], "firmwareLimits": d.get("limitations", "")}


def parse(text):
    """One table as VCM Editor copies it: unit, x sites, x unit / y site, values / y unit."""
    rows = [r.split("\t") for r in text.strip("\r\n").split("\r\n")]
    unit, top = rows[0][0], rows[0][1:]
    x_unit = top.pop() if len(top) > 1 else ""
    y_unit = rows.pop()[0] if len(rows[-1]) == 1 else ""
    return {"unit": unit, "x": top, "xUnit": x_unit, "yUnit": y_unit, "y": [r[0] for r in rows[1:]],
            "cells": [[float(v) for v in r[1:]] for r in rows[1:]]}


def same(ours, theirs, unit, slack=0):
    factor, plus = TO_OURS.get(unit, (1, 0))
    theirs = float(theirs) * factor + plus
    return abs(ours - theirs) <= max(2e-6 * abs(theirs), 2e-5, slack)


def compare(item, table, z=0, slack=0):
    """What differs between one extracted layer and one HP Tuners table."""
    ours, axes, found = item["values"][z], item["axes"], []
    cells = table["cells"]
    if len(ours) == 1 and len(cells) == len(ours[0]) and len(cells[0]) == 1:
        cells, table = [[r[0] for r in cells]], dict(table, x=table["y"], xUnit="", y=[], yUnit="")
    if [len(ours), len(ours[0])] != [len(cells), len(cells[0])]:
        return ["size %d x %d, HP Tuners %d x %d" % (len(ours), len(ours[0]), len(cells), len(cells[0]))]
    bad = sum(not same(a, b, table["unit"]) for r, s in zip(ours, cells) for a, b in zip(r, s))
    if bad:
        found.append("%d of %d values differ" % (bad, len(ours) * len(ours[0])))
    for role, sites, unit in (("x", table["x"], table["xUnit"]), ("y", table["y"], table["yUnit"])):
        if role not in axes:
            continue
        mine = axes[role]["values"]
        if isinstance(mine[0], str):
            bad = [a for a, b in zip(mine, sites) if a != b and b != "??"]
        else:
            bad = len(mine) != len(sites) or [a for a, b in zip(mine, sites) if not same(a, b, unit, slack)]
        if bad:
            found.append("%s axis differs" % role)
    return found


def against_hpt(item, before, fix, ref, comparable):
    ids = fix["hpt"] if isinstance(fix["hpt"], list) else [fix["hpt"]] if fix["hpt"] else []
    names = [fix.get("hpt_name") or ref["tables"][i]["name"] for i in ids]
    item.update(hptId=", ".join(ids), hptName="; ".join(names), correction=fix.get("correction", ""), limit=fix.get("limit", ""),
                originalName=before["name"] if before["name"] != item["name"] else "")
    if not ids or "status" in fix:
        item["hpTuners"] = {"agrees": AGREES, "differs": DIFFERS}.get(fix.get("status"), ABSENT)
        item["compared"] = ""
        return
    good = CORRECTED if fix.get("correction") else CONFIRMED
    if not comparable:
        item["hpTuners"] = good
        return
    if "hpt_value" in fix:
        factor, plus = TO_OURS.get(fix.get("hpt_unit"), (1, 0))
        off = abs((item["values"][0][0][0] - plus) / factor - fix["hpt_value"])
        item["hpTuners"] = good if off <= fix["tolerance"] else DIFFERS
        item["compared"] = "HP Tuners shows %s%s" % (number(fix["hpt_value"]), " " + fix["hpt_unit"] if "hpt_unit" in fix else "")
        return
    tables = [parse(ref["tables"][i]["text"]) for i in ids]
    layers = [(0, t) for t in tables] if fix.get("any") else list(enumerate(tables))
    problems = sorted({p for z, t in layers for p in compare(item, t, z, fix.get("axis_tolerance", 0))})
    if len(item["values"]) != len({z for z, _ in layers}):
        problems.append("not every layer compared")
    n = sum(len(r) for p in item["values"] for r in p)
    item["hpTuners"] = DIFFERS if problems else good
    item["compared"] = "; ".join(problems) or "all %d values and the axes agree" % n
    item["originalResult"] = original_result(before, tables)


def original_result(before, tables):
    return "; ".join(compare(before, tables[0])) or "agreed"


def run(flash, defs, ref):
    if flash.os != str(defs["target_os"]):
        raise Refusal("this file holds operating system %s; the definitions are for %s" % (flash.os, defs["target_os"]))
    items = []
    for d in defs["parameters"]:
        fix = ref["parameters"].get(d["id"], {"hpt": None}) if ref else {}
        item = extract(flash, merged(d, fix))
        if ref:
            against_hpt(item, extract(flash, d), fix, ref, flash.sha == ref["binary_sha256"])
        else:
            item.update(hptId="", hptName="", correction="", limit="", originalName="", hpTuners="not compared", compared="")
        flat = [v for p in item["values"] for r in p for v in r]
        item["shown"] = number(flat[0]) if len(flat) == 1 else number(min(flat)) if min(flat) == max(flat) else \
            "%s to %s" % (number(min(flat)), number(max(flat)))
        item["inferredFeatureStatus"] = "on" if any(flat) else "off"     # the report template's "hide" filter
        if ref and flash.sha != ref["binary_sha256"]:
            item["hpTuners"] = "on the reference calibration: " + item["hpTuners"]
            item["compared"] = "not compared on this file; the reference is the %s" % ref["calibration"]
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
            "hpTuners", "hptId", "hptName", "compared", "correction", "limit", "originalName", "firmwareEvidence", "firmwareLimits"]
    write_csv(out / "calibrations.csv", cols, ([i[c] for c in cols] for i in items))
    write_csv(out / "tables.csv", ["id", "name", "xIndex", "yIndex", "zIndex", "x", "xUnit", "y", "yUnit", "z", "zUnit",
                                   "stored", "value", "unit"], cells(items))
    bad = [s["name"] for s in flash.segments if s["checksum"] != "valid"]
    warnings = ["checksum not valid: " + ", ".join(bad)] if bad else []
    facts = {"sourceSha256": flash.sha, "operatingSystem": flash.os, "ecu": defs["ecm_family"], "toolVersion": VERSION,
             "calibration": ref["calibration"] if ref and flash.sha == ref["binary_sha256"] else "",
             "hpTunersSource": ref["source"] if ref else "none"}
    doc = {"snapshot": facts, "warnings": warnings, "segments": flash.segments, "calibrations": items}
    (out / "extraction.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    tables = []
    for i in items:
        if i["size"] == "1":
            continue
        axes = {r: {"sites": [number(v) for v in a["values"]], "unit": " ".join(filter(None, [a["name"], a["unit"]])),
                    "channel": a["name"]} for r, a in i["axes"].items()}
        note = ["stored at " + i["address"], "firmware confidence: " + i["firmware"]]
        note += ["HP Tuners %s %s" % (i["hptId"], i["hptName"])] if i["hptId"] else []
        note += [s for s in (i["compared"], i["correction"], i["limit"]) if s]
        tables.append({"name": i["name"], "unit": i["unit"], "axes": axes, "status": i["hpTuners"], "note": " · ".join(note),
                       "cells": [[[number(v) for v in r] for r in p] for p in i["values"]], "setting": i["id"],
                       "shape": ([int(n) for n in i["size"].split(" x ")][::-1] + [1, 1])[:3],
                       "inferredFeatureStatus": i["inferredFeatureStatus"]})
    count = collections.Counter(i["hpTuners"] for i in items)
    page = {"snapshot": facts, "calibrations": [{k: v for k, v in i.items() if k not in ("values", "stored", "axes")} for i in items],
            "tables": tables, "corrections": [i for i in ({k: v for k, v in i.items() if k not in ("values", "stored", "axes")}
                                                          for i in items) if i["correction"]], "segments": flash.segments}
    page["ui"] = {
        "facts": " · ".join(filter(None, ["GM E92", facts["calibration"], "operating system " + flash.os, "file " + flash.sha[:16],
                                               "calibration checksums valid" if not bad else warnings[0]])),
        "note": "Firmware confidence says how well reverse engineering supports an item. HP Tuners result is a separate, cell by cell "
                "comparison with VCM Editor: " + ", ".join("%d %s" % (n, k) for k, n in count.most_common()) + "."
                if ref else "Not compared with HP Tuners.",
        "hide": "Hide items that hold only zeros",
        "tabs": {"calibrations": ["Calibrations", ["name", "shown", "unit", "size", "hpTuners", "hptId", "hptName", "firmware", "address",
                                                   "storedType", "scaling", "limit", "firmwareEvidence", "firmwareLimits"],
                                  ["Calibration", "Value or range", "Unit", "Size", "HP Tuners result", "HP Tuners ID", "HP Tuners name",
                                   "Firmware confidence", "Address", "Stored as", "Scaling", "What is open", "Firmware evidence",
                                   "Firmware limits"]],
                 "tables": ["Tables"],
                 "corrections": ["Corrections", ["name", "originalName", "correction", "originalResult", "compared"],
                                 ["Calibration", "Name before", "What was corrected", "Comparison before", "Comparison now"]],
                 "segments": ["File segments", ["segment", "name", "start", "end", "partNumber", "checksum"],
                              ["Segment", "Contents", "Start", "End", "Part number", "Checksum"]]}}
    for c in page["corrections"]:
        c.setdefault("originalResult", "")
    data = json.dumps(page, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    tpl = (ROOT / "tools" / "motec_m1_report.html").read_text(encoding="utf-8")
    title = "GM E92 calibration" + (", " + facts["calibration"] if facts["calibration"] else "")
    (out / "report.html").write_text(tpl.replace("@@TITLE@@", html.escape(title)).replace("@@DATA@@", data), encoding="utf-8")
    return count, warnings


def main(argv=None):
    ap = argparse.ArgumentParser(description="Extract GM E92 calibrations into readable files.")
    ap.add_argument("flash")
    ap.add_argument("--out", required=True)
    ap.add_argument("--definitions", default=str(LOCAL / "research" / "e92_os12678648_definitions.json"))
    ap.add_argument("--reference", default=str(LOCAL / "hpt-reference.json"), help="HP Tuners tables and corrections (optional)")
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
        print("  %2d %s" % (n, k))
    for w in warnings:
        print("Warning: " + w)
    print("Report: %s" % (pathlib.Path(a.out) / "report.html"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
