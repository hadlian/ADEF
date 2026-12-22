#!/usr/bin/env python3
"""M1-B: MoTeC M1 package adapter ``motec-m1-pkg`` (adef/adapters/motec_m1_*).

Suites, in the order of the M1-B test specification revision 3
(local/.../run-018/M1B-TEST-SPEC-r3.md):

  N  negative             N01-N45   synthetic, always run
  P  positive             P01-P10   synthetic, always run
  C  store selection      C-01-C-09 synthetic, always run
  G  firmware GUID        G-01-G-04 synthetic, always run
  S  SecurityGroups       S-01-S-06 synthetic, always run
  H  hardware reference   H-01-H-13 synthetic references, always run
  U  units reference      U-01-U-11 synthetic references, always run
  J  strict JSON          J-01-J-04 synthetic, always run
  E  enrichment split     E-01-E-04 synthetic + repository scan, always run
  X  additional           X-01-X-02 detect() and archive header fields
  GV generator validity   one Garage cross-check (SKIP if Garage is absent)
  K  corpus conformance   K-01-K-11 local corpus only; reported as NOT RUN,
                          never PASS, when the locator is absent (N44)

Every synthetic package and reference is invented by tests/m1_synth.py at
run time; no proprietary byte is committed or needed. The K suite reads a
git-ignored locator (local/motec-m1/m1b-corpus-locator.json, or the path in
ADEF_M1_CORPUS_LOCATOR); each file is opened only after its SHA-256 matches
the locator and is absent from the holdout lock. H1/H2 are never opened.

Superseded specification items (D-5, D-6, R-22; plan r4) are tested in their
adapted form and labelled "adapted" in the output: N26, N27, N29, N43, P03,
P06, K-04 (replaced by K-10).

Corrective phase (C0-C5, plan r3, spec r6): tests/m1_corrective_tests.py
adds the r5/r6 tests; tests/m1_phase_ledger.json gives each test its owning
phase and failing-before (FB) expectation; ``--phase`` classifies every
result as PASS / BASELINE-PASS / XFAIL / STOP / FAIL (plan r3 section 1,
C0 clarification CLAR-01) and states whether the phase gate is met.

Usage:
    python tests/run_motec_m1_tests.py               # all suites, raw results
    python tests/run_motec_m1_tests.py --no-corpus   # K suite NOT RUN
    python tests/run_motec_m1_tests.py --phase C0    # ledger classification and gate
    python tests/run_motec_m1_tests.py --write-baselines   # C0 only: frozen 0.1.0 outputs

The adapter is registered since Product Integration 02; its use through the
registry is tested in tests/run_extract_tests.py, not here.
"""
from __future__ import annotations

import ast
import builtins
import contextlib
import hashlib
import importlib.util
import io
import json
import math
import os
import pathlib
import re
import struct
import subprocess
import sys
import tempfile
import tracemalloc
import xml.etree.ElementTree as ET
from fractions import Fraction

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.dont_write_bytecode = True

import m1_synth as M  # noqa: E402
from adef.adapters import motec_m1_adapter as A  # noqa: E402
from adef.adapters import motec_m1_container as C  # noqa: E402
from adef.adapters import motec_m1_dictionary as D  # noqa: E402
from adef.adapters import motec_m1_reference as R  # noqa: E402
from adef.adapters import motec_m1_store as S  # noqa: E402
from adef.core import envelope as core_envelope  # noqa: E402
from adef.core.envelope import canonical_bytes  # noqa: E402

RESULTS = []
H1H2 = {"3d0bad127fd65d6eec4de876af8de7867ab104e9fc7a0cf4380dd893c1ecc202",
        "5ace8740d2b7cbd2dd457776f6c686980163223c9df3ee75363c121f2354b1d1"}
TMP = pathlib.Path(tempfile.mkdtemp(prefix="adef-m1-test-"))
_CORE_IDENTITY = (core_envelope.canonical_bytes, core_envelope.build_envelope,
                  core_envelope.compute_coverage, json.dumps)
_LOCATOR_TOUCHED = []


def report(tid, label, passed, measured, status=None):
    status = status or ("PASS" if passed else "FAIL")
    RESULTS.append((tid, label, status, measured))
    print(f"[{status}] {tid}  {label}")
    print(f"       {measured}")


TESTS = []


def test(tid, label):
    def deco(f):
        TESTS.append((tid, label, f))
        return f
    return deco


# ----------------------------------------------------------------- helpers

def ext(b, refs=None, limits=C.LIMITS):
    items, counts, warns, _ = A.extract_bytes(b, references=refs, limits=limits)
    return {i.id: i for i in items}, counts, warns


def refusal(b, refs=None, limits=C.LIMITS):
    try:
        A.extract_bytes(b, references=refs, limits=limits)
    except C.M1Refusal as e:
        return e
    return None


def refused(b, code, layer=None, copy_code=None, copy_index=None):
    e = refusal(b)
    if e is None:
        return False, "not refused"
    ok = e.code == code and (layer is None or e.layer == layer)
    if copy_code is not None:
        ok = ok and any(c["code"] == copy_code and (copy_index is None or c["index"] == copy_index)
                        for c in e.copies)
    return ok, f"code={e.code} layer={e.layer} copies={e.copies}"


def write(name, data):
    p = TMP / name
    p.write_bytes(data)
    return str(p)


def mandatory_bytes(items):
    return canonical_bytes({"items": [dict(id=i.id, level=i.level, value=i.value, meta=i.meta,
                                           provenance=i.provenance, unit=i.unit)
                                      for i in sorted(items.values(), key=lambda x: x.id)
                                      if not i.level.startswith("enrichment")]})


def flip(b, i=1):
    b = bytearray(b)
    b[i] ^= 0x5A
    return bytes(b)


def mutate_sg(target, **change):
    def m(chunks):
        out = []
        for c in chunks:
            if c["sg"] == target:
                c = dict(c)
                for k, v in change.items():
                    c[k] = v(c) if callable(v) else v
            out.append(c)
        return out
    return m


def corrupt_data(sg=0):
    return mutate_sg(sg, check_data=lambda c: c["data"], data=lambda c: flip(c["data"]))


def snapshot(items):
    return items["snapshot"].meta


def refs(units=None, system=None):
    r = {}
    if units is not None:
        r["units"] = write("units-%s.xml" % hashlib.sha256(units).hexdigest()[:8], units)
    if system is not None:
        r["system"] = write("sys-%s.m1sys" % hashlib.sha256(system).hexdigest()[:8], system)
    return r


@contextlib.contextmanager
def compat(records):
    old = R.load_compatibility
    R.load_compatibility = lambda path=None: records
    try:
        yield
    finally:
        R.load_compatibility = old


def hw_record(items, sys_bytes, rid="syn-1", **over):
    sysref = R.load_system(write("rec.m1sys", sys_bytes))
    s = snapshot(items)
    r = {"id": rid, "board": s["boardType"], "systemVersion": sysref["systemVersion"],
         "referenceSha256": sysref["sha256"], "hardwareXmlSha256": sysref["hardwareXmlSha256"],
         "tuneConfigXmlSha256": s["tuneConfigXmlSha256"], "firmwareGuid": s["firmwareGuid"]}
    r.update(over)
    return r


def io_spec(words, **kw):
    s = M.spec(**kw)
    for i, v in enumerate(words):
        s["words"][0x38 + 4 * i] = M.u32(v)
    return s


def io_names(spec_, sys_bytes, records=None, rec_over=None):
    b = M.build(spec_)
    base, _, _ = ext(b)
    recs = [hw_record(base, sys_bytes, **(rec_over or {}))] if records is None else records
    with compat({"hardware": recs, "units": []}):
        items, counts, warns = ext(b, refs(system=sys_bytes))
    return items, counts, warns, base


SYS = M.m1sys(M.hardware_xml())


# ======================================================== N: negative tests

@test("N01", "truncated file -> container_truncated")
def n01():
    b = M.build(M.spec())
    return refused(b[:len(b) // 2], "container_truncated", "container")


@test("N02", "record length overruns parent -> container_malformed")
def n02():
    b = bytearray(M.build(M.spec()))
    pat = b"Mo" + struct.pack(">HBBHI", 0, 2, 1, 0x44, 16) + M.GUID
    i = bytes(b).find(pat)
    struct.pack_into(">I", b, i + 8, 17)
    return refused(bytes(b), "container_malformed", "container")


@test("N03", "excessive nesting -> container_depth_exceeded")
def n03():
    return refused(M.build(M.spec(wrap_depth=40)), "container_depth_exceeded", "container")


@test("N04", "archive not zlib -> archive_unreadable")
def n04():
    b = bytearray(M.build(M.spec(archive=True)))
    b[20] = 0x00
    return refused(bytes(b), "archive_unreadable", "container")


@test("N05", "TuneConfig missing -> dictionary_missing")
def n05():
    return refused(M.build(M.spec(no_tuneconfig=True)), "dictionary_missing", "dictionary")


@test("N06", "TuneConfig not parseable (validly re-wrapped) -> dictionary_unparseable")
def n06():
    bad = b'<?xml version="1.0"?>\n<TuneConfig><Broken></TuneConfig>'
    return refused(M.build(M.spec(tuneconfig=bad)), "dictionary_unparseable", "dictionary")


@test("N07", "no calibration chunk set -> no_calibration_copy")
def n07():
    return refused(M.build(M.spec(stores=[{"form": "A_wrapped", "chunks": []}])),
                   "no_calibration_copy", "store")


@test("N08", "md5 check failure -> REFUSE-COPY chunk_check_failed")
def n08():
    s = M.spec(stores=[{"form": "A_wrapped", "mutate": corrupt_data(0)}])
    return refused(M.build(s), "calibration_copy_invalid", "store", "chunk_check_failed", 0)


@test("N09", "crc32 failure in copy A of two -> calibration_copy_invalid (D-2)")
def n09():
    s = M.two_store_spec()
    s["stores"][0].update(kinds={0: "crc32", 1: "crc32"}, mutate=corrupt_data(1))
    return refused(M.build(s), "calibration_copy_invalid", "store", "chunk_check_failed", 0)


@test("N10", "crc32_68 failure in copy B -> calibration_copy_invalid (D-2)")
def n10():
    s = M.two_store_spec()
    s["stores"][1].update(kinds={0: "crc32_68", 1: "crc32_68"}, mutate=corrupt_data(0))
    return refused(M.build(s), "calibration_copy_invalid", "store", "chunk_check_failed", 1)


@test("N11", "68-byte header matching neither schema -> unverified_header")
def n11():
    m = mutate_sg(0, header=lambda c: struct.pack(">I", 0) + bytes(range(1, 65)))
    return refused(M.build(M.spec(stores=[{"form": "A_wrapped", "mutate": m}])),
                   "calibration_copy_invalid", "store", "unverified_header", 0)


@test("N12", "12-byte header -> unknown_header_length")
def n12():
    m = mutate_sg(0, header=lambda c: M.header("crc32", 0, c["data"]) + bytes(4))
    return refused(M.build(M.spec(stores=[{"form": "A_wrapped", "mutate": m}])),
                   "calibration_copy_invalid", "store", "unknown_header_length", 0)


@test("N13", "non-zero header pad with valid check -> header_pad_nonzero (md5 and crc32_68)")
def n13():
    out = []
    for kind, pos in (("md5", 40), ("crc32_68", 60)):
        def h(c, kind=kind, pos=pos):
            x = bytearray(M.header(kind, c["base"], c["data"]))
            x[pos] = 1
            return bytes(x)
        s = M.spec(stores=[{"form": "A_wrapped", "mutate": mutate_sg(0, header=h)}])
        out.append(refused(M.build(s), "calibration_copy_invalid", "store", "header_pad_nonzero", 0))
    return all(o[0] for o in out), "; ".join(o[1] for o in out)


def _layout(groups, size, image_size):
    return M.spec(groups=groups, section_size=size, image_size=image_size)


@test("N14", "gap between chunks (SecurityGroups valid) -> image_gap")
def n14():
    s = _layout([(0, (0, 0x80)), (1, (0xA0, 0x1A0)), (2, (0, 0))], 0x180, 0x1A0)
    return refused(M.build(s), "calibration_copy_invalid", "store", "image_gap", 0)


@test("N15", "overlapping chunks with valid checks -> image_overlap")
def n15():
    s = _layout([(0, (0, 0x80)), (1, (0x70, 0x170)), (2, (0, 0))], 0x180, 0x180)
    return refused(M.build(s), "calibration_copy_invalid", "store", "image_overlap", 0)


@test("N16", "image not at zero -> image_not_at_zero")
def n16():
    s = _layout([(0, (0x10, 0x90)), (1, (0x90, 0x190)), (2, (0, 0))], 0x180, 0x190)
    return refused(M.build(s), "calibration_copy_invalid", "store", "image_not_at_zero", 0)


def _item_status(extra, iid):
    s = M.spec()
    s["items"].append(extra)
    items, counts, _ = ext(M.build(s))
    return items[iid], counts


@test("N17", "item beyond image -> ITEM offset_out_of_image, no value")
def n17():
    it, counts = _item_status(M.P("Eng.Far", "f32", 0x200), "Eng.Far")
    ok = (it.meta["status"] == "offset_out_of_image" and it.value is None
          and it.provenance == "unknown" and counts["parameters"]["unknown"] == 1)
    return ok, f"status={it.meta['status']} value={it.value} unknown={counts['parameters']['unknown']}"


@test("N18", "unknown value type -> ITEM unsupported_type")
def n18():
    it, _ = _item_status(M.P("Eng.Half", "f16", 0x154), "Eng.Half")
    return it.meta["status"] == "unsupported_type" and it.value is None, it.meta["status"]


def _differ_spec():
    s = M.two_store_spec()
    wb = dict(s["words"])
    wb[0x04] = M.s32(77)                         # parameter Eng.Count
    wb[0x74] = M.f32(21.5)                       # table Tab.One body
    wb[0x4C + 8] = M.u32(0x6202)                 # I/O Io.Out.Resource word 2
    s["stores"][1]["image"] = M.make_image(wb, s["image_size"])
    return s


@test("N19", "copies differ (D-5) -> B selected, committed_store, exactly 3 disclosed")
def n19():
    items, _, warns = ext(M.build(_differ_spec()))
    want = {"Eng.Count", "Tab.One", "Io.Out.Resource"}
    have = {k for k, i in items.items() if "otherCopy" in i.meta}
    w = [x for x in warns if x.startswith("copies_differ_committed_selected")]
    ok = (snapshot(items)["selectionBasis"] == "committed_store" and snapshot(items)["selectedStore"] == 1
          and have == want and len(w) == 1 and w[0].endswith(",".join(sorted(want)))
          and items["Eng.Count"].value == 77 and items["Eng.Count"].meta["otherCopy"]["value"] == -5
          and items["Eng.Count"].meta["otherCopy"]["meta"]["rawWord"] == "0xFFFFFFFB"
          and items["Tab.One"].value["body"][1] == 21.5
          and items["Tab.One"].meta["otherCopy"]["value"]["body"][1] == 20.0
          and items["Io.Out.Resource"].meta["otherCopy"]["value"]["words"] == [0, 0, 0, 0, 0]
          and not any("ambiguous" in json.dumps(i.meta) for i in items.values()))
    return ok, f"disclosed={sorted(have)} warning={w}"


@test("N20", "unknown copy form (same-depth x-chain) -> unknown_copy_form, snapshot refused")
def n20():
    s = M.two_store_spec()
    s["stores"][0] = {"form": "chain", "chain": (0x00, 0x07, 0x42, 0x07, 0x41)}
    return refused(M.build(s), "calibration_copy_invalid", "store", "unknown_copy_form", 0)


@test("N21", "more than two copies -> unexpected_copy_count")
def n21():
    s = M.two_store_spec()
    s["stores"].append({"form": "B_plain"})
    return refused(M.build(s), "unexpected_copy_count", "store")


@test("N22", "two B_plain copies -> copy_forms_not_distinct")
def n22():
    s = M.two_store_spec()
    s["stores"][0] = dict(s["stores"][1])
    return refused(M.build(s), "copy_forms_not_distinct", "store")


@test("N23", "NaN on a used axis site -> status nonfinite, raw retained")
def n23():
    items, _, _ = ext(M.build(M.spec()))
    it = items["Tab.NanSite"]
    st = it.value["axes"]["x"]["stored"][0]
    return (it.meta["status"] == "nonfinite" and st == {"nonfinite": "nan", "raw": "0x7FC00000"}
            and it.value["axes"]["x"]["usedSites"] == 1), f"{it.meta['status']} {st}"


@test("N24", "outside validator, non-zero -> value kept, outside_validator_nonzero")
def n24():
    it = ext(M.build(M.spec()))[0]["Eng.Ceiling"]
    return it.value == 500.0 and it.meta["status"] == "outside_validator_nonzero", it.meta["status"]


@test("N25", "outside validator, zero -> outside_validator_zero_unexplained, never plausible")
def n25():
    it = ext(M.build(M.spec()))[0]["Eng.Floor"]
    return (it.value == 0.0 and it.meta["status"] == "outside_validator_zero_unexplained"), it.meta["status"]


@test("N26", "(adapted, D-6) cross-firmware naming -> names withheld")
def n26():
    other = M.spec()
    other["items"].append(M.P("Eng.Other", "f32", 0x154))
    rec_other = hw_record(ext(M.build(other))[0], SYS)
    items, _, _, _ = io_names(M.spec(), SYS, records=[rec_other])
    e = items["enrichment-io:Io.In.Resource"]
    return (e.value is None and e.meta["basis"] == "compatibility_not_established"), e.meta["basis"]


@test("N27", "(adapted, R-22) unexplained I/O words -> five raw words, no heuristic id")
def n27():
    items = ext(M.build(io_spec([0x6101, 0, 0x6201, 0, 0x6103])))[0]
    it = items["Io.In.Resource"]
    ok = (it.value == {"words": [0x6101, 0, 0x6201, 0, 0x6103], "assigned": True}
          and it.meta["slotHandles"] == {"din": 0x6101, "ain": 0x6201, "cfg": 0x6103}
          and not any("resource" in k.lower() and "id" in k.lower() for k in it.meta))
    return ok, f"{it.value} {it.meta}"


@test("N28", "Base 2 table -> not-in-package, counted separately")
def n28():
    items, counts, _ = ext(M.build(M.spec()))
    it = items["Tab.Remote"]
    return (it.level == "not-in-package" and it.meta["base"] == 2 and counts["not-in-package"]["expected"] == 1
            and counts["tables"]["expected"] == 8), f"{it.level} {it.meta}"


@test("N29", "(adapted, D-10) display unit: none in mandatory; dADV labelled by evidence only")
def n29():
    b = M.build(M.spec())
    items = ext(b)[0]
    mand = items["Eng.Advance"]
    with compat({"hardware": [], "units": []}):
        e = ext(b, refs(units=M.UNITS_XML))[0]["enrichment-display:Eng.Advance"]
    ok = ("display" not in json.dumps(mand.meta).lower() and mand.value == -12.800000190734863
          and e.meta["status"] == "manufacturer_documented")
    return ok, f"mandatory meta keys={sorted(mand.meta)} enrichment status={e.meta['status']}"


@test("N30", "no encrypted section -> decodes normally")
def n30():
    b = M.build(M.spec())
    items, counts, _ = ext(b)
    return b":Encrypt" not in b and counts["parameters"]["extracted"] == 14, "decoded"


@test("N31", "opaque 0F/35 fields zeroed -> identical items")
def n31():
    a = ext(M.build(M.spec()))[0]
    z = ext(M.build(M.spec(opaque=bytes(16))))[0]
    strip = {"sourceSha256", "treeSha256"}
    sa = {k: v for k, v in snapshot(a).items() if k not in strip}
    sz = {k: v for k, v in snapshot(z).items() if k not in strip}
    da = {k: v for k, v in a.items() if k != "snapshot"}
    dz = {k: v for k, v in z.items() if k != "snapshot"}
    same = mandatory_bytes(da) == mandatory_bytes(dz) and sa == sz
    return same, "identical apart from source/tree hashes" if same else "differ"


@test("N32", "identity binding; no path, name or comment in output")
def n32():
    p = write("Some Person Name - VIN123.m1pkg", M.build(M.spec()))
    env = A.run(p)
    c = env["content"]
    s = [i for i in c["items"] if i["id"] == "snapshot"][0]["meta"]
    text = json.dumps(c)
    ok = (c["adapter"] == "motec-m1-pkg" and c["adapterVersion"] == A.ADAPTER_VERSION
          and len(c["sourceSha256"]) == 64 and len(s["tuneConfigXmlSha256"]) == 64
          and len(s["tuneConfigPayloadSha256"]) == 64
          and s["tuneConfigXmlSha256"] != s["tuneConfigPayloadSha256"]
          and s["firmwareName"] == "Synthetic Firmware" and s["firmwareVersion"] == "00.00.0001"
          and "Some Person" not in text and "VIN123" not in text and str(TMP) not in text
          and TMP.name not in text)
    return ok, f"hashes present; firmware={s['firmwareName']} {s['firmwareVersion']}"


@test("N33", "holdout guard: refused before any unwrap/decompress/parse; lock holds H1/H2")
def n33():
    b = M.build(M.spec(archive=True))
    sha = hashlib.sha256(b).hexdigest()
    calls = []
    saved = (C.unwrap, C.Tree, D.load, S.discover, C.load_holdout_lock)

    def spy(name, f):
        def w(*a, **k):
            calls.append(name)
            return f(*a, **k)
        return w
    C.unwrap, C.Tree = spy("unwrap", C.unwrap), spy("Tree", C.Tree)
    D.load, S.discover = spy("dictionary", D.load), spy("stores", S.discover)
    C.load_holdout_lock = lambda path=None: frozenset({sha})
    try:
        e = refusal(b)
    finally:
        C.unwrap, C.Tree, D.load, S.discover, C.load_holdout_lock = saved
    shipped = C.load_holdout_lock()
    ok = e is not None and e.code == "holdout_locked" and e.layer == "lock" and not calls and H1H2 <= shipped
    return ok, f"code={e and e.code} calls_after_lock={calls} shipped_lock_has_H1_H2={H1H2 <= shipped}"


@test("N34", "negative dictionary offset -> ITEM invalid_offset, no negative indexing")
def n34():
    it, _ = _item_status(M.P("Eng.Neg", "f32", -8), "Eng.Neg")
    return it.meta["status"] == "invalid_offset" and it.value is None, it.meta["status"]


@test("N35", "chunk base near 2^32 -> image_size_exceeds_limit before allocation")
def n35():
    s = _layout([(0, (0, 0x80)), (1, (0xFFFFFF00, 0xFFFFFF80)), (2, (0, 0))], 0x100, 0x100)
    b = M.build(s)
    tracemalloc.start()
    r = refused(b, "calibration_copy_invalid", "store", "image_size_exceeds_limit", 0)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return r[0] and peak < 32 << 20, f"{r[1]} peak={peak} B (< 32 MiB; the refused image would be ~4 GiB)"


@test("N36", "excessive / negative table dimensions -> ITEM table_dimensions_invalid")
def n36():
    out = []
    for n in (4096, -1):
        it, _ = _item_status(M.T("Tab.Huge", M.AX(None, "f32", 0x154),
                                 {"x": M.AX(n, "f32", 0x154), "y": M.AX(4096, "f32", 0x154)}), "Tab.Huge")
        out.append(it.meta["status"])
    return out == ["table_dimensions_invalid"] * 2, str(out)


@test("N37", "duplicate item path / conflicting enum id -> dictionary_duplicate_identity")
def n37():
    s = M.spec()
    s["items"].append(M.P("Eng.Count", "s32", 0x154))
    a = refused(M.build(s), "dictionary_duplicate_identity", "dictionary")
    s2 = M.spec()
    s2["enums"].append(("1", {"name": "Dup", "items": [(5, "X")]}))
    b = refused(M.build(s2), "dictionary_duplicate_identity", "dictionary")
    return a[0] and b[0], f"{a[1]} | {b[1]}"


@test("N38", "truncated I/O record -> ITEM incomplete_record, not unassigned")
def n38():
    it, _ = _item_status(M.IO("Io.Edge", 0x180 - 8), "Io.Edge")
    return it.meta["status"] == "incomplete_record" and it.value is None, it.meta["status"]


@test("N39", "unsupported type f64 -> ITEM unsupported_type, no u32 default")
def n39():
    it, _ = _item_status(M.P("Eng.Wide", "f64", 0x154), "Eng.Wide")
    return it.meta["status"] == "unsupported_type" and it.value is None, it.meta["status"]


@test("N40", "decompression limits / truncation / trailing data, bounded memory")
def n40():
    lim = dict(C.LIMITS, tree_bytes=1 << 20)
    tree = M.build_tree(M.spec())
    bomb = b"Mo" + bytes(4 << 20)
    res = []
    tracemalloc.start()
    for data in (M.archive(bomb), M.archive(bomb, declared=100)):
        e = refusal(data, limits=lim)
        res.append(e and e.code)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    z = __import__("zlib").compress(tree)
    e2 = refusal(M.archive(tree, zdata=z[:-10]))
    e3 = refusal(M.archive(tree, zdata=z + b"GARBAGE!"))
    res += [e2 and e2.code, e3 and e3.code]
    want = ["archive_limit_exceeded", "archive_limit_exceeded", "archive_truncated", "archive_trailing_data"]
    return res == want and peak < 12 << 20, f"{res} peak={peak} B"


@test("N41", "invalid-copy fallback: each check kind x each position -> refused (D-2)")
def n41():
    out = []
    for kind in ("md5", "crc32", "crc32_68"):
        for pos in (0, 1):
            s = M.two_store_spec()
            s["stores"][pos].update(kinds={0: kind, 1: kind}, mutate=corrupt_data(0))
            r = refused(M.build(s), "calibration_copy_invalid", "store", "chunk_check_failed", pos)
            out.append(r[0])
    return all(out) and len(out) == 6, f"{sum(out)}/6"


@test("N42", "hash-prefix collision of TuneConfig SHA-256 -> no names")
def n42():
    base = ext(M.build(M.spec()))[0]
    real = snapshot(base)["tuneConfigXmlSha256"]
    fake = real[:16] + ("0" if real[16] != "0" else "1") + real[17:]
    items, _, _, _ = io_names(M.spec(), SYS, rec_over={"tuneConfigXmlSha256": fake})
    e = items["enrichment-io:Io.In.Resource"]
    return e.value is None and e.meta["basis"] == "compatibility_not_established", e.meta["basis"]


@test("N43", "(adapted, D-5 s3.4) no item is ever ambiguous; metadata-only difference is identical")
def n43():
    s = M.two_store_spec()
    s["stores"][0]["kinds"] = {0: "md5", 1: "md5"}
    s["stores"][1]["kinds"] = {0: "crc32", 1: "crc32_68"}
    a = ext(M.build(s))[0]
    b = ext(M.build(_differ_spec()))[0]
    ok = (snapshot(a)["selectionBasis"] == "stores_identical"
          and not any("otherCopy" in i.meta for i in a.values())
          and snapshot(b)["selectionBasis"] == "committed_store"
          and all(i.value is not None for k, i in b.items() if i.level in ("parameters", "tables", "io-resources"))
          and not any("ambiguous" in json.dumps(i.meta) for i in list(a.values()) + list(b.values())))
    return ok, f"(a) {snapshot(a)['selectionBasis']} (b) {snapshot(b)['selectionBasis']}"


@test("N44", "no proprietary fixtures: synthetic suites ran without the corpus; K reports NOT RUN")
def n44():
    k = k_suite(None, dry=True)
    ok = not _LOCATOR_TOUCHED and all(r[2] == "NOT RUN" for r in k) and len(k) == len(K_TESTS)
    return ok, f"locator touched before K suite: {bool(_LOCATOR_TOUCHED)}; K without locator: {len(k)} NOT RUN"


@test("N45", "privacy at the boundary: private leaves never read or emitted")
def n45():
    s = M.spec(private=True)
    b = M.build(s)
    read = []
    orig = C.Tree.leaf_bytes

    def spy(self, node):
        v = orig(self, node)
        read.append(v)
        return v
    C.Tree.leaf_bytes = spy
    try:
        p = write("priv.m1pkg", b)
        env = A.run(p)
        s2 = M.spec(private=True)
        s2["stores"][0]["guid"] = bytes(16)
        e = refusal(M.build(s2))
    finally:
        C.Tree.leaf_bytes = orig
    text = json.dumps(env) + str(e) + repr(e.__dict__)
    leaked = [t for t in M.PRIVATE_TOKENS if t in text]
    read_priv = [t for t in M.PRIVATE_TOKENS if any(t.encode() in r for r in read)]
    return not leaked and not read_priv and e.code == "firmware_guid_mismatch", \
        f"emitted={leaked} read_into_adapter={read_priv} refusal={e.code}"


# ======================================================== P: positive tests

@test("P01", "each supported type, big-endian, exact")
def p01():
    it = ext(M.build(M.spec()))[0]
    adv = struct.unpack(">f", bytes.fromhex("C14CCCCD"))[0]
    ok = (it["Eng.Advance"].value == adv and it["Eng.Advance"].meta["rawWord"] == "0xC14CCCCD"
          and it["Eng.Count"].value == -5 and it["Eng.Mask"].value == 0xFFFFFFFE
          and it["Eng.Mode"].value == -1 and it["Eng.Mode"].meta["enumName"] == "Off"
          and it["Eng.Mode"].level == "enums"
          and it["Eng.Scale"].value == 123456789 and it["Eng.Scale"].meta["scaleExponent"] == -7
          and it["Eng.Scale"].meta["derived"]["value"] == 123456789 / 10 ** 7
          and math.copysign(1, it["Eng.NegZero"].value) == -1)
    return ok, f"f32={it['Eng.Advance'].value!r} s32=-5 u32=0xFFFFFFFE enum=-1/Off s32e7 raw kept; -0.0 kept"


@test("P02", "each header kind (md5, crc32, crc32_68) assembles the image")
def p02():
    out = []
    img = M.make_image(M.DEFAULT_WORDS(), 0x180)
    for kind in ("md5", "crc32", "crc32_68"):
        items = ext(M.build(M.spec(stores=[{"form": "A_wrapped", "kinds": {0: kind, 1: kind}}])))[0]
        st = items["store:0"].meta
        out.append(st["checkKinds"] == [kind] and st["imageSha256"] == hashlib.sha256(img).hexdigest())
    return all(out), f"{out} (failing-check cases: N08-N10, N41)"


@test("P03", "(adapted, D-5 names) single copy / identical copies -> single_store / stores_identical")
def p03():
    a = snapshot(ext(M.build(M.spec()))[0])["selectionBasis"]
    b = snapshot(ext(M.build(M.two_store_spec()))[0])["selectionBasis"]
    return (a, b) == ("single_store", "stores_identical"), f"{a}, {b}"


@test("P04", "tables: MaxSites strides for addressed, enum-fixed and disabled axes; 3D")
def p04():
    it = ext(M.build(M.spec()))[0]
    two, three = it["Tab.Two"].value, it["Tab.Three"].value
    ok = (len(two["body"]) == 6 and two["body"][(0 * 2 + 1) * 3 + 2] == 6.0
          and two["axes"]["x"]["kind"] == "enum_fixed" and two["axes"]["x"]["sites"] == [0, 1, 2]
          and two["axes"]["x"]["siteNames"] == ["First", "Second", "Third"]
          and len(three["body"]) == 8 and three["body"][(1 * 2 + 1) * 2 + 1] == 17.0
          and three["axes"]["z"]["disabled"] and three["axes"]["z"]["usedSites"] == 1
          and three["axes"]["z"]["usedSitesBasis"] == "axis_disabled_in_objs_prop"
          and it["Tab.Three"].meta["usedCells"] == 4)
    return ok, f"Tab.Two cells={len(two['body'])} Tab.Three cells={len(three['body'])} z disabled"


@test("P05", "padding kinds retained; used count labelled inferred")
def p05():
    it = ext(M.build(M.spec()))[0]
    got = {k: it[k].value["axes"]["x"]["padding"] for k in
           ("Tab.One", "Tab.Pad", "Tab.NanPad", "Tab.Other", "Tab.Pos")}
    got["Tab.Three.z"] = it["Tab.Three"].value["axes"]["z"]["padding"]
    got["Tab.Two.y"] = it["Tab.Two"].value["axes"]["y"]["padding"]
    want = {"Tab.One": "neg_infinity", "Tab.Pad": "repeat_last", "Tab.NanPad": "nan",
            "Tab.Other": "other", "Tab.Pos": "pos_infinity", "Tab.Three.z": "zero", "Tab.Two.y": "none"}
    basis = it["Tab.Pad"].value["axes"]["x"]["usedSitesBasis"]
    return got == want and basis == "strictly_increasing_prefix_inferred", f"{got} basis={basis}"


@test("P06", "(adapted, R-22) I/O record: five raw words, slot handles, slot 3 raw")
def p06():
    it = ext(M.build(M.spec()))[0]
    a, u = it["Io.In.Resource"], it["Io.Out.Resource"]
    ok = (a.value == {"words": [0x6101, 0, 0x6201, 0, 0], "assigned": True} and a.meta["slot3"] == 0
          and a.meta["slotHandles"] == {"din": 0x6101, "ain": 0x6201}
          and u.value["assigned"] is False and u.meta["status"] == "unassigned")
    return ok, f"{a.value} {a.meta}"


@test("P07", "coverage reconciles exactly to the synthetic dictionary per category")
def p07():
    p = write("cov.m1pkg", M.build(M.spec()))
    env = A.run(p)
    cov = env["content"]["coverage"]
    _, counts, _ = ext(M.build(M.spec()))
    want = dict(M.DEFAULT_COUNTS, stores=1, snapshot=1)
    got = {k: v["expected"] for k, v in counts.items()}
    ok = got == want and all(v["unknown"] == 0 for v in counts.values()) \
        and env["content"]["extractionStatus"] == "complete"
    return ok, f"expected={got} status={env['content']['extractionStatus']} coverage keys={sorted(cov)[:4]}"


@test("P08", "determinism: identical content hash across runs and processes")
def p08():
    p = write("det.m1pkg", M.build(M.two_store_spec()))
    h1 = A.run(p)["runMetadata"]["contentHash"]
    h2 = A.run(p)["runMetadata"]["contentHash"]
    code = ("import sys;sys.path.insert(0,%r);from adef.adapters import motec_m1_adapter as A;"
            "print(A.run(%r)['runMetadata']['contentHash'])" % (str(ROOT), p))
    env = dict(os.environ, PYTHONHASHSEED="12345")
    h3 = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env,
                        cwd=str(TMP)).stdout.strip()
    return h1 == h2 == h3, f"{h1[:16]} x3"


@test("P09", "archive and plain forms of one package -> identical items")
def p09():
    a = ext(M.build(M.spec()))[0]
    b = ext(M.build(M.spec(archive=True)))[0]
    sa = {k: v for k, v in snapshot(a).items() if k not in ("sourceSha256", "container")}
    sb = {k: v for k, v in snapshot(b).items() if k not in ("sourceSha256", "container")}
    da = {k: v for k, v in a.items() if k != "snapshot"}
    db = {k: v for k, v in b.items() if k != "snapshot"}
    ok = mandatory_bytes(da) == mandatory_bytes(db) and sa == sb and snapshot(b)["container"] == "m1pkg-archive"
    return ok, "identical (treeSha256 equal)"


@test("P10", "adef/core unchanged; core manufacturer-free")
def p10():
    d = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "adef/core"], cwd=ROOT).returncode
    u = subprocess.run(["git", "status", "--porcelain", "--", "adef/core"], cwd=ROOT,
                       capture_output=True, text=True).stdout.strip()
    hits = [str(p) for p in (ROOT / "adef" / "core").rglob("*.py")
            if re.search(r"motec|m1pkg", p.read_text(encoding="utf-8"), re.I)]
    reg = re.search(r"motec_m1", (ROOT / "adef" / "adapters" / "__init__.py").read_text(), re.I)
    return d == 0 and not u and not hits and bool(reg), \
        f"git diff rc={d} untracked/modified='{u}' manufacturer hits={hits} registered={bool(reg)}"


# =================================================== C: store selection (D-5)

def _committed(value):
    s = M.two_store_spec()
    s["stores"][1]["committed"] = M.u32prop_raw(value) if isinstance(value, bytes) else value
    return s


@test("C-01", "identical copies, committed on B -> stores_identical")
def c01():
    return snapshot(ext(M.build(M.two_store_spec()))[0])["selectionBasis"] == "stores_identical", "ok"


@test("C-02", "differing copies, committed on B -> committed_store with provenance")
def c02():
    it = ext(M.build(_differ_spec()))[0]
    s = snapshot(it)
    ok = (s["selectionBasis"] == "committed_store" and s["selectedStore"] == 1
          and "D-5" in s["selectionEvidence"] and it["store:1"].meta["selected"]
          and not it["store:0"].meta["selected"] and it["store:1"].meta["committed"] == "0201000000")
    return ok, f"{s['selectionBasis']} evidence='{s['selectionEvidence']}'"


@test("C-03", "two copies, no committed marker -> store_state_unrecognised")
def c03():
    s = M.two_store_spec()
    s["stores"][1].pop("committed")
    return refused(M.build(s), "store_state_unrecognised", "store")


@test("C-04", "committed value 02 00 00 00 00 -> store_state_unrecognised")
def c04():
    return refused(M.build(_committed(bytes.fromhex("0200000000"))), "store_state_unrecognised", "store")


@test("C-05", "committed on both stores / on A only -> store_state_unrecognised")
def c05():
    s = M.two_store_spec()
    s["stores"][0]["committed"] = M.u32prop_raw(M.COMMITTED)
    a = refused(M.build(s), "store_state_unrecognised", "store")
    s["stores"][1].pop("committed")
    b = refused(M.build(s), "store_state_unrecognised", "store")
    return a[0] and b[0], f"{a[1]} | {b[1]}"


@test("C-06", "committed property duplicated within B -> store_state_unrecognised")
def c06():
    s = M.two_store_spec()
    s["stores"][1]["props"] = [M.prop("committed", M.u32prop_raw(M.COMMITTED))]
    return refused(M.build(s), "store_state_unrecognised", "store")


@test("C-07", "committed value of unexpected length / type byte -> store_state_unrecognised")
def c07():
    a = refused(M.build(_committed(bytes.fromhex("020100000000"))), "store_state_unrecognised", "store")
    b = refused(M.build(_committed(bytes.fromhex("0301000000"))), "store_state_unrecognised", "store")
    return a[0] and b[0], f"{a[1]} | {b[1]}"


@test("C-08", "single A store: definitive single_store; with a marker -> refused")
def c08():
    a = snapshot(ext(M.build(M.spec()))[0])["selectionBasis"]
    s = M.spec(stores=[{"form": "A_wrapped", "committed": M.u32prop_raw(M.COMMITTED)}])
    b = refused(M.build(s), "store_state_unrecognised", "store")
    return a == "single_store" and b[0], f"{a} | {b[1]}"


@test("C-09", "unsupported store structure -> unsupported_store_structure")
def c09():
    out = []
    for st in ({"form": "chain", "chain": (0x00, 0x07, 0x07, 0x07)},           # extra wrapper level
               {"form": "chain", "chain": (0x00, 0x07, 0x41, 0x07, 0x41, 0x07)}):  # deeper x-chain
        s = M.two_store_spec()
        s["stores"][0] = st
        out.append(refused(M.build(s), "unsupported_store_structure", "store"))
    s = M.two_store_spec()
    s["stores"][1]["chunks"] = []                                            # store with no chunks
    out.append(refused(M.build(s), "unsupported_store_structure", "store"))
    return all(o[0] for o in out), " | ".join(o[1] for o in out)


# ======================================================== G: firmware GUID

@test("G-01", "store GUID != firmware GUID -> firmware_guid_mismatch")
def g01():
    return refused(M.build(M.spec(stores=[{"form": "A_wrapped", "guid": bytes(16)}])),
                   "firmware_guid_mismatch", "store")


@test("G-02", "GUID missing in a store / in the firmware bundle -> firmware_guid_missing")
def g02():
    a = refused(M.build(M.spec(stores=[{"form": "A_wrapped", "guid": None}])), "firmware_guid_missing", "store")
    b = refused(M.build(M.spec(fw_guid=None)), "firmware_guid_missing", "store")
    return a[0] and b[0], f"{a[1]} | {b[1]}"


@test("G-03", "two GUID leaves in one store -> firmware_guid_duplicate")
def g03():
    a = refused(M.build(M.spec(stores=[{"form": "A_wrapped", "extra_guid": M.GUID}])),
                "firmware_guid_duplicate", "store")
    b = refused(M.build(M.spec(fw_guid_extra=M.GUID)), "firmware_guid_duplicate", "store")
    return a[0] and b[0], f"{a[1]} | {b[1]}"


@test("G-04", "GUID of wrong length -> firmware_guid_malformed")
def g04():
    a = refused(M.build(M.spec(stores=[{"form": "A_wrapped", "guid": bytes(15)}])),
                "firmware_guid_malformed", "store")
    b = refused(M.build(M.spec(fw_guid=bytes(17))), "firmware_guid_malformed", "store")
    return a[0] and b[0], f"{a[1]} | {b[1]}"


# ====================================================== S: SecurityGroups

def _sg(mutate):
    return M.build(M.spec(stores=[{"form": "A_wrapped", "mutate": mutate}]))


@test("S-01", "chunk index not in TuneConfig -> security_group_unknown")
def s01():
    return refused(_sg(mutate_sg(1, sg=7)), "calibration_copy_invalid", "store", "security_group_unknown", 0)


@test("S-02", "chunk bounds != group bounds -> security_group_bounds_mismatch")
def s02():
    return refused(_sg(mutate_sg(1, data=lambda c: c["data"][:-4])), "calibration_copy_invalid", "store",
                   "security_group_bounds_mismatch", 0)


@test("S-03", "non-empty group without a chunk -> security_group_missing_chunk")
def s03():
    return refused(_sg(lambda cs: [c for c in cs if c["sg"] != 1]), "calibration_copy_invalid", "store",
                   "security_group_missing_chunk", 0)


@test("S-04", "two chunks with one index -> security_group_duplicate")
def s04():
    return refused(_sg(lambda cs: cs + [dict(cs[0])]), "calibration_copy_invalid", "store",
                   "security_group_duplicate", 0)


@test("S-05", "chunk for an empty group -> security_group_empty_with_chunk")
def s05():
    return refused(_sg(lambda cs: cs + [{"sg": 2, "base": 0, "data": bytes(4), "kind": "md5"}]),
                   "calibration_copy_invalid", "store", "security_group_empty_with_chunk", 0)


@test("S-06", ".ecu_cal missing / Size != sum of groups -> dictionary_sections_invalid")
def s06():
    a = refused(M.build(M.spec(no_section=True)), "dictionary_sections_invalid", "dictionary")
    b = refused(M.build(M.spec(section_size=0x200)), "dictionary_sections_invalid", "dictionary")
    return a[0] and b[0], f"{a[1]} | {b[1]}"


# ================================================= H: hardware reference

@test("H-01", "no reference -> no enrichment-io level; mandatory unchanged")
def h01():
    items, counts, _ = ext(M.build(M.spec()))
    return "enrichment-io" not in counts and not any(k.startswith("enrichment") for k in items), "absent"


@test("H-02", "board absent from reference -> board_absent")
def h02():
    items, _, _, _ = io_names(M.spec(board=8), SYS)
    b = {i.meta["basis"] for k, i in items.items() if i.level == "enrichment-io"}
    return b == {"board_absent"}, str(b)


@test("H-03", "no matching record (older or newer reference version) -> compatibility_not_established")
def h03():
    out = []
    for v in ("09.09.08.0001", "09.09.10.0001"):
        newer = M.m1sys(M.hardware_xml(), version=v)
        items, _, _, base = io_names(M.spec(), newer, records=[hw_record(ext(M.build(M.spec()))[0], SYS)])
        e = items["enrichment-io:Io.In.Resource"]
        out.append(e.meta["basis"] == "compatibility_not_established" and e.value is None
                   and items["Io.In.Resource"].value == base["Io.In.Resource"].value)
    items, _, _, _ = io_names(M.spec(), SYS, records=[])
    out.append(items["enrichment-io:Io.In.Resource"].meta["basis"] == "compatibility_not_established")
    return all(out), str(out)


@test("H-04", "package system version not locatable -> names withheld (L-14)")
def h04():
    items, _, _, _ = io_names(M.spec(system_version=None), SYS)
    e = items["enrichment-io:Io.In.Resource"]
    return e.value is None and e.meta["basis"] == "system_version_unlocatable", e.meta["basis"]


@test("H-05", "handle present only in another slot's table -> unresolved_handle")
def h05():
    items, _, _, _ = io_names(io_spec([0x6201, 0, 0, 0, 0]), SYS)
    e = items["enrichment-io:Io.In.Resource"]
    return e.value is None and e.meta["basis"] == "unresolved_handle", e.meta["basis"]


@test("H-06", "slots resolve to different io -> slots_disagree")
def h06():
    items, _, _, _ = io_names(io_spec([0x6101, 0, 0x6202, 0, 0]), SYS)
    e = items["enrichment-io:Io.In.Resource"]
    return e.value is None and e.meta["basis"] == "slots_disagree", e.meta["basis"]


@test("H-07", "slot 3 non-zero -> slot3_nonzero_unexplained; words unchanged")
def h07():
    items, _, _, _ = io_names(io_spec([0x6101, 0, 0x6201, 5, 0]), SYS)
    e = items["enrichment-io:Io.In.Resource"]
    return (e.value is None and e.meta["basis"] == "slot3_nonzero_unexplained"
            and items["Io.In.Resource"].value["words"] == [0x6101, 0, 0x6201, 5, 0]), e.meta["basis"]


@test("H-08", "reference defines one handle twice with different io -> reference_conflict")
def h08():
    devs = ('<device device_type="devA"><io_din index="1" io="X1"/><io_din index="1" io="X2"/></device>'
            '<device device_type="devB"><io_ain index="1" io="X1"/></device>')
    sysb = M.m1sys(M.hardware_xml(devices=devs))
    items, _, _, base = io_names(M.spec(), sysb)
    e = items["enrichment-io:Io.In.Resource"]
    return (e.meta["basis"] == "reference_conflict" and e.value is None
            and mandatory_bytes(items) == mandatory_bytes(base)), e.meta["basis"]


@test("H-09", "malformed / oversized / non-UTF-8 / bad .m1sys tree -> reference rejected; mandatory unchanged")
def h09():
    b = M.build(M.spec())
    base = ext(b)[0]
    out = []
    cases = [(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><hardware/>', "reference_unparseable"),
             (b"\xff\xfe<hardware><broken", "reference_unparseable"),
             (b"<hardware><unclosed></hardware>", "reference_unparseable"),
             (M.m1sys(M.hardware_xml())[:-40] + bytes(8), "reference_container_invalid")]
    for data, code in cases:
        items, _, warns = ext(b, {"system": write("bad-%d.m1sys" % len(out), data)})
        w = [x for x in warns if x.startswith("reference_system_unusable")]
        out.append(w == ["reference_system_unusable: " + code]
                   and mandatory_bytes(items) == mandatory_bytes(base))
    try:
        R.load_system(write("big.xml", M.hardware_xml()), dict(C.LIMITS, m1sys_bytes=100))
        out.append(False)
    except R.ReferenceError_ as e:
        out.append(e.code == "reference_limit_exceeded")
    return all(out), str(out)


@test("H-10", "positive: din/ain, dout, cfg handles; global io inheritance; pins")
def h10():
    got = []
    for words in ([0x6101, 0, 0x6201, 0, 0], [0, 0x6102, 0, 0, 0], [0, 0, 0, 0, 0x6103]):
        items, _, _, _ = io_names(io_spec(words), SYS)
        e = items["enrichment-io:Io.In.Resource"]
        got.append((e.meta["basis"], e.value))
    want = [("hardware_reference_demonstrated", {"io": "X1", "display": "Synthetic Input 1", "pins": ["A3"]}),
            ("hardware_reference_demonstrated", {"io": "X2", "display": "Synthetic Input 2", "pins": ["B7"]}),
            ("hardware_reference_demonstrated", {"io": "G1", "display": "Global Line 1", "pins": []})]
    return got == want, str(got)


@test("H-11", "matching record -> names, pins, basis and record id cited")
def h11():
    items, counts, warns, _ = io_names(M.spec(), SYS, rec_over={"id": "syn-record-7"})
    e = items["enrichment-io:Io.In.Resource"]
    ok = (e.meta["basis"] == "hardware_reference_demonstrated" and e.meta["compatibilityRecord"] == "syn-record-7"
          and e.value["pins"] == ["A3"] and counts["enrichment-io"]["expected"] == 1
          and "enrichment-io:Io.Out.Resource" not in items)
    return ok, f"{e.value} record={e.meta['compatibilityRecord']}"


@test("H-12", "reference one byte different / GUID differs / board differs -> not established")
def h12():
    base = ext(M.build(M.spec()))[0]
    rec = hw_record(base, SYS)
    out = []
    near = M.m1sys(M.hardware_xml().replace(b"<ecus>", b"<ecus> "))
    items, _, _, _ = io_names(M.spec(), near, records=[rec])
    out.append(items["enrichment-io:Io.In.Resource"].meta["basis"])
    for over in ({"firmwareGuid": "00" * 16}, {"board": 8}):
        items, _, _, _ = io_names(M.spec(), SYS, records=[dict(rec, **over)])
        out.append(items["enrichment-io:Io.In.Resource"].meta["basis"])
    return out == ["compatibility_not_established"] * 3, str(out)


@test("H-13", "D-7: env vars and install-like files ignored with references=None; no stray reads")
def h13():
    inst = TMP / "ProgramData" / "MoTeC" / "M1" / "System"
    inst.mkdir(parents=True, exist_ok=True)
    (inst / "09.09.09.0009.m1sys").write_bytes(SYS)
    (TMP / "units.xml").write_bytes(M.UNITS_XML)
    p = write("d7.m1pkg", M.build(M.spec()))
    opened = []
    orig = builtins.open

    def spy(f, *a, **k):
        opened.append(os.path.abspath(str(f)))
        return orig(f, *a, **k)
    saved = {k: os.environ.get(k) for k in ("ADEF_M1_UNITS", "ADEF_M1_SYSTEM", "MOTEC_M1_SYSTEM", "ProgramData")}
    os.environ.update({"ADEF_M1_UNITS": str(TMP / "units.xml"), "ADEF_M1_SYSTEM": str(inst),
                       "MOTEC_M1_SYSTEM": str(inst), "ProgramData": str(TMP / "ProgramData")})
    builtins.open = spy
    try:
        res = A.extract(p, references=None)
    finally:
        builtins.open = orig
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    lock = os.path.abspath(C._LOCK_PATH)
    stray = [f for f in opened if f not in (os.path.abspath(p), lock)]
    levels = {i.level for i in res[0]}
    return not stray and not any(lv.startswith("enrichment") for lv in levels), f"opened={len(opened)} stray={stray}"


# ===================================================== U: units reference

def _disp(items, iid):
    return items["enrichment-display:" + iid]


def _units_items(spec_=None, records=None, units=M.UNITS_XML):
    b = M.build(spec_ or M.spec())
    with compat({"hardware": [], "units": records or []}):
        items, counts, warns = ext(b, refs(units=units))
    return items, counts, warns, ext(b)[0]


def _record_for(units, pairs):
    return [{"id": "syn-units", "unitsSha256": hashlib.sha256(units).hexdigest(),
             "nativelyObserved": [{"from": a, "to": b} for a, b in pairs]}]


@test("U-01", "no units reference -> no enrichment-display level")
def u01():
    items, counts, _ = ext(M.build(M.spec()))
    return "enrichment-display" not in counts, "absent"


@test("U-02", "angle: deg->dBTDC/dADV exact negation; deg->dRTD/dATDC identity; dADV natively_observed by record")
def u02():
    s = M.spec()
    s["items"] += [M.P("Eng.Retard", "f32", 0x00, "deg", display=("dRTD", "1")),
                   M.P("Eng.After", "f32", 0x00, "deg", display=("dATDC", "1"))]
    items, _, _, _ = _units_items(s, _record_for(M.UNITS_XML, [("deg", "dADV")]))
    st = struct.unpack(">f", bytes.fromhex("C14CCCCD"))[0]
    adv, btdc = _disp(items, "Eng.Advance"), _disp(items, "Eng.Trim")
    rtd, atdc = _disp(items, "Eng.Retard"), _disp(items, "Eng.After")
    ok = (adv.value == -st and adv.meta["formula"]["k"] == "-1" and adv.meta["status"] == "natively_observed"
          and btdc.meta["formula"]["k"] == "-1" and btdc.meta["status"] == "manufacturer_documented"
          and rtd.value == st and atdc.value == st and rtd.meta["formula"]["k"] == "1")
    return ok, f"dADV={adv.value!r} ({adv.meta['status']}) dRTD={rtd.value!r} dATDC={atdc.value!r}"


@test("U-03", "temperature: 100 C -> 212 F; 0 C -> 273.15 K")
def u03():
    items = _units_items()[0]
    f, k = _disp(items, "Eng.Temp"), _disp(items, "Eng.Coolant")
    return f.value == 212.0 and k.value == 273.15, f"{f.value!r} F (k={f.meta['formula']['k']}, c={f.meta['formula']['c']}); {k.value!r} K"


def verify_formula(meta, stored, display):
    k, c = Fraction(meta["formula"]["k"]), Fraction(meta["formula"]["c"])
    return float(k) * stored + float(c) == display


@test("U-04", "offset unit %Trim (scalar 100, offset -100): ratio 1.05 -> 5 (f32-exact)")
def u04():
    items = _units_items()[0]
    d = _disp(items, "Eng.Lambda")
    st = items["Eng.Lambda"].value
    ok = (d.meta["formula"]["k"] == "100" and d.meta["formula"]["c"] == "-100"
          and d.value == 100.0 * st - 100.0 and abs(d.value - 5) < 1e-5)
    return ok, f"stored f32 {st!r} -> {d.value!r}"


@test("U-05", "truncated-constant composition deg/s->rpm recorded with formula; wrong formulas detected")
def u05():
    items = _units_items()[0]
    d = _disp(items, "Eng.Speed")
    k = Fraction("9.5492965855") / Fraction("5.7295779e1")
    t = _disp(items, "Eng.Temp")
    bad_sign = dict(d.meta, formula=dict(d.meta["formula"], k=str(-k)))
    bad_off = dict(t.meta, formula=dict(t.meta["formula"], c="0"))
    ok = (d.value == float(k) * 6000.0 and d.value != 1000.0 and Fraction(d.meta["formula"]["k"]) == k
          and verify_formula(d.meta, 6000.0, d.value) and not verify_formula(bad_sign, 6000.0, d.value)
          and verify_formula(t.meta, 100.0, t.value) and not verify_formula(bad_off, 100.0, t.value))
    return ok, f"6000 deg/s -> {d.value!r} rpm (no silent rounding to 1000)"


@test("U-06", "different quantities / unknown symbol -> quantity_mismatch / unit_unknown, no value")
def u06():
    s = M.spec()
    s["items"] += [M.P("Eng.Odd", "f32", 0x00, "deg", display=("kPa", "1")),
                   M.P("Eng.Unk", "f32", 0x00, "zz", display=("deg", "1"))]
    items = _units_items(s)[0]
    a, b = _disp(items, "Eng.Odd"), _disp(items, "Eng.Unk")
    return (a.meta["status"], a.value, b.meta["status"], b.value) == (
        "quantity_mismatch", None, "unit_unknown", None), f"{a.meta['status']}, {b.meta['status']}"


@test("U-07", "non-finite stored value -> structured non-finite display, never a number")
def u07():
    s = M.spec()
    s["words"][0x20] = M.NEG_INF
    items = _units_items(s)[0]
    d = _disp(items, "Eng.Trim")
    one = _disp(items, "Tab.One").value
    ok = d.value == {"nonfinite": "neg_infinity", "raw": "0xFF800000"} and isinstance(one["axes"]["x"][3], dict)
    return ok, f"{d.value} axis tail={one['axes']['x'][3]}"


@test("U-08", "stored 0.0 with k=-1 -> display +0.0; stored value and raw unchanged")
def u08():
    items = _units_items()[0]
    d = _disp(items, "Eng.Trim")
    ok = (d.value == 0.0 and math.copysign(1, d.value) == 1 and items["Eng.Trim"].value == 0.0
          and math.copysign(1, items["Eng.Trim"].value) == 1 and items["Eng.Trim"].meta["rawWord"] == "0x00000000")
    return ok, f"display={d.value!r}"


@test("U-09", "DisplayDPS 1 on 12.800000190734863 -> unrounded, displayDps metadata")
def u09():
    d = _disp(_units_items()[0], "Eng.Advance")
    return d.value == 12.800000190734863 and d.meta["displayDps"] == "1", f"{d.value!r} dps={d.meta['displayDps']}"


@test("U-10", "composition from decimal strings: k = -1 exactly (Fraction)")
def u10():
    u = R.load_units(write("u10.xml", M.UNITS_XML))
    pair, err = R.resolve_pair(u, "deg", "dADV")
    k, c = R.compose(*pair)
    return k == Fraction(-1) and c == 0 and isinstance(k, Fraction), f"k={k} c={c}"


@test("U-11", "stored values never altered by enrichment (every U case)")
def u11():
    out = []
    for sp in (M.spec(), M.two_store_spec()):
        items, _, _, base = _units_items(sp)
        out.append(mandatory_bytes(items) == mandatory_bytes(base))
    return all(out), str(out)


# ========================================================== J: strict JSON

@test("J-01", "axis tail 0xFF800000 -> padding neg_infinity, structured cells with raw")
def j01():
    ax = ext(M.build(M.spec()))[0]["Tab.One"].value["axes"]["x"]
    return ax["padding"] == "neg_infinity" and ax["stored"][3] == {"nonfinite": "neg_infinity",
                                                                    "raw": "0xFF800000"}, str(ax["stored"])


@test("J-02", "+inf and NaN payloads -> pos_infinity / nan, raw bit-exact")
def j02():
    it = ext(M.build(M.spec()))[0]
    a = it["Tab.Pos"].value["axes"]["x"]["stored"][1]
    b = it["Tab.NanPad"].value["axes"]["x"]["stored"][2]
    c = it["Eng.Spare"].value
    ok = (a == {"nonfinite": "pos_infinity", "raw": "0x7F800000"}
          and b == {"nonfinite": "nan", "raw": "0x7FC00000"} and c == {"nonfinite": "nan", "raw": "0x7FA00001"})
    return ok, f"{a} {b} {c}"


@test("J-03", "whole envelope strict JSON; no NaN/Infinity token in any output")
def j03():
    p = write("j03.m1pkg", M.build(M.two_store_spec()))
    rp = refs(units=M.UNITS_XML, system=SYS)
    env = A.run(p, rp)
    text = json.dumps(env, allow_nan=False)
    out = TMP / "j03.json"
    out.write_text(text, encoding="utf-8")
    raw = out.read_text(encoding="utf-8")
    bad = re.findall(r"(?<![\w\"])(NaN|-?Infinity)(?![\w\"])", raw)
    return not bad, f"{len(raw)} bytes, bare tokens={bad}"


@test("J-04", "core encoding unchanged and not monkey-patched")
def j04():
    now = (core_envelope.canonical_bytes, core_envelope.build_envelope,
           core_envelope.compute_coverage, json.dumps)
    return now == _CORE_IDENTITY, "core functions identical"


# ===================================================== E: enrichment split

@test("E-01", "with vs without references: mandatory items, levels and coverage identical")
def e01():
    b = M.build(M.two_store_spec())
    base, cb, _ = ext(b)
    full, cf, _ = ext(b, refs(units=M.UNITS_XML, system=SYS))
    mand = {k: v for k, v in cf.items() if not k.startswith("enrichment")}
    return mandatory_bytes(full) == mandatory_bytes(base) and mand == cb and \
        {"enrichment-io", "enrichment-display"} <= set(cf), f"levels={sorted(cf)}"


@test("E-02", "reference change: only enrichment items and their referenceSha256 change")
def e02():
    b = M.build(M.spec())
    u2 = M.UNITS_XML.replace(b'<Alias Symbol="degree"/>', b'<Alias Symbol="degree"/><Alias Symbol="dg"/>')
    a = ext(b, refs(units=M.UNITS_XML))[0]
    c = ext(b, refs(units=u2))[0]
    ha = {i.meta["referenceSha256"] for i in a.values() if i.level == "enrichment-display"}
    hc = {i.meta["referenceSha256"] for i in c.values() if i.level == "enrichment-display"}
    return mandatory_bytes(a) == mandatory_bytes(c) and len(ha) == len(hc) == 1 and ha != hc, "ok"


@test("E-03", "every enrichment item refers to an existing mandatory item")
def e03():
    items = ext(M.build(M.spec()), refs(units=M.UNITS_XML, system=SYS))[0]
    enr = [i for i in items.values() if i.level.startswith("enrichment")]
    bad = [i.id for i in enr if i.meta["itemRef"] not in items or items[i.meta["itemRef"]].level.startswith("enrichment")]
    return enr and not bad, f"{len(enr)} enrichment items, dangling={bad}"


# Generic signatures of manufacturer reference files; corpus-specific names
# (firmware, vehicles) are read from the git-ignored locator when present.
SIGNATURES = (b"Analogue Voltage Input", b"Half Bridge Output", b"noNamespaceSchemaLocation",
              b"<SI2Unit Scalar=\"57.29", b"device_iogroup")
PROPRIETARY_EXT = (".m1pkg", ".m1pkg-archive", ".m1sys", ".m1cfg", ".m1prj")


@test("E-04", "repository scan: no MoTeC file, reference content or corpus name committed")
def e04():
    ls = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                        capture_output=True, text=True).stdout.split("\n")
    files = [f for f in ls if f and not f.startswith(("local/", "vendor/"))]
    bad_ext = [f for f in files if f.lower().endswith(PROPRIETARY_EXT)]
    known = set(H1H2)
    cpt = json.load(open(ROOT / "adef" / "adapters" / "motec_m1_compatibility.json", encoding="utf-8"))
    for r in cpt["hardware"]:
        known |= {r["referenceSha256"], r["hardwareXmlSha256"]}
    known |= {r["unitsSha256"] for r in cpt["units"]}
    scope = [f for f in files if f.startswith(("adef/", "tests/", "tools/motec_m1"))]
    sigs = list(SIGNATURES)
    lp = ROOT / "local" / "motec-m1" / "m1b-corpus-locator.json"
    if lp.is_file():
        sigs += [x.encode() for x in json.loads(lp.read_text(encoding="utf-8")).get("privacySignatures", [])]
    hash_hits, sig_hits = [], []
    for f in scope:
        p = ROOT / f
        if not p.is_file():
            continue
        data = p.read_bytes()
        if hashlib.sha256(data).hexdigest() in known:
            hash_hits.append(f)
        if f.startswith(("adef/", "tests/")):
            sig_hits += [f"{f}:#{n}" for n, s in enumerate(sigs) if s in data and f != "tests/run_motec_m1_tests.py"]
    return not bad_ext and not hash_hits and not sig_hits, \
        f"files={len(scope)} ext={bad_ext} hash={hash_hits} signatures={sig_hits}"


# ============================================= X: additional (not in spec r3)

@test("X-01", "detect(): both package forms recognised; other files rejected")
def x01():
    ok = [A.detect(write("d.m1pkg", M.build(M.spec()))),
          A.detect(write("d.m1pkg-archive", M.build(M.spec(archive=True)))),
          not A.detect(write("d.txt", M.build(M.spec()))),
          not A.detect(write("e.m1pkg", b"PK\x03\x04 not a package")),
          not A.detect(str(TMP / "missing.m1pkg"))]
    return all(ok), str(ok)


@test("X-02", "archive header fields validated: magic, header length, declared tail")
def x02():
    tree = M.build_tree(M.spec())
    a = bytearray(M.archive(tree))
    bad_mo = bytes(a[:4]) + b"XX" + bytes(a[6:])
    bad_start = bytes(a[:9]) + (8).to_bytes(3, "big") + bytes(a[12:])
    bad_tail = M.archive(tree, tail=5)
    got = [getattr(refusal(x), "code", None) for x in (bad_mo, bad_start, bad_tail, b"NOTM1" + bytes(20))]
    want = ["archive_unreadable", "archive_unreadable", "archive_truncated", "container_not_m1"]
    return got == want, str(got)


# ===================================================== generator validity

def gv01():
    g = ROOT / "vendor" / "garage-snapshot" / "parsers" / "motec_m1pkg.py"
    if not g.is_file():
        report("GV-01", "synthetic package cross-checked by Garage (read-only)", False,
               "SKIPPED: Garage snapshot absent", status="SKIP")
        return
    spec = importlib.util.spec_from_file_location("garage_motec_m1pkg", g)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    s = M.spec(archive=True)
    b = M.build(s)
    raw = mod.unwrap(b)
    top = list(mod.records(raw, 0, len(raw)))
    tc = mod.tune_config(raw)
    ok = (raw == M.build_tree(s) and len(top) == 1 and top[0]["x"] == 0x0E
          and tc == M.tuneconfig_payload(s))
    report("GV-01", "synthetic package cross-checked by Garage (read-only)", ok,
           f"Garage unwrap/records/tune_config agree: top x=0x{top[0]['x']:02X}, TuneConfig {len(tc)} B")


# =================================== corrective tests (spec r5/r6), C0-C5

import m1_corrective_tests as CT  # noqa: E402

R3_SYNTH_IDS = [t[0] for t in TESTS]        # r3 tests, registered above
CT.register(globals())


# =========================================================== K: corpus suite

K_TESTS = ["K-01", "K-02", "K-03", "K-04", "K-05", "K-06", "K-07", "K-08", "K-09", "K-10", "K-11"]


def load_locator(no_corpus):
    if no_corpus:
        return None
    p = pathlib.Path(os.environ.get("ADEF_M1_CORPUS_LOCATOR")
                     or ROOT / "local" / "motec-m1" / "m1b-corpus-locator.json")
    _LOCATOR_TOUCHED.append(str(p))
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


class Corpus:
    def __init__(self, loc):
        self.loc = loc
        self.lock = C.load_holdout_lock()
        self._cache = {}

    def _checked(self, entry):
        data = open(entry["path"], "rb").read()
        h = hashlib.sha256(data).hexdigest()
        if h != entry["sha256"]:
            raise RuntimeError("corpus file hash mismatch")
        if h in self.lock or h in H1H2:
            raise RuntimeError("holdout file listed in the locator")
        return data

    def pkg(self, k, refs_=None):
        key = (k, json.dumps(refs_, sort_keys=True))
        if key not in self._cache:
            data = self._checked(self.loc["packages"][k])
            self._cache[key] = ext(data, refs_)
        return self._cache[key]

    def raw(self, k):
        return self._checked(self.loc["packages"][k])

    def export(self, k):
        e = self.loc["exports"][k]
        return ET.fromstring(self._checked(e))

    def ref(self, k):
        e = self.loc["references"][k]
        self._checked(e)
        return e["path"]


def _idx(items):
    idx = {}
    for k, i in items.items():
        if i.level in ("parameters", "enums", "io-resources", "tables", "dictionary", "not-in-package"):
            idx.setdefault(k, i)
            if k.endswith(".Value"):
                idx.setdefault(k[:-6], i)
    return idx


def _cell_eq(typ, text, v):
    t = (text or "").strip()
    if isinstance(v, dict):
        f = float(t)
        return ((v["nonfinite"] == "nan" and f != f) or (v["nonfinite"] == "pos_infinity" and f == math.inf)
                or (v["nonfinite"] == "neg_infinity" and f == -math.inf))
    if typ == "f32":
        return isinstance(v, float) and float(t) == v
    if typ in ("s32", "u32", "s32e7", "enum"):
        return isinstance(v, int) and (int(t, 16) if t.lower().startswith("0x") else int(float(t))) == v
    return False


def compare_export(items, root):
    """K-03 exact comparison of every exported cell (enum-indexed axes
    included) and every parameter, enum and I/O assignment."""
    idx = _idx(items)
    r = {"param": [0, 0], "enum": [0, 0], "io": [0, 0], "cells": [0, 0], "enumAxisCells": 0,
         "proxyNotExtracted": 0, "firmwareFixed": 0, "unmatched": [], "mism": []}
    for p in root.iter("Parameter"):
        name = p.get("Name")
        c = p.find("Cell")
        typ, text = c.get("Type"), (c.text or "").strip()
        it = idx.get(name) or idx.get(name + ".Value")
        if it is None:
            if name.endswith(".Calibration.Proxy"):
                r["proxyNotExtracted"] += 1
            else:
                r["unmatched"].append(name)
            continue
        if it.level == "dictionary":
            r["firmwareFixed"] += 1
            continue
        if it.level == "io-resources":
            ok = (text == "Not in Use") == (not it.value["assigned"])
            k = "io"
        elif typ == "enum":
            ok, k = text == it.meta.get("enumName"), "enum"
        else:
            ok, k = _cell_eq(typ, text, it.value), "param"
        r[k][0 if ok else 1] += 1
        if not ok:
            r["mism"].append(name)
    for t in root.iter("Table"):
        name = t.get("Name")
        it = idx.get(name) or idx.get(name + ".Value")
        if it is None or it.level != "tables":
            r["unmatched"].append(name)
            continue
        v = it.value
        nx = v["axes"]["x"]["maxSites"] if "x" in v["axes"] else 1
        ny = v["axes"]["y"]["maxSites"] if "y" in v["axes"] else 1
        for role in ("X", "Y", "Z"):
            e = t.find(role)
            if e is None:
                continue
            a = v["axes"][role.lower()]
            typ = e.find("Cells").get("Type")
            cells = e.find("Cells").findall("Cell")
            if len(cells) != a["maxSites"]:
                r["mism"].append(f"{name}:{role}:count")
            for c in cells:
                i = int(c.get("Site").split(",")["XYZ".index(role)])
                if a["kind"] == "enum_fixed":
                    ok = int(float(c.text)) == a["sites"][i]
                    r["enumAxisCells"] += 1
                else:
                    ok = _cell_eq(typ, c.text, a["stored"][i])
                r["cells"][0 if ok else 1] += 1
                if not ok:
                    r["mism"].append(f"{name}:{role}:{i}")
        b = t.find("Body/Cells")
        typ = b.get("Type")
        for c in b.findall("Cell"):
            x, y, z = (int(q) for q in c.get("Site").split(","))
            ok = _cell_eq(typ, c.text, v["body"][(z * ny + y) * nx + x])
            r["cells"][0 if ok else 1] += 1
            if not ok:
                r["mism"].append(f"{name}:body:{x},{y},{z}")
    return r


K_EXPORTS = {"V01": "V01", "V02": "V02", "V03": "V03", "V04": "V04", "V06": "V06"}
K03_CELLS = {"V01": 16865, "V02": 30606, "V03": 36439, "V04": 41810, "V06": 39451}


def k01(cp):
    W = pathlib.Path(cp.loc["evidence"]["probeDecodes"])
    names = cp.loc.get("probeDecodeNames", {})
    stat = {"decoded_plausible": "plausible", "decoded_nonfinite": "nonfinite",
            "decoded_outside_validator_zero_unexplained": "outside_validator_zero_unexplained",
            "decoded_outside_validator_nonzero": "outside_validator_nonzero",
            "decoded_assigned": "assigned", "decoded_unassigned": "unassigned"}

    def same(a, b):
        if isinstance(b, dict):
            return isinstance(a, float) and ((b["nonfinite"] == "nan" and a != a) or
                                             (b["nonfinite"] == "neg_infinity" and a == -math.inf) or
                                             (b["nonfinite"] == "pos_infinity" and a == math.inf))
        if isinstance(a, float) and isinstance(b, float):
            return a == b and math.copysign(1, a) == math.copysign(1, b)
        return a == b
    tot = {"compared": 0, "mismatch": 0, "statusDiff": 0, "enumAxesProbeUndecoded": 0}
    amb = {}
    for k in cp.loc["packages"]:
        items = cp.pkg(k)[0]
        sel = snapshot(items)["selectedStore"]
        pr = json.loads((W / (names.get(k, k) + ".json")).read_text(encoding="utf-8"))
        for it in pr["items"]:
            r = it
            if it.get("status") == "ambiguous_copies_differ":       # production difference 1 (D-5)
                r = dict(it)
                r.update({a: b for a, b in it["by_copy"][sel].items() if a not in ("copy_index", "form")})
                amb[k] = amb.get(k, 0) + 1
                r["status"] = "decoded_" + items[it["path"]].meta["status"]   # probe kept no per-copy status
            if r["status"].startswith("not_"):                       # dictionary / not-in-package levels
                continue
            m = items[it["path"]]
            tot["compared"] += 1
            if m.meta.get("status") != stat.get(r["status"], r["status"]):
                tot["statusDiff"] += 1
            if it["kind"] == "IOResourceParameter":                  # difference 2: no heuristic id
                ok = m.value["words"] == r["stored"]
            elif it["kind"] == "Parameter":
                ok = same(r["stored"], m.value)                     # difference 3: structured non-finite
            else:
                ok = (len(r["body_stored"]) == len(m.value["body"])
                      and all(same(a, b) for a, b in zip(r["body_stored"], m.value["body"])))
                for role, ax in r["axes_decoded"].items():
                    mx = m.value["axes"][role]
                    if ax.get("stored") is not None:
                        ok = ok and mx["usedSites"] == ax["used_sites"] and all(
                            same(a, b) for a, b in zip(ax["stored"], mx["stored"]))
                    elif ax.get("fixed"):
                        ok = ok and mx["siteNames"] == ax["sites"]
                    else:
                        tot["enumAxesProbeUndecoded"] += 1           # difference 4: probe skipped
            tot["mismatch"] += 0 if ok else 1
    tot["ambiguousResolvedByD5"] = amb
    ok_amb = amb == {"V06-run010-S1": 4, "V02-run012-S1": 5, "V04-run013-S1": 5}
    return tot["mismatch"] == 0 and tot["statusDiff"] == 0 and ok_amb, \
        (f"{len(cp.loc['packages'])} packages, {tot['compared']} items equal to probe 0.2.4; "
         f"documented differences: D-5 selection for ambiguous items, structured non-finite, raw I/O words, "
         f"{tot['enumAxesProbeUndecoded']} enum axes the probe left undecoded; {tot}")


def _mand_cal(items):
    return mandatory_bytes({k: v for k, v in items.items() if v.level not in ("snapshot", "stores")})


def k02(cp):
    a = _mand_cal(cp.pkg("V04")[0]) == _mand_cal(cp.pkg("V05")[0])
    b = _mand_cal(cp.pkg("V06")[0]) == _mand_cal(cp.pkg("V06-import")[0])
    return a and b, f"V04==V05 {a}; V06 archive==import {b}"


def k03(cp):
    out, tot, ok = [], 0, True
    for e, k in K_EXPORTS.items():
        r = compare_export(cp.pkg(k)[0], cp.export(e))
        n = sum(r["cells"])
        tot += n
        good = (r["cells"][1] == 0 and n == K03_CELLS[e] and r["param"][1] == r["enum"][1] == r["io"][1] == 0
                and not r["unmatched"])
        if e == "V01":
            good = good and r["param"][0] == 126
        if e == "V03":
            good = good and r["param"][0] == 530
        ok = ok and good
        out.append(f"{e}: cells {r['cells'][0]}/{n} (enum-axis {r['enumAxisCells']}) params {r['param'][0]}/{sum(r['param'])} "
                   f"enums {r['enum'][0]}/{sum(r['enum'])} io {r['io'][0]}/{sum(r['io'])} fixed {r['firmwareFixed']} "
                   f"proxy-not-extracted {r['proxyNotExtracted']} unmatched {len(r['unmatched'])} mism {r['mism'][:3]}")
    return ok and tot == 165171, f"total cells {tot} (want 165,171); " + " || ".join(out)


S1 = {"V06": ("V06-run008-S0", "V06-run010-S1", "V06-S1", 28),
      "V02": ("V02-run012-S0", "V02-run012-S1", "V02-S1", 9),
      "V04": ("V04-run013-S0", "V04-run013-S1", "V04-S1", 10)}


def k04(cp):
    return None, "superseded by D-5 (plan r4 s3.4): no item is ambiguous; see K-10"


def k05(cp):
    out, ok = [], True
    for fam, (s0, s1, ex, _) in S1.items():
        root = cp.export(ex)
        i0, i1 = cp.pkg(s0)[0], cp.pkg(s1)[0]
        r0, r1 = compare_export(i0, root), compare_export(i1, root)
        ids = [k for k, v in i1.items() if "otherCopy" in v.meta]
        strip = (lambda k: k[:-6] if k.endswith(".Value") else k)
        disclosed = {strip(k) for k in ids}
        io_items = {strip(k) for k in ids if i1[k].level == "io-resources"}
        hit = {strip(m.split(":")[0]) for m in r0["mism"]}
        good = (r1["mism"] == [] and bool(hit) and hit <= disclosed and (disclosed - io_items) <= hit)
        ok = ok and good
        out.append(f"{fam}: S0-vs-S1export mismatching items {sorted(hit)}; disclosed {len(disclosed)} "
                   f"(I/O {len(io_items)}); S1-vs-S1export mismatches {len(r1['mism'])}")
    names = []
    sysp = cp.ref("system-0108")
    for fam, (s0, s1, ex, _) in S1.items():
        root = cp.export(ex)
        exp = {p.get("Name"): (p.find("Cell").text or "").strip() for p in root.iter("Parameter")}
        e0 = cp.pkg(s0, {"system": sysp})[0]
        e1 = cp.pkg(s1, {"system": sysp})[0]
        for k, v in e1.items():
            if v.level != "enrichment-io":
                continue
            ref = v.meta["itemRef"]
            nm = ref[:-6] if ref.endswith(".Value") else ref
            x = exp.get(nm, exp.get(ref))
            if "otherCopy" in e1[ref].meta and x is not None:
                n0 = (e0[k].value or {}).get("display") if k in e0 else "Not in Use"
                names.append((fam, nm, n0 != x, (v.value or {}).get("display") == x))
    io_ok = names and all(a and b for _, _, a, b in names)
    return ok and io_ok, " || ".join(out) + f" || I/O name edits detected {sum(a for *_, a, _ in names)}/{len(names)}"


def k06(cp):
    want = {"V01": 23, "V02": 0, "V03": 133, "V04": 158, "V06": 25}
    got = {k: sum(1 for i in cp.pkg(k)[0].values() if i.meta.get("status") == "outside_validator_zero_unexplained")
           for k in want}
    return got == want, f"{got} (want {want})"


def k07(cp):
    ev = cp.loc["evidence"]
    tool = pathlib.Path(ev["discriminationTool"]["path"])
    if hashlib.sha256(tool.read_bytes()).hexdigest() != ev["discriminationTool"]["sha256"]:
        return False, "discrimination tool hash differs from the G03 revision"
    sys.path.insert(0, str(tool.parent))
    try:
        spec = importlib.util.spec_from_file_location("m1_discrimination_sealed", tool)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(tool.parent))

    def f(v):
        if isinstance(v, dict):
            return {"nan": math.nan, "pos_infinity": math.inf, "neg_infinity": -math.inf}[v["nonfinite"]]
        return v
    totals, comp = {}, {}
    for e, k in K_EXPORTS.items():
        items = cp.pkg(k)[0]
        probe_items = []
        for iid, i in items.items():
            if i.level in ("parameters", "enums"):
                probe_items.append({"path": iid, "kind": "Parameter", "stored": f(i.value),
                                    "enum_name": i.meta.get("enumName"), "status": "x"})
            elif i.level == "io-resources":
                w = i.value["words"]                 # test-only: M1-A's word-2/1/0 rule, to reproduce M1-A counts
                rid = w[2] or w[1] or w[0]
                probe_items.append({"path": iid, "kind": "IOResourceParameter", "status": "x",
                                    "resource_id": rid if i.value["assigned"] else None})
            elif i.level == "tables":
                v = i.value
                probe_items.append({"path": iid, "item_value": iid + ".Value", "kind": "Table", "status": "x",
                                    "axes": {r: {"max_sites": a["maxSites"]} for r, a in v["axes"].items()},
                                    "axes_decoded": {r: ({"fixed": True} if a["kind"] == "enum_fixed"
                                                         else {"stored": [f(x) for x in a["stored"]]})
                                                     for r, a in v["axes"].items()},
                                    "body_stored": [f(x) for x in v["body"]]})
            elif i.level == "dictionary":
                probe_items.append({"path": iid, "kind": i.meta["category"], "status": "x"})
        dec = TMP / f"k07-{e}.json"
        dec.write_text(json.dumps({"items": probe_items, "source": "adapter", "tool_version": A.ADAPTER_VERSION}),
                       encoding="utf-8")
        exp_path = cp.loc["exports"][e]["path"]
        cp.export(e)                                      # hash check
        with contextlib.redirect_stdout(io.StringIO()):
            mod.main(str(dec), exp_path, str(TMP / f"k07-{e}-out.json"))
        res = json.loads((TMP / f"k07-{e}-out.json").read_text(encoding="utf-8"))
        for c, n in res["total"].items():
            totals[c] = totals.get(c, 0) + n
        for c, d in res["competitor_check"].items():
            t = comp.setdefault(c, {})
            for name, n in d["also_reproduced_by"].items():
                t[name] = t.get(name, 0) + n
    text = pathlib.Path(ev["competitors"]["path"]).read_text(encoding="utf-8")
    want = {}
    for m in re.finditer(r"^\s+(\w+)\s+values\s+(\d+)\s+also reproduced by: (.*)$", text, re.M):
        want[m.group(1)] = (int(m.group(2)), {} if m.group(3).strip() == "none" else ast.literal_eval(m.group(3)))
    got = {c: (totals[c], comp.get(c, {})) for c in want}
    return got == want, f"reproduced {len(want)} classes: " + "; ".join(f"{c} {v[0]}" for c, v in got.items())


def k08(cp):
    out = {}
    for ref in ("system-0108", "system-0067"):
        path = cp.ref(ref)
        tally = {"named": 0, "exportMatch": 0, "withheld": 0, "wrong": 0, "slot3": 0}
        for e, k in K_EXPORTS.items():
            items = cp.pkg(k, {"system": path})[0]
            exp = {p.get("Name"): (p.find("Cell").text or "").strip() for p in cp.export(e).iter("Parameter")}
            for i in items.values():
                if i.level != "enrichment-io":
                    continue
                ref_id = i.meta["itemRef"]
                tally["slot3"] += items[ref_id].meta["slot3"] != 0
                nm = ref_id[:-6] if ref_id.endswith(".Value") else ref_id
                if i.value is None:
                    tally["withheld"] += 1
                else:
                    tally["named"] += 1
                    if exp.get(nm, exp.get(ref_id)) == i.value["display"]:
                        tally["exportMatch"] += 1
                    else:
                        tally["wrong"] += 1
        out[ref] = tally
    a, b = out["system-0108"], out["system-0067"]
    ok = (a["named"] == a["exportMatch"] == 240 and a["slot3"] == 0 and a["wrong"] == 0
          and b["named"] == 0 and b["wrong"] == 0 and b["withheld"] == 240)
    return ok, f"01.04.00.0108: {a}; 01.03.16.0067: {b}"


def k09(cp):
    txt = pathlib.Path(cp.loc["evidence"]["storeSummary"]["path"]).read_text(encoding="utf-8")
    rows = {}
    for line in txt.splitlines():
        m = re.match(r"^(V\S+)\s+(\d)\s+\|\s+(.*)$", line)
        if m:
            rows[m.group(1)] = [re.findall(r"committed=(\S+) guid_eq=(\S+) kinds=(\S+) sg=(\d+)/(\d+)", s)[0]
                                for s in m.group(3).split("||")]
    stores = guid = comm_b = 0
    bad = []
    for k in cp.loc["packages"]:
        items = cp.pkg(k)[0]
        fw = snapshot(items)["firmwareGuid"]
        sts = sorted((i.meta for i in items.values() if i.level == "stores"), key=lambda m: m["index"])
        stores += len(sts)
        for m, row in zip(sts, rows[k]):
            guid += m["guid"] == fw
            com = "absent" if m["committed"] is None else m["committed"]
            comm_b += m["form"] == "B_plain" and com == "0201000000"
            if (com, "True", ",".join(m["checkKinds"]), str(m["chunkCount"])) != (row[0], row[1], row[2], row[3]) \
                    or m["securityGroupBinding"] != "all_chunks_bound" or (m["form"] == "A_wrapped") != (com == "absent"):
                bad.append(k)
        if len(sts) != len(rows[k]):
            bad.append(k)
    ok = len(cp.loc["packages"]) == 13 and stores == 22 and guid == 22 and comm_b == 9 and not bad
    return ok, f"13 packages, {stores} stores, GUID {guid}/22, committed only on B {comm_b}/9, per-store rows differ: {bad}"


def k10(cp):
    out, ok = [], True
    for fam, (s0, s1, _, nwords) in S1.items():
        x0 = A._mandatory(cp.raw(s0), C.LIMITS)
        x1 = A._mandatory(cp.raw(s1), C.LIMITS)
        i0, i1 = cp.pkg(s0)[0], cp.pkg(s1)[0]
        disclosed = {k for k, v in i1.items() if "otherCopy" in v.meta}
        eq0 = all(canonical_bytes({"v": i1[k].meta["otherCopy"]["value"]}) == canonical_bytes({"v": i0[k].value})
                  for k in disclosed)
        a, b = x1["images"]
        words = [o for o in range(0, min(len(a), len(b)) - 3, 4) if a[o:o + 4] != b[o:o + 4]]
        ranges = []
        for it in x1["dic"]["items"]:
            if it["path"] not in disclosed and it["path"] not in i1:
                continue
            if it["kind"] == "Table":
                for role, ax in it["axes"].items():
                    if ax.get("base") == 0 and ax.get("offset") is not None:
                        n = 1
                        if role == "body":
                            for r2, a2 in it["axes"].items():
                                if r2 != "body":
                                    n *= a2["maxSites"]
                        else:
                            n = ax["maxSites"]
                        ranges.append((ax["offset"], ax["offset"] + 4 * n, it["path"]))
            elif it.get("base") == 0 and isinstance(it.get("offset"), int):
                ranges.append((it["offset"], it["offset"] + (20 if it["kind"] == "IOResourceParameter" else 4),
                               it["path"]))
        hit = {p for o in words for (s, e, p) in ranges if s <= o < e}
        unmapped = [o for o in words if not any(s <= o < e for s, e, _ in ranges)]
        good = (snapshot(i1)["selectedStore"] == 1 and snapshot(i1)["selectionBasis"] == "committed_store"
                and eq0 and len(words) == nwords and not unmapped and hit == disclosed
                and x0["images"][0] == x0["images"][1] == x1["images"][0])
        ok = ok and good
        out.append(f"{fam}: B selected; {len(disclosed)} disclosed, otherCopy==S0 {eq0}; "
                   f"{len(words)} changed words -> {sorted(hit)}; unmapped {unmapped}")
    return ok, " || ".join(out)


def k11(cp):
    items = cp.pkg("V04", {"units": cp.ref("units-d")})[0]
    k = cp.loc["k11Item"]                  # item id kept in the git-ignored locator
    d = items["enrichment-display:" + k]
    items_c = cp.pkg("V04", {"units": cp.ref("units-c")})[0]
    dc = items_c["enrichment-display:" + k]
    ok = (items[k].meta["rawWord"] == "0xC14CCCCD" and d.value == 12.800000190734863
          and d.meta["status"] == "natively_observed" and dc.value == d.value
          and dc.meta["status"] == "natively_observed")
    return ok, f"stored {items[k].meta['rawWord']} -> {d.value!r} ({d.meta['status']}); second installed units copy {dc.value!r}"


K_FUNCS = {"K-01": (k01, "V01-V06 and snapshots equal to probe 0.2.4, documented differences only"),
           "K-02": (k02, "V04 == V05; V06 archive == import"),
           "K-03": (k03, "native-export comparison, every exported cell, exact (G-4 exports)"),
           "K-04": (k04, "(superseded by D-5; replaced by K-10)"),
           "K-05": (k05, "negative controls: S0 vs S1 export; I/O name edits"),
           "K-06": (k06, "outside-validator zeros 23/0/133/158/25"),
           "K-07": (k07, "competitor discrimination check reproduces run-016"),
           "K-08": (k08, "hardware names: 0108 240/240; 0067 withheld (D-6)"),
           "K-09": (k09, "store facts as STORE-PROBE-SUMMARY"),
           "K-10": (k10, "controlled-save negative controls under D-5"),
           "K-11": (k11, "dADV display 12.800000190734863 (D-10)")}


# ------------------------------------------- corrective K tests (spec r5/r6)

import m1_regression_diff as RD  # noqa: E402

PHASE = "C0"                      # set by --phase; K-14 permits per phase
BASELINE_DIR = ROOT / "local" / "motec-m1" / "baselines" / "m1b-0.1.0"
CAL_PROXIES = {"V01": (5, 4), "V02": (0, 0), "V03": (0, 17), "V04": (4, 23), "V06": (1, 11)}


def _proxies(cp, e, k):
    items = cp.pkg(k)[0]
    names = {p.get("Name"): (p.find("Cell").text or "").strip() for p in cp.export(e).iter("Parameter")
             if p.get("Name", "").endswith(".Calibration.Proxy")}
    sel = {i.id: i for i in items.values() if i.level == "calibration-selections"}
    matched = [n for n in names if n in sel]
    return {"matched": matched, "notStored": [n for n in names if n not in sel],
            "equal": [n for n in matched if sel[n].value == names[n]],
            "orphan": [n for n in sel if n not in names], "emittedNotStored": 0}


def k03b(cp):
    ok3, msg3 = k03(cp)
    got = {e: _proxies(cp, e, k) for e, k in K_EXPORTS.items()}
    counts = {e: (len(r["matched"]), len(r["notStored"])) for e, r in got.items()}
    ok = ok3 and counts == CAL_PROXIES
    return ok, f"(matched through calibration-selections, proxy_not_stored) {counts} want {CAL_PROXIES}; K-03 figures as r3: {ok3}"


def k13(cp):
    got = {e: _proxies(cp, e, k) for e, k in K_EXPORTS.items()}
    m = sum(len(r["matched"]) for r in got.values())
    eq = sum(len(r["equal"]) for r in got.values())
    ns = sum(len(r["notStored"]) for r in got.values())
    orphan = sum(len(r["orphan"]) for r in got.values())
    ok = m == eq == 10 and ns == 55 and orphan == 0
    return ok, f"stored selections equal to the export {eq}/{m} (want 10/10); proxy_not_stored {ns} (want 55, not emitted); selections without an exported proxy {orphan}"


def k09b(cp):
    bad, n_st, n_a = [], 0, 0
    for k, e in cp.loc["packages"].items():
        for i in cp.pkg(k)[0].values():
            if i.level != "stores":
                continue
            n_st += 1
            m = i.meta
            ok = m.get("guidRecordCount") == 9
            if m.get("form") == "A_wrapped":
                n_a += 1
                ok = ok and (m.get("wrapperMagic2"), m.get("wrapperLabelCount"), m.get("signatureLeafBytes")) == (0x14, 1, 192)
            if not ok:
                bad.append(e["sha256"][:8])
    return not bad and n_st == 22, (f"{n_st} stores, {n_a} A_wrapped: GUID records 9 per store; wrapper 0x14 / 1 / 192 "
                                    f"(corpus observation); differing packages {sorted(set(bad))}")


def k12(cp):
    got, bad, conv = {}, [], None
    units = {"units": cp.ref("units-d")}
    for k, e in cp.loc["packages"].items():
        items = cp.pkg(k, units)[0]
        ax = [i for i in items.values() if i.level == "enrichment-display" and i.meta.get("bodyStatus") == "no_display_unit"]
        p = e["sha256"][:8]
        got[p] = len(ax)
        if len(ax) != RD.K12_AXIS_ONLY.get(p):
            bad.append(p)
        if p == "52d48569":
            it = items.get("enrichment-display:" + cp.loc.get("k12Item", ""))
            axes = (it.meta.get("axes") if it else None) or {}
            conv = bool(it) and bool(axes) and all("formula" in a for a in axes.values())
    return not bad and conv is True, f"axis-only items {got}; differing {bad}; mixture-aim main table axes converted with formula: {conv}"


PREC_RE = re.compile(r"^float\(\w+\) \* \w+ \+ float\(\w+\)$")


def _precision_scan():
    """Plan r2 section 5 precision row: in the reference module's code (not
    its comments), exactly one expression float(k) * stored + float(c), and
    it is in convert()."""
    tree = ast.parse((ROOT / "adef" / "adapters" / "motec_m1_reference.py").read_text(encoding="utf-8"))
    hits = []
    for fn in ast.walk(tree):
        if isinstance(fn, ast.FunctionDef):
            for n in ast.walk(fn):
                if isinstance(n, ast.BinOp) and PREC_RE.match(ast.unparse(n)):
                    hits.append(fn.name)
    return hits == ["convert"]


EXPECTED_NEW_PATH = ROOT / "local" / "motec-m1" / "m1b-expected-new-items.json"


def load_expected_new():
    """(ok, message, doc): the C0-pinned expected new items (stored
    calibration selections and axis-only display tables per package,
    established independently of the adapter; local and git-ignored, D-8)."""
    pin = LEDGER.get("constants", {}).get("expectedNewItemsSha256")
    if not EXPECTED_NEW_PATH.is_file():
        return False, "expected-new-items file absent", None
    raw = EXPECTED_NEW_PATH.read_bytes()
    h = hashlib.sha256(raw).hexdigest()
    if pin is None or h != pin:
        return False, f"expected-new-items digest {h[:16]} is not the pinned C0 digest", None
    return True, f"expected-new-items sha256 {h[:16]}... (pinned)", json.loads(raw.decode("utf-8"))


def k14(cp):
    shas = [e["sha256"] for e in cp.loc["packages"].values()]
    pin = LEDGER.get("constants", {}).get("baselineManifestSha256")
    if pin != RD.BASELINE_MANIFEST_SHA256:
        return False, "the ledger's and the diff module's pinned manifest digests disagree"
    ok_m, msg_m, man = RD.verify_manifest(BASELINE_DIR, shas, pin)
    if not ok_m:
        return False, f"baseline integrity: {msg_m}"
    ok_e, msg_e, exp = load_expected_new()
    if not ok_e or sorted(exp["packages"]) != sorted(x[:8] for x in shas):
        return False, f"{msg_e}; packages listed: {sorted(exp['packages']) if exp else None}"
    viol, n = {}, 0
    for k, e in cp.loc["packages"].items():
        data = cp.raw(k)
        for cfg, rr in RD.CONFIGS.items():
            r = None if rr is None else {a: cp.ref(b) for a, b in rr.items()}
            res = A.extract_bytes(data, references=r)
            if not isinstance(res, tuple) or len(res) != 4:
                viol[f"{e['sha256'][:8]}/{cfg}"] = ["extract_bytes no longer returns (items, counts, warnings, envelope)"]
                continue
            items, counts, warns, _ = res
            new = RD.load(RD.dump(RD.serialize(list(items), counts, warns)))
            base = RD.load((BASELINE_DIR / RD.baseline_name(e["sha256"], cfg)).read_bytes())
            v = RD.diff(base, new, PHASE, **RD.expected_for(e["sha256"], cfg, exp))
            n += 1
            if v:
                viol[f"{e['sha256'][:8]}/{cfg}"] = v[:4] + ([f"... {len(v)} in all"] if len(v) > 4 else [])
    prec = _precision_scan()
    return not viol and prec and n == RD.BASELINE_FILES, (
        f"{msg_m}; {msg_e}; {n} outputs compared at phase {PHASE}; unlisted differences {viol or 'none'}; "
        f"convert computes float(k) * stored + float(c) once: {prec}")


def k15(cp):
    """The extraction tool against every M1 Tune export: nothing wrong, nothing missing."""
    sys.path.insert(0, str(ROOT / "tools"))
    import motec_m1_extract as X
    refs = {"units": cp.ref("units-d"), "system": cp.ref("system-0108")}
    ok, bad, n = {}, [], 0
    for e, k in K15_EXPORTS.items():
        cp.raw(k)                                    # SHA-256 and holdout check before the path is used
        items, _, _, model = X.build(cp.loc["packages"][k]["path"], refs)
        f = pathlib.Path(cp.loc["exports"][e]["path"])
        if hashlib.sha256(f.read_bytes()).hexdigest() != cp.loc["exports"][e]["sha256"]:
            return False, f"export {e}: digest differs from the locator"
        r = X.compare(items, model, f)
        n += 1
        bad += [(e, len(r["wrong"]), len(r["missing"]))] if r["wrong"] or r["missing"] else []
        for a, b in r["ok"].items():
            ok[a] = ok.get(a, 0) + b
    return not bad and n == 8 and ok.get("I/O fixed by firmware") == 160, f"{n} exports; (export, wrong, missing) {bad or 'none'}; matching {ok}"


K15_EXPORTS = {"V01": "V01", "V02": "V02", "V03": "V03", "V04": "V04", "V06": "V06",
               "V06-S1": "V06-run010-S1", "V02-S1": "V02-run012-S1", "V04-S1": "V04-run013-S1"}
def k16(cp):
    """Pins of linked devices as M1 Tune's Resources screen shows them (M142, read 2026-12-15)."""
    from adef.adapters import motec_m1_reference as R
    disp = R.board_tables(R.load_system(cp.ref("system-0108"))["root"], 7)[1]
    want = {"DIFF_KNOCK1": ["D7", "D13"], "DIFF_KNOCK2": ["A13", "A14"], "BRIDGE_4": ["B20", "B21"], "AV1": ["C14"]}
    got = {k: disp[k][1] for k in want}
    return got == want, f"{got}"


K_NEW = {"K-16": (k16, "connector pins of linked devices equal M1 Tune's Resources screen"),
         "K-15": (k15, "extraction tool against all 8 M1 Tune exports: 0 wrong, 0 missing (settings, options, tables, axes, I/O, sensor library)"),
         "K-03b": (k03b, "proxies: calibration-selections 5/0/0/4/1, proxy_not_stored 4/0/17/23/11"),
         "K-09b": (k09b, "GUID records 9 per store; wrapper 0x14 / 1 / 192 on every A store (observation)"),
         "K-12": (k12, "axis-only display items per package (units-d)"),
         "K-13": (k13, "stored selections 10/10 equal to the exports; 55 proxy_not_stored"),
         "K-14": (k14, "frozen 0.1.0 regression contract (plan r2 s5 / r3 s10)")}
K_FUNCS.update(K_NEW)
K_TESTS = K_TESTS + list(K_NEW)


# ------------------------------------------------------- phase ledger

PHASES = RD.PHASES
LEDGER_PATH = ROOT / "tests" / "m1_phase_ledger.json"
LEDGER = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
R3_IDS = frozenset(R3_SYNTH_IDS + ["GV-01"] + K_TESTS[:11])


# Authorized supersessions: test id -> its replacement (r3 D-5: K-04 by K-10).
SUPERSEDED_BY = {"K-04": "K-10"}


def classify(tid, status, measured, phase, ledger, r3_ids=R3_IDS):
    """(class, note) for one result at a phase exit (plan r3 section 1;
    CLAR-01 adds BASELINE-PASS; C0-r2 adds UNEXPECTED for an unauthorized
    SKIP or SUPERSEDED, CHAT-C0-02)."""
    if status == "NOT RUN":
        return "NOT RUN", ""
    if status == "SUPERSEDED":
        if tid in SUPERSEDED_BY:
            return "SUPERSEDED", f"authorized: replaced by {SUPERSEDED_BY[tid]}"
        return "UNEXPECTED", "SUPERSEDED is not authorized for this test"
    if status == "SKIP":
        return "UNEXPECTED", "SKIP is not authorized at a phase exit"
    if status not in ("PASS", "FAIL"):
        return "UNEXPECTED", f"unknown status {status!r}"
    passed = status == "PASS"
    if tid in r3_ids:
        return ("PASS", "r3") if passed else ("FAIL", "r3 test failed")
    e = ledger["tests"].get(tid)
    if e is None:
        return "FAIL", "test missing from the ledger"
    own = e["own"]
    locked = tid in ledger.get("locked", {})
    if PHASES.index(phase) >= PHASES.index(own) or locked:
        if passed:
            return "PASS", f"owned by {own}" + ("; locked" if locked else "")
        return "FAIL", ("locked test failed" if locked else f"fails at or after its owning phase {own}")
    if e["fb"] == "pass":
        if passed:
            return "BASELINE-PASS", f"passes on 0.1.0 as predicted (FB pass); owned by {own}; locked from C0"
        return "FAIL", "a baseline-pass test failed"
    if passed:
        return "STOP", f"early pass: owned by {own}, predicted to fail before it"
    if re.search(e["cause"], measured):
        return "XFAIL", f"owned by {own}; fails for the predicted cause: {e['causeText']}"
    return "STOP", f"owned by {own}; fails for a cause the ledger does not predict"


def expected_ids(ledger):
    """Every test id a phase exit must report exactly once: the pinned r3
    list plus every ledger test (independent of what happened to register)."""
    return list(ledger["r3Tests"]) + list(ledger["tests"])


def completeness(results, expected):
    """Problems with the result set itself (owner B.1-B.3): a missing,
    duplicated or unexpected test id; an authorized supersession whose
    replacement is absent or did not pass."""
    ids = [r[0] for r in results]
    status = {r[0]: r[2] for r in results}
    exp = list(expected)
    out = []
    dup_exp = sorted({t for t in exp if exp.count(t) > 1})
    if dup_exp:
        out.append(f"expected list repeats {dup_exp}")
    dup = sorted({t for t in ids if ids.count(t) > 1})
    if dup:
        out.append(f"duplicate results {dup}")
    missing = [t for t in exp if t not in status]
    if missing:
        out.append(f"missing results {missing}")
    extra = sorted(set(ids) - set(exp))
    if extra:
        out.append(f"unexpected results {extra}")
    for t, rep in SUPERSEDED_BY.items():
        if status.get(t) == "SUPERSEDED" and status.get(rep) != "PASS":
            out.append(f"{t} superseded but its replacement {rep} is {status.get(rep, 'absent')}")
    return out


def gate(classes, problems=()):
    if problems or any(c in ("FAIL", "UNEXPECTED") for c in classes):
        return "FAILED"
    if any(c == "STOP" for c in classes):
        return "HALTED"
    if any(c == "NOT RUN" for c in classes):
        return "INCOMPLETE (corpus required at a phase exit)"
    return "MET"


@test("L-01", "runner ledger: classes, gate and result completeness exact on synthetic results (incl. missing / duplicate / unexpected / SKIP / SUPERSEDED)")
def l01():
    led = {"tests": {"T-1": {"own": "C2", "fb": "fail", "cause": "code=None", "causeText": "x"},
                     "T-2": {"own": "C2", "fb": "pass"}, "T-3": {"own": "C1", "fb": "fail", "cause": "x", "causeText": "x"}},
           "locked": {"T-3": "early pass investigated"}, "r3Tests": ["R-1", "K-04", "K-10"]}
    r3 = frozenset({"R-1", "K-04", "K-10"})
    cases = [
        (("R-1", "PASS", "", "C0"), "PASS"), (("R-1", "FAIL", "", "C3"), "FAIL"),
        (("T-1", "FAIL", "got code=None here", "C1"), "XFAIL"), (("T-1", "FAIL", "other cause", "C1"), "STOP"),
        (("T-1", "PASS", "", "C1"), "STOP"), (("T-1", "PASS", "", "C2"), "PASS"), (("T-1", "FAIL", "code=None", "C2"), "FAIL"),
        (("T-1", "FAIL", "code=None", "C5"), "FAIL"),
        (("T-2", "PASS", "", "C0"), "BASELINE-PASS"), (("T-2", "FAIL", "", "C0"), "FAIL"), (("T-2", "PASS", "", "C3"), "PASS"),
        (("T-3", "PASS", "", "C0"), "PASS"), (("T-3", "FAIL", "x", "C0"), "FAIL"),
        (("T-9", "PASS", "", "C0"), "FAIL"), (("K-x", "NOT RUN", "", "C1"), "NOT RUN"),
        # C0-r2: SKIP never authorized; SUPERSEDED only K-04 (by K-10)
        (("R-1", "SKIP", "", "C0"), "UNEXPECTED"), (("T-1", "SKIP", "", "C1"), "UNEXPECTED"),
        (("K-04", "SUPERSEDED", "", "C0"), "SUPERSEDED"), (("R-1", "SUPERSEDED", "", "C0"), "UNEXPECTED"),
        (("T-2", "SUPERSEDED", "", "C0"), "UNEXPECTED"), (("R-1", "ERROR", "", "C0"), "UNEXPECTED"),
    ]
    got = [classify(a, b, c, d, led, r3)[0] for (a, b, c, d), _ in cases]
    want = [w for _, w in cases]
    gates = [gate(["PASS", "XFAIL", "BASELINE-PASS", "SUPERSEDED"]), gate(["PASS", "STOP"]), gate(["STOP", "FAIL"]),
             gate(["PASS", "NOT RUN"]), gate(["PASS", "UNEXPECTED"]), gate(["PASS"], ["missing results ['X']"]),
             gate(["NOT RUN", "UNEXPECTED"])]
    gw = ["MET", "HALTED", "FAILED", "INCOMPLETE (corpus required at a phase exit)", "FAILED", "FAILED", "FAILED"]
    exp = expected_ids(led)
    full = [(t, "", "PASS", "") for t in exp]
    comp = {
        "complete": (full, []),
        "missing": (full[:-1], ["missing"]),
        "duplicate": (full + [full[0]], ["duplicate"]),
        "unexpected": (full + [("T-8", "", "PASS", "")], ["unexpected"]),
        "authorized supersession": ([r if r[0] != "K-04" else ("K-04", "", "SUPERSEDED", "") for r in full], []),
        "replacement failed": ([("K-04", "", "SUPERSEDED", "") if r[0] == "K-04" else
                                (("K-10", "", "FAIL", "") if r[0] == "K-10" else r) for r in full], ["replacement"]),
        "replacement missing": ([("K-04", "", "SUPERSEDED", "") if r[0] == "K-04" else r for r in full if r[0] != "K-10"],
                                ["missing", "replacement"]),
    }
    comp_ok = {}
    for name, (res, words) in comp.items():
        probs = completeness(res, exp)
        comp_ok[name] = (all(any(w in p for p in probs) for w in words) and len(probs) == len(words))
    # a duplicated id in the expected list itself is reported
    comp_ok["expected list repeats"] = any("repeats" in p for p in completeness(full, exp + [exp[0]]))
    ok = got == want and gates == gw and all(comp_ok.values())
    return ok, (f"classes {got == want} {[(c[0][0], c[0][1], c[0][3], g) for c, g in zip(cases, got)]}; "
                f"gates {gates}; completeness {comp_ok}")


@test("R-DIFF", "regression diff tool: one permitted and one forbidden change per contract row, per phase (C0-r2: closed structure, identities, required keys)")
def r_diff():
    import copy as _copy
    b = M.build(M.two_store_spec())
    rr = refs(units=M.UNITS_XML, system=SYS)
    items, counts, warns, _ = A.extract_bytes(b, references=rr)
    base = RD.load(RD.dump(RD.serialize(list(items), counts, warns)))

    def find(doc, level, iid=None):
        return next(d for d in doc["items"] if d["level"] == level and (iid is None or d["id"] == iid))

    # C1 (CLAR-35): the synthetic baseline stands for a frozen 0.1.0 output,
    # whatever version the live adapter has, so the version rows keep their meaning
    find(base, "snapshot")["meta"].update(adapterVersion=RD.BASELINE_ADAPTER_VERSION,
                                          limitsVersion=RD.BASELINE_LIMITS_VERSION)

    def c2(n):                       # the keys C2 adds, and then requires
        find(n, "snapshot")["meta"]["rootPropertyBlocks"] = 1
        for d in n["items"]:
            if d["level"] == "stores":
                d["meta"]["guidRecordCount"] = 9
                if d["meta"].get("form") == "A_wrapped":
                    d["meta"].update(wrapperMagic2=0x14, wrapperLabelCount=1, signatureLeafBytes=192)

    def v1(n):                       # the version changes C1 permits
        m = find(n, "snapshot")["meta"]
        m.update(adapterVersion="0.2.0", limitsVersion="m1-limits-2")

    # one firmware-fixed I/O constant in the baseline, so its E1 rows bind
    base["items"].append({"id": "Eng.Fixed.Value", "level": "dictionary", "kind": "dictionary-entry", "provenance": "named",
                          "value": None, "unit": None, "warnings": [], "meta": {"category": "IOResourceConstant"}})

    def fixed(n):
        ids = sorted(RD._fixed_io(base))
        for i in ids:
            n["items"].append({"id": i, "level": "io-fixed", "kind": "io-fixed-resource", "provenance": "named",
                               "value": {"io": "X1"}, "unit": None, "warnings": [],
                               "meta": {"itemRef": i[len("fixed-io:"):], "basis": "firmware_constant"}})
            if phase_units[0]:
                n["items"].append({"id": "enrichment-io:" + i, "level": "enrichment-io-fixed", "kind": "io-name",
                                   "provenance": "unknown", "value": None, "unit": None, "warnings": [],
                                   "meta": {"basis": "unresolved_io"}})
        c = {"expected": len(ids), "discovered": len(ids), "extracted": len(ids), "unknown": 0}
        n["counts"]["io-fixed"] = c
        if phase_units[0]:
            n["counts"]["enrichment-io-fixed"] = dict(c, extracted=0, unknown=len(ids))

    phase_units = [False]

    def upto(phase, *more, sel_=True, axo_=True):
        """Everything a conforming output has at ``phase`` (E1+: the expected
        selection; E2+: the expected axis-only item), then ``more``."""
        def f(n):
            if RD.at(phase, "C1"):
                v1(n)
            if RD.at(phase, "E1"):
                find(n, "snapshot")["meta"]["adapterVersion"] = "0.3.1"
                fixed(n)
            if RD.at(phase, "C2"):
                c2(n)
            if RD.at(phase, "E1") and sel_:
                add_sel()(n)
            if RD.at(phase, "E2") and axo_:
                add_axo()(n)
            for g in more:
                g(n)
        return f

    def run(mut, phase, **kw):
        phase_units[0] = bool(kw.get("has_units"))
        n = _copy.deepcopy(base)
        mut(n)
        return RD.diff(base, n, phase, **kw)
    CAL = {"Fuel.Calibration.Proxy": "A"}
    sel = {"id": "Fuel.Calibration.Proxy", "level": "calibration-selections", "kind": "calibration-selection",
           "provenance": "named", "value": "A", "unit": None, "warnings": [], "meta": {"basis": "stored_selection"}}
    AXO = ["enrichment-display:Tab.X"]
    axo = {"id": "enrichment-display:Tab.X", "level": "enrichment-display", "kind": "display-conversion",
           "provenance": "named", "value": {"body": None, "axes": {"x": [1.0]}}, "unit": None, "warnings": [],
           "meta": {"bodyStatus": "no_display_unit", "axes": {"x": {"status": "converted"}}, "status": "axes_only",
                    "itemRef": "Tab.X"}}

    def add_sel(item=None, count=True):
        def f(n):
            n["items"].append(_copy.deepcopy(item or sel))
            if count:
                n["counts"]["calibration-selections"] = {"expected": 1, "discovered": 1, "extracted": 1, "unknown": 0}
        return f

    def add_axo(item=None, delta=1, unknown=0):
        def f(n):
            n["items"].append(_copy.deepcopy(item or axo))
            c = n["counts"]["enrichment-display"]
            for k in ("expected", "discovered", "extracted"):
                c[k] += delta
            c["unknown"] += unknown
        return f

    def set_(level, field, value, iid=None, meta=False):
        def f(n):
            d = find(n, level, iid)
            (d["meta"] if meta else d)[field] = value
        return f

    def axo_with(**ch):
        it = _copy.deepcopy(axo)
        for k, v in ch.items():
            if k.startswith("meta_"):
                it["meta"][k[5:]] = v
            else:
                it[k] = v
        return it

    def sel_with(**ch):
        it = _copy.deepcopy(sel)
        it.update(ch)
        return it

    def drop_meta(level, key, form=None):
        def f(n):
            for d in n["items"]:
                if d["level"] == level and (form is None or d["meta"].get("form") == form):
                    d["meta"].pop(key, None)
        return f
    K3 = {"cal": CAL}
    K4 = {"cal": CAL, "axo": AXO, "has_units": True}
    NS = {"sel_": False}
    NA = {"axo_": False}
    # name: (forbidden mutation, phase, kwargs, word the violation must contain), permitted (mutation, phase, kwargs) or None
    rows = {
        "mandatory value bits (+0.0 -> -0.0)": ((set_("parameters", "value", -0.0, "Eng.Floor"), "C0", {}, "field value"), None),
        "mandatory value type (int -> float)": ((set_("parameters", "value", -5.0, "Eng.Count"), "C0", {}, "field value"), None),
        "store meta key before C2": ((set_("stores", "guidRecordCount", 9, meta=True), "C1", {}, "not permitted at C1"),
                                     (upto("C2"), "C2", K4)),
        "item removed": ((upto("C5", lambda n: n["items"].remove(find(n, "parameters", "Eng.Mask"))), "C5", K4, "item removed"),
                         (upto("C5"), "C5", K4)),
        "calibration-selections before E1": ((upto("C1", add_sel()), "C1", {}, "new item not permitted"), (upto("E1"), "E1", K3)),
        "calibration-selections count": ((upto("E1", add_sel(count=False), **NS), "E1", K3, "counts.calibration-selections absent"), None),
        "calibration-selections missing": ((upto("E1", **NS), "E1", K3, "missing 1"), None),
        "calibration-selection identity": ((upto("E1", add_sel(sel_with(id="Other.Calibration.Proxy")), **NS), "E1", K3,
                                            "not among the expected"), None),
        "calibration-selection value": ((upto("E1", add_sel(sel_with(value="B")), **NS), "E1", K3, "value is not"), None),
        "calibration-selection kind": ((upto("E1", add_sel(sel_with(kind="calibration_selection")), **NS), "E1", K3,
                                        "kind is not"), None),
        "calibration-selection meta": ((upto("E1", add_sel(sel_with(meta={"basis": "inferred"})), **NS), "E1", K3,
                                        "meta is not"), None),
        "calibration-selection provenance": ((upto("E1", add_sel(sel_with(provenance="unknown")), **NS), "E1", K3,
                                              "provenance is not"), None),
        "pins on a plain I/O": ((upto("E1", set_("enrichment-io", "value", {"io": "AV1", "display": "x", "pins": ["Z9"]})), "E1", K3,
                                 "field value changed"), None),
        "fixed I/O before E1": ((upto("C1", fixed), "C1", {}, "new item not permitted"), (upto("E1"), "E1", K3)),
        "fixed I/O missing": ((upto("E1", lambda n: n["items"].remove(find(n, "io-fixed"))), "E1", K3, "missing 1"), None),
        "fixed I/O value": ((upto("E1", set_("io-fixed", "value", None)), "E1", K3, "not a conforming fixed"), None),
        "enableTags before E1": ((upto("C1", set_("parameters", "enableTags", ["Feature"], "Eng.Mask", meta=True)), "C1", {},
                                  "not permitted at C1"),
                                 (upto("E1", set_("parameters", "enableTags", ["Feature"], "Eng.Mask", meta=True)), "E1", K3)),
        "enableTags value": ((upto("E1", set_("parameters", "enableTags", ["x"], "Eng.Mask", meta=True)), "E1", K3,
                              "meta.enableTags"), None),
        "snapshot meta": ((set_("snapshot", "firmwareName", "X", meta=True), "C5", {}, "meta.firmwareName changed"),
                          (upto("C1"), "C1", {})),
        "adapterVersion at C0": ((set_("snapshot", "adapterVersion", "0.2.0", meta=True), "C0", {}, "meta.adapterVersion"), None),
        "adapterVersion other value": ((upto("C1", set_("snapshot", "adapterVersion", "0.3.0", meta=True)), "C1", {},
                                        "meta.adapterVersion"), None),
        "counts value": ((lambda n: n["counts"]["parameters"].update(extracted=n["counts"]["parameters"]["extracted"] + 1),
                          "C0", {}, "counts.parameters changed"), None),
        "count object unexpected key": ((lambda n: n["counts"]["parameters"].update(extra=0), "C0", {}, "counts.parameters keys"), None),
        "count object missing key": ((lambda n: n["counts"]["parameters"].pop("unknown"), "C0", {}, "counts.parameters keys"), None),
        "count object non-integer": ((lambda n: n["counts"]["parameters"].update(unknown=0.0), "C0", {}, "not all integers"), None),
        "enrichment count object unexpected key": ((upto("E2", lambda n: n["counts"]["enrichment-display"].update(axesOnly=0)),
                                                    "E2", K4, "counts.enrichment-display keys"), None),
        "display formula string": ((lambda n: find(n, "enrichment-display")["meta"]["formula"].update(k="2"), "C0", {},
                                    "meta.formula changed"), (upto("E2"), "E2", K4)),
        "bodyStatus on an existing display item": ((upto("E2", lambda n: find(n, "enrichment-display")["meta"].update(
            bodyStatus="no_display_unit")), "E2", K4, "new meta.bodyStatus not permitted"), None),
        "axis-only item before E2": ((upto("E1", add_axo()), "E1", K3, "new item not permitted at E1"), None),
        "axis-only item without units": ((upto("E2", add_axo(), **NA), "E2", {"cal": CAL}, "new item not permitted at E2"),
                                         (upto("E2", **NA), "E2", {"cal": CAL})),
        "axis-only identity": ((upto("E2", add_axo(axo_with(id="enrichment-display:Tab.Y", meta_itemRef="Tab.Y")), **NA),
                                "E2", K4, "not among the expected axis-only"), None),
        "axis-only missing": ((upto("E2", **NA), "E2", K4, "missing 1"), None),
        "axis-only body not null": ((upto("E2", add_axo(axo_with(value={"body": [1.0], "axes": {"x": [1.0]}})), **NA), "E2", K4,
                                     "value is not"), None),
        "axis-only bodyStatus absent": ((upto("E2", add_axo(axo_with(meta_bodyStatus=None)), **NA), "E2", K4,
                                         "bodyStatus is not"), None),
        "axis-only meta.axes absent": ((upto("E2", add_axo(axo_with(meta_axes={})), **NA), "E2", K4, "meta.axes missing"), None),
        "axis-only unknown": ((upto("E2", add_axo(axo_with(provenance="unknown", meta_status="unit_unknown"), unknown=1), **NA),
                               "E2", K4, "required named / axes_only"), None),
        "axis-only count delta": ((upto("E2", add_axo(delta=2), **NA), "E2", K4, "expected +1"), None),
        "axis-only unknown raised": ((upto("E2", add_axo(unknown=1), **NA), "E2", K4, "expected +1"), None),
        "enrichment-io basis": ((set_("enrichment-io", "basis", "x", meta=True), "C0", {}, "meta.basis changed"), None),
        "pinsIncomplete": ((set_("enrichment-io", "pinsIncomplete", True, meta=True), "C0", {}, "pinsIncomplete present"), None),
        "withheld": ((set_("snapshot", "withheld", {"product": "format"}, meta=True), "C0", {}, "withheld present"), None),
        "conversion_out_of_range (item status)": ((set_("enrichment-display", "status", "conversion_out_of_range", meta=True),
                                                   "C0", {}, ": conversion_out_of_range"), None),
        "conversion_out_of_range (axis status)": ((upto("E2", add_axo(axo_with(meta_axes={"x": {"status": "conversion_out_of_range"}})),
                                                        **NA), "E2", K4, ": conversion_out_of_range"), None),
        "warnings": ((lambda n: n["warnings"].__setitem__(0, n["warnings"][0] + "!"), "C0", {}, "warnings changed"), None),
        "duplicate identity (output)": ((lambda n: n["items"].append(_copy.deepcopy(find(n, "parameters", "Eng.Mask"))),
                                         "C0", {}, "duplicate item identity"), None),
        "unexpected item field": ((lambda n: find(n, "parameters", "Eng.Mask").update(contains_pii=False), "C0", {},
                                   "outside the contract"), None),
        "missing item field": ((lambda n: find(n, "parameters", "Eng.Mask").pop("unit"), "C0", {}, "outside the contract"), None),
        "unexpected envelope field": ((lambda n: n.update(envelope={}), "C0", {}, "envelope fields"), None),
        "required rootPropertyBlocks at C2": ((upto("C2", drop_meta("snapshot", "rootPropertyBlocks")), "C2", {},
                                               "meta.rootPropertyBlocks required"), None),
        "required guidRecordCount at C3": ((upto("C3", drop_meta("stores", "guidRecordCount")), "C3", K4,
                                            "meta.guidRecordCount required"), None),
        "required wrapper key on A_wrapped": ((upto("C2", drop_meta("stores", "wrapperMagic2", "A_wrapped")), "C2", {},
                                               "required on an A_wrapped store"), None),
        "wrapper key on B_plain": ((upto("C2", lambda n: next(d for d in n["items"] if d["level"] == "stores" and
                                                              d["meta"].get("form") == "B_plain")["meta"].update(
            wrapperMagic2=0x14)), "C2", {}, "not A_wrapped"), None),
        "required key not an integer": ((upto("C2", set_("snapshot", "rootPropertyBlocks", "1", meta=True)), "C2", {},
                                         "not a positive integer"), None),
        "C1 output at C5 (C2 keys absent)": ((upto("C1"), "C5", {}, "required from C5"), None),
    }
    # the baseline itself is closed too: a duplicate identity in it is reported
    dup_base = _copy.deepcopy(base)
    dup_base["items"].append(_copy.deepcopy(dup_base["items"][0]))
    base_dup = bool(RD.diff(dup_base, _copy.deepcopy(base), "C0"))
    full_c5 = run(upto("C5"), "C5", **K4)
    res, ok = [], (not RD.diff(base, _copy.deepcopy(base), "C0") and base_dup and not full_c5)
    for name, (forb, perm) in rows.items():
        f = run(forb[0], forb[1], **forb[2])
        good = any(forb[3] in v for v in f)
        if perm is not None:
            p = run(perm[0], perm[1], **perm[2])
            good = good and not p
        ok = ok and good
        res.append(f"{name}: {'ok' if good else 'NO ' + str(f[:3])}")
    return ok, (f"identity accepted at C0; complete C5 output accepted: {not full_c5} {full_c5[:3]}; "
                f"duplicate in baseline reported: {base_dup}; "
                f"{len(rows)} rows; " + "; ".join(res))


def k_suite(loc, dry=False):
    out = []
    if loc is None:
        for t in K_TESTS:
            out.append((t, K_FUNCS[t][1], "NOT RUN", "corpus locator absent"))
        return out
    cp = Corpus(loc)
    for t in K_TESTS:
        f, label = K_FUNCS[t]
        try:
            ok, msg = f(cp)
            st = "SUPERSEDED" if ok is None else ("PASS" if ok else "FAIL")
        except Exception as e:  # a crash is a FAIL
            st, msg = "FAIL", f"raised {type(e).__name__}: {e}"
        out.append((t, label, st, msg))
    return out


# ==================================================================== main

def write_baselines():
    """C0 only: write the frozen 0.1.0 outputs once (spec r6 K-14 baseline
    integrity). Refuses to overwrite."""
    if A.ADAPTER_VERSION != "0.1.0":
        sys.exit("baselines are the 0.1.0 outputs; the adapter version is " + A.ADAPTER_VERSION)
    if BASELINE_DIR.exists() and any(BASELINE_DIR.iterdir()):
        sys.exit(f"baselines already written; refusing to overwrite ({BASELINE_DIR.name})")
    loc = load_locator(False)
    if loc is None:
        sys.exit("corpus locator absent")
    cp = Corpus(loc)
    BASELINE_DIR.mkdir(parents=True, exist_ok=True)
    names = []
    for k, e in loc["packages"].items():
        for cfg, rr in RD.CONFIGS.items():
            r = None if rr is None else {a: cp.ref(b) for a, b in rr.items()}
            items, counts, warns = cp.pkg(k, r)
            n = RD.baseline_name(e["sha256"], cfg)
            (BASELINE_DIR / n).write_bytes(RD.dump(RD.serialize(items, counts, warns)))
            names.append(n)
    srcs = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest()
            for f in sorted(str(p.relative_to(ROOT)).replace("\\", "/")
                            for p in (ROOT / "adef" / "adapters").glob("motec_m1_*"))}
    man = RD.write_manifest(BASELINE_DIR, names, {
        "adapterVersion": A.ADAPTER_VERSION, "limitsVersion": C.LIMITS_VERSION,
        "python": sys.version.split()[0], "configs": RD.CONFIGS, "sources": srcs,
        "packages": sorted(e["sha256"] for e in loc["packages"].values())})
    h = hashlib.sha256((BASELINE_DIR / "MANIFEST.json").read_bytes()).hexdigest()
    print(f"wrote {len(names)} baseline files; MANIFEST.json sha256 {h}")


def write_expected_new_items():
    """C0-r2 only: establish, independently of the adapter's selection and
    display-item code, the new items C3 and C4 must add on the corpus (owner
    A.6): the stored pkg.calibrations records read directly from the tree,
    and the axis-only tables found from the dictionary by the spec r5 K-12
    rule. Cross-checked against K-12 / CAL_SELECTIONS counts and against
    the exports. Local (git-ignored, D-8); its digest is pinned in the
    ledger. Refuses to overwrite."""
    if A.ADAPTER_VERSION != "0.1.0":
        sys.exit("the expected new items are established on 0.1.0; the adapter version is " + A.ADAPTER_VERSION)
    if EXPECTED_NEW_PATH.exists():
        sys.exit("expected-new-items file already written; refusing to overwrite")
    loc = load_locator(False)
    if loc is None:
        sys.exit("corpus locator absent")
    cp = Corpus(loc)
    out = {}
    for k, e in loc["packages"].items():
        x = A._mandatory(cp.raw(k), C.LIMITS)
        t = x["tree"]
        root = S.find_package_root(t)
        blocks = [c for c in root.children if c.x == 0x09 and c.is_container]
        sel = {}
        for blk in blocks:
            for n in blk.children:
                if C.property_key(t, n) == b"pkg.calibrations":
                    for r in n.children[1].children:
                        key = t.leaf_bytes(r.children[0]).rstrip(b"\0").decode("ascii")
                        if key in sel:
                            sys.exit("duplicate stored selection key")
                        sel[key] = t.leaf_bytes(r.children[1]).rstrip(b"\0").decode("ascii")
        chan = x["dic"]["channelDisplay"]
        axo = []
        for it in x["dic"]["items"]:
            if it["kind"] != "Table" or it.get("display", {}).get("DisplayUnit"):
                continue
            body = it["axes"].get("body") or {}
            disp_axes = [a for r, a in it["axes"].items() if r != "body"
                         and (chan.get(a.get("input") or "") or (None, {}))[1].get("DisplayUnit")]
            if (body.get("type") == "f32" and body.get("base") == 0
                    and any(a.get("type") == "f32" and a.get("offset") is not None for a in disp_axes)):
                axo.append("enrichment-display:" + it["path"])
        p8 = e["sha256"][:8]
        if len(sel) != RD.CAL_SELECTIONS.get(p8, 0) or len(axo) != RD.K12_AXIS_ONLY[p8]:
            sys.exit(f"{p8}: counts differ from the spec (selections {len(sel)}, axis-only {len(axo)})")
        out[p8] = {"calibrationSelections": sel, "axisOnly": sorted(axo), "rootPropertyBlocks": len(blocks)}
    # cross-check with the exports: every exported proxy that is stored has the stored value
    matched = 0
    for ex, k in K_EXPORTS.items():
        names = {q.get("Name"): (q.find("Cell").text or "").strip() for q in cp.export(ex).iter("Parameter")
                 if q.get("Name", "").endswith(".Calibration.Proxy")}
        stored = out[loc["packages"][k]["sha256"][:8]]["calibrationSelections"]
        for n, v in stored.items():
            if n not in names or names[n] != v:
                sys.exit(f"{ex}: a stored selection is not equal to its exported proxy")
            matched += 1
    if matched != 10:
        sys.exit(f"stored selections matched to exports: {matched}, expected 10")
    doc = {"note": "C0-r2 expected new items (owner A.6), established independently of the adapter's "
                   "C3/C4 code. MoTeC-derived: local only (D-8).",
           "rule": {"calibrationSelections": "pkg.calibrations x0A records (key, value) in root x09 blocks, read from the tree",
                    "axisOnly": "Table, no body DisplayUnit, f32 body at base 0, an f32 stored axis whose input "
                                "channel has a DisplayUnit (spec r5 K-12 rule)"},
           "packages": out}
    raw = json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=True).encode("ascii")
    EXPECTED_NEW_PATH.write_bytes(raw)
    print(f"wrote expected new items for {len(out)} packages; stored selections {sum(len(v['calibrationSelections']) for v in out.values())} "
          f"(10/10 equal to exports); axis-only {sum(len(v['axisOnly']) for v in out.values())}; "
          f"sha256 {hashlib.sha256(raw).hexdigest()}")


TRANSCRIPT_FILES = ("adef/adapters/motec_m1_*", "tests/m1_*", "tests/run_motec_m1_tests.py")


def transcript_header(phase):
    """Self-binding transcript header (AG-M1B-C0-05): versions, every
    production and test file's SHA-256, and the complete LIMITS mapping."""
    print(f"python {sys.version.split()[0]}; adapter {A.ADAPTER_ID} {A.ADAPTER_VERSION}; "
          f"limits {C.LIMITS_VERSION}; phase {phase or '(raw results)'}")
    files = sorted({str(p.relative_to(ROOT)).replace("\\", "/") for g in TRANSCRIPT_FILES for p in ROOT.glob(g)
                    if p.is_file()})
    for f in files:
        print(f"sha256 {hashlib.sha256((ROOT / f).read_bytes()).hexdigest()}  {f}")
    print("LIMITS " + json.dumps(C.LIMITS, sort_keys=True))
    print("ledger constants " + json.dumps(LEDGER.get("constants", {}), sort_keys=True))


def main():
    global PHASE
    args = sys.argv[1:]
    if "--write-baselines" in args:
        write_baselines()
        return
    if "--write-expected-new-items" in args:
        write_expected_new_items()
        return
    no_corpus = "--no-corpus" in args
    phase = None
    if "--phase" in args:
        phase = args[args.index("--phase") + 1]
        if phase not in PHASES:
            sys.exit(f"--phase must be one of {PHASES}")
        PHASE = phase
    transcript_header(phase)
    for tid, label, f in TESTS:
        try:
            ok, msg = f()
            report(tid, label, bool(ok), msg)
        except Exception as e:  # a crash is a FAIL, never a silent pass
            report(tid, label, False, f"raised {type(e).__name__}: {e}")
    try:
        gv01()
    except Exception as e:
        report("GV-01", "synthetic package cross-checked by Garage (read-only)", False,
               f"raised {type(e).__name__}: {e}")
    synth = list(RESULTS)
    print("\n----- K suite (local corpus, by SHA-256; never H1/H2) -----")
    k = k_suite(load_locator(no_corpus))
    for t, label, st, msg in k:
        report(t, label, st == "PASS", msg, status=st)
    print("\n----- summary -----")
    r3s = [r for r in synth if r[0] in R3_IDS]
    sp = sum(1 for r in r3s if r[2] == "PASS")
    ss = [r[0] for r in r3s if r[2] == "SKIP"]
    sf = [r[0] for r in r3s if r[2] == "FAIL"]
    kr3 = [r for r in k if r[0] in R3_IDS]
    kp = sum(1 for r in kr3 if r[2] == "PASS")
    knr = sum(1 for r in k if r[2] == "NOT RUN")
    ksup = [r[0] for r in kr3 if r[2] == "SUPERSEDED"]
    kf = [r[0] for r in kr3 if r[2] == "FAIL"]
    print(f"r3 synthetic: {sp}/{len(r3s)} passed, {len(ss)} skipped {ss or ''}. Failed: {sf or 'none'}")
    if knr:
        print(f"K suite: NOT RUN ({knr}) - the M1-B acceptance gate is not met without it (G-3)")
    else:
        print(f"r3 K suite: {kp}/{len(kr3) - len(ksup)} passed, superseded {ksup}. Failed: {kf or 'none'}")
    corr = [r for r in RESULTS if r[0] not in R3_IDS]
    print(f"corrective tests (spec r5/r6): {sum(1 for r in corr if r[2] == 'PASS')}/{len(corr)} pass on this code")
    problems = completeness(RESULTS, expected_ids(LEDGER))
    print(f"results: {len(RESULTS)} for {len(expected_ids(LEDGER))} expected test ids "
          f"({len(LEDGER['r3Tests'])} r3 + {len(LEDGER['tests'])} ledger); completeness problems: {problems or 'none'}")
    if phase is None:
        sys.exit(1 if (sf or kf or problems or any(r[2] == "FAIL" for r in corr)) else 0)
    print(f"\n----- phase ledger: {phase} -----")
    tally = {}
    for tid, label, st, msg in RESULTS:
        cls, note = classify(tid, st, msg, phase, LEDGER)
        tally.setdefault(cls, []).append(tid)
        if tid not in R3_IDS or cls not in ("PASS",):
            print(f"[{cls}] {tid}  {note}")
    for cls in ("PASS", "BASELINE-PASS", "XFAIL", "STOP", "FAIL", "UNEXPECTED", "NOT RUN", "SUPERSEDED"):
        if cls in tally:
            r3n = sum(1 for t in tally[cls] if t in R3_IDS)
            print(f"{cls}: {len(tally[cls])} ({r3n} r3)" + ("" if cls in ("PASS", "BASELINE-PASS", "XFAIL")
                                                            else f" {tally[cls]}"))
    g = gate([c for c in tally for _ in tally[c]], problems)
    print(f"phase {phase} gate: {g}")
    sys.exit(0 if g == "MET" else 1)


if __name__ == "__main__":
    main()
