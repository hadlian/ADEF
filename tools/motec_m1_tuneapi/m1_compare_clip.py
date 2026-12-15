"""M1-A investigation tool: compare an M1 Tune clipboard copy of a table body
with the independent file decode (m1_decode.py JSON).

Clipboard format observed (M1 Tune 1.5.0.439, Ctrl+A/Ctrl+C in a table grid):
tab-separated, quoted "%.17e" display-unit values, one line per displayed row,
top displayed row first (highest Y first), used sites only.

Usage: python -I m1_compare_clip.py DECODE.json "Table.Path" CLIP.txt TRANSFORM [Z] [top_high|top_low]
TRANSFORM: one of  id | neg | x100 | x0.001 | rpm | x1000   (display = f(stored))
Match criterion: float32(inverse(shown)) == stored float32, bit-exact.
"""
import json
import sys

import struct

T = {"id": lambda v: v, "neg": lambda v: -v, "x100": lambda v: v * 100.0,
     "x0.001": lambda v: v / 1000.0, "rpm": lambda v: v / 6.0, "x1000": lambda v: v * 1000.0}
INV = {"id": lambda v: v, "neg": lambda v: -v, "x100": lambda v: v / 100.0,
       "x0.001": lambda v: v * 1000.0, "rpm": lambda v: v * 6.0, "x1000": lambda v: v / 1000.0}


def f32(v):
    return struct.unpack(">f", struct.pack(">f", v))[0]


def main(dec, path, clip, tf, z=0, orient="top_high"):
    d = json.load(open(dec))
    it = next(i for i in d["items"] if i.get("path") == path or i.get("item_value") == path)
    ax = it["axes_decoded"]
    nx = it["axes"].get("x", {}).get("max_sites") or 1  # stride = MaxSites for any axis kind
    ux = ax["x"]["used_sites"] if "x" in ax and "used_sites" in ax["x"] else 1
    ny = it["axes"].get("y", {}).get("max_sites") or 1
    uy = ax["y"]["used_sites"] if "y" in ax and "used_sites" in ax["y"] else ny if "y" in ax else 1
    body = it["body_stored"]
    rows = [[float(c.strip().strip('"')) for c in line.split("\t") if c.strip()]
            for line in open(clip, encoding="utf-8-sig").read().splitlines() if line.strip()]
    f = T[tf]
    exact = tf in ("id", "neg")
    # orient: "top_high" (default view: rows=Y, top row = highest Y),
    # "top_low" (rows=Y, Reversed), "xrows_top_low" (objs.prop R Axis=0 Reversed=1:
    # rows=X ascending, columns=Y), "xrows_top_high".
    xrows = orient.startswith("xrows")
    nrows, ncols = (ux, uy) if xrows else (uy, ux)
    res = {"table": path, "transform": tf, "z": z, "orient": orient, "decoded_used_rows_cols": [nrows, ncols],
           "clip_shape": [len(rows), len(rows[0]) if rows else 0], "cells": 0, "match": 0, "mismatch": []}
    res["shape_ok"] = res["clip_shape"] == [nrows, ncols]
    if res["shape_ok"]:
        for r, line in enumerate(rows):
            ri = r if orient.endswith("top_low") else nrows - 1 - r
            for c, shown in enumerate(line):
                x, y = (ri, c) if xrows else (c, ri)
                stored = body[(z * ny + y) * nx + x]
                want = f(stored)
                res["cells"] += 1
                ok = f32(INV[tf](shown)) == stored  # bit-exact at the stored float32 precision
                res["bitexact_display"] = res.get("bitexact_display", 0) + (want == shown)
                res["max_abs_display_diff"] = max(res.get("max_abs_display_diff", 0.0), abs(want - shown))
                if ok:
                    res["match"] += 1
                elif len(res["mismatch"]) < 10:
                    res["mismatch"].append({"y": y, "x": x, "stored": stored, "expected": want, "shown": shown})
    print(json.dumps(res, indent=1))
    return 0 if res["shape_ok"] and res["match"] == res["cells"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 0,
                  sys.argv[6] if len(sys.argv) > 6 else "top_high"))
