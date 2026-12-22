#!/usr/bin/env python3
"""Tests for the common extraction command (adef/extract.py), the GM E92 adapter and the registration of the MoTeC M1 adapter.

    python tests/run_extract_tests.py

The first group runs on made-up files. The second runs on the private files
under local/gm-e92 and local/motec-m1 and on the Garage snapshot, and is
reported as NOT RUN when they are absent. Its reference is what the accepted standalone extractor 0.9.1
wrote for the ten flash files (local/gm-e92/extracted-r9b).
"""
import collections
import contextlib
import csv
import glob
import hashlib
import inspect
import io
import json
import os
import pathlib
import re
import struct
import subprocess
import sys
import tempfile
import types
from concurrent.futures import ProcessPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))
from adef import extract as x                                                           # noqa: E402
from adef import run_slice                                                              # noqa: E402
from adef.adapters import gm_e92_adapter as e92                                         # noqa: E402
from adef.adapters import motec_m1_adapter as m1a                                       # noqa: E402
from adef.adapters import motec_m1_container as m1c                                     # noqa: E402
from adef.core import registry                                                          # noqa: E402
from adef.core.envelope import CanonicalItem, canonical_bytes                           # noqa: E402
import gm_e92_extract as g                                                              # noqa: E402  (the standalone tool, loaded apart from the adapter's)
import m1_synth as m1                                                                   # noqa: E402  (the made-up packages of the M1 suite)

LOCAL = ROOT / "local" / "gm-e92"
ACCEPTED = LOCAL / "extracted-r9b"
SYNTHETIC_SOURCE = ROOT / "fixtures" / "sample.synthwidget"
FAKE_VIN = "1AAAA11A1A1000001"
OS = 99999999


# --- made-up files ---------------------------------------------------------------

def put(image, address, fmt, *values):
    struct.pack_into(">" + fmt, image, address, *values)


def image(os_number=OS, part=12345678):
    im = bytearray(g.FULL)
    put(im, 0x0C0105, "I", os_number)
    for _, _, start, _ in g.SEGMENTS:
        put(im, start + 5, "I", part)
    put(im, 0x060000, "24H", *range(1, 25))
    put(im, 0x060040, "3B", 0, 5, 6)
    put(im, 0x060050, "f", 0.1)
    put(im, 0x060060, "3h", -800, 0, 800)
    put(im, 0x1C0000, "3H", 0x0005, 0x0016, 0x0036)
    return im


def data_files(sha):
    """Every kind of setting: single value, curve, array, table, layers, trouble codes; confirmed, limited, not proven, unknown."""
    def d(ident, address, kind, size, **more):
        return {"id": ident, "name": "Name of " + ident, "category": "made_up", "units": "", "cpu_address": "0x%06X" % address, "data_type": kind, "scale": 1.0,
                "dimensions": size, "axes": {}, "scaling_formula": "raw", "confidence": "high", "evidence": "", "defined_in": "Round 3", **more}
    fixed = lambda n, source="firmware": {"name": "A", "units": "", "kind": "explicit_labels", "labels": list(range(1, n + 1)), "source": source}
    stored = {"name": "Temp", "units": "degC", "kind": "memory", "cpu_address": "0x060060", "data_type": "int16", "length": 3, "scale": 0.125,
              "ghidra_axis_verified": False}
    defs = {"target_os": str(OS), "ecm_family": "E92", "parameters": [
        d("single", 0x060050, "float32", [], units="g", evidence="seen in " + FAKE_VIN), d("array", 0x060000, "uint16", [4]),
        d("curve", 0x060000, "uint16", [3], units="RPM", axes={"x": stored}),
        d("table", 0x060000, "uint16", [2, 3], axes={"x": fixed(3), "y": fixed(2)}),
        d("weak", 0x060000, "uint16", [2, 3], axes={"x": fixed(3), "y": fixed(2)}),
        d("layers", 0x060000, "uint16", [2, 3, 4], scale=0.5, axes={"x": fixed(4), "y": fixed(3), "z": fixed(2)}),
        d("firmware_high", 0x060000, "uint16", []), d("firmware_medium", 0x060002, "uint16", [], confidence="medium"),
        d("codes", 0x060040, "uint8", [3], axes={"x": {"name": "Code", "units": "", "kind": "dtc_code_table_u16", "cpu_address": "0x1C0000", "length": 3}})]}
    text = lambda x_, y, cells, unit="", x_unit="": {"unit": unit, "x": x_, "xUnit": x_unit, "y": y, "yUnit": "", "cells": cells}
    tables = {"1": {"name": "Table", "text": text([1, 2, 3], [1, 2], [[1, 2, 3], [4, 5, 6]])},
              "2": {"name": "Curve", "text": text([-100, 0, 100], [""], [[1, 2, 3]], "rpm", "°C")}, "50": {"name": "Codes"}}
    cover = {"id": 1, "name": "Table", "category": "", "size": "2 x 3", "unit": "", "extractedAs": "table", "state": "confirmed", "tuned": "no"}
    ref = {"source": "made up", "extra": [], "round1": {}, "digests": {}, "code_names": {"P0016": "Cam"}, "tables": tables,
           "parameters": {"table": {"hpt": "1"}, "weak": {"hpt": "1", "identity": "weak"}, "curve": {"hpt": "2"}, "codes": {"hpt": "50"},
                          "firmware_high": {"hpt": None, "support": "firmware only"}, "firmware_medium": {"hpt": None, "support": "firmware only"}},
           "files": {sha: {"calibration": "made up", "tables": tables, "values": {},
                           "codes": {"P0005": [False, g.MODES[0]], "P0016": [True, g.MODES[1]], "P0036": [True, g.MODES[2]]}}},
           "coverage": [cover, dict(cover, id=3, extractedAs="", state="not located")]}
    return defs, ref


@contextlib.contextmanager
def made_up(change=lambda im: None, defs=None, ref=None, reference=True):
    """A folder with a flash file and its data files, named by the adapter's variable. The file's name holds a made-up VIN."""
    with tempfile.TemporaryDirectory() as folder:
        folder, im = pathlib.Path(folder), image()
        change(im)
        source = folder / ("tune " + FAKE_VIN + ".bin")
        source.write_bytes(im)
        d, r = data_files(hashlib.sha256(im).hexdigest())
        (defs or (lambda _: None))(d), (ref or (lambda _: None))(r)
        (folder / e92.DEFINITIONS).write_text(json.dumps(d), encoding="utf-8")
        if reference:
            (folder / e92.REFERENCE).write_text(json.dumps(r), encoding="utf-8")
        before = os.environ.get(e92.DATA_VARIABLE)
        os.environ[e92.DATA_VARIABLE] = str(folder)
        try:
            yield source, folder
        finally:
            os.environ.pop(e92.DATA_VARIABLE)
            if before is not None:
                os.environ[e92.DATA_VARIABLE] = before


@contextlib.contextmanager
def adapter(**hooks):
    """One more registered adapter, for a made-up extension."""
    manifest = registry.AdapterManifest(**{**dict(adapter_id="a-test", adapter_version="0", formats=(".probe",), method="made up", read_only=True,
                                                  detect=lambda p: p.endswith(".probe"), extract=lambda p: ([], {}, [], None)), **hooks})
    registry.register(manifest)
    try:
        with tempfile.TemporaryDirectory() as folder:
            source = pathlib.Path(folder) / (FAKE_VIN + ".probe")
            source.write_bytes(b"probe")
            yield source
    finally:
        registry._REGISTRY.pop("a-test")


def fails(path):
    try:
        x.extract_file(path)
    except x.ExtractionError as e:
        return e.status, str(e)
    return None


def command(*args):
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = x.main([str(a) for a in args])
    return code, said.getvalue()


def layered(v, size):
    """The extractor's own layout, layers of rows, from the item's value."""
    n = 0 if size == "1" else len(size.split(" x "))
    return v if n == 3 else [v] if n == 2 else [[v]] if n == 1 else [[[v]]]


def restored(content):
    """extraction.json, rebuilt from nothing but the envelope. The adapter has no part in it."""
    items = {i["id"]: i for i in content["items"]}
    of = lambda level, kind=None: sorted((i for i in items.values() if i["level"] == level and kind in (None, i["kind"])), key=lambda i: i["meta"]["recordIndex"])
    plain = lambda i: {k: v for k, v in i["meta"].items() if k not in ("recordIndex", "identityClass", "valueVerification", "identityConfirmedIn")}
    calibrations = []
    for i in of("calibrations"):
        meta = plain(i)
        del meta["dimensionOrder"]
        calibrations.append({**meta, "id": i["id"].removeprefix("calibration/"), "unit": i["unit"], "stored": layered(meta["stored"], meta["size"]),
                             "values": layered(i["value"], meta["size"])})
    return {"snapshot": items["source/identity"]["meta"], "warnings": items["source/identity"]["warnings"],
            "segments": [plain(i) for i in of("source-structure", "file-segment")], "calibrations": calibrations,
            "coverage": [plain(i) for i in of("hp-tuners-parameters")]}


def text_of(doc):
    """Sorted keys, but every number as it was written: 1 and 1.0 differ here, unlike with ==."""
    return json.dumps(doc, sort_keys=True, ensure_ascii=False, allow_nan=False)


def standalone(source, folder):
    """What the accepted tool itself writes, through its own command line."""
    more = ["--reference", str(folder / e92.REFERENCE)]
    with contextlib.redirect_stdout(io.StringIO()):
        assert g.main([str(source), "--out", str(folder / "alone"), "--definitions", str(folder / e92.DEFINITIONS), *more]) == 0
    return json.loads((folder / "alone" / "extraction.json").read_text(encoding="utf-8"))


# --- the adapter, on made-up files -------------------------------------------------

def nothing_is_lost():
    """The envelope, as stored, holds the whole document of the standalone tool, with and without a reference."""
    for reference in (True, False):
        with made_up(reference=reference) as (source, folder):
            content = json.loads(canonical_bytes(x.extract_file(source)))["content"]
            alone = standalone(source, folder)
            assert len(alone["calibrations"]) == 9 and text_of(restored(content)) == text_of(alone)


def values_and_kinds():
    with made_up() as (source, _):
        items = {i["id"]: i for i in x.extract_file(source)["content"]["items"]}
    got = {k.split("/")[1]: (i["kind"], i["value"], i["meta"]["dimensionOrder"]) for k, i in items.items() if k.startswith("calibration/")}
    rows = [[1, 2, 3], [4, 5, 6]]
    assert got == {"single": ("scalar", 0.1, []), "array": ("array", [1, 2, 3, 4], ["x"]), "curve": ("curve", [1, 2, 3], ["x"]), "table": ("table", rows, ["y", "x"]),
                   "weak": ("table", rows, ["y", "x"]), "codes": ("trouble-code-list", [0, 5, 6], ["x"]),
                   "firmware_high": ("scalar", 1, []), "firmware_medium": ("scalar", 2, []),
                   "layers": ("layered-table", [[[(12 * z + 4 * y + n + 1) / 2 for n in range(4)] for y in range(3)] for z in range(2)], ["z", "y", "x"])}, got
    curve = items["calibration/curve"]
    assert curve["unit"] == "rpm" and curve["meta"]["axes"]["x"]["values"] == [-100, 0, 100] and curve["meta"]["axes"]["x"]["unit"] == "°C"
    assert curve["meta"]["storedType"] == "uint16" and curve["meta"]["address"] == "0x060000" and curve["meta"]["scaling"] == "raw"
    assert items["source/identity"]["value"] == str(OS) and items["source/segment/2"]["value"] == "12345678"


def confidence_is_not_raised():
    with made_up() as (source, _):
        content = json.loads(canonical_bytes(x.extract_file(source)))["content"]
    items = {i["id"]: i for i in content["items"]}
    look = lambda n: (items["calibration/" + n]["meta"]["hpTuners"], items["calibration/" + n]["provenance"])
    assert look("table") == (g.CONFIRMED, "named") and look("weak") == (g.AGREES, "typed-unknown") and look("single") == (g.NOT_COMPARED, "typed-unknown")
    assert look("curve") == (g.LIMITED, "named") and items["calibration/curve"]["warnings"][0].startswith("limitation: x sites: ")
    assert items["calibration/weak"]["warnings"] == ["identity not established: " + g.AGREES] and items["calibration/table"]["warnings"] == []
    assert items["hp-tuners-parameter/3"]["provenance"] == "unknown" and items["hp-tuners-parameter/3"]["meta"]["stateInComparedFiles"] == "not located"
    cover = content["coverage"]
    assert cover["hp-tuners-parameters"] == {"expected": 2, "discovered": 2, "extracted": 1, "unknown": 1, "extractedOfExpected": 0.5}
    assert cover["calibrations"]["expected"] is None and content["extractionStatus"] == "partial"
    assert sum(content["verification"]["results"].values()) == 9
    for status in (g.LIMITED, g.AGREES, g.NOT_COMPARED):
        assert any('"%s"' % status in w for w in content["warnings"]), status


NAMED = {"hp-tuners-confirmed", "hp-tuners-by-firmware-code", "firmware-only"}
CLASSES = {**dict.fromkeys((g.CONFIRMED, g.CORRECTED, g.SHARED, g.LIMITED, g.IDENTICAL, g.IDENTICAL_LIMITED), "hp-tuners-confirmed"),
           **dict.fromkeys((g.BY_CODE, g.BY_CODE_UNREAD), "hp-tuners-by-firmware-code"), **dict.fromkeys((g.AGREES, g.UNPROVEN), "not-proven"),
           **dict.fromkeys((g.DIFFERS, g.INCOMPLETE, g.NOT_COMPARED, "not compared", "a result added later"), "not-established")}


def every_result_has_its_class():
    """Every result the extractor can give; one it may add later is not named (F-1)."""
    record = {"identifiedBy": "firmware only", "firmware": "high"}
    assert {r: e92._identity(r, record) for r in CLASSES} == CLASSES and set(e92._NAMED) == NAMED
    look = lambda by, sure: e92._identity(g.ABSENT, {"identifiedBy": by, "firmware": sure})
    assert [look("firmware only", c) for c in g.CONFIDENCE] == ["firmware-only"] * 3 + ["not-established"] * 2
    assert look("", "high") == look("values only", "high") == e92._identity(g.ABSENT) == "not-established"
    # P-1: confirmations elsewhere keep only an HP Tuners identity whose data was not compared, and raise nothing else
    sure = {"hptId": "1", "identifiedBy": "firmware code and values", "firmware": "high"}
    assert e92._identity(g.NOT_COMPARED, sure, ["a compared file"]) == "hp-tuners-confirmed"
    assert e92._identity(g.NOT_COMPARED, sure) == e92._identity(g.NOT_COMPARED, dict(sure, hptId=""), ["a compared file"]) == "not-established"
    assert {r: e92._identity(r, sure, ["a compared file"]) for r in CLASSES if r != g.NOT_COMPARED} == {r: c for r, c in CLASSES.items() if r != g.NOT_COMPARED}
    # P-2: a record counts only if its evidence is that of what HP Tuners showed in its file and of the rules it is compared by
    fix = {"hpt": "1", "hpt_value": 5.0, "tolerance": 0.1}
    good = g.rules(5.0, fix)
    held = lambda c, flag, value=5.0: {"calibration": c, "values": {k: v for k, v in (("flag", flag), ("t", value)) if v is not None}}
    files = {"f1": held("one", 0), "f2": held("two", 1), "f3": held("three", None), "f5": held("five", 0), "f6": held("six", 0),
             "f7": held("seven", 0, 6.0), "f8": held("eight", 0, None)}
    records = [{"file": f, "calibration": c, "evidence": good} for f, c in (("f1", "one"), ("f1", "one"), ("f2", "two"), ("f3", "three"), ("f4", "four"),
                                                                            ("f5", "other"), ("f7", "seven"), ("f8", "eight"))]
    records += [{"file": "f6", "calibration": "six", "evidence": e} for e in ("0" * 64, "", None, good.upper(), g.rules(5.0, dict(fix, tolerance=0.2)), 5)]
    records += [{"file": "f6", "calibration": "six"}, {"file": "f8", "calibration": "eight", "evidence": g.rules(None, fix)}]      # evidence of nothing
    ref = {"parameters": {"t": {"axes": {"x": {"by_flag": {"cpu_address": "0x10", "when": {}}}}}}, "files": files, "digests": {"t": records}}
    confirm = lambda flag, rules=fix, **k: e92._confirmations(dict({"id": "t", "hptId": "1"}, **k), (ref, {}, {} if flag is None else {16: ("flag", flag)},
                                                                                                         lambda i: rules))
    assert confirm(0) == (["one"], ["flag"], True, 10) and confirm(1) == (["two"], ["flag"], True, 10) and confirm(2) == ([], ["flag"], True, 10)
    assert confirm(None) == ([], ["0x10 (no setting read)"], True, 10) and confirm(0, hptId="") == ([], [], False, 0)
    assert confirm(0, dict(fix, tolerance=0.2)) == (["six"], ["flag"], True, 13) and confirm(0, dict(fix, hpt_value=None)) == ([], ["flag"], False, 14)
    assert e92._confirmations({"id": "t", "hptId": "1"}, (None, {}, {}, None)) == ([], [], False, 0)
    assert [e92._evidence_holds({"id": "t"}, r, files[r["file"]], fix) for r in records if r["file"] in ("f1", "f6", "f7", "f8")] == [True, True] + [False] * 10
    table = {"hpt": "1"}                                                                  # a malformed capture is no evidence, and no error
    assert not any(e92._evidence_holds({"id": "t"}, {"evidence": g.rules(None, table)}, other, table)
                   for other in ({"tables": {"1": {"text": {}}}}, {"tables": {"1": {"text": None}}}, {"tables": {"1": {"text": {"cells": [[None]]}}}}, {}))
    checks = {**dict.fromkeys((g.CONFIRMED, g.CORRECTED, g.SHARED, g.LIMITED), "compared-confirmed"), g.IDENTICAL: "identical-to-compared-data",
              g.IDENTICAL_LIMITED: "identical-to-compared-data", g.AGREES: "compared-agrees", g.BY_CODE: "compared-agrees", g.DIFFERS: "compared-differs",
              g.INCOMPLETE: "comparison-incomplete", g.ABSENT: "no-hp-tuners-parameter", g.NOT_COMPARED: "not-compared", g.UNPROVEN: "not-compared",
              g.BY_CODE_UNREAD: "not-compared", "not compared": "not-compared", "a result added later": "unknown-result"}
    assert {r: e92._value_check(r) for r in checks} == checks
    a, b, c = (types.SimpleNamespace(meta={"identityClass": k, "valueVerification": v}) for k, v in (
        ("hp-tuners-confirmed", "compared-confirmed"), ("hp-tuners-by-firmware-code", "not-compared"), ("hp-tuners-confirmed", "identical-to-compared-data")))
    both = lambda result, parameter: e92._coverage({"resultInThisFile": result, "id": parameter}, {"1": [a], "2": [a, b], "3": [a, c]})
    assert both("not extracted", 9) == ("not-extracted", "not-extracted") and both("x", 1) == ("hp-tuners-confirmed", "compared-confirmed")
    assert both("x", 2) == ("hp-tuners-by-firmware-code", "not-compared") and both("x", 3) == ("hp-tuners-confirmed", "identical-to-compared-data")
    assert both("x", 4) == ("not-established", "unknown-result")


def firmware_names_are_named_as_such():
    """F-1: a firmware-only setting is named, but never as an HP Tuners identity, and nothing the extractor says of it changes."""
    with made_up() as (source, folder):
        items = {i["id"]: i for i in json.loads(canonical_bytes(x.extract_file(source)))["content"]["items"]}
        alone = {r["id"]: r for r in standalone(source, folder)["calibrations"]}
    for name, sure in (("firmware_high", "high"), ("firmware_medium", "medium")):
        i, meta = items["calibration/" + name], items["calibration/" + name]["meta"]
        assert (i["provenance"], meta["identityClass"]) == ("named", "firmware-only")
        assert i["warnings"] == ["firmware identity, no corresponding HP Tuners parameter; firmware confidence: " + sure]
        assert (meta["hpTuners"], meta["identifiedBy"], meta["firmware"], meta["hptId"]) == (g.ABSENT, "firmware only", sure, "")
        assert all(meta[k] == alone[name][k] for k in ("hpTuners", "identifiedBy", "firmware", "firmwareEvidence", "firmwareLimits", "limitations", "notVerified", "comparison"))
    assert {k: items["calibration/" + k]["meta"]["identityClass"] for k in ("table", "curve", "weak", "single")} == \
        {"table": "hp-tuners-confirmed", "curve": "hp-tuners-confirmed", "weak": "not-proven", "single": "not-established"}
    assert [items["hp-tuners-parameter/%d" % n]["meta"]["identityClass"] for n in (1, 3)] == ["not-proven", "not-extracted"]


def verification_says_what_was_done():
    def scope(**k):
        with made_up(**k) as (source, folder):
            v = x.extract_file(source)["content"]["verification"]
            used = v["provenance"]
            assert used["extractorVersion"] == g.VERSION == "0.9.1"
            assert used["definitions"] == {"name": e92.DEFINITIONS, "sha256": hashlib.sha256((folder / e92.DEFINITIONS).read_bytes()).hexdigest()}
            return v["scope"], used["reference"] and used["reference"]["name"]
    assert scope() == ("compared-with-reference-application", e92.REFERENCE)
    assert scope(ref=lambda r: r.update(files={})) == ("none-supplied", e92.REFERENCE)
    assert scope(reference=False) == ("none-supplied", None)
    with made_up(reference=False) as (source, _):
        assert not any(i["provenance"] == "named" for i in x.extract_file(source)["content"]["items"] if i["level"] == "calibrations")


def only_a_flash_file_is_detected():
    with tempfile.TemporaryDirectory() as folder:
        def seen(name, data):
            p = pathlib.Path(folder) / name
            p.write_bytes(data)
            return e92.detect(str(p))
        good = bytes(image())
        assert seen("a.bin", good) and seen("b.BIN", good) and seen("c.bin", good[:0x0FFF0] + good[0x10000:])
        assert not seen("d.dat", good) and not seen("e.bin", good[:-1]) and not seen("f.bin", b"") and not seen("g.bin", bytes(g.FULL))
        assert not seen("h.bin", b"\xff" * g.FULL) and not seen("i.bin", bytes(image(part=7))) and not e92.detect(str(pathlib.Path(folder) / "absent.bin"))


def refusals_are_told():
    with made_up(change=lambda im: put(im, 0x0C0105, "I", 12345678)) as (source, _):
        assert fails(source) == ("extraction-failed", "this file holds operating system 12345678; the definitions are for 99999999")
    with made_up(change=lambda im: put(im, 0x060050, "I", 0x7FC00000)) as (source, _):
        assert fails(source)[0] == "extraction-failed" and "not a finite number" in fails(source)[1]
    with made_up(defs=lambda d: d["parameters"][1].update(dimensions=FAKE_VIN)) as (source, _):
        assert fails(source)[0] == "extraction-failed"
    with made_up(defs=lambda d: d["parameters"][1].update(data_type=FAKE_VIN)) as (source, _):
        assert "[VIN removed]" in fails(source)[1] and FAKE_VIN not in fails(source)[1]
    with made_up() as (source, folder):
        (folder / e92.DEFINITIONS).unlink()
        assert e92.DEFINITIONS in fails(source)[1] and e92.DATA_VARIABLE in fails(source)[1] and str(folder) not in fails(source)[1]
    with made_up() as (source, folder):
        (folder / e92.REFERENCE).write_text("{", encoding="utf-8")                      # damaged is not the same as absent
        assert fails(source) == ("extraction-failed", "JSONDecodeError")


def the_extractor_is_not_copied():
    source = (ROOT / "adef" / "adapters" / "gm_e92_adapter.py").read_text(encoding="utf-8")
    assert not re.search(r"0x[0-9A-Fa-f]{4,}|\bstruct\b|\bround\(|\btidy\b|\bcompare\(", source)
    assert pathlib.Path(e92._tool().__file__) == ROOT / "tools" / "gm_e92_extract.py"
    defaults = inspect.getsource(g.main)
    assert '"%s"' % e92.DEFINITIONS in defaults and '"%s"' % e92.REFERENCE in defaults


# --- the common command ------------------------------------------------------------

def one_command_for_every_format():
    """The real process: two formats and a file nobody knows, in one call, without the name of any file."""
    with made_up() as (source, folder):
        other = folder / (FAKE_VIN + ".txt")
        other.write_text("nothing")
        r = subprocess.run([sys.executable, "-I", str(ROOT / "adef" / "extract.py"), str(SYNTHETIC_SOURCE), str(source), str(other), "--out", str(folder / "results")],
                           capture_output=True, text=True, cwd=folder)
        files = sorted((folder / "results").rglob("*.*"))
        assert r.returncode == 1 and not r.stderr, r.stderr
        assert [f.parent.name for f in files] == ["gm-e92-bin", "synthetic-widget-shim"]
        assert "File 3 of 3\n  not extracted (no-adapter-detected)" in r.stdout and FAKE_VIN not in r.stdout
        for f, s in zip(files, (source, SYNTHETIC_SOURCE)):
            sha, raw = hashlib.sha256(s.read_bytes()).hexdigest(), f.read_bytes()
            env = json.loads(raw)
            assert f.stem == sha[:16] and env["content"]["sourceSha256"] == sha and FAKE_VIN.encode() not in raw and raw == canonical_bytes(env)
            assert env["runMetadata"]["contentHash"] == hashlib.sha256(canonical_bytes(env["content"])).hexdigest() and env["runMetadata"]["contentHash"] in r.stdout
            assert set(env["content"]) == {"adapter", "adapterVersion", "sourceSha256", "extractionStatus", "verification", "coverage", "items", "warnings", "limitations"}


def same_result_every_time():
    with made_up() as (source, _):
        a, b = x.extract_file(source), x.extract_file(source)
        assert canonical_bytes(a["content"]) == canonical_bytes(b["content"]) == canonical_bytes(e92.run(str(source))["content"])


def errors_tell_no_path():
    def broken(p):
        raise ValueError("cannot read " + p)
    with adapter(extract=broken) as p:
        assert fails(p) == ("extraction-failed", "ValueError")
    with adapter(detect=broken) as p:
        assert fails(p) == ("detect-failed", "ValueError")
    with adapter(identity=broken) as p:
        assert fails(p) == ("identity-failed", "ValueError")
    with adapter(extract=lambda p: ([CanonicalItem("a", "l", "k", "named", object())], {}, [], None)) as p:
        assert fails(p) == ("extraction-failed", "TypeError")
    with adapter() as p:                                                                # the file's name holds a made-up VIN
        code, said = command(p, p.with_name(FAKE_VIN + ".absent"), "--out", p.parent / "results")
        assert code == 1 and "a-test v0" in said and "read-failed" in said and FAKE_VIN not in said
        assert fails(p.with_name("absent.probe")) == ("read-failed", "FileNotFoundError") and fails(p.parent)[0] == "read-failed"
        assert fails(p) is None


def identity_hook_is_used():
    with adapter(identity=lambda p: "ab" * 32) as p:
        assert x.extract_file(p)["content"]["sourceSha256"] == "ab" * 32


def a_changing_source_is_refused():
    def change(p):
        pathlib.Path(p).write_bytes(b"other")
        return [], {}, [], None
    with adapter(extract=change) as p:
        assert fails(p)[0] == "source-changed"


def a_failed_write_keeps_the_earlier_result():
    with tempfile.TemporaryDirectory() as folder:
        code, _ = command(SYNTHETIC_SOURCE, "--out", folder)
        (path,) = pathlib.Path(folder).rglob("*.json")
        before, replace = path.read_bytes(), x.os.replace

        def stop(*_):
            raise PermissionError("C:/somewhere/" + FAKE_VIN)
        x.os.replace = stop
        try:
            failed, said = command(SYNTHETIC_SOURCE, "--out", folder)
        finally:
            x.os.replace = replace
        assert (code, failed) == (0, 1) and "write-failed): PermissionError" in said and FAKE_VIN not in said
        assert path.read_bytes() == before and [p for p in pathlib.Path(folder).rglob("*") if p.is_file()] == [path]


def usage():
    code, said = command("--list")
    assert code == 0 and all(m.adapter_id in said for m in registry.adapters()) and [f["adapter"] for f in x.formats()] == [m.adapter_id for m in registry.adapters()]
    for args in ([], [str(SYNTHETIC_SOURCE)], ["--out", "x"]):
        with contextlib.redirect_stderr(io.StringIO()):
            try:
                x.main(args)
            except SystemExit as e:
                assert e.code == 2
            else:
                raise AssertionError(args)


def no_manufacturer_in_the_common_parts():
    names = r"(gm|e92|hp.?tuners|hpt|motec|m1|m800|e35|maxx\w*|haltech|nsp|aim|xrk|pdm|htt|corvette)"
    for f in sorted((ROOT / "adef" / "core").glob("*.py")):                             # whole words, as in T3: an old comment names a module
        assert not re.search(r"\b%s\b" % names, f.read_text(encoding="utf-8").lower()), f.name
    for f in (ROOT / "adef" / "extract.py", ROOT / "adef" / "consumer.py"):             # inside names too
        assert not re.search(r"(?<![a-z])%s(?![a-z])" % names, f.read_text(encoding="utf-8").lower()), f.name


def registered_adapters():
    """The MaxxECU log and AiM adapters stay unregistered: they publish time series. Asked of a new process too: a test that
    imports an adapter module registers it, whether or not the package does."""
    code = "import sys; sys.path.insert(0, sys.argv[1]); from adef import extract; print(*[f['adapter'] for f in extract.formats()])"
    alone = subprocess.run([sys.executable, "-c", code, str(ROOT)], capture_output=True, text=True).stdout.split()
    assert alone == [m.adapter_id for m in registry.adapters()] == [
        "gm-e92-bin", "haltech-nsp-axis-copy-shim", "haltech-nsp-definition-shim", "haltech-nsp-listbox-shim", "haltech-nsp-scalar-page-shim",
        "hp-tuners-htt-shim", "maxxecu-save-shim", "motec-e35-shim", "motec-m1-pkg", "motec-pdm-shim", "synthetic-widget-shim"]


# --- MoTeC M1 packages (PI-02) ------------------------------------------------------

M1_ID = "motec-m1-pkg"
M1_LOCATOR = ROOT / "local" / "motec-m1"
M1_VALUES = {"parameters", "enums", "io-resources", "tables"}
# source -> content hash of what the accepted adapter 0.3.1 gave before it was registered (baseline 9b22715, its own run())
M1_ACCEPTED = {
    "54a15c8f7c08d3956779ad228a60c7e2004814fe807f4d583cded24fbdf658a2":
        "b784a9e7f845209516721c08c8951f199e0c4fafec8964ed9ac5dfa1a8b3a8c9",
    "d281c45daa00b4396f49f5d3056b4533892953b0f0d63030d3299280182bb98d":
        "7f16205ab8296b1b0dc862625aeb9be712d2e7652276c3ba0e620e44300a8b6c",
    "c1897212d2fd4957e507c7310ff953ca4fbc98ad54d74adc2cddf6195d056b6a":
        "b6c3256355d3f5a90c2bb2c66cd3383239187bd25a6afe05462958fb1ce55a36",
    "5bb427bea9811440a41e2a1144f23d6c564f9249461c86bb327f0877f74066a5":
        "50df621946b8cc0bbff60828e3a7631dd7d79851d42e548a968b35dc302ff79e",
    "981d44e95a6d7bd649131eaa978b0791295e947b82e8468b2f71b3acae1e4b16":
        "575359a860487e02516910219765d3d6c8a0e43b10f07bc35db4c350da0623fe",
    "52d48569de606e5c8e58171862ddf32ac5d15a91cfe89e2bc27633f4460e8f18":
        "a603b719150c90ca80d9b3e899dd5507869b1cf2772881c8e1228e44841baae4",
    "a0ecd8bfee4a92742e766725365167cbea8d2bb6afd682803cec36132c8e32ca":
        "89a44a1fdc815451e91cde6494d66d87ab466faff1ea67b3b79dd8cb9e8b716c",
    "29cafb0582d9838354398939080bb6eecc9a5ac4f5b8e3ef89588a8be34b0167":
        "7a530917b72de967004247419edda4ecb741871eb9ce938840c4eaa9cca44646",
    "c617b6516e500c6b62a88bc2714e800d8d6b739b40e2fcaae8f883428111d9f7":
        "448dac0faa2ea4442f62b85680b94f07b91f0ecc7ed1a958371079aa897dbe47",
    "f4a572674975198be8dca2a94e63d824e54c87551dba69ecca6303487472b50f":
        "5f159da0237e6bfb7981873c202af85a366871954d3b5e949c1b4a966ccb429a",
    "183ec63f882bea56f11585ff4216e05ff4b0906ab0b9523d7f7a078f0e1d943c":
        "aeefe33735c4868b896d1163e84fb5c4ebbd20757228a71ddc6dae7e4ac792df",
    "1a47f285f84a7ab5361e863ec3e825b1caef18752505c8b74f906ff43c700b73":
        "0f302f4ec4fd9f46d65525610462f1f62cd7588b906d83ea731dbd2ed2678540",
    "d3e6c00c9fe3cb97fa6fdf1d62a43f54c354d0f48c7170c663791b17263aea46":
        "dd23d074d601c2e55fe6e079676526dd72f8ce4155f60cbb5681192e9ac93548",
}


@contextlib.contextmanager
def package(data, name=None):
    """A made-up M1 package in a folder of its own. Its file name holds a made-up VIN."""
    with tempfile.TemporaryDirectory() as folder:
        source = pathlib.Path(folder) / (name or FAKE_VIN + ".m1pkg")
        source.write_bytes(data)
        yield source


def m1_spec(**more):
    """Every kind of value the made-up generator knows, two stores that differ, a library selection and a value the image does not hold."""
    other = m1.make_image({**m1.DEFAULT_WORDS(), 0x00: m1.f32(1.0)}, 0x180)
    spec = m1.two_store_spec(items=m1.DEFAULT_ITEMS() + [m1.P("Eng.Gone", "f32", 0x4000, "deg"), {"k": "CalibrationSchema", "path": "Lib.Sensor.Calibration.Schema"}],
                             extra_props=[m1.calibrations([("Lib.Sensor.Calibration.Proxy", "Maker 123")])], private=True, **more)
    spec["stores"][0]["image"] = other
    return spec


def m1_equals_its_own_run():
    """Both extensions, in any case: found by this adapter alone, and the stored content is byte for byte that of the accepted run()."""
    for name, data in (("a.m1pkg", m1.build(m1_spec())), ("b.M1PKG", m1.build(m1.spec())), ("c.m1pkg-archive", m1.build(m1_spec(archive=True))),
                       ("d.M1Pkg-Archive", m1.build(m1.spec(archive=True)))):
        with package(data, name) as source:
            assert [m.adapter_id for m in registry.adapters() if m.detect(str(source))] == [M1_ID], name
            code, said = command(source, "--out", source.parent / "results")
            (stored,) = (source.parent / "results").rglob("*.*")
            env, sha = json.loads(stored.read_bytes()), hashlib.sha256(data).hexdigest()
            assert code == 0 and stored.parent.name == M1_ID and stored.name == sha[:16] + ".json" and env["content"]["sourceSha256"] == sha, name
            own = m1a.run(str(source))
            assert canonical_bytes(env["content"]) == canonical_bytes(own["content"]) and env["runMetadata"]["contentHash"] == own["runMetadata"]["contentHash"], name
            assert set(env["runMetadata"]) == set(own["runMetadata"]) | {"method"} and source.read_bytes() == data, name
            assert source.stem not in said.replace(M1_ID, "") or len(source.stem) == 1, name


def m1_loses_no_field():
    """Every field of every item, count and warning that extract() gives is in the stored content, and what it says is what the package holds."""
    with package(m1.build(m1_spec())) as source:
        given, counts, warnings, verification = m1a.extract(str(source))
        content = json.loads(canonical_bytes(x.extract_file(source)))["content"]
    plain = lambda v: json.loads(json.dumps(v, default=list, allow_nan=False))
    assert {i["id"]: i for i in content["items"]} == {i.id: plain(vars(i)) for i in given} and len(content["items"]) == len(given)
    assert {k: {f: v[f] for f in counts[k]} for k, v in content["coverage"].items()} == counts and content["warnings"] == sorted(warnings) and verification is None
    items = {i["id"]: i for i in content["items"]}
    assert items["Eng.Trim"]["unit"] == "deg" and items["Eng.Count"]["value"] == -5 and items["Eng.Mode"]["meta"]["enumName"]
    assert items["Eng.Advance"]["value"] == struct.unpack(">f", m1.f32(-12.8))[0] and items["Eng.Advance"]["meta"]["otherCopy"]["value"] == 1.0
    assert items["Tab.One"]["value"]["body"][:3] == [10.0, 20.0, 30.0] and items["Tab.One"]["value"]["axes"]["x"]
    assert items["Io.In.Resource"]["value"] == {"words": [0x6101, 0, 0x6201, 0, 0], "assigned": True}
    assert items["Lib.Sensor.Calibration.Proxy"]["value"] == "Maker 123" and items["Tab.Remote"]["level"] == "not-in-package"
    assert items["snapshot"]["meta"]["selectionBasis"] == "committed_store" and any(w.startswith("copies_differ_committed_selected: 1 ") for w in content["warnings"])
    assert not any(t in json.dumps(content) for t in m1.PRIVATE_TOKENS + (FAKE_VIN,))


def m1_identity_is_not_verification():
    """The five principles: a name comes from the firmware's own dictionary and says nothing of the value; nothing is called verified or confirmed."""
    with package(m1.build(m1_spec())) as source:
        content = json.loads(canonical_bytes(x.extract_file(source)))["content"]
    gone = next(i for i in content["items"] if i["id"] == "Eng.Gone")                      # not readable: its identity stays, its value is not made up
    assert (gone["level"], gone["provenance"], gone["value"], gone["unit"], gone["meta"]["status"]) == ("parameters", "unknown", None, "deg", "offset_out_of_image")
    assert content["coverage"]["parameters"]["unknown"] == 1 and content["extractionStatus"] == "partial"
    assert any(l.startswith("parameters: 1 item(s) of ") for l in content["limitations"])
    assert content["verification"]["scope"] == "none-supplied" and "confirmed" not in json.dumps(content).lower()
    status = {i["id"]: (i["provenance"], i["meta"].get("status")) for i in content["items"]}
    assert status["Eng.Ceiling"] == ("named", "outside_validator_nonzero") and status["Eng.Spare"] == ("named", "nonfinite")      # named, and still told


def m1_enrichment_is_told():
    """The common command supplies no reference files and says so, before and after; the adapter's own interface still takes them."""
    units, system = m1.UNITS_XML, m1.m1sys(m1.hardware_xml())
    with package(m1.build(m1_spec())) as source:
        for name, data in (("units.xml", units), ("09.09.09.0009.m1sys", system)):         # beside the package, where a silent search would find them
            (source.parent / name).write_bytes(data)
        code, said = command(source, "--out", source.parent / "results")
        (stored,) = (source.parent / "results").rglob("*.json")
        env = json.loads(stored.read_bytes())
        enriched = {i.id: i for i in m1a.extract(str(source), references={"units": str(source.parent / "units.xml"),
                                                                          "system": str(source.parent / "09.09.09.0009.m1sys")})[0]}
        plain = {i.id: i for i in m1a.extract(str(source))[0]}
    (listed,) = [f for f in x.formats() if f["adapter"] == M1_ID]
    assert code == 0 and "no manufacturer reference files supplied" in listed["method"] and listed["formats"] == [".m1pkg", ".m1pkg-archive"]
    assert "  method: " + listed["method"] in said and env["runMetadata"]["method"] == listed["method"] and listed["method"] in command("--list")[1]
    assert not any("enrichment" in i["level"] for i in env["content"]["items"]) and not any("reference_" in w for w in env["content"]["warnings"])
    more = {k for k in enriched if k not in plain}
    assert more and all(enriched[k].level.startswith("enrichment-") for k in more) and all(enriched[k] == plain[k] for k in plain)


def m1_refusals_are_kept():
    """What the adapter refuses, the common command refuses with the same code, without a result and without the file's name."""
    good, packed = m1.build(m1.spec()), m1.build(m1.spec(archive=True))
    three = m1.two_store_spec()
    three["stores"] = three["stores"] + [dict(three["stores"][1])]
    uncommitted = m1.two_store_spec()
    uncommitted["stores"][1]["committed"] = m1.u32prop_raw(bytes(5))
    uncommitted["stores"][0]["image"] = m1.make_image({**m1.DEFAULT_WORDS(), 0x00: m1.f32(1.0)}, 0x180)
    bad = {"cut": good[:-40], "tail": good + b"\x01\x02\x03\x04", "head only": b"Mo", "not a package": m1.cont(0x04, [m1.string("x")]),
           "no dictionary": m1.build(m1.spec(no_tuneconfig=True)), "broken dictionary": m1.build(m1.spec(tuneconfig=b"<TuneConfig>")),
           "other firmware": m1.build(m1.spec(fw_guid=bytes(16))), "no firmware id": m1.build(m1.spec(fw_guid=None)), "three stores": m1.build(three),
           "no store": m1.build(m1.spec(stores=[])), "unknown store state": m1.build(uncommitted)}
    archives = {"cut archive": packed[:-10], "archive tail": packed + b"x", "damaged archive": packed[:20] + bytes(len(packed) - 20)}
    codes = {}

    def look(what, name, data):
        with package(data, FAKE_VIN + name) as source:
            try:
                m1a.run(str(source))
                raise AssertionError(what + " is not refused")
            except m1a.M1Refusal as e:
                codes[what] = str(e)
            code, said = command(source, "--out", source.parent / "results")
            assert code == 1 and "not extracted (extraction-failed): %s\n" % codes[what] in said and FAKE_VIN not in said, (what, said)
            assert fails(source) == ("extraction-failed", codes[what]) and not list((source.parent / "results").rglob("*.*")), what
    for what, data in bad.items():
        look(what, ".m1pkg", data)
    for what, data in archives.items():
        look(what, ".m1pkg-archive", data)
    look("too large", ".m1pkg", good + bytes(m1c.LIMITS["input_bytes"]))
    lock = m1c.load_holdout_lock
    m1c.load_holdout_lock = lambda *_: lock() | {hashlib.sha256(good).hexdigest()}
    try:
        look("locked", ".m1pkg", good)
    finally:
        m1c.load_holdout_lock = lock
    assert codes["locked"] == "lock:holdout_locked" and codes["too large"] == "container:input_limit_exceeded" and codes["cut archive"] == "container:archive_truncated"
    assert len(set(codes.values())) >= 9 and all(re.fullmatch(r"[a-z]+:[a-z_]+", c) for c in codes.values()), codes
    for name, data in ((".m1pkg", b"PK" + good[2:]), (".m1pkg", b""), (".m1pkg-archive", b"\xff\xff\x00\x00XX" + packed[6:]), (".zip", good)):
        with package(data, FAKE_VIN + name) as source:                                    # not the format at all: detect() as accepted
            assert not m1a.detect(str(source)) and fails(source)[0] == "no-adapter-detected"


def m1_strict_numbers():
    """R-24: a number JSON has no form for is refused by run(), and so by the common command, although the core would store it."""
    real = m1a.extract
    with package(m1.build(m1.spec())) as source:
        for broken in (float("nan"), float("inf")):
            m1a.extract = lambda *a, **k: ([CanonicalItem("a", "l", "k", "named", {"body": [broken]})], {}, [], None)
            try:
                assert fails(source) == ("extraction-failed", "ValueError")
            finally:
                m1a.extract = real
        assert fails(source) is None


def m1_is_registered_not_copied():
    """The registry holds the accepted detect() and calls the accepted extract(), with the path and nothing else."""
    (manifest,) = [m for m in registry.adapters() if m.adapter_id == M1_ID]
    assert manifest.detect is m1a.detect and manifest.adapter_version == m1a.ADAPTER_VERSION == "0.3.1" and manifest.identity is None and manifest.read_only
    real, seen = m1a.extract, []
    m1a.extract = lambda *a, **k: seen.append((a, k)) or ([], {}, [], None)
    try:
        assert manifest.extract("the path") == ([], {}, [], None) and seen == [(("the path",), {})]
    finally:
        m1a.extract = real


def formats_mixed_in_one_command():
    """The real process: flash file, both M1 forms, a refused M1 package and another format in one call; each gives its own result."""
    with made_up() as (flash, folder):
        good, packed = m1.build(m1_spec()), m1.build(m1_spec(archive=True))
        sources = {"one.m1pkg": good, "two.m1pkg-archive": packed, "three.m1pkg": good[:-40]}
        paths = [folder / (FAKE_VIN + n) for n in sources]
        for p, data in zip(paths, sources.values()):
            p.write_bytes(data)
        r = subprocess.run([sys.executable, "-I", str(ROOT / "adef" / "extract.py"), str(paths[0]), str(flash), str(paths[2]), str(SYNTHETIC_SOURCE), str(paths[1]),
                            "--out", str(folder / "results")], capture_output=True, text=True, cwd=folder)
        assert r.returncode == 1 and not r.stderr and FAKE_VIN not in r.stdout, r.stderr
        assert "File 3 of 5\n  not extracted (extraction-failed): container:container_truncated\n" in r.stdout and r.stdout.count("not extracted (extraction-failed)") == 1
        got = {(f.parent.name, f.stem): f.read_bytes() for f in (folder / "results").rglob("*.*")}
        name = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:16]
        assert set(got) == {(M1_ID, name(paths[0])), (M1_ID, name(paths[1])), ("gm-e92-bin", name(flash)), ("synthetic-widget-shim", name(SYNTHETIC_SOURCE))}
        for p in paths[:2]:
            assert canonical_bytes(json.loads(got[M1_ID, name(p)])["content"]) == canonical_bytes(m1a.run(str(p))["content"])


# --- real files --------------------------------------------------------------------

def flash_files():
    return {hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest(): p for p in sorted(glob.glob(str(LOCAL / "Source" / "bin" / "*.bin")))}


def one_file(job):
    """One flash file, through the registry and the stored bytes, against what the accepted standalone 0.9.1 wrote: the whole
    document, and apart from it every cell and axis site of its CSV files."""
    sha, path = job
    csv.field_size_limit(2 ** 31 - 1)
    content = json.loads(canonical_bytes(x.extract_file(path)))["content"]
    folder = ACCEPTED / sha[:8]
    assert content["adapter"] == "gm-e92-bin" and content["sourceSha256"] == sha
    assert text_of(restored(content)) == text_of(json.loads((folder / "extraction.json").read_text(encoding="utf-8"))), sha[:8]
    read = lambda name: csv.DictReader(io.StringIO((folder / name).read_text(encoding="utf-8-sig")))
    items = {i["id"].removeprefix("calibration/"): i for i in content["items"] if i["level"] == "calibrations"}
    cells = 0
    for r in read("tables.csv"):
        i = items[r["id"]]
        at = dict(x=int(r["xIndex"]), y=int(r["yIndex"]), z=int(r["zIndex"]))
        value, stored = i["value"], i["meta"]["stored"]
        for role in i["meta"]["dimensionOrder"]:
            value, stored = value[at[role]], stored[at[role]]
        assert (str(value), str(stored), i["unit"]) == (r["value"], r["stored"], r["unit"]), (sha[:8], r["id"], at)
        for role, a in i["meta"]["axes"].items():
            assert (str(a["values"][at[role]]), a["unit"]) == (r[role], r[role + "Unit"]), (sha[:8], r["id"], role)
        cells += 1
    assert cells == 82386 and len(items) == 1074
    assert [(r["id"], r["hpTuners"], r["firmware"]) for r in read("calibrations.csv")] == \
        [(k, i["meta"]["hpTuners"], i["meta"]["firmware"]) for k, i in sorted(items.items(), key=lambda p: p[1]["meta"]["recordIndex"])]
    cover = content["coverage"]["hp-tuners-parameters"]
    assert (cover["expected"], cover["extracted"], cover["unknown"]) == (1143, 1050, 93)
    count = lambda level: collections.Counter((i["meta"]["identityClass"], i["provenance"]) for i in content["items"] if i["level"] == level)
    assert count("calibrations") == {("hp-tuners-confirmed", "named"): 602, ("hp-tuners-by-firmware-code", "named"): 425, ("firmware-only", "named"): 32,
                                     ("not-proven", "typed-unknown"): 15}
    assert count("hp-tuners-parameters") == {("hp-tuners-confirmed", "named"): 610, ("hp-tuners-by-firmware-code", "named"): 425,
                                             ("not-proven", "typed-unknown"): 15, ("not-extracted", "unknown"): 93}
    assert all(i["meta"]["valueVerification"] == e92._value_check(i["meta"]["hpTuners"]) and "identityConfirmedIn" not in i["meta"] for i in items.values())
    for i in content["items"]:
        if i["level"] == "hp-tuners-parameters" and i["meta"]["resultInThisFile"] != "not extracted":
            held = [s for s in items.values() if str(i["meta"]["id"]) in s["meta"]["hptId"].split(", ")]
            assert held and i["meta"]["valueVerification"] == min((s["meta"]["valueVerification"] for s in held), key=e92._CHECKS.index), i["id"]
            assert i["meta"]["identityClass"] == min((s["meta"]["identityClass"] for s in held), key=e92._IDENTITIES.index), i["id"]
    only = [i for i in items.values() if i["meta"]["identityClass"] == "firmware-only"]
    assert collections.Counter(i["meta"]["firmware"] for i in only) == {"high": 30, "medium": 2}
    assert all(i["meta"]["hpTuners"] == g.ABSENT and i["meta"]["identifiedBy"] == "firmware only" and not i["meta"]["hptId"] and i["meta"]["name"] and
               i["meta"]["firmwareEvidence"] and i["warnings"][0].startswith("firmware identity, no corresponding") for i in only)
    return cells


def ten_files_equal_the_accepted_output():
    """All ten, side by side. The sources stay as they are."""
    files = flash_files()
    assert len(files) == 10 and {s[:8] for s in files} == {p.name for p in ACCEPTED.iterdir()}
    with ProcessPoolExecutor(5) as pool:
        cells = sum(pool.map(one_file, files.items()))
    print("         10 files, %d cells" % cells)
    assert flash_files() == files


def the_reference_is_required():
    """N-1: the accepted definitions depend on corrections in the reference. Both ways refuse alike, and README says so."""
    path = next(iter(flash_files().values()))
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        (folder / e92.DEFINITIONS).write_bytes((LOCAL / e92.DEFINITIONS).read_bytes())
        before, os.environ[e92.DATA_VARIABLE] = os.environ.get(e92.DATA_VARIABLE), str(folder)
        try:
            status, message = fails(path)
        finally:
            os.environ.pop(e92.DATA_VARIABLE)
            if before is not None:
                os.environ[e92.DATA_VARIABLE] = before
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            code = g.main([path, "--out", str(folder / "out"), "--definitions", str(folder / e92.DEFINITIONS), "--reference", str(folder / "absent.json")])
    assert (status, code, said.getvalue()) == ("extraction-failed", 2, "Not extracted: %s\n" % message)
    assert '("%s")' % message in " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())


EDITED = "8a2164ce"                                                                      # compared with HP Tuners itself
CHANGED = {"injector_di_base_flow_rate": "hp-tuners-confirmed", "fuel_pe_tps_enable": "hp-tuners-confirmed",               # scalar, curve
           "fuel_pe_eq_ratio_table1": "hp-tuners-confirmed", "driver_demand_torque_mode_a": "hp-tuners-confirmed",          # tables
           "hpt_33460_max_boost_limit": "hp-tuners-confirmed", "hpt_14025_oss_tos_physically_connected": "hp-tuners-by-firmware-code",
           "airflow_maf_secondary_enable": "firmware-only", "driver_demand_zero_pedal_drag_curve": "firmware-only",
           "hpt_20217_hp_fuel_pump_o_ring_protect": "not-proven"}
DEMAND = ["driver_demand_torque_mode_" + m for m in "abcd"]
FLAGS = ("driver_demand_axle_mode_flag", "driver_demand_rpm_axis_flag")
COPIES = {"original": ([], None), "values": ([("value", k) for k in CHANGED] + [("axis", "hpt_33460_max_boost_limit", "x")], None),
          "axle torque": ([("set", FLAGS[0], 1)], None), "both flags": ([("set", FLAGS[0], 1), ("set", FLAGS[1], 1)], None),
          "no evidence": ([("value", "fuel_pe_eq_ratio_table1"), ("value", "fuel_pe_tps_enable")], {"fuel_pe_eq_ratio_table1": "none", "fuel_pe_tps_enable": "foreign"})}
TABLE, SCALAR = "fuel_pe_eq_ratio_table1", "injector_di_base_flow_rate"                    # their HP Tuners evidence: a table, a value
EVIDENCE = {"key missing": "no key", "empty": "blank", "zeros": "zeros", "incorrect digest": "wrong", "capture changed": "capture",
            "rules changed": "rules", "capture missing": "no capture", "one record valid": "first invalid", "all records invalid": "all invalid"}
COPIES["evidence intact"] = ([("value", TABLE), ("value", SCALAR)], None)                # the same edits, the reference as it is
COPIES.update({"evidence " + name: ([("value", TABLE), ("value", SCALAR)], {TABLE: how, SCALAR: how}) for name, how in EVIDENCE.items()})
COPIES["display axes"] = ([("value", "spark_ect_correction")], None)                       # its rules hold axes read from this file
COPIES["axle torque, its evidence invalid"] = ([("set", FLAGS[0], 1)], dict.fromkeys(DEMAND, "automatic invalid"))


def changed_records(ref, k, how):
    """P-2: the reference's records of the confirmation of k, or what they rest on, changed as `how` says."""
    fix, records = ref["parameters"][k], ref["digests"][k]
    if how in ("none", "foreign"):
        ref["digests"][k] = [] if how == "none" else [dict(d, file="0" * 64) for d in records]
    elif how == "rules":                                                                 # the same capture, compared by other rules
        fix.update({"tolerance": fix["tolerance"] * 2} if "tolerance" in fix else
                   {"rows": list(range(len(ref["files"][records[0]["file"]]["tables"][fix["hpt"]]["text"]["cells"])))})
    for n, d in enumerate(records if how not in ("none", "foreign", "rules") else ()):
        held = ref["files"][d["file"]]
        if how == "no key":
            del d["evidence"]
        elif how == "blank" or how == "all invalid" and n == 1:
            d["evidence"] = ""
        elif how == "zeros" or how in ("first invalid", "all invalid") and n == 0:
            d["evidence"] = "0" * 64
        elif how == "wrong":
            d["evidence"] = hashlib.sha256(b"not the evidence of this record").hexdigest()
        elif how == "capture":
            if "hpt_value" in fix:
                held["values"][k] += 1
            else:
                held["tables"][fix["hpt"]]["text"]["cells"][0][0] += 0.001
        elif how == "no capture":
            held["values" if "hpt_value" in fix else "tables"].pop(k if "hpt_value" in fix else fix["hpt"])
        elif how == "automatic invalid" and tuple(held["values"][f] for f in FLAGS) == (1, 0):
            d["evidence"] = "0" * 64


def edited_copy(name):
    """A copy of the compared file with the edits of COPIES[name], extracted; where the copy says so, with a reference whose records of
    a setting are taken away or name files that the reference does not hold."""
    edits, records = COPIES[name]
    doc = json.loads((ACCEPTED / EDITED / "extraction.json").read_text(encoding="utf-8"))
    r, axes = {c["id"]: c for c in doc["calibrations"]}, {d["id"]: d.get("axes") or {} for d in json.loads((LOCAL / e92.DEFINITIONS).read_text(encoding="utf-8"))["parameters"]}
    size = {"uint8": 1, "int8": 1, "uint16": 2, "int16": 2, "uint32": 4, "int32": 4, "float32": 4}
    flip = lambda at, kind: data.__setitem__(at + (2 if kind == "float32" else size[kind] - 1), data[at + (2 if kind == "float32" else size[kind] - 1)] ^ 1)
    data = bytearray(pathlib.Path(next(p for s, p in flash_files().items() if s.startswith(EDITED))).read_bytes())
    for e in edits:
        if e[0] == "value":
            flip(int(r[e[1]]["fileOffset"], 16), r[e[1]]["storedType"])
        elif e[0] == "set":
            data[int(r[e[1]]["fileOffset"], 16)] = e[2]
        else:
            kind = axes[e[1]][e[2]]["data_type"]
            flip(int(r[e[1]]["axes"][e[2]]["address"], 16) - 0x10 + axes[e[1]][e[2]].get("header_bytes", 0) + (len(r[e[1]]["axes"][e[2]]["values"]) - 1) * size[kind], kind)
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        (folder / "edited.bin").write_bytes(data)
        if records:
            ref = json.loads((LOCAL / e92.REFERENCE).read_text(encoding="utf-8"))
            for k, how in records.items():
                changed_records(ref, k, how)
            (folder / e92.REFERENCE).write_text(json.dumps(ref), encoding="utf-8")
            (folder / e92.DEFINITIONS).write_bytes((LOCAL / e92.DEFINITIONS).read_bytes())
        before = os.environ.get(e92.DATA_VARIABLE)
        if records:                                                                      # a worker runs several copies: put it back after each
            os.environ[e92.DATA_VARIABLE] = str(folder)
        try:
            return {i["id"]: i for i in json.loads(canonical_bytes(x.extract_file(folder / "edited.bin")))["content"]["items"]}
        finally:
            os.environ.pop(e92.DATA_VARIABLE, None)
            if before is not None:
                os.environ[e92.DATA_VARIABLE] = before


_EDITED = {}


def edited_copies():
    """Every copy of COPIES, extracted once for both tests that look at them."""
    if not _EDITED:
        with ProcessPoolExecutor(5) as pool:
            _EDITED.update(zip(COPIES, pool.map(edited_copy, COPIES)))
    return _EDITED


def identity_is_not_verification():
    """P-1, on controlled copies of a compared file: an edited value is never confirmed, and an established identity stays where its
    evidence applies, also through a flag that changes a unit, but not to a reading that no compared file had."""
    got = edited_copies()
    before, ref = got["original"], json.loads((LOCAL / e92.REFERENCE).read_text(encoding="utf-8"))
    cal = lambda copy, k: got[copy]["calibration/" + k]
    for copy, items in got.items():
        read = lambda i: (i["meta"]["stored"], i["unit"], {r: (a["name"], a["unit"], a["values"]) for r, a in i["meta"]["axes"].items()})
        changed = {k for k, i in items.items() if k.startswith("calibration/") and read(i) != read(before[k])}
        for k, i in items.items():
            m = i["meta"]
            if i["level"] not in ("calibrations", "hp-tuners-parameters"):
                continue
            if copy != "original":                                                       # nothing of a changed file counts as compared here
                assert m["valueVerification"] not in ("compared-confirmed", "compared-agrees"), (copy, k)
            if m["valueVerification"] == "identical-to-compared-data":                    # the same data as a compared file, as the flags of Driver Demand
                assert m["comparison"]["evidence"] == "inherited" if "comparison" in m else True, (copy, k)
            if k.startswith("calibration/") and k not in changed:
                assert (m["identityClass"], i["provenance"]) == (before[k]["meta"]["identityClass"], before[k]["provenance"]), (copy, k)
            for field in ("name", "identifiedBy", "hptId", "firmware", "firmwareEvidence") if k.startswith("calibration/") else ():
                assert m[field] == before[k]["meta"][field], (copy, k, field)
    for k, identity in CHANGED.items():
        i, was = cal("values", k), before["calibration/" + k]
        assert i["meta"]["stored"] != was["meta"]["stored"] or k == "hpt_33460_max_boost_limit", k
        assert (i["meta"]["identityClass"], i["provenance"]) == (identity, was["provenance"]) == (identity, "named" if identity in NAMED else "typed-unknown"), k
        assert i["meta"]["valueVerification"] == ("no-hp-tuners-parameter" if identity == "firmware-only" else "not-compared"), k
        if identity == "hp-tuners-confirmed":
            calibrations = [d["calibration"] for d in ref["digests"][k]]
            assert i["meta"]["hpTuners"] == g.NOT_COMPARED and i["meta"]["identityConfirmedIn"] and set(i["meta"]["identityConfirmedIn"]) <= set(calibrations), k
            assert i["warnings"][0] == "value not compared with HP Tuners in this file; identity confirmed in " + ", ".join(i["meta"]["identityConfirmedIn"]), k
        for h in filter(None, i["meta"]["hptId"].split(", ")):
            p = got["values"]["hp-tuners-parameter/" + h]
            assert (p["meta"]["identityClass"], p["provenance"], p["meta"]["valueVerification"]) == (identity, i["provenance"], "not-compared"), (k, h)
    assert cal("values", "hpt_33460_max_boost_limit")["meta"]["axes"]["x"]["values"] != before["calibration/hpt_33460_max_boost_limit"]["meta"]["axes"]["x"]["values"]
    settings = lambda f: tuple(ref["files"][f]["values"][k] for k in FLAGS)
    for k in DEMAND:
        axle, both = cal("axle torque", k), cal("both flags", k)
        flag = cal("axle torque", FLAGS[0])
        assert (flag["meta"]["identityClass"], flag["meta"]["valueVerification"], flag["meta"]["stored"]) == ("hp-tuners-confirmed", "identical-to-compared-data", 1)
        assert (before["calibration/" + k]["unit"], axle["unit"], both["unit"]) == ("kW", "N·m at the axle", "N·m at the axle"), k
        assert (axle["meta"]["identityClass"], axle["provenance"], axle["meta"]["valueVerification"]) == ("hp-tuners-confirmed", "named", "not-compared"), k
        assert axle["meta"]["identityConfirmedIn"] == [d["calibration"] for d in ref["digests"][k] if settings(d["file"]) == (1, 0)] != [], k
        assert (both["meta"]["identityClass"], both["provenance"], both["meta"]["valueVerification"]) == ("not-established", "typed-unknown", "not-compared"), k
        assert "identityConfirmedIn" not in both["meta"] and both["warnings"][0] == \
            "identity not established: not compared with HP Tuners; no compared file was read with this setting of " + ", ".join(FLAGS), k
        p = got["both flags"]["hp-tuners-parameter/" + both["meta"]["hptId"]]
        assert (p["meta"]["identityClass"], p["provenance"]) == ("not-established", "typed-unknown"), k
    for k in COPIES["no evidence"][1]:
        i = cal("no evidence", k)
        assert (i["meta"]["identityClass"], i["provenance"], i["warnings"][0]) == ("not-established", "typed-unknown", "identity not established: not compared with HP Tuners"), k
    print("         %d copies; %s" % (len(got), ", ".join("%s: %d changed" % (c, sum(i["meta"]["stored"] != before[k]["meta"]["stored"] for k, i in items.items()
                                                                                     if k.startswith("calibration/"))) for c, items in got.items())))


def evidence_is_validated():
    """P-2, on controlled copies of a compared file whose table and value were both edited: a confirmation elsewhere keeps an
    identity only through a record whose evidence is that of what HP Tuners showed in its file and of the rules it is compared by.
    A record without it is not named; one valid record is enough, and only it is named. Nothing else changes."""
    got, ref = edited_copies(), json.loads((LOCAL / e92.REFERENCE).read_text(encoding="utf-8"))
    cal = lambda copy, k: got[copy]["calibration/" + k]
    for k in (TABLE, SCALAR):                                                             # modified, with valid evidence: the identity stays, the value is not confirmed
        i = cal("evidence intact", k)
        assert (i["meta"]["hpTuners"], i["meta"]["identityClass"], i["provenance"], i["meta"]["valueVerification"]) == \
            (g.NOT_COMPARED, "hp-tuners-confirmed", "named", "not-compared") and i["meta"]["stored"] != got["original"]["calibration/" + k]["meta"]["stored"], k
        assert i["meta"]["identityConfirmedIn"] == [d["calibration"] for d in ref["digests"][k]], k
    i = cal("display axes", "spark_ect_correction")                                       # evidence through the rules as applied to this file
    assert (i["meta"]["hpTuners"], i["meta"]["identityClass"], i["meta"]["valueVerification"], i["meta"]["identityConfirmedIn"]) == \
        (g.NOT_COMPARED, "hp-tuners-confirmed", "not-compared", [d["calibration"] for d in ref["digests"]["spark_ect_correction"]])
    for name, how in EVIDENCE.items():
        for k in (TABLE, SCALAR):
            i, valid = cal("evidence " + name, k), cal("evidence intact", k)
            m = i["meta"]
            assert (m["hpTuners"], m["valueVerification"]) == (g.NOT_COMPARED, "not-compared") and m["stored"] == valid["meta"]["stored"], (name, k)
            assert {f: m[f] for f in ("identifiedBy", "hptId", "firmware", "firmwareEvidence", "comparison")} == \
                {f: valid["meta"][f] for f in ("identifiedBy", "hptId", "firmware", "firmwareEvidence", "comparison")}, (name, k)
            p = got["evidence " + name]["hp-tuners-parameter/" + m["hptId"]]
            if how == "first invalid":                                                    # the second record stays, the first is not named
                assert (m["identityClass"], i["provenance"], m["identityConfirmedIn"]) == ("hp-tuners-confirmed", "named", [ref["digests"][k][1]["calibration"]]), k
                assert i["warnings"][0] == "value not compared with HP Tuners in this file; identity confirmed in " + ref["digests"][k][1]["calibration"], k
            else:
                assert (m["identityClass"], i["provenance"], "identityConfirmedIn" in m) == ("not-established", "typed-unknown", False), (name, k)
                assert i["warnings"][0] == "identity not established: not compared with HP Tuners; the evidence of %d record(s) of its confirmation " \
                    "in a compared file is missing or does not match" % len(ref["digests"][k]), (name, k)
            assert (p["meta"]["identityClass"], p["provenance"], p["meta"]["valueVerification"]) == (m["identityClass"], i["provenance"], "not-compared"), (name, k)
        others = lambda copy: {k: (i["provenance"], i["meta"].get("identityClass"), i["meta"].get("valueVerification"), i["meta"].get("identityConfirmedIn"), i["warnings"])
                               for k, i in got[copy].items() if k.split("/")[-1] not in (TABLE, SCALAR, ref["parameters"][TABLE]["hpt"], ref["parameters"][SCALAR]["hpt"])}
        assert others("evidence " + name) == others("evidence intact"), name
    for k in DEMAND:                                                                      # the configuration matches, but only records whose evidence is invalid
        i, valid = cal("axle torque, its evidence invalid", k), cal("axle torque", k)
        assert (i["unit"], i["meta"]["valueVerification"]) == (valid["unit"], "not-compared") and valid["meta"]["identityConfirmedIn"], k
        assert (i["meta"]["identityClass"], i["provenance"], "identityConfirmedIn" in i["meta"]) == ("not-established", "typed-unknown", False), k
        assert i["warnings"][0] == "identity not established: not compared with HP Tuners; no compared file was read with this setting of " + ", ".join(FLAGS), k
    print("         %d evidence copies, a table and a value each; Driver Demand with invalid evidence for its configuration" % len(EVIDENCE))


def ten_files_hold_no_vin():
    path = next(iter(flash_files().values()))
    text = canonical_bytes(x.extract_file(path)).decode("utf-8")
    assert not any(p.search(text) for p in g.VIN) and pathlib.Path(path).stem not in text


def registered_formats_are_unchanged():
    """Every other real file of run_slice.py: the common command gives what the adapter's own run() gives. The source identity is
    that of the registry, as in run_slice.py: run() of the adapters with companion files leaves those out."""
    seen = {}
    for path in run_slice._candidate_paths():
        m = registry.for_path(str(path))
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        own = sys.modules[m.extract.__module__].run(str(path))
        own["content"]["sourceSha256"] = m.identity(str(path)) if m.identity else before
        assert canonical_bytes(x.extract_file(path)["content"]) == canonical_bytes(own["content"]), m.adapter_id
        assert hashlib.sha256(path.read_bytes()).hexdigest() == before
        seen[m.adapter_id] = seen.get(m.adapter_id, 0) + 1
    print("         " + ", ".join("%s %d" % p for p in sorted(seen.items())))
    assert {"maxxecu-save-shim", "motec-e35-shim", "motec-pdm-shim", "hp-tuners-htt-shim", "synthetic-widget-shim"} <= seen.keys()


def one_package(job):
    """One accepted M1 package through the registry and the stored bytes: the content the accepted adapter gave before it was registered."""
    sha, path = job
    data = pathlib.Path(path).read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha and registry.for_path(path).adapter_id == M1_ID
    env = x.extract_file(path)
    raw = canonical_bytes(env)
    content = json.loads(raw)["content"]
    assert hashlib.sha256(canonical_bytes(content)).hexdigest() == M1_ACCEPTED[sha] == env["runMetadata"]["contentHash"], sha[:8]
    assert canonical_bytes(content) == canonical_bytes(m1a.run(path)["content"]) and pathlib.Path(path).read_bytes() == data
    assert content["extractionStatus"] == "complete" and content["verification"]["scope"] == "none-supplied"
    assert M1_VALUES | {"io-fixed", "stores", "snapshot"} <= content["coverage"].keys() and pathlib.Path(path).stem.encode() not in raw
    assert not any(p.search(raw.decode("utf-8")) for p in g.VIN)
    return pathlib.Path(path).suffix, sum(i["level"] in M1_VALUES for i in content["items"]), any("enableTags" in i["meta"] for i in content["items"])


def m1_packages_equal_the_accepted_output():
    """All of the corpus, side by side, both extensions."""
    packages = json.loads((M1_LOCATOR / "m1b-corpus-locator.json").read_text(encoding="utf-8"))["packages"]
    jobs = [(p["sha256"], p["path"]) for p in packages.values()]
    assert {s for s, _ in jobs} == M1_ACCEPTED.keys()
    with ProcessPoolExecutor(4) as pool:
        got = list(pool.map(one_package, jobs))
    assert {s for s, _, _ in got} == {".m1pkg", ".m1pkg-archive"} and sum(e for _, _, e in got) == 10     # the three of V02 have no such tags
    print("         %d packages, %d settings, tables and I/O assignments" % (len(got), sum(n for _, n, _ in got)))


SYNTHETIC = [nothing_is_lost, values_and_kinds, confidence_is_not_raised, every_result_has_its_class, firmware_names_are_named_as_such,
             verification_says_what_was_done,
             only_a_flash_file_is_detected, refusals_are_told, the_extractor_is_not_copied, one_command_for_every_format, same_result_every_time,
             errors_tell_no_path, identity_hook_is_used, a_changing_source_is_refused, a_failed_write_keeps_the_earlier_result, usage,
             no_manufacturer_in_the_common_parts, registered_adapters,
             m1_equals_its_own_run, m1_loses_no_field, m1_identity_is_not_verification, m1_enrichment_is_told, m1_refusals_are_kept, m1_strict_numbers,
             m1_is_registered_not_copied, formats_mixed_in_one_command]
REAL = [(ten_files_equal_the_accepted_output, ACCEPTED), (the_reference_is_required, ACCEPTED), (identity_is_not_verification, ACCEPTED), (evidence_is_validated, ACCEPTED),
        (ten_files_hold_no_vin, ACCEPTED), (registered_formats_are_unchanged, run_slice.GARAGE),
        (m1_packages_equal_the_accepted_output, M1_LOCATOR)]


def main():
    passed = failed = 0
    for test, needs in [(t, ROOT) for t in SYNTHETIC] + REAL:
        if not needs.is_dir():
            print("NOT RUN  %s (private files absent)" % test.__name__)
            continue
        try:
            test()
            passed += 1
            print("PASS     " + test.__name__)
        except Exception as e:                                                          # report every test
            failed += 1
            print("FAIL     %s: %s %s" % (test.__name__, type(e).__name__, g.private(str(e))[:1500]))
    print("%d passed, %d failed" % (passed, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
