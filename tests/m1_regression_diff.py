"""Field-level regression contract for motec-m1-pkg (plan r2 section 5, as
amended by plan r3 section 10; executed by K-14, spec r6).

The frozen 0.1.0 outputs ("baselines") are written once in C0 by
``python tests/run_motec_m1_tests.py --write-baselines`` for the 13
development packages x {mandatory only; units-d + system 0108; units-c +
system 0067}. They are MoTeC-derived and stay local (git-ignored
``local/``; D-8). ``MANIFEST.json`` records the SHA-256 of every baseline
file; ``verify_manifest`` checks them before any comparison.

``diff(base, new, phase, ...)`` returns the list of contract violations
between a baseline and a later output. Numbers are compared by their
IEEE-754 bits and their JSON type (int is not float; -0.0 is not +0.0);
strings and structures exactly. A difference is permitted only where the
contract names it, and only from the phase that introduces it:

  C1  snapshot adapterVersion 0.1.0 -> 0.2.0, limitsVersion -> m1-limits-2
  E1  (extraction engineering, owner 2026-12-15) adapterVersion 0.3.1; new
      level calibration-selections: exactly the stored selections
      established independently at C0 (identity, value, kind
      calibration-selection, provenance named, meta {basis: stored_selection});
      new level io-fixed: exactly one item per dictionary IOResourceConstant,
      with enrichment-io-fixed when a hardware reference is given; new meta
      key enableTags on value items; connector pins on an existing
      enrichment-io item of a linked device, where the baseline has none
  E2  new enrichment-display items: exactly the axis-only tables established
      independently at C0 (value {body: null, axes}, bodyStatus
      no_display_unit, meta.axes with per-axis status, named / axes_only);
      enrichment-display expected/discovered/extracted raised by exactly that
      number, unknown unchanged
  C2  new meta keys: snapshot rootPropertyBlocks; store guidRecordCount,
      wrapperMagic2, wrapperLabelCount, signatureLeafBytes

E1 and E2 were C3 and C4 rows; they are delivered before the remaining
C2-C5 (strictness) work.

Structure is closed (C0-r2): the envelope is exactly {items, counts,
warnings}; every item has exactly the eight CanonicalItem fields; (level, id)
is unique in both documents (checked before any dictionary is built); every
count object is exactly {expected, discovered, extracted, unknown} of
integers. New keys on existing items: only those above, from their phase;
they are then also required (stores: wrapper keys on A_wrapped only).
bodyStatus on an existing display item is a violation (every 0.1.0 display
item has a body display unit).

Everything else is a violation, including ``withheld`` anywhere (expected on
0 corpus items), ``pinsIncomplete`` (0 corpus items), a status
``conversion_out_of_range`` at item or axis level (0 corpus items), and any
warning text change. ``verify_manifest`` pins the C0 manifest digest and
checks the 39 files, membership, versions and configurations.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import struct

PHASES = ("C0", "C1", "E1", "E2", "C2", "C3", "C4", "C5")
CONFIGS = {"mandatory": None,
           "units-d+0108": {"units": "units-d", "system": "system-0108"},
           "units-c+0067": {"units": "units-c", "system": "system-0067"}}

# Stored calibration selections per package, by SHA-256 prefix (evidence
# corpus-verification-r3: V01 5, V04 4, V06 1 and their S0/S1/import/V05
# variants; V02 and its variants have no property, V03 an empty container).
CAL_SELECTIONS = {"54a15c8f": 5, "5bb427be": 4, "981d44e9": 4, "1a47f285": 4, "d3e6c00c": 4,
                  "52d48569": 1, "a0ecd8bf": 1, "29cafb05": 1, "c617b651": 1}

# Axis-only display items per package with units-d (spec r5 K-12).
K12_AXIS_ONLY = {"54a15c8f": 17, "d281c45d": 19, "f4a57267": 19, "183ec63f": 19, "c1897212": 27,
                 "5bb427be": 45, "981d44e9": 45, "1a47f285": 45, "d3e6c00c": 45,
                 "52d48569": 53, "a0ecd8bf": 53, "29cafb05": 53, "c617b651": 53}

# Keys that EXISTING baseline items may gain, from the phase that adds them
# (plan r2 section 5, plan r3 section 10). bodyStatus is not here: every
# 0.1.0 display item has a body display unit, and r2 requires bodyStatus to
# be absent then (C0-r2, Grok / AG-M1B-C0-06 / owner A.1).
NEW_KEYS = {"snapshot": {"C2": {"rootPropertyBlocks"}},
            "stores": {"C2": {"guidRecordCount", "wrapperMagic2", "wrapperLabelCount", "signatureLeafBytes"}},
            **{lvl: {"E1": {"enableTags"}} for lvl in ("parameters", "enums", "io-resources", "tables")}}
ENABLE_TAGS = (["Feature"], ["Resource"])

# Keys that become REQUIRED on existing items at a phase (owner A.8). The
# wrapper keys are required on A_wrapped stores only and forbidden on others.
REQUIRED_KEYS = {"snapshot": {"C2": {"rootPropertyBlocks"}},
                 "stores": {"C2": {"guidRecordCount"}}}
WRAPPER_KEYS = ("wrapperMagic2", "wrapperLabelCount", "signatureLeafBytes")

# The regression contract's closed structure (CHAT-C0-04 / owner A.7).
ENVELOPE_FIELDS = frozenset({"items", "counts", "warnings"})
ITEM_FIELDS = frozenset({"id", "level", "kind", "provenance", "value", "unit", "warnings", "meta"})
COUNT_FIELDS = frozenset({"expected", "discovered", "extracted", "unknown"})

# Frozen C0 baseline identity (owner A.9 / A.10, AG-M1B-C0-04).
BASELINE_MANIFEST_SHA256 = "3dbd4e42209350dfe289acb75eb93d0a53ce3d492cf4ac792dc8848baabe0dad"
BASELINE_ADAPTER_VERSION = "0.1.0"
BASELINE_LIMITS_VERSION = "m1-limits-1"
BASELINE_FILES = 39

def at(phase, since):
    return PHASES.index(phase) >= PHASES.index(since)


# ---------------------------------------------------------- serialization

def item_dict(i):
    """Every attribute of the item (not a fixed list), so a field outside the
    contract is visible to ``diff`` (CHAT-C0-04)."""
    d = dict(vars(i)) if hasattr(i, "__dict__") else {f: getattr(i, f) for f in i.__slots__}
    if isinstance(d.get("warnings"), tuple):
        d["warnings"] = list(d["warnings"])
    return d


def serialize(items, counts, warnings):
    """``items`` is the adapter's item LIST (never a dict keyed by id, which
    would hide duplicates: CHAT-C0-01)."""
    if isinstance(items, dict):
        raise TypeError("serialize needs the item list, not a dict keyed by id")
    return {"items": sorted((item_dict(i) for i in items), key=lambda d: (str(d.get("level")), str(d.get("id")))),
            "counts": counts, "warnings": list(warnings)}


def dump(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def load(b):
    return json.loads(b.decode("utf-8"))


def baseline_name(sha, config):
    return f"{sha[:16]}-{config}.json"


def write_manifest(outdir, files, meta):
    man = dict(meta)
    man["files"] = {n: hashlib.sha256((outdir / n).read_bytes()).hexdigest() for n in sorted(files)}
    (outdir / "MANIFEST.json").write_bytes(dump(man))
    return man


def verify_manifest(outdir, expected_packages=None, pinned=BASELINE_MANIFEST_SHA256):
    """(ok, message, manifest). Owner A.9 / A.10: the manifest's own SHA-256
    is the pinned C0 digest; exactly 39 listed files, each present with its
    hash; no unlisted file in the directory; adapter 0.1.0, limits
    m1-limits-1; configurations exactly CONFIGS; the listed files are
    exactly packages x configurations (``expected_packages``: SHA-256s)."""
    p = pathlib.Path(outdir) / "MANIFEST.json"
    if not p.is_file():
        return False, "baseline manifest absent", None
    raw = p.read_bytes()
    problems = []
    digest = hashlib.sha256(raw).hexdigest()
    if digest != pinned:
        problems.append(f"manifest digest {digest[:16]} is not the pinned C0 digest")
    man = load(raw)
    files = man.get("files", {})
    if len(files) != BASELINE_FILES:
        problems.append(f"{len(files)} listed files, expected {BASELINE_FILES}")
    bad = [n for n, h in files.items()
           if not (p.parent / n).is_file() or hashlib.sha256((p.parent / n).read_bytes()).hexdigest() != h]
    if bad:
        problems.append(f"hash mismatches {bad}")
    unlisted = sorted(q.name for q in p.parent.iterdir() if q.name != "MANIFEST.json" and q.name not in files)
    if unlisted:
        problems.append(f"unlisted files {unlisted}")
    if man.get("adapterVersion") != BASELINE_ADAPTER_VERSION:
        problems.append(f"adapterVersion {man.get('adapterVersion')!r}")
    if man.get("limitsVersion") != BASELINE_LIMITS_VERSION:
        problems.append(f"limitsVersion {man.get('limitsVersion')!r}")
    if man.get("configs") != CONFIGS:
        problems.append("configurations differ from CONFIGS")
    if expected_packages is not None:
        if sorted(man.get("packages", [])) != sorted(expected_packages):
            problems.append("package list differs from the locator")
        want = {baseline_name(sha, c) for sha in expected_packages for c in CONFIGS}
        if set(files) != want:
            problems.append(f"membership: missing {sorted(want - set(files))}, extra {sorted(set(files) - want)}")
    msg = (f"manifest sha256 {digest[:16]}... (pinned: {digest == pinned}); {len(files)} files listed, "
           f"{len(files) - len(bad)} verified; adapter {man.get('adapterVersion')}, limits {man.get('limitsVersion')}"
           + (f"; problems {problems}" if problems else ""))
    return not problems, msg, man


# ------------------------------------------------------------- comparison

def same(a, b):
    """Exact equality: JSON type identical; floats by IEEE-754 bits."""
    if type(a) is not type(b):
        return False
    if isinstance(a, float):
        return struct.pack(">d", a) == struct.pack(">d", b)
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    return a == b


def _keys_since(table, level, phase):
    out = set()
    for since, keys in table.get(level, {}).items():
        if at(phase, since):
            out |= keys
    return out


def _structure(doc, label, out):
    """Closed structure of one serialized output: envelope fields, item
    fields, unique (level, id), count objects (CHAT-C0-01/04, owner A.3/A.5/A.7)."""
    if not isinstance(doc, dict) or set(doc) != ENVELOPE_FIELDS:
        out.append(f"{label}: envelope fields {sorted(doc) if isinstance(doc, dict) else type(doc).__name__}"
                   f" != {sorted(ENVELOPE_FIELDS)}")
        return False
    seen, ok = set(), True
    for d in doc["items"]:
        if not isinstance(d, dict) or set(d) != ITEM_FIELDS:
            out.append(f"{label}: item fields {sorted(d) if isinstance(d, dict) else type(d).__name__}"
                       f" outside the contract")
            ok = False
            continue
        if not isinstance(d["meta"], dict):
            out.append(f"{label}: {d['level']}:{d['id']}: meta is not an object")
            ok = False
        k = (d["level"], d["id"])
        if k in seen:
            out.append(f"{label}: duplicate item identity {k[0]}:{k[1]}")
            ok = False
        seen.add(k)
    if not isinstance(doc["counts"], dict):
        out.append(f"{label}: counts is not an object")
        return False
    for lvl, c in doc["counts"].items():
        if not isinstance(c, dict) or set(c) != COUNT_FIELDS:
            out.append(f"{label}: counts.{lvl} keys {sorted(c) if isinstance(c, dict) else c!r} != {sorted(COUNT_FIELDS)}")
            ok = False
        elif not all(type(v) is int for v in c.values()):
            out.append(f"{label}: counts.{lvl} values are not all integers")
            ok = False
    if not isinstance(doc["warnings"], list):
        out.append(f"{label}: warnings is not a list")
        ok = False
    return ok


LINKED_IO = re.compile(r"DIFF_KNOCK\d+|BRIDGE_\d+|UDIG_PAIR\d+|SERIAL_\d+(_TX|_RX)?|RS232")


def _linked_pins(b, n):
    """Only pins were added, to a linked device that had none."""
    return (isinstance(b, dict) and isinstance(n, dict) and b.get("pins") == [] and bool(n.get("pins"))
            and all(isinstance(p, str) and re.fullmatch(r"[A-Z]\d+", p) for p in n["pins"])
            and bool(LINKED_IO.fullmatch(str(b.get("io")))) and same(dict(n, pins=[]), b))


def _cmp_item(b, n, phase, out):
    key = f"{b['level']}:{b['id']}"
    for f in ("kind", "provenance", "value", "unit", "warnings"):
        if same(b[f], n[f]):
            continue
        if f == "value" and b["level"] == "enrichment-io" and at(phase, "E1") and _linked_pins(b[f], n[f]):
            continue
        out.append(f"{key}: field {f} changed")
    bm, nm = b["meta"], n["meta"]
    for k, v in bm.items():
        if k not in nm:
            out.append(f"{key}: meta.{k} removed")
            continue
        if same(v, nm[k]):
            continue
        if b["level"] == "snapshot" and k == "adapterVersion" and at(phase, "C1") and nm[k] == ("0.3.1" if at(phase, "E1") else "0.2.0"):
            continue
        if b["level"] == "snapshot" and k == "limitsVersion" and at(phase, "C1") and nm[k] == "m1-limits-2":
            continue
        out.append(f"{key}: meta.{k} changed")
    allowed = _keys_since(NEW_KEYS, b["level"], phase)
    for k in nm.keys() - bm.keys():
        if k not in allowed:
            out.append(f"{key}: new meta.{k} not permitted at {phase}")
        elif k == "enableTags" and nm[k] not in ENABLE_TAGS:
            out.append(f"{key}: meta.enableTags {nm[k]!r}")
    # required new metadata at its phase (owner A.8)
    for k in _keys_since(REQUIRED_KEYS, b["level"], phase):
        if k not in nm:
            out.append(f"{key}: meta.{k} required from {phase}")
        elif type(nm[k]) is not int or nm[k] < 1:
            out.append(f"{key}: meta.{k} is not a positive integer")
    if b["level"] == "stores" and at(phase, "C2"):
        wrapped = bm.get("form") == "A_wrapped"
        for k in WRAPPER_KEYS:
            if wrapped and k not in nm:
                out.append(f"{key}: meta.{k} required on an A_wrapped store from {phase}")
            elif wrapped and (type(nm[k]) is not int or nm[k] < 0):
                out.append(f"{key}: meta.{k} is not a non-negative integer")
            elif not wrapped and k in nm:
                out.append(f"{key}: meta.{k} on a store that is not A_wrapped")


def _check_selection(d, cal, out):
    """A new calibration-selections item (CLAR-14, owner A.6)."""
    key = f"{d['level']}:{d['id']}"
    if d["id"] not in cal:
        out.append(f"{key}: calibration selection not among the expected stored selections")
        return
    want = {"kind": "calibration-selection", "provenance": "named", "value": cal[d["id"]], "unit": None,
            "warnings": [], "meta": {"basis": "stored_selection"}}
    for f, v in want.items():
        if not same(d[f], v):
            out.append(f"{key}: {f} is not the required calibration-selection {f}")


def _fixed_io(base):
    """The fixed I/O items a baseline's dictionary implies."""
    return {"fixed-io:" + d["id"] for d in base["items"]
            if d["level"] == "dictionary" and d["meta"].get("category") == "IOResourceConstant"}


def _check_fixed(d, out):
    key = f"{d['level']}:{d['id']}"
    v = d["value"]
    if d["level"] == "io-fixed":
        ok = (d["kind"] == "io-fixed-resource" and d["provenance"] == "named" and isinstance(v, dict)
              and set(v) == {"io"} and isinstance(v["io"], str)
              and same(d["meta"], {"itemRef": d["id"][len("fixed-io:"):], "basis": "firmware_constant"}))
    else:
        ok = d["kind"] == "io-name" and (v is not None) == (d["meta"].get("basis") == "hardware_reference_demonstrated")
    if not ok or d["unit"] is not None or d["warnings"] != []:
        out.append(f"{key}: not a conforming fixed I/O item")


def _check_axis_only(d, axo, out):
    """A new axis-only enrichment-display item (plan r3 section 8, owner A.2/A.6)."""
    key = f"{d['level']}:{d['id']}"
    if d["id"] not in axo:
        out.append(f"{key}: display item not among the expected axis-only tables")
        return
    v, m = d["value"], d["meta"]
    if d["kind"] != "display-conversion" or d["unit"] is not None or d["warnings"] != []:
        out.append(f"{key}: kind/unit/warnings not those of a display item")
    if not isinstance(v, dict) or set(v) != {"body", "axes"} or v["body"] is not None or not isinstance(v["axes"], dict):
        out.append(f"{key}: value is not {{body: null, axes: {{...}}}}")
    if m.get("bodyStatus") != "no_display_unit":
        out.append(f"{key}: bodyStatus is not no_display_unit")
    axes = m.get("axes")
    if not isinstance(axes, dict) or not axes or not all(isinstance(a, dict) and "status" in a for a in axes.values()):
        out.append(f"{key}: meta.axes missing or without per-axis status")
    elif isinstance(v, dict) and isinstance(v.get("axes"), dict) and set(v["axes"]) != set(axes):
        out.append(f"{key}: value.axes and meta.axes name different axes")
    # The C0 contract: on the corpus every axis-only item converts (named,
    # axes_only) and enrichment-display unknown is unchanged.
    if d["provenance"] != "named" or m.get("status") != "axes_only":
        out.append(f"{key}: provenance {d['provenance']!r} status {m.get('status')!r}, required named / axes_only")
    if m.get("itemRef") not in (None, d["id"].split(":", 1)[1]):
        out.append(f"{key}: itemRef does not name the table")


def diff(base, new, phase, cal=None, axo=None, has_units=False):
    """Violations of the regression contract (empty list: conforming).

    ``cal``: the package's expected stored calibration selections
    {item id: value}; ``axo``: the package's expected axis-only display item
    ids. Both are established independently of the adapter at C0 (owner A.6)."""
    out = []
    cal = dict(cal or {})
    axo = set(axo or ())
    if not (_structure(base, "baseline", out) & _structure(new, "output", out)):
        return out
    bi = {(d["level"], d["id"]): d for d in base["items"]}
    ni = {(d["level"], d["id"]): d for d in new["items"]}
    for k in bi.keys() - ni.keys():
        out.append(f"{k[0]}:{k[1]}: item removed")
    added = ni.keys() - bi.keys()
    cal_new = {k[1] for k in added if k[0] == "calibration-selections"}
    disp_new = {k[1] for k in added if k[0] == "enrichment-display"}
    for k in sorted(added):
        d = ni[k]
        if k[0] == "calibration-selections" and at(phase, "E1"):
            _check_selection(d, cal, out)
        elif at(phase, "E1") and (k[0] == "io-fixed" or (k[0] == "enrichment-io-fixed" and has_units)):
            _check_fixed(d, out)
        elif k[0] == "enrichment-display" and at(phase, "E2") and has_units:
            _check_axis_only(d, axo, out)
        else:
            out.append(f"{k[0]}:{k[1]}: new item not permitted at {phase}")
    if at(phase, "E1"):
        want = _fixed_io(base)
        for lvl, ids in (("io-fixed", want),
                         ("enrichment-io-fixed", {"enrichment-io:" + i for i in want} if has_units else set())):
            got = {k[1] for k in added if k[0] == lvl}
            if got != ids:
                out.append(f"{lvl}: identities differ from the firmware constants "
                           f"(missing {len(ids - got)}, unexpected {len(got - ids)})")
    if at(phase, "E1") and cal_new != set(cal):
        out.append(f"calibration-selections: identities differ from the expected stored selections "
                   f"(missing {len(set(cal) - cal_new)}, unexpected {len(cal_new - set(cal))})")
    if at(phase, "E2") and has_units and disp_new != axo:
        out.append(f"enrichment-display: new identities differ from the expected axis-only tables "
                   f"(missing {len(axo - disp_new)}, unexpected {len(disp_new - axo)})")
    for k in bi.keys() & ni.keys():
        _cmp_item(bi[k], ni[k], phase, out)
    # anywhere: values that must occur on 0 corpus items
    for d in new["items"]:
        m = d["meta"]
        if "withheld" in m:
            out.append(f"{d['level']}:{d['id']}: withheld present")
        if "pinsIncomplete" in m:
            out.append(f"{d['level']}:{d['id']}: pinsIncomplete present")
        if m.get("status") == "conversion_out_of_range" or (
                isinstance(m.get("axes"), dict) and any(isinstance(a, dict) and a.get("status") == "conversion_out_of_range"
                                                        for a in m["axes"].values())):
            out.append(f"{d['level']}:{d['id']}: conversion_out_of_range")
    # counts
    bc, nc = base["counts"], new["counts"]
    for lvl in bc.keys() - nc.keys():
        out.append(f"counts.{lvl} removed")
    for lvl in nc.keys() - bc.keys():
        if lvl in ("io-fixed", "enrichment-io-fixed") and at(phase, "E1"):
            its = [d for d in new["items"] if d["level"] == lvl]
            ok_n = sum(1 for d in its if d["value"] is not None)
            want = {"expected": len(its), "discovered": len(its), "extracted": ok_n, "unknown": len(its) - ok_n}
            if not its or not same(nc[lvl], want):
                out.append(f"counts.{lvl} {nc[lvl]} != {want}")
            continue
        if lvl == "calibration-selections" and at(phase, "E1"):
            n = len(cal)
            want = {"expected": n, "discovered": n, "extracted": n, "unknown": 0}
            if not same(nc[lvl], want):
                out.append(f"counts.{lvl} {nc[lvl]} != {want}")
            continue
        out.append(f"counts.{lvl} new level not permitted at {phase}")
    if at(phase, "E1") and cal and "calibration-selections" not in nc:
        out.append("counts.calibration-selections absent")
    for lvl in bc.keys() & nc.keys():
        if same(bc[lvl], nc[lvl]) and not (lvl == "enrichment-display" and at(phase, "E2") and has_units and axo):
            continue
        if lvl == "enrichment-display" and at(phase, "E2") and has_units:
            n = len(axo)
            d = {f: nc[lvl][f] - bc[lvl][f] for f in COUNT_FIELDS}
            if d == {"expected": n, "discovered": n, "extracted": n, "unknown": 0}:
                continue
            out.append(f"counts.{lvl} changed {bc[lvl]} -> {nc[lvl]}; expected +{n} to expected/discovered/extracted, unknown unchanged")
            continue
        out.append(f"counts.{lvl} changed {bc[lvl]} -> {nc[lvl]}")
    if not same(base["warnings"], new["warnings"]):
        out.append("warnings changed")
    return out


def expected_for(sha, config, expected_new):
    """The package's expected new items, from the C0-pinned expected-new-items
    file (local, git-ignored; its digest is pinned in the ledger)."""
    p = sha[:8]
    e = expected_new["packages"][p]
    return {"cal": e["calibrationSelections"],
            "axo": e["axisOnly"] if CONFIGS[config] else [],
            "has_units": bool(CONFIGS[config])}
