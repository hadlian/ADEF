"""Extract a MoTeC M1 package into files a person can read.

    python -I tools/motec_m1_extract.py PACKAGE --out DIR
        [--units units.xml] [--system VERSION.m1sys] [--compare EXPORT.m1cfg]

PACKAGE is a .m1pkg or .m1pkg-archive. It is only read, never changed.

Writes to DIR:
    report.html       searchable view: settings, tables, I/O pins, sensor library choices
    parameters.csv    one row per setting
    tables.csv        one row per used table cell, with its axis values
    io.csv            one row per I/O assignment (stored and fixed by the firmware)
    extraction.json   the adapter's complete canonical output (exact stored values)
    comparison.txt    with --compare: the result against an M1 Tune "Export Configuration"

--units and --system are MoTeC's own reference files from an M1 Tune
installation. Without them, values are in stored units and pins are unnamed.

Two columns are inferences, and are labelled as such:
  inferredFeatureStatus
               "on" or "off": whether the item's feature or resource seems to be
               switched on, from the firmware's Feature/Resource tags. Not
               authoritative: M1 Tune disagrees for some items. Nothing is left
               out or hidden because of it; the report offers it as a filter.
  pin status   "unconfirmed" when the pin name was resolved, but this firmware
               has not been checked against an M1 Tune export (D-6).
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import pathlib
import struct
import sys
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from adef.adapters import motec_m1_adapter as A  # noqa: E402
from adef.adapters import motec_m1_reference as R  # noqa: E402

FEATURE = "inferredFeatureStatus"
VALUE_LEVELS = ("parameters", "enums", "io-resources", "tables")


def key(path):
    """The name M1 Tune shows: the path without a trailing ".Value"."""
    return path[:-6] if path.endswith(".Value") else path


def number(v, dps=None):
    """Text of one value. Full precision unless display decimals are given."""
    if isinstance(v, dict):
        return v["nonfinite"]
    if v is None:
        return ""
    if dps is not None and str(dps).isdigit():
        return "%.*f" % (int(dps), v)
    return repr(v) if isinstance(v, float) else str(v)


def shown_number(v, dps=None):
    """Text for reading. Without declared decimals, the 7 significant digits an
    f32 holds; the exact stored value is in the "stored" columns."""
    if isinstance(v, float) and not str(dps).isdigit():
        return "%.7g" % v
    return number(v, dps)


def is_off(item):
    return not item.value["assigned"] if item.level == "io-resources" else item.value == 0


def in_use(values):
    """{id: "on" | "off"}, inferred: an item is "off" when a Feature/Resource item in
    one of its enclosing groups is off. The switch itself stays in use."""
    switches = {}
    for i in values:
        if i.meta.get("enableTags") and i.value is not None:
            switches.setdefault(key(i.id).rpartition(".")[0], []).append(i)
    off = {g for g, its in switches.items() if all(is_off(i) for i in its)}
    out = {}
    for i in values:
        parts = key(i.id).split(".")
        own = ".".join(parts[:-1])
        groups = {".".join(parts[:n]) for n in range(1, len(parts))}
        if i.meta.get("enableTags"):
            groups.discard(own)
        out[i.id] = "off" if groups & off else "on"
    return out


def build(path, references):
    """(items, rows) where rows is the readable model."""
    items, counts, warnings, _ = A.extract(path, references=references or None)
    snap = next(i.meta for i in items if i.id == "snapshot")
    display = {i.meta["itemRef"]: i for i in items if i.level == "enrichment-display"}
    names = {i.meta["itemRef"]: i for i in items if i.level in ("enrichment-io", "enrichment-io-fixed")}
    board = None
    if references.get("system"):
        try:
            board = R.board_tables(R.load_system(references["system"])["root"], snap["boardType"])
        except R.ReferenceError_:
            pass                                     # the adapter's warning already reports it
    values = [i for i in items if i.level in VALUE_LEVELS]
    used = in_use(values)

    params, tables, io = [], [], []

    def pin(item):
        e = names.get(item.id)
        if e is not None and e.value:
            return e.value["display"], " ".join(e.value["pins"]), "confirmed"
        if e is not None and e.meta["basis"] == "compatibility_not_established" and board:
            if item.level == "io-fixed":
                d = board[1].get(item.value["io"])
            else:
                d = R.resolve_words(board, item.value["words"])[0]
            if d:
                return d[0], " ".join(d[1]), "unconfirmed"
        raw = item.value["io"] if item.level == "io-fixed" else " ".join("%08X" % w for w in item.value["words"])
        return "", "", "not resolved (%s)" % raw

    for i in values:
        if i.level == "io-resources":
            if i.value is None:
                row = ("", "", "unreadable (%s)" % i.meta["status"])
            elif not i.value["assigned"]:
                row = ("Not in Use", "", "")
            else:
                row = pin(i)
            io.append({"name": key(i.id), "input": row[0], "pins": row[1], "status": row[2],
                       "source": "calibration", FEATURE: used[i.id]})
        elif i.level == "tables":
            tables.append(_table(i, display.get(i.id), used[i.id]))
        else:
            d = display.get(i.id)
            if i.level == "enums":
                name = i.meta.get("enumName")
                shown, unit = (name if name is not None else "undeclared value %s" % i.value), ""
            elif d is not None and d.value is not None:
                shown, unit = shown_number(d.value, d.meta["displayDps"]), d.meta["displayUnit"]
            else:
                shown, unit = shown_number(i.value), i.unit or ""
            params.append({"name": key(i.id), "value": shown, "unit": unit, "stored": number(i.value),
                           "storedUnit": i.unit or "", "type": i.meta["type"], "status": i.meta["status"],
                           FEATURE: used[i.id]})
    for i in items:
        if i.level == "io-fixed":
            n, p, st = pin(i)
            io.append({"name": key(i.meta["itemRef"]), "input": n, "pins": p, "status": st,
                       "source": "fixed by firmware", FEATURE: "on"})
    library = [{"name": i.id[:-len(A.CAL_SUFFIX)], "selection": i.value or "(withheld: unexpected format)"}
               for i in items if i.level == "calibration-selections"]
    facts = {k: snap[k] for k in ("firmwareName", "firmwareVersion", "product", "boardType",
                                  "systemVersionReferenced", "sourceSha256", "selectionBasis", "adapterVersion")}
    model = {"snapshot": facts, "parameters": params, "tables": tables, "io": io, "library": library,
             "warnings": warnings}
    return items, counts, warnings, model


def _table(i, d, used):
    out = {"name": key(i.id), FEATURE: used, "status": i.meta["status"], "axes": {}, "cells": []}
    if i.value is None:
        return out
    shown = d.value if d is not None and d.value is not None else None
    body, unit, dps = i.value["body"], i.meta["bodyUnit"], None
    if shown is not None and shown["body"] is not None:
        body, unit, dps = shown["body"], d.meta["displayUnit"], d.meta["displayDps"]
    out["unit"], out["storedUnit"] = unit or "", i.meta["bodyUnit"] or ""
    size, n = {}, {}
    for r in "xyz":
        a = i.value["axes"].get(r)
        size[r], n[r] = (a["maxSites"], a["usedSites"]) if a else (1, 1)
        if a is None:
            continue
        u = a["usedSites"]
        if a["kind"] == "enum_fixed":
            sites, au = a["siteNames"][:u], ""
        elif shown is not None and r in shown["axes"]:
            sites, au = [shown_number(v) for v in shown["axes"][r][:u]], d.meta["axes"][r]["displayUnit"]
        else:
            sites, au = [shown_number(v) for v in a["stored"][:u]], a["unit"] or ""
        out["axes"][r] = {"sites": sites, "unit": au, "disabled": a["disabled"]}
    out["shape"] = [n["x"], n["y"], n["z"]]
    out["cells"] = [[[shown_number(body[(z * size["y"] + y) * size["x"] + x], dps) for x in range(n["x"])]
                     for y in range(n["y"])] for z in range(n["z"])]
    out["stored"] = [[[number(i.value["body"][(z * size["y"] + y) * size["x"] + x]) for x in range(n["x"])]
                      for y in range(n["y"])] for z in range(n["z"])]
    return out


# ------------------------------------------------------------- comparison

def _f32(v):
    try:
        return struct.pack(">f", v)
    except OverflowError:
        return None


def _equal(typ, text, v):
    if typ == "f32":
        x = float(text)
        if isinstance(v, dict):
            return {"nan": x != x, "pos_infinity": x == float("inf"), "neg_infinity": x == float("-inf")}[v["nonfinite"]]
        return x == x and _f32(x) == _f32(v)
    return (int(text, 16) if text.lower().startswith("0x") else int(float(text))) == v


def compare(items, model, cfg_path):
    """Every value in an M1 Tune "Export Configuration" against the extraction.
    Returns {"ok": {kind: n}, "wrong": [...], "missing": [...], "notExported": n}.
    f32 values must be bit-exact; every allocated table site is compared."""
    by = {}
    for i in items:
        if i.level in VALUE_LEVELS or i.level == "calibration-selections":
            by[i.id] = by[key(i.id)] = i
        elif i.level == "io-fixed":
            by[i.meta["itemRef"]] = i
    pins = {r["name"]: r for r in model["io"]}
    schemas = {i.id.rpartition(".")[0] for i in items
               if i.level == "dictionary" and i.meta.get("category") == "CalibrationSchema"}
    ok, wrong, missing, seen = {}, [], [], set()

    def check(kind, good, *detail):
        if good:
            ok[kind] = ok.get(kind, 0) + 1
        else:
            wrong.append((kind,) + detail)
        return good

    root = ET.parse(cfg_path).getroot()
    for p in root.iter("Parameter"):
        name, c = p.get("Name"), p.find("Cell")
        typ, text = c.get("Type"), (c.text or "").strip()
        i = by.get(name)
        if i is None:
            if name.endswith(A.CAL_SUFFIX) and name[:-len(".Proxy")] in schemas and text == "Manual":
                check("sensor library: none stored, Tune shows Manual", True)
            else:
                missing.append((name, text))
            continue
        seen.add(i.id)
        if i.level in ("io-resources", "io-fixed"):
            row = pins[key(i.meta["itemRef"] if i.level == "io-fixed" else i.id)]
            if not row["input"]:
                missing.append((name, text, row["status"]))
            else:
                check("I/O fixed by firmware" if i.level == "io-fixed" else
                      "I/O not in use" if text == "Not in Use" else "I/O pin", row["input"] == text,
                      name, text, row["input"])
        elif i.level == "calibration-selections":
            check("sensor library selection", i.value == text, name, text, i.value)
        elif typ == "enum":
            check("option setting", i.meta.get("enumName") == text, name, text, i.meta.get("enumName"))
        else:
            check("number setting", _equal(typ, text, i.value), name, text, i.value)
    for t in root.iter("Table"):
        name = t.get("Name")
        i = by.get(name)
        if i is None or i.level != "tables" or i.value is None:
            missing.append((name, "table"))
            continue
        seen.add(i.id)
        v, good = i.value, True
        nx = v["axes"].get("x", {}).get("maxSites", 1)
        ny = v["axes"].get("y", {}).get("maxSites", 1)
        for n, r in enumerate("xyz"):
            cells = t.find(r.upper() + "/Cells")
            if cells is None:
                continue
            a = v["axes"].get(r)
            if a is None:
                missing.append((name, "axis " + r))
                good = False
                continue
            stored, typ = (a["sites"], "s32") if a["kind"] == "enum_fixed" else (a["stored"], cells.get("Type"))
            for c in cells.findall("Cell"):
                s, text = int(c.get("Site").split(",")[n]), (c.text or "").strip()
                good &= check("table axis site", s < len(stored) and _equal(typ, text, stored[s]),
                              name, "%s[%d]" % (r, s), text)
        cells = t.find("Body/Cells")
        for c in cells.findall("Cell"):
            x, y, z = (int(q) for q in c.get("Site").split(","))
            s, text = (z * ny + y) * nx + x, (c.text or "").strip()
            good &= check("table cell", s < len(v["body"]) and _equal(cells.get("Type"), text, v["body"][s]),
                          name, "[%d,%d,%d]" % (x, y, z), text)
        if good:
            ok["whole table"] = ok.get("whole table", 0) + 1
    used = {r["name"]: r[FEATURE] for k in ("parameters", "tables", "io") for r in model[k]}
    ids = [i.id for i in items if i.level in VALUE_LEVELS]
    return {"ok": ok, "wrong": wrong, "missing": missing, "notExported": sum(1 for p in ids if p not in seen),
            "inUseAgrees": sum((used[key(p)] == "on") == (p in seen) for p in ids), "inUseTotal": len(ids)}


def comparison_text(c):
    out = ["Comparison with the M1 Tune export", "",
           "WRONG: %d    MISSING: %d" % (len(c["wrong"]), len(c["missing"])), "", "Matching:"]
    out += ["  %-48s %7d" % kv for kv in sorted(c["ok"].items())]
    out += ["", "Extracted but not in the export (Tune leaves out switched-off features): %d" % c["notExported"],
            "The inferred feature status agrees with the export for %d of %d items."
            % (c["inUseAgrees"], c["inUseTotal"])]
    for title in ("wrong", "missing"):
        if c[title]:
            out += ["", title.upper() + ":"] + ["  " + " | ".join(str(x) for x in r) for r in c[title]]
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------- output

def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def write_outputs(out, items, counts, warnings, model):
    out.mkdir(parents=True, exist_ok=True)
    cols = ["name", "value", "unit", "stored", "storedUnit", "type", "status", FEATURE]
    write_csv(out / "parameters.csv", cols, ([p[c] for c in cols] for p in model["parameters"]))
    cols = ["name", "input", "pins", "status", "source", FEATURE]
    write_csv(out / "io.csv", cols, ([p[c] for c in cols] for p in model["io"]))

    def cells():
        for t in model["tables"]:
            for z, plane in enumerate(t["cells"]):
                for y, row in enumerate(plane):
                    for x, v in enumerate(row):
                        site = [t["axes"][r]["sites"][n] if r in t["axes"] else ""
                                for r, n in (("x", x), ("y", y), ("z", z))]
                        yield [t["name"], x, y, z] + site + [v, t["unit"], t["stored"][z][y][x],
                                                             t["storedUnit"], t["status"], t[FEATURE]]
    write_csv(out / "tables.csv", ["table", "xIndex", "yIndex", "zIndex", "x", "y", "z", "value", "unit",
                                   "stored", "storedUnit", "status", FEATURE], cells())
    doc = {"counts": counts, "warnings": warnings, "items": [vars(i) for i in items]}
    (out / "extraction.json").write_text(json.dumps(doc, indent=1, allow_nan=False, ensure_ascii=False, default=list),
                                         encoding="utf-8")
    page = {k: v for k, v in model.items()}
    page["tables"] = [{k: v for k, v in t.items() if k != "stored"} for t in model["tables"]]
    data = json.dumps(page, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    title = "%s %s" % (model["snapshot"]["firmwareName"], model["snapshot"]["firmwareVersion"])
    tpl = (ROOT / "tools" / "motec_m1_report.html").read_text(encoding="utf-8")
    (out / "report.html").write_text(tpl.replace("@@TITLE@@", html.escape(title)).replace("@@DATA@@", data),
                                     encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Extract a MoTeC M1 package into readable files.")
    ap.add_argument("package")
    ap.add_argument("--out", required=True)
    ap.add_argument("--units", help="MoTeC units.xml, for display units")
    ap.add_argument("--system", help="MoTeC .m1sys system file, for I/O pin names")
    ap.add_argument("--compare", help="M1 Tune Export Configuration (.m1cfg) of the same package")
    a = ap.parse_args(argv)
    refs = {k: v for k, v in (("units", a.units), ("system", a.system)) if v}
    try:
        items, counts, warnings, model = build(a.package, refs)
    except A.M1Refusal as e:
        print("Not extracted: %s" % e, file=sys.stderr)
        return 2
    except OSError as e:
        print("Cannot read the package: %s" % e.strerror, file=sys.stderr)
        return 2
    out = pathlib.Path(a.out)
    write_outputs(out, items, counts, warnings, model)
    s = model["snapshot"]
    live = sum(1 for r in model["io"] if r["input"] not in ("", "Not in Use"))
    print("%s %s: %d settings, %d tables, %d I/O assignments (%d pins named), %d sensor library selections"
          % (s["firmwareName"], s["firmwareVersion"], len(model["parameters"]), len(model["tables"]),
             len(model["io"]), live, len(model["library"])))
    unread = [i.id for i in items if i.level in VALUE_LEVELS and i.value is None]
    if unread:
        print("Not readable: %d item(s): %s" % (len(unread), ", ".join(unread[:10])))
    for w in warnings:
        if "unusable" in w:
            print("Warning: " + w)
    print("Report: %s" % (out / "report.html"))
    if a.compare:
        c = compare(items, model, a.compare)
        (out / "comparison.txt").write_text(comparison_text(c), encoding="utf-8")
        print("M1 Tune comparison: %d wrong, %d missing (%s)" % (len(c["wrong"]), len(c["missing"]),
                                                                 out / "comparison.txt"))
        return 1 if c["wrong"] or c["missing"] else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
