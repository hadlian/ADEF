"""M1-A investigation tool: how DISCRIMINATING is the native-export agreement?

For every value M1 Tune's Export Configuration wrote and the decoder matched
(the export is from the same application: corroboration, not independent
proof), classify the stored 32-bit word by which competing interpretations it
could tell apart. A value that is equal under several interpretations is
counted as agreement, but it is not evidence for the chosen one.

Interpretations considered for a 32-bit word:
  type:   f32 | s32 | u32        endian: big | little
  enum:   signed | unsigned (same word, differs only when negative)
Classes (first that applies):
  zero_word              0x00000000: equal under every type, sign and endian
  endian_symmetric       bytes palindromic (e.g. 0x3F80803F): endian not tested
  int_nonneg_small       integer/enum < 2^31: s32 == u32 (sign not tested);
                         type f32 vs int and endian still tested
  int_negative           s32/enum negative: discriminates signed vs unsigned
  int_negative_endian_symmetric  e.g. enum -1 = 0xFFFFFFFF: tests sign, not endian
                         (classified before endian_symmetric; corrective round)
  f32_nonzero            discriminates f32 vs integer and byte order
  nonfinite              NaN / inf padding words (f32 only)
Usage: python -I m1_discrimination.py DECODE.json EXPORT.m1cfg OUT.json [--copy N]
"""
import json
import math
import struct
import sys
import os
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m1_compare_cfg as C  # noqa: E402


def word(typ, v):
    if typ == "f32":
        return struct.pack(">f", v)
    if typ in ("s32", "s32e7", "enum"):
        return struct.pack(">i", int(v))
    return struct.pack(">I", int(v) & 0xFFFFFFFF)


def classify(typ, v):
    if v is None:
        return None
    w = word(typ, v)
    if w == bytes(4):
        return "zero_word"
    if typ == "f32" and (v != v or math.isinf(v)):
        return "nonfinite"
    if typ != "f32" and int(v) < 0:
        # checked before endian symmetry: -1 (0xFFFFFFFF) is palindromic, so it
        # does not test byte order, but it does test signed vs unsigned
        return "int_negative_endian_symmetric" if w == w[::-1] else "int_negative"
    if w == w[::-1]:
        return "endian_symmetric"
    if typ == "f32":
        return "f32_nonzero"
    return "int_negative" if int(v) < 0 else "int_nonneg_small"


COMPETITORS = [("f32", ">f"), ("f32_le", "<f"), ("s32", ">i"), ("s32_le", "<i"), ("u32", ">I"), ("u32_le", "<I")]


def same(a, b):
    if isinstance(a, float) and isinstance(b, float) and a != a and b != b:
        return True
    return a == b


def competitor_agreement(typ, v):
    """Corrective round (M1-R2-C15): show, rather than assume, that competing
    readings of the same stored word DISAGREE with the accepted value. Returns
    the competitor readings that would ALSO have reproduced the value (and so
    are not excluded by this value). The accepted reading itself is skipped."""
    if v is None:
        return []
    w = word(typ, v)
    own = {"f32": "f32", "s32": "s32", "s32e7": "s32", "enum": "s32"}.get(typ, "u32")
    agree = []
    for name, fmt in COMPETITORS:
        if name == own:
            continue
        alt = struct.unpack(fmt, w)[0]
        if same(float(alt) if typ == "f32" else alt, v if typ != "f32" else float(v)):
            agree.append(name)
    return agree


def main(dec, cfg, out, copy=None):
    d = json.load(open(dec, encoding="utf-8"))
    items = []
    for it in d["items"]:
        r = C.resolve(it, copy)
        if r is not None:
            items.append(r)
    idx = {}
    for it in items:
        for k in (it.get("path"), it.get("item_value")):
            if k:
                idx.setdefault(k, it)
                if k.endswith(".Value"):
                    idx.setdefault(k[:-6], it)
    root = ET.parse(cfg).getroot()
    res = {"decode": d.get("source"), "decoder_version": d.get("tool_version"), "copy": copy,
           "scalar": {}, "enum": {}, "io_resource_word2": {}, "table_axis": {}, "table_body": {}}

    comp = {}

    def add(bucket, cls, typ=None, v=None):
        if cls:
            res[bucket][cls] = res[bucket].get(cls, 0) + 1
            c = comp.setdefault(cls, {"values": 0, "excluded_by_every_value": {}, "also_reproduced_by": {}})
            c["values"] += 1
            for name in competitor_agreement(typ, v):
                c["also_reproduced_by"][name] = c["also_reproduced_by"].get(name, 0) + 1

    for p in root.iter("Parameter"):
        it = idx.get(p.get("Name")) or idx.get(p.get("Name") + ".Value")
        if it is None or it["kind"] in ("IOResourceConstant",):
            continue
        typ = p.find("Cell").get("Type")
        if it["kind"] == "IOResourceParameter":
            add("io_resource_word2", classify("u32", it.get("resource_id") or 0), "u32", it.get("resource_id") or 0)
        elif typ == "enum":
            add("enum", classify("enum", it.get("stored")), "enum", it.get("stored"))
        else:
            add("scalar", classify(typ, it.get("stored")), typ, it.get("stored"))
    for t in root.iter("Table"):
        it = idx.get(t.get("Name"))
        if it is None or it["kind"] != "Table" or "axes_decoded" not in it:
            continue
        nx = it["axes"].get("x", {}).get("max_sites") or 1
        ny = it["axes"].get("y", {}).get("max_sites") or 1
        for role in ("X", "Y", "Z"):
            e = t.find(role)
            a = it["axes_decoded"].get(role.lower(), {})
            if e is None or a.get("stored") is None or a.get("fixed"):
                continue
            typ = e.find("Cells").get("Type")
            for c in e.find("Cells").findall("Cell"):
                i = int(c.get("Site").split(",")["XYZ".index(role)])
                add("table_axis", classify(typ, a["stored"][i]), typ, a["stored"][i])
        b = t.find("Body/Cells")
        typ = b.get("Type")
        for c in b.findall("Cell"):
            x, y, z = (int(v) for v in c.get("Site").split(","))
            v = it["body_stored"][(z * ny + y) * nx + x]
            add("table_body", classify(typ, v), typ, v)
    tot = {}
    for k in ("scalar", "enum", "io_resource_word2", "table_axis", "table_body"):
        for c, n in res[k].items():
            tot[c] = tot.get(c, 0) + n
    res["total"] = tot
    res["total_values"] = sum(tot.values())
    res["non_discriminating_for_type_and_endian"] = tot.get("zero_word", 0)
    for c in comp.values():
        c["excluded_by_every_value"] = [n for n, _ in COMPETITORS if n not in c["also_reproduced_by"]]
    res["competitor_check"] = comp
    json.dump(res, open(out, "w", encoding="utf-8", newline="\n"), indent=1)
    print(json.dumps({k: res[k] for k in ("total", "total_values")}))
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    cp = None
    if "--copy" in a:
        i = a.index("--copy")
        cp = int(a[i + 1])
        del a[i:i + 2]
    sys.exit(main(a[0], a[1], a[2], cp))
