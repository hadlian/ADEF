"""M1-A investigation tool: compare M1 Tune's native "Export Configuration"
(.m1cfg XML, device units, %.17e) with the independent file decode.

The export is produced by M1 Tune itself (same application as the package
author tool): agreement is CORROBORATION, not independent verification.

Match rules:
  f32          float32(export) == stored float32, bit-exact
  s32/u32      integer equality
  enum         export text == decoded enum item name
  IO resource  export "Not in Use" <=> decoded unassigned; otherwise the export
               full pin name is recorded against the decoded resource id
  tables       the export writes EVERY allocated site (MaxSites), padding
               included: axis cell count == MaxSites; every exported axis and
               body cell bit-exact at its site (NaN == NaN). Used-site counts
               are NOT in the export and are verified by screen/clipboard only.
  firmware-fixed resources (IOResourceConstant) and calibration proxies are
  counted separately.

  IO assignments: besides assigned-state, every decoded resource_id seen with
               an exported pin name is collected; the id<->name relation must be
               one-to-one (io_name_consistency). All five stored words are kept in
               the decode; only word 2 (resource id) is interpreted here.

Decoder 0.2.x output: an item whose Base 0 copies differ carries
status "ambiguous_copies_differ" and per-copy values in "by_copy". By default
such items are reported as "ambiguous" and not compared. --copy N compares
against copy N for EVALUATION ONLY (e.g. testing a candidate working-copy rule);
it is recorded in the output and is not a working-calibration determination.

--io-ref CMP.json (repeatable) loads id->name pairs ("io_names") from earlier
comparison outputs of OTHER native exports, same hardware family, and checks
each assigned decoded resource id against them (io_name_vs_reference).

Usage: python -I m1_compare_cfg.py DECODE.json EXPORT.m1cfg OUT.json [--copy N] [--io-ref CMP.json ...]
"""
import json
import struct
import sys
import xml.etree.ElementTree as ET


def f32(v):
    return struct.unpack(">f", struct.pack(">f", v))[0]


def eq(typ, text, stored):
    t = text.strip()
    if typ == "f32":
        if stored is None:
            return False
        v = float(t)
        if v != v:  # NaN padding: compare as NaN
            return stored != stored
        return f32(v) == stored
    if typ in ("s32", "u32", "s32e7"):
        return stored is not None and (int(t, 16) if t.lower().startswith("0x") else int(float(t))) == stored
    return None


def resolve(it, copy):
    if it.get("status") != "ambiguous_copies_differ":
        return it
    if copy is None:
        return None
    r = dict(it)
    r.update({k: v for k, v in it["by_copy"][copy].items() if k not in ("copy_index", "form")})
    return r


def main(dec, cfg, out, copy=None, io_refs=()):
    # Reference id->name pairs from OTHER native exports (same hardware family);
    # used to detect a changed pin assignment, which assigned-state alone cannot.
    ref = {}
    for f in io_refs:
        for k, v in json.load(open(f, encoding="utf-8")).get("io_names", {}).items():
            ref.setdefault(k, set()).update(v)
    ref_by_name = {}
    for k, v in ref.items():
        for n in v:
            ref_by_name.setdefault(n, set()).add(k)
    d = json.load(open(dec, encoding="utf-8"))
    n_amb = 0
    items = []
    for it in d["items"]:
        r = resolve(it, copy)
        if r is None:
            n_amb += 1
            r = dict(it, kind="__ambiguous__")
        items.append(r)
    d["items"] = items
    idx = {}
    for it in d["items"]:
        for k in (it.get("path"), it.get("item_value")):
            if k:
                idx.setdefault(k, it)
                if k.endswith(".Value"):
                    idx.setdefault(k[:-6], it)
    root = ET.parse(cfg).getroot()
    res = {"export_parameters": 0, "export_tables": 0, "unmatched_names": [],
           "param": {"match": 0, "mismatch": 0}, "io": {"match": 0, "mismatch": 0},
           "enum": {"match": 0, "mismatch": 0},
           "table": {"tables_all_match": 0, "tables_with_mismatch": 0, "cells_match": 0, "cells_mismatch": 0,
                     "axis_count_match": 0, "axis_count_mismatch": 0},
           "mismatches": [], "io_names": {}, "ambiguous_items_in_decode": n_amb,
           "ambiguous_skipped": [], "copy_selected_for_evaluation": copy,
           "decoder_version": d.get("tool_version"), "decode_source": d.get("source"),
           "io_name_vs_reference": {"references": list(io_refs), "match": 0, "mismatch": 0, "unreferenced": 0}}

    def bad(x):
        if len(res["mismatches"]) < 200:
            res["mismatches"].append(x)

    for p in root.iter("Parameter"):
        res["export_parameters"] += 1
        name = p.get("Name")
        it = idx.get(name) or idx.get(name + ".Value")
        c = p.find("Cell")
        typ, text = c.get("Type"), (c.text or "").strip()
        if it is None and name.endswith(".Calibration.Proxy"):
            sel = d["package_meta"]["calibrations"].get(name)
            r = res.setdefault("calibration_proxy", {"match": 0, "mismatch": 0, "values": {}})
            r["values"][name] = text
            ok = (sel is not None and text == sel) or (sel is None and text == "Manual")
            r["match" if ok else "mismatch"] += 1
            if not ok:
                bad({"name": name, "export": text, "pkg.calibrations": sel})
            continue
        if it is None:
            res["unmatched_names"].append(name)
            continue
        if it["kind"] == "__ambiguous__":
            res["ambiguous_skipped"].append(name)
            continue
        if it["kind"] == "IOResourceConstant":
            r = res.setdefault("firmware_fixed_resource", {"count": 0, "values": {}})
            r["count"] += 1
            r["values"][name] = [it.get("firmware_fixed_resource"), text]
            continue
        if it["kind"] == "IOResourceParameter":
            ok = (text == "Not in Use") == (not it.get("assigned"))
            res["io"]["match" if ok else "mismatch"] += 1
            if it.get("assigned"):
                rid = hex(it["resource_id"])
                res["io_names"].setdefault(rid, set()).add(text)
                rr = res["io_name_vs_reference"]
                if rid in ref or text in ref_by_name:
                    nok = text in ref.get(rid, ()) and ref_by_name.get(text, {rid}) == {rid}
                    rr["match" if nok else "mismatch"] += 1
                    if not nok:
                        bad({"name": name, "export": text, "decoded_id": rid,
                             "reference_names_for_id": sorted(ref.get(rid, ())),
                             "reference_ids_for_name": sorted(ref_by_name.get(text, ()))})
                else:
                    rr["unreferenced"] += 1
            if not ok:
                bad({"name": name, "export": text, "decoded": it.get("resource_id")})
        elif typ == "enum":
            ok = text == it.get("enum_name")
            res["enum"]["match" if ok else "mismatch"] += 1
            if not ok:
                bad({"name": name, "export": text, "decoded": it.get("enum_name"), "stored": it.get("stored")})
        else:
            ok = eq(typ, text, it.get("stored"))
            res["param"]["match" if ok else "mismatch"] += 1
            if not ok:
                bad({"name": name, "type": typ, "export": text, "stored": it.get("stored")})

    for t in root.iter("Table"):
        res["export_tables"] += 1
        name = t.get("Name")
        it = idx.get(name) or idx.get(name + ".Value")
        if it is not None and it["kind"] == "__ambiguous__":
            res["ambiguous_skipped"].append(name)
            continue
        if it is None or it["kind"] != "Table" or "axes_decoded" not in it:
            res["unmatched_names"].append(name)
            continue
        ax = it["axes_decoded"]
        # strides are MaxSites for every axis kind (addressed, enum-fixed or disabled)
        nx = it["axes"].get("x", {}).get("max_sites") or 1
        ny = it["axes"].get("y", {}).get("max_sites") or 1
        tbad = 0
        for role in ("X", "Y", "Z"):
            e = t.find(role)
            if e is None:
                continue
            a = ax.get(role.lower(), {})
            cells = e.find("Cells").findall("Cell")
            if a.get("stored") is not None and not a.get("fixed"):
                cnt_ok = len(cells) == it["axes"][role.lower()]["max_sites"]
                res["table"]["axis_count_match" if cnt_ok else "axis_count_mismatch"] += 1
                if not cnt_ok:
                    tbad += 1
                    bad({"table": name, "axis": role, "export_sites": len(cells),
                         "max_sites": it["axes"][role.lower()]["max_sites"]})
                typ = e.find("Cells").get("Type")
                for c in cells:
                    i = int(c.get("Site").split(",")["XYZ".index(role)])
                    ok = eq(typ, c.text or "", a["stored"][i])
                    res["table"]["cells_match" if ok else "cells_mismatch"] += 1
                    if not ok:
                        tbad += 1
                        bad({"table": name, "axis": role, "site": i, "export": (c.text or "").strip(), "stored": a["stored"][i]})
        b = t.find("Body/Cells")
        typ = b.get("Type")
        for c in b.findall("Cell"):
            x, y, z = (int(v) for v in c.get("Site").split(","))
            stored = it["body_stored"][(z * ny + y) * nx + x]
            ok = eq(typ, c.text or "", stored)
            res["table"]["cells_match" if ok else "cells_mismatch"] += 1
            if not ok:
                tbad += 1
                bad({"table": name, "site": [x, y, z], "export": (c.text or "").strip(), "stored": stored})
        res["table"]["tables_all_match" if tbad == 0 else "tables_with_mismatch"] += 1
    res["io_names"] = {k: sorted(v) for k, v in res["io_names"].items()}
    by_name = {}
    for k, v in res["io_names"].items():
        for n in v:
            by_name.setdefault(n, set()).add(k)
    res["io_name_consistency"] = {
        "resource_ids": len(res["io_names"]),
        "ids_with_one_name": sum(1 for v in res["io_names"].values() if len(v) == 1),
        "names_with_one_id": sum(1 for v in by_name.values() if len(v) == 1),
        "conflicts": {n: sorted(v) for n, v in by_name.items() if len(v) > 1}
                     | {k: v for k, v in res["io_names"].items() if len(v) > 1}}
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
    s = {k: v for k, v in res.items() if k not in ("mismatches", "io_names", "unmatched_names", "ambiguous_skipped",
                                                   "decode_source", "firmware_fixed_resource")}
    s["firmware_fixed_resource"] = res.get("firmware_fixed_resource", {}).get("count", 0)
    s["ambiguous_skipped"] = len(res["ambiguous_skipped"])
    s["unmatched_names"] = len(res["unmatched_names"])
    print(json.dumps(s, indent=1))
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    cp = None
    if "--copy" in a:
        i = a.index("--copy")
        cp = int(a[i + 1])
        del a[i:i + 2]
    refs = []
    while "--io-ref" in a:
        i = a.index("--io-ref")
        refs.append(a[i + 1])
        del a[i:i + 2]
    sys.exit(main(a[0], a[1], a[2], cp, refs))
