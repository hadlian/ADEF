#!/usr/bin/env python3
"""E3.4-C — evidence study for candidate AiM decoding rules (C2).

Not part of ADEF: nothing under adef/ imports this. Standard library only.

A candidate rule (record kind, dtype, width) -> rule is added to the shared
reader's DECODE_SUPPORT INSIDE THIS PROCESS ONLY (the source file is not
touched), the recording is walked, and every channel the candidate decodes is
judged against the controlled vendor-DLL dump with the accepted comparison
(tools/aim_xrk_validation.py compare_dll, tool 0.5.0). For each channel it
reports the comparison class, exact/compared pairs, the conversion, unmatched
samples, refusals as lossy, and the observed value range, so it is visible
whether the evidence could tell e.g. a signed from an unsigned reading.

    python -I -B tools/aim_xrk_rule_evidence.py <ID> <phase> <out.json> KIND:DTYPE:WIDTH=RULE...
        e.g. "(G:20:2=binary16" "(M:6:4=float32"

A rule is evidence-supported on a recording only if, for EVERY channel it
decodes that the DLL exposes, every DLL sample corresponds to a native sample
(class "native ..." or "record-order ..."), every compared pair is exact under
identity, nothing is unmatched, and nothing is refused as lossy. The study
decides nothing by itself: adoption is a separate, documented step.
"""
import collections
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from adef.adapters import aim_xrk_reader as R  # noqa: E402

E34C = os.path.join(ROOT, "local", "aim-xrk", "e3.4c")


def _tool():
    spec = importlib.util.spec_from_file_location(
        "aim_xrk_validation", os.path.join(ROOT, "tools", "aim_xrk_validation.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main(a):
    if len(a) < 4:
        print(__doc__)
        return 2
    rid, phase, out, specs = a[0], a[1], a[2], a[3:]
    man = json.load(open(os.path.join(E34C, "CORPUS-MANIFEST.json"), encoding="utf-8"))
    rec = next(r for r in man["recordings"] if r["id"] == rid)
    if rec["role"] == "holdout":
        print("refused: holdouts are never used to develop rules")
        return 2
    cands = {}
    for s in specs:
        k, rule = s.split("=")
        kind, dt, wd = k.split(":")
        cands[(kind, int(dt), int(wd))] = rule
    clash = [k for k in cands if k in R.DECODE_SUPPORT]
    if clash:
        print(f"refused: already supported {clash}")
        return 2
    R.DECODE_SUPPORT.update(cands)            # this process only
    V = _tool()
    xrk = os.path.join(E34C, "corpus", f"{rid}.xrk")
    dump = os.path.join(E34C, "C1", rid, "dll")
    data, chans, groups, w, ev = V.build(xrk)
    _e, cmp_ = V.compare_dll(xrk, dump, built=(data, chans, groups, w, ev))
    by_raw = {r["rawIndex"]: r for r in cmp_["channels"] if "rawIndex" in r}
    # only channels the UNMODIFIED reader (phase C1) left unsupported for that
    # exact record kind, dtype and width: nothing already decoded is re-judged
    c1 = json.load(open(os.path.join(E34C, "C1", rid, "account.json"), encoding="utf-8"))
    c1_rules = {c["index"]: set(c.get("decodeRule") or []) for c in c1["channels"]}
    per_rule = collections.defaultdict(list)
    for c in chans:
        hit = [k for k in cands
               if f"{k[0]} dtype {k[1]} width {k[2]}: unsupported" in c1_rules.get(c["index"], ())]
        if not hit:
            continue
        s = w.samples.get(("ch", c["index"]), [])
        vals = [v for _, v in s]
        row = by_raw.get(c["index"])
        nums = [v for v in vals if isinstance(v, (int, float))]
        ent = {"index": c["index"], "name": c["name"], "dtype": c["dtype"], "width": c["width"],
               "decodedSamples": len(s), "lossyRefused": w.lossy.get(c["index"], 0),
               "valueMin": min(nums) if nums else None, "valueMax": max(nums) if nums else None,
               "negativeValues": sum(1 for v in nums if v < 0),
               "distinctValues": len(set(nums)),
               "dll": None if row is None else {
                   k: row.get(k) for k in ("dllName", "dllUnits", "dllSamples", "comparison",
                                           "timeBasis", "alignment", "dllUnmatched",
                                           "rawUnmatched", "values")}}
        d = ent["dll"]
        ent["supports"] = bool(
            d and d["comparison"] and (d["comparison"].startswith("native timestamp and value")
                                       or d["comparison"].startswith("record-order"))
            and d.get("values") and d["values"].get("compared") == len(s) == d["dllSamples"]
            and d["values"].get("exact") == d["values"]["compared"]
            and d["values"].get("conversion") == "identity"
            and not d.get("dllUnmatched") and not d.get("rawUnmatched")
            and not ent["lossyRefused"])
        for k in hit:
            per_rule["%s:%d:%d=%s" % (k[0], k[1], k[2], cands[k])].append(ent)
    res = {"tool": "aim_xrk_rule_evidence", "id": rid, "sha256": rec["sha256"],
           "comparisonTool": V.TOOL_VERSION, "origin": cmp_["laps"].get("originMs"),
           "originRule": cmp_["laps"].get("originRule"), "candidates": {}}
    for k, ents in per_rule.items():
        exposed = [e for e in ents if e["dll"]]
        res["candidates"][k] = {
            "channels": len(ents), "dllExposed": len(exposed),
            "dllExposedSupporting": sum(e["supports"] for e in exposed),
            "samplesDecoded": sum(e["decodedSamples"] for e in ents),
            "samplesComparedExact": sum(((e["dll"] or {}).get("values") or {}).get("exact", 0) or 0
                                        for e in exposed),
            "negativeValuesObserved": sum(e["negativeValues"] for e in ents),
            "lossyRefused": sum(e["lossyRefused"] for e in ents),
            "channelRows": ents}
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: {x: v[x] for x in v if x != "channelRows"}
                      for k, v in res["candidates"].items()}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
