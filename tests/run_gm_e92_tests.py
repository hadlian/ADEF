#!/usr/bin/env python3
"""Tests for tools/gm_e92_extract.py.

    python tests/run_gm_e92_tests.py

The first group runs on a made-up flash image. The second runs on the private
files under local/gm-e92 and is reported as NOT RUN when they are absent.
"""
import collections
import contextlib
import csv
import glob
import hashlib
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
import types
import traceback

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gm_e92_extract as g                                                              # noqa: E402

LOCAL = ROOT / "local" / "gm-e92"
FAKE_VIN = "1AAAA11A1A1000001"


def put(image, address, fmt, *values):
    struct.pack_into(">" + fmt, image, address, *values)


def flash(fill=lambda image: None, full=True):
    """A made-up flash file; addresses are the processor's."""
    image = bytearray(g.FULL)
    put(image, 0x0C0105, "I", 99999999)
    fill(image)
    return g.Flash(bytes(image if full else image[:0x10000] + image[0x10010:]))


def definition(address, kind, size, **more):
    return {"id": "t", "name": "T", "category": "c", "units": "", "cpu_address": "0x%06X" % address, "data_type": kind, "scale": 1.0,
            "dimensions": size, "axes": {}, "scaling_formula": "", "confidence": "high", "evidence": "", **more}


def memory(address, kind, n, **more):
    return {"name": "A", "units": "", "kind": "memory", "cpu_address": "0x%06X" % address, "data_type": kind, "length": n, **more}


def refuses(call):
    try:
        call()
    except g.Refusal:
        return True
    return False


# --- synthetic -----------------------------------------------------------------

def address_translation():
    fill = lambda im: put(im, 0x060000, "H", 0xBEEF)
    short, whole = flash(fill, full=False), flash(fill)
    assert len(short.data) == 0x3FFFF0 and short.offset(0x060000) == 0x05FFF0 and whole.offset(0x060000) == 0x060000
    assert short.offset(0x0FFF) == 0x0FFF and short.offset(0x10000) == 0xFFF0
    assert short.read(0x060000, "H") == whole.read(0x060000, "H") == (0xBEEF,) and short.os == whole.os == "99999999"
    assert refuses(lambda: g.Flash(b"\0" * 1000))


def numeric_conversion():
    def fill(im):
        put(im, 0x060000, "hHbf", -256, 0xFFFF, -3, 0.1)
    f = flash(fill)
    one = lambda a, t, **k: g.extract(f, definition(a, t, [], **k))["values"][0][0][0]
    assert one(0x060000, "int16", scale=1 / 128) == -2 and one(0x060000, "uint16", scale=1 / 128) == 510
    assert one(0x060002, "uint16", scale=100 / 32767) == round(65535 * 100 / 32767, 6)
    assert one(0x060004, "int8", scale=0.5, offset=10.0) == 8.5
    assert one(0x060005, "float32") == 0.1
    assert g.tidy(0.00012345678) == 0.0001234568 and g.tidy(0) == 0


def display_units():
    assert g.same(100, 212, "°F", "°C") and g.same(-40, -40, "°F", "°C") and not g.same(100, 213, "°F", "°C")
    assert g.same(100, 73.7562149277, "lb·ft", "N·m") and g.same(40, 0.04, "g", "mg") and g.same(160.9344, 100, "mph", "km/h")
    assert g.same(3.785411784, 1, "gal", "L") and g.same(473.5, 762.024384, "mi⁻¹", "rev/km")
    assert not g.same(0.000002, 0.000001, "", "")        # small coefficients are not lost in the tolerance


def dimensions_and_axis_order():
    def fill(im):
        put(im, 0x060000, "6H", *range(6))
        put(im, 0x060100, "3f", 10, 20, 30)
        put(im, 0x060200, "H2h", 2, -8, 8)
        put(im, 0x060300, "24B", *range(24))
    f = flash(fill)
    axes = {"x": memory(0x060100, "float32", 3), "y": memory(0x060200, "int16", 2, header_bytes=2, scale=0.125)}
    t = g.extract(f, definition(0x060000, "uint16", [2, 3], axes=axes))
    assert t["values"] == [[[0, 1, 2], [3, 4, 5]]] and t["size"] == "2 x 3"
    assert t["axes"]["x"]["values"] == [10, 20, 30] and t["axes"]["y"]["values"] == [-1, 1]
    rows = list(g.cells([t]))
    assert rows[5][2:9] == [2, 1, 0, 30, "", 1, ""] and rows[5][11:13] == [5, 5]
    cube = g.extract(f, definition(0x060300, "uint8", [2, 3, 4]))["values"]
    assert cube[1][2][3] == 23 and cube[1][0][0] == 12 and cube[0][1][0] == 4
    wrong = {"x": memory(0x060200, "int16", 3, header_bytes=2)}
    assert refuses(lambda: g.extract(f, definition(0x060000, "uint16", [2, 3], axes=wrong)))


def headers():
    def fill(im):
        put(im, 0x060000, "HH6H", 3, 2, *range(6))
        put(im, 0x060100, "BBB6b", 3, 2, 1, *range(-3, 3))
        for n in range(2):
            put(im, 0x060200 + 8 * n, "H3h", 3, *(10 * n + i for i in range(3)))
    f = flash(fill)
    read = lambda a, t, h, **k: g.extract(f, definition(a, t, [2, 3], header_format=h, **k))
    assert read(0x060000, "uint16", "u16_nx_ny")["values"] == [[[0, 1, 2], [3, 4, 5]]]
    assert read(0x060100, "int8", "u8_nx_ny_shift", header_shift=1)["values"] == [[[-3, -2, -1], [0, 1, 2]]]
    stacked = read(0x060200, "int16", "stacked_u16_len_per_row", row_stride_bytes=8)
    assert stacked["values"] == [[[0, 1, 2], [10, 11, 12]]] and stacked["dataAddress"] == "0x060202"
    assert refuses(lambda: g.extract(f, definition(0x060000, "uint16", [3, 2], header_format="u16_nx_ny")))
    assert refuses(lambda: read(0x060200, "int16", "stacked_u16_len_per_row", row_stride_bytes=10))


def trouble_codes_decode():
    assert [g.trouble_code(w) for w in (0x0036, 0x107B, 0x2616, 0x4123, 0xA69A, 0xD001)] == ["P0036", "P107B", "P2616", "C0123", "B269A", "U1001"]


def axis_basis():
    """Every axis says where its sites come from; an even grid counts as inferred unless the definition names its proof."""
    f = flash(lambda im: put(im, 0x060100, "3H", 8, 16, 24))
    grid = {"name": "X", "units": "rpm", "kind": "uniform", "min": 0, "max": 100, "length": 3}
    labels = {"name": "X", "units": "", "kind": "explicit_labels", "labels": [1, 2, 3]}
    stored = {"name": "X", "units": "rpm", "kind": "memory", "cpu_address": "0x060100", "data_type": "uint16", "length": 3, "scale": 0.125}
    cases = [(grid, g.EVEN), (dict(grid, basis="generated by firmware code"), "generated by firmware code"), (labels, g.FIXED),
             (dict(labels, source="HP Tuners"), g.SHOWN), (stored, g.READ), (dict(stored, source="found by its values"), g.READ)]
    assert [g.axis(f, d)["basis"] for d, _ in cases] == [b for _, b in cases]
    assert g.axis(f, stored)["values"] == [1, 2, 3] and g.axis(f, grid)["values"] == [0, 50, 100]


def comparison_finds_differences():
    f = flash(lambda im: put(im, 0x060000, "6H", *range(6)))
    labels = lambda *v: {"name": "X", "units": "", "kind": "explicit_labels", "labels": list(v)}
    t = g.extract(f, definition(0x060000, "uint16", [2, 3], axes={"x": labels("0", "1", "2"), "y": labels("a", "b")}))
    seen = lambda **k: {"unit": "", "x": [0, 1, 2], "xUnit": "", "y": ["a", "b"], "yUnit": "", "cells": [[0, 1, 2], [3, 4, 5]], **k}
    assert g.compare(t, seen()) == []
    assert g.compare(t, seen(cells=[[0, 1, 2], [3, 4, 6]])) == ["1 of 6 values differ"]
    assert g.compare(t, seen(cells=[[0, 3], [1, 4], [2, 5]]))[0].startswith("size")          # a turned table does not pass
    assert g.compare(t, seen(x=[0, 2, 1])) == ["x axis differs"]


def firmware_axes_and_display_axes():
    """Where HP Tuners shows other axes, another row length or a rounded scale, the output keeps what the firmware uses and says so."""
    f = flash(lambda im: (put(im, 0x060000, "6H", *range(5), 32768), put(im, 0x060100, "3H", 0, 600, 800)))
    axes = {"x": memory(0x060100, "uint16", 3, units="rpm"), "y": {"name": "Y", "units": "", "kind": "explicit_labels", "labels": [1, 2], "source": "firmware"}}
    d = definition(0x060000, "uint16", [2, 3], axes=axes, defined_in="Round 5")
    labels = lambda *v, u="": {"name": "Shown", "units": u, "kind": "explicit_labels", "labels": list(v), "source": "HP Tuners"}
    table = {"name": "T", "text": {"unit": "", "x": [0, 500], "xUnit": "rpm", "y": [1, 2, 3], "yUnit": "", "cells": [[0, 1], [2, 3], [4, 32769]]}}
    fix = {"hpt": "1", "value_tolerance": {"tolerance": 1, "unit": ""}, "display": {"size": [3, 2], "axes": {"x": labels(0, 500, u="rpm"), "y": labels(1, 2, 3)}}}
    ref = {"extra": [], "round1": {}, "digests": {}, "tables": {"1": table}, "parameters": {"t": fix}, "files": {f.sha: {"calibration": "", "tables": {"1": table}, "values": {}}}}
    run = lambda: g.run(f, {"target_os": "99999999", "parameters": [d]}, ref)[0]
    item = run()
    assert item["hpTuners"] == LIMITED and item["compared"].startswith("all 6 values agree; values within 1; not verified: x sites: HP Tuners shows another axis than the firmware uses (Shown, 0 to 500 rpm)")
    assert item["values"] == [[[0, 1, 2], [3, 4, 32768]]] and item["axes"]["x"]["values"] == [0, 600, 800] and item["axes"]["x"]["basis"] == g.READ
    assert item["axes"]["x"]["hpTunersAxis"] == "Shown, 0 to 500 rpm" and item["axes"]["x"]["hpTunersSites"] == [0, 500]
    table["text"]["x"] = [0, 400]                                                        # HP Tuners shows something not on record
    assert run()["hpTuners"] == g.DIFFERS
    table["text"]["x"] = [0, 500]
    del fix["value_tolerance"]
    assert run()["compared"] == "1 of 6 values differ"


def whole_run():
    """Definitions, reference, trouble codes and coverage through to the written files."""
    def fill(im):
        put(im, 0x060000, "4H", 1, 2, 3, 4)
        put(im, 0x060010, "3B", 0, 5, 6)
        put(im, 0x1C0000, "3H", 0x0005, 0x0016, 0x0036)
        im[0x1D0000:0x1D0011] = FAKE_VIN.encode()
    f = flash(fill)
    axes = {role: {"name": role, "units": "", "kind": "explicit_labels", "labels": [1, 2], "source": "firmware"} for role in "xy"}
    codes = {"name": "Code", "units": "", "kind": "dtc_code_table_u16", "cpu_address": "0x1C0000", "length": 3}
    defs = {"target_os": "99999999", "ecm_family": "E92", "parameters": [
        definition(0x060000, "uint16", [2, 2], id="a", defined_in="Round 3", evidence="seen in " + FAKE_VIN, axes=axes),
        definition(0x060000, "uint16", [2, 2], id="b", defined_in="Round 3", axes=axes),
        definition(0x060010, "uint8", [3], id="codes", defined_in="Round 3", axes={"x": codes})]}
    table = {"name": "Table", "text": {"unit": "", "x": [1, 2], "xUnit": "", "y": [1, 2], "yUnit": "", "cells": [[1, 2], [3, 4]]}}
    listed = {"P0005": [False, g.MODES[0]], "P0016": [True, g.MODES[1]], "P0036": [True, g.MODES[2]]}
    cover = {"id": 1, "name": "Table", "category": "", "size": "2 x 2", "unit": "", "extractedAs": "a", "state": "confirmed", "tuned": "no"}
    ref = {"source": "made up", "calibration": "", "extra": [], "round1": {}, "digests": {}, "code_names": {"P0016": "Cam"}, "tables": {"1": table, "50": {"name": "L"}},
           "parameters": {"a": {"hpt": "1"}, "b": {"hpt": "1", "identity": "weak"}, "codes": {"hpt": "50"}},
           "files": {f.sha: {"calibration": "made up", "tables": {"1": table}, "values": {}, "codes": listed}},
           "coverage": [cover, dict(cover, id=2, extractedAs="", state="not located")]}
    items = g.run(f, defs, ref)
    assert [i["hpTuners"] for i in items] == [g.CONFIRMED, g.AGREES, g.CONFIRMED]
    assert items[2]["codes"][1] == {"code": "P0016", "description": "Cam", "mode": "MIL on First Error", "serviceEngineSoon": True, "stored": 5}
    with tempfile.TemporaryDirectory() as folder:
        out = pathlib.Path(folder)
        g.write_outputs(out, f, items, defs, ref)
        files = {p.name: p.read_text(encoding="utf-8-sig") for p in out.iterdir()}
    assert sorted(files) == ["axes.csv", "calibrations.csv", "coverage.csv", "extraction.json", "report.html", "tables.csv", "trouble-codes.csv"]
    assert not any(FAKE_VIN in text for text in files.values()) and "[VIN removed]" in files["calibrations.csv"]
    assert [r["extractedAs"] for r in csv.DictReader(io.StringIO(files["coverage.csv"]))] == ["a", "not extracted"]
    listed["P0036"] = [False, g.MODES[2]]
    assert g.run(f, defs, ref)[2]["hpTuners"] == g.DIFFERS
    assert refuses(lambda: g.run(f, dict(defs, target_os="1"), ref))
    assert len(g.run(f, defs, None)) == 3
    other = [i["hpTuners"] for i in g.run(f, defs, dict(ref, files={}))]                     # a file without a capture
    assert other == [g.NOT_COMPARED, g.UNPROVEN, g.NOT_COMPARED]
    ref["parameters"]["b"]["identity"] = "firmware"
    assert g.run(f, defs, ref)[1]["hpTuners"] == g.BY_CODE
    assert g.run(f, defs, dict(ref, files={}))[1]["hpTuners"] == g.BY_CODE_UNREAD


# --- defects found in Round 6; every test in DEFECTS fails on tool 0.5.0 ---

AGREEMENT = {g.CONFIRMED, g.CORRECTED, g.SHARED, g.AGREES, g.BY_CODE, g.IDENTICAL}
SIX = [[1, 2, 3], [4, 5, 6]]


def two_by_three(image):
    put(image, 0x060000, "6H", *range(1, 7))


def sites(*labels, unit=""):
    return {"name": "A", "units": unit, "kind": "explicit_labels", "labels": list(labels), "source": "firmware"}


def shown(rows, x=(), y=(), unit="", xu="", yu=""):
    """A table as HP Tuners shows it."""
    return {"unit": unit, "x": list(x), "xUnit": xu, "y": list(y), "yUnit": yu, "cells": rows}


def ran(d, fix=None, tables=(), fill=two_by_three, captured=True, listed=True, **seen):
    """The result for one made-up setting; tables: what HP Tuners shows for IDs 1, 2 and so on."""
    f = flash(fill)
    tables = {str(n): {"name": "T", "text": t} for n, t in enumerate(tables, 1)}
    ref = {"source": "", "calibration": "", "extra": [], "round1": {}, "digests": {}, "code_names": {}, "coverage": [], "tables": tables or {"1": {"name": "T"}},
           "parameters": {d["id"]: {"hpt": "1", **(fix or {})}} if listed else {},
           "files": {f.sha: {"calibration": "", "tables": tables, "values": {}, **seen}} if captured else {}}
    return g.run(f, {"target_os": "99999999", "ecm_family": "E92", "parameters": [{"defined_in": "Round 5", **d}]}, ref)[0]


def private_in_any_case():
    for vin in (FAKE_VIN, FAKE_VIN.lower(), FAKE_VIN.capitalize(), "1AAAA11a1a1000001"):
        assert g.private("x " + vin + ".bin") == "x [VIN removed].bin", "a number in another case is not hidden"
    plain = "hpt_12360_cranking_ve_vs_map_vs_rpm 0x066668 9d495a70189d6490f6ed3226187c808ef9c5871a 0.30000000000000004"
    assert g.private(plain) == plain


def private_in_every_output():
    """The number is put into every text that can reach a file."""
    say = "from " + FAKE_VIN
    d = definition(0x060000, "uint16", [2, 3], name=say, evidence=say, limitations=say, scaling_formula=say, category=say,
                   axes={"x": sites(say, "b", "c", unit=say), "y": sites("a", "b")})
    f = flash(two_by_three)
    cover = {"id": 1, "name": say, "category": say, "size": "", "unit": "", "extractedAs": "t", "state": say, "tuned": say, "kind": say, "varies": say, "identifiedBy": say}
    ref = {"source": say, "calibration": say, "extra": [], "round1": {"t": say}, "digests": {}, "code_names": {}, "coverage": [cover], "tables": {"1": {"name": say}},
           "parameters": {"t": {"hpt": "1", "limit": say, "correction": say, "history": say, "support": say}},
           "files": {f.sha: {"calibration": say, "tables": {}, "values": {}}}}
    defs = {"target_os": "99999999", "ecm_family": say, "parameters": [d]}
    with tempfile.TemporaryDirectory() as folder:
        g.write_outputs(pathlib.Path(folder), f, g.run(f, defs, ref), defs, ref)
        leaks = sorted(p.name for p in pathlib.Path(folder).iterdir() if FAKE_VIN in p.read_text(encoding="utf-8-sig"))
    assert not leaks, "the number is in " + ", ".join(leaks)


def private_in_messages():
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        (folder / "f.bin").write_bytes(flash(two_by_three).data)
        defs = {"target_os": "99999999", "ecm_family": "E92", "parameters": [definition(0x060000, "uint16", [2, 3])]}
        (folder / "d.json").write_text(json.dumps(defs), encoding="utf-8")
        wrong = definition(0x060000, "uint16", [3], id=FAKE_VIN, header_format="u16_len")
        (folder / "bad.json").write_text(json.dumps(dict(defs, parameters=[wrong])), encoding="utf-8")
        (folder / "file").write_text("", encoding="utf-8")
        fixed = ["--reference", str(folder / "none.json"), "--definitions"]
        cases = {"report path": [str(folder / "f.bin"), "--out", str(folder / FAKE_VIN), *fixed, str(folder / "d.json")],
                 "refusal": [str(folder / "f.bin"), "--out", str(folder / "o"), *fixed, str(folder / "bad.json")],
                 "missing file": [str(folder / (FAKE_VIN + ".bin")), "--out", str(folder / "o")],
                 "folder that cannot be made": [str(folder / "f.bin"), "--out", str(folder / "file" / FAKE_VIN), *fixed, str(folder / "d.json")],
                 "unknown argument": [str(folder / "f.bin"), "--out", "o", FAKE_VIN + ".bin"]}
        leaks = []
        for name, args in cases.items():
            said = io.StringIO()
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                try:
                    g.main(args)
                except (SystemExit, OSError) as e:                                       # an error the tool lets through is printed by Python
                    said.write(str(e))
            if FAKE_VIN in said.getvalue():
                leaks.append(name)
    assert not leaks, "the number is printed: " + ", ".join(leaks)


def identity_area_is_never_read():
    f = flash(lambda im: im.__setitem__(slice(0x020000, 0x020011), FAKE_VIN.encode()))
    for at in (0x020000, 0x03FFFE):
        assert refuses(lambda: g.extract(f, definition(at, "uint8", [4]))), "0x%06X was read" % at
    assert refuses(lambda: g.axis(f, memory(0x020000, "uint8", 4)))
    assert f.read(0x040000, "B") == (0,)


def result_needs_a_capture():
    d = definition(0x060000, "uint16", [2, 3])
    for status in ("agrees", "differs"):
        for captured in (True, False):
            got = result(d, {"hpt": None, "hpt_name": "N", "status": status}, captured=captured)
            assert got not in AGREEMENT | {g.DIFFERS}, "without any HP Tuners data: " + got
    got = ran(d, captured=False)["hpTuners"]
    assert "confirmed" not in got, "no file was ever compared: " + got
    got = ran(d, listed=False)["hpTuners"]
    assert got != g.ABSENT, "not in the reference: " + got


def empty_capture_is_no_result():
    axes = {"x": sites(1, 2, 3), "y": sites(1, 2)}
    for rows in ([[None] * 3] * 2, [[1, 2, 3], [4, 5, None]]):
        got = ran(definition(0x060000, "uint16", [2, 3], axes=axes), tables=[shown(rows, [1, 2, 3], [1, 2])])
        assert got["hpTuners"] not in AGREEMENT | {g.DIFFERS}, "%s: %s" % (got["hpTuners"], got["compared"])
    d = definition(0x060000, "uint8", [2], axes={"x": {"name": "C", "units": "", "kind": "dtc_code_table_u16", "cpu_address": "0x1C0000", "length": 2}})
    got = ran(d, codes={}, fill=lambda im: put(im, 0x1C0000, "2H", 5, 6))["hpTuners"]
    assert got not in AGREEMENT | {g.DIFFERS}, "no trouble codes were read: " + got


def text_follows_the_result():
    for n, text in ((1, "the value agrees"), (2, "1 of 1 values differ")):
        assert (got := ran(definition(0x060000, "uint16", []), tables=[shown([[n]], [""], [""])])["compared"]) == text, "HP Tuners shows %d, stored is 1: %s" % (n, got)


def axis_that_does_not_fit_is_refused():
    for role, a in (("x", sites(1, 2)), ("y", sites(1, 2, 3)), ("z", sites(1, 2))):
        assert refuses(lambda: g.extract(flash(two_by_three), definition(0x060000, "uint16", [2, 3], axes={role: a}))), role + " axis was left out silently"


def missing_axis_is_not_confirmed():
    full, table = {"x": sites(1, 2, 3), "y": sites(1, 2)}, shown(SIX, [1, 2, 3], [1, 2])
    assert ran(definition(0x060000, "uint16", [2, 3], axes=full), tables=[table])["hpTuners"] == g.CONFIRMED
    for role in "xy":
        for identity in ({}, {"identity": "shared"}, {"identity": "firmware"}, {"identity": "weak"}):
            got = ran(definition(0x060000, "uint16", [2, 3], axes={role: full[role]}), identity, [table])
            assert got["hpTuners"] not in AGREEMENT | {g.DIFFERS}, "%s: %s" % (got["hpTuners"], got["compared"])


def layers_without_an_axis_are_not_confirmed():
    d = definition(0x060000, "uint16", [2, 1, 3], axes={"x": sites(1, 2, 3), "z": sites("a", "b")})
    got = ran(d, {"hpt": ["1", "2"]}, [shown([row], [1, 2, 3], [""]) for row in SIX])
    assert got["hpTuners"] not in AGREEMENT, "%s: %s" % (got["hpTuners"], got["compared"])


def label_axes_are_compared_in_full():
    item = g.extract(flash(two_by_three), definition(0x060000, "uint16", [2, 3], axes={"x": sites("A", "B", "C"), "y": sites(1, 2)}))
    assert g.compare(item, shown(SIX, "ABC", [1, 2])) == []
    for x in ("A", "", "ABCD", "ABD"):
        assert g.compare(item, shown(SIX, x, [1, 2])) == ["x axis differs"], "labels A, B, C against %s: no difference" % (", ".join(x) or "none")


def units_of_one_quantity_only():
    """The stored number is chosen so that the old conversion, which looked at the HP Tuners unit only, gives agreement."""
    fill = lambda im: put(im, 0x060000, "2f", 1.3558179483, 1000)
    for ours, theirs, n, ok in (("rpm", "lb·ft", 1, False), ("kPa", "lb·ft", 1, False), ("N·m", "lb·ft", 1, True), ("lb·ft", "lb·ft", 1.3558179483, True)):
        d = definition(0x060000, "float32", [], units=ours)
        for got in (ran(d, tables=[shown([[n]], [""], [""], theirs)], fill=fill),
                    ran(d, {"hpt_value": n, "hpt_unit": theirs, "tolerance": 1e-4}, fill=fill, values={"t": n})):
            assert (got["hpTuners"] == g.CONFIRMED) == ok and got["hpTuners"] != g.DIFFERS, "%s against %s: %s" % (ours, theirs, got["hpTuners"])
    d = definition(0x060000, "float32", [2], axes={"x": sites(0, 100, unit="degC")})
    for unit, ok in (("°F", True), ("rpm", False)):                                          # a curve shown as one column
        got = ran(d, tables=[shown([[1.3558179483], [1000]], [""], [32, 212], yu=unit)], fill=fill)["hpTuners"]
        assert (got == g.CONFIRMED) == ok, "column with %s: %s" % (unit, got)


def unit_left_out_by_hp_tuners():
    d, table = definition(0x060000, "uint16", [], units="Nm"), shown([[1]], [""], [""])
    got = ran(d, tables=[table])["hpTuners"]
    assert got not in AGREEMENT | {g.DIFFERS}, "N·m against no unit: " + got
    assert ran(dict(d, units="EQ Ratio"), tables=[table])["hpTuners"] == g.CONFIRMED


def blank_axis_is_not_compared():
    """HP Tuners shows the values but no sites: nothing to agree with, and no difference either."""
    for role, blank in (("x", ["", "", ""]), ("y", ["", ""])):
        table = shown(SIX, **{"x": [1, 2, 3], "y": [1, 2], role: blank})
        got = ran(definition(0x060000, "uint16", [2, 3], axes={"x": sites(1, 2, 3), "y": sites(1, 2)}), tables=[table])
        assert got["hpTuners"] not in AGREEMENT | {g.DIFFERS}, "blank %s sites: %s" % (role, got["hpTuners"])


def display_size_keeps_every_cell():
    item = {"id": "t", "values": [SIX, [[7, 8, 9], [10, 11, 12]]], "axes": {}}
    laid = g.as_shown(item, {"display": {"size": [3, 2], "axes": {}}})["values"]
    assert laid == [[[1, 2], [3, 4], [5, 6]], [[7, 8], [9, 10], [11, 12]]], "%d of 2 layers left" % len(laid)
    for size in ([99, 4], [2, 2], [0, 6]):
        assert refuses(lambda: g.as_shown(item, {"display": {"size": size, "axes": {}}})), "size %s accepted" % size
    assert refuses(lambda: g.as_shown(item, {"display": {"axes": {"x": {}}}}))


def display_axis_needs_its_role():
    got = {"display": {"axes": {"x": sites(1, 2, 3)}}}
    assert refuses(lambda: ran(definition(0x060000, "uint16", [2, 3], axes={"y": sites(1, 2)}), got, [shown(SIX, [1, 2, 3], [1, 2])]))


def layer_count_is_checked_first():
    axes = {"x": sites(1, 2, 3), "y": sites(1, 2)}
    got = ran(definition(0x060000, "uint16", [2, 3], axes=axes), {"hpt": ["1", "2"]}, [shown(SIX, [1, 2, 3], [1, 2])] * 2)
    assert got["hpTuners"] == g.DIFFERS and got["compared"] == "1 layers, HP Tuners 2 tables"


def every_row_has_its_length():
    item = g.extract(flash(two_by_three), definition(0x060000, "uint16", [2, 3], axes={"x": sites(1, 2, 3), "y": sites(1, 2)}))
    for rows in ([[1, 2, 3], [4, 5]], [[1, 2, 3], [4, 5, 6, 7]], []):
        found = g.compare(item, shown(rows, [1, 2, 3], [1, 2]))
        assert found and found[0].startswith("size"), "rows of %s cells: no difference" % [len(r) for r in rows]


def header_shift_is_checked():
    f = flash(lambda im: put(im, 0x060000, "BBB6b", 3, 2, 7, *range(6)))
    read = lambda **k: g.extract(f, definition(0x060000, "int8", [2, 3], header_format="u8_nx_ny_shift", **k))
    assert read(header_shift=7)["size"] == "2 x 3"
    assert refuses(lambda: read(header_shift=2)), "shift 7 accepted for 2"
    assert refuses(read), "shift accepted without an expected one"


def sizes_and_headers_fit():
    def fill(im):
        put(im, 0x060100, "HH6H", 3, 2, *range(6))
        put(im, 0x060200, "H3H", 3, 3, 3, 3)
    f = flash(fill)
    read = lambda a, size, h, **k: lambda: g.extract(f, definition(a, "uint16", size, header_format=h, **k))
    assert refuses(read(0x060100, [3], "u16_nx_ny")), "3 x 2 read as a row of 3"
    assert refuses(read(0x060200, [2, 3], "stacked_u16_len_per_row", row_stride_bytes=2)), "rows that overlap"
    for size in ([0], [2, 0], [-1, 3], [1, 1, 1, 6]):
        assert refuses(read(0x060000, size, "none")), "size %s accepted" % size


def addresses_stay_in_the_file():
    short, whole = flash(full=False), flash()
    for at in (0x00FFEE, 0x00FFF0, 0x00FFFF):
        assert refuses(lambda: short.read(at, "B" if at > 0xFFEE else "4B")), "0x%06X: bytes of another address" % at
    assert whole.read(0x00FFF0, "4B") == (0,) * 4 and short.read(0x00FFEC, "4B") == (0,) * 4
    for f in (short, whole):
        assert refuses(lambda: f.read(0x3FFFFE, "4B")) and refuses(lambda: f.read(-4, "4B")) and f.read(0x3FFFFC, "4B") == (0,) * 4


def one_site_is_an_axis():
    grid = {"name": "X", "units": "", "kind": "uniform", "min": 5, "max": 5, "length": 1}
    assert g.axis(None, grid)["values"] == [5]
    assert refuses(lambda: g.axis(None, dict(grid, length=0))) and refuses(lambda: g.axis(None, sites()))


def unknown_flag_is_refused():
    d = {"name": "T", "by_flag": {"cpu_address": "0x060000", "when": {"0": {}, "1": {}}}}
    assert refuses(lambda: g.by_flag(flash(lambda im: put(im, 0x060000, "B", 7)), d))


def one_value_does_not_confirm_a_table():
    d = definition(0x060000, "uint16", [2, 3], axes={"x": sites(1, 2, 3), "y": sites(1, 2)})
    got = ran(d, {"hpt_value": 1, "tolerance": 0}, values={"t": 1})["hpTuners"]
    assert got not in AGREEMENT, "1 of 6 values compared: " + got


def later_rounds_are_not_early_definitions():
    for made_in, early in (("Round 1", True), ("Round 2", True), ("Round 5", False), ("Round 6", False), ("Round 10", False)):
        got = ran(definition(0x060000, "uint16", [], defined_in=made_in), tables=[shown([[1]], [""], [""])])["suppliedResult"]
        assert (got == "agreed") == early, "%s treated as %s definition" % (made_in, "an early" if got else "a new")


# --- defects found in the review of 0.5.1; every test in REVIEWED fails on that version or holds a check in place that no test held ---

LIMITED, IDENTICAL_LIMITED, NOT_VERIFIED = "confirmed with limitations", "identical to stock data confirmed with limitations", "; not verified: "
FULL = {"x": sites(1, 2, 3), "y": sites(1, 2)}
VVE, KNOCK, IAT, DEMAND = "airflow_vve_coeff0_primary", "knock_percyl_sensitivity_thresh", "sensor_iat_thermistor", "driver_demand_torque_mode_a"


def all_hold(*cases):
    """Reports every case that fails, not only the first. A case is (what it is, whether it holds) or (what it is, a call that says so)."""
    bad = []
    for what, holds in cases:
        try:
            holds = holds() if callable(holds) else holds
        except Exception as e:
            holds, what = False, "%s (%s)" % (what, type(e).__name__)
        if not holds:
            bad.append(what)
    assert not bad, "; ".join(bad)


def result(*args, **more):
    """The HP Tuners result, or "refused"."""
    try:
        return ran(*args, **more)["hpTuners"]
    except g.Refusal:
        return "refused"


def six(**more):
    return definition(0x060000, "uint16", [2, 3], **{"axes": FULL, **more})


def tolerances(**each):
    """In the form the version under test reads: up to 0.5.1 one number served all axes."""
    return each if hasattr(g, "APPROVED") else max(t["tolerance"] for t in each.values())


def tool(folder, defs, ref=None, image=None, out="o"):
    """Runs the tool as a user would. Returns its exit code and all it said; an error it lets through counts as code 1."""
    folder = pathlib.Path(folder)
    (folder / "f.bin").write_bytes((image or flash(two_by_three)).data)
    for name, thing in (("d.json", defs), ("r.json", ref)):
        if thing is not None:
            (folder / name).write_bytes(thing if isinstance(thing, bytes) else json.dumps(thing).encode())
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        try:
            code = g.main([str(folder / "f.bin"), "--out", str(folder / out), "--definitions", str(folder / "d.json"), "--reference", str(folder / "r.json")])
        except Exception:
            traceback.print_exc()
            code = 1
    return code, said.getvalue()


def definitions(*params):
    return {"target_os": "99999999", "ecm_family": "E92", "parameters": list(params)}


def reference(f, tables, fix=None, name="t", **more):
    tables = {str(n): {"name": "T", "text": t} for n, t in enumerate(tables, 1)}
    return {"source": "", "calibration": "", "extra": [], "round1": {}, "digests": {}, "code_names": {}, "coverage": [], "tables": tables,
            "parameters": {name: {"hpt": "1", **(fix or {})}}, "files": {f.sha: {"calibration": "file A", "tables": tables, "values": {}}}, **more}


def private_joined_to_other_letters():
    low = FAKE_VIN.lower()
    hidden = ["tune%s.bin" % FAKE_VIN, "%sstock.bin" % FAKE_VIN, "my%sfile" % FAKE_VIN, "TUNE" + low, low + "TUNE", low + ".bin", "x_%s_y" % low, "(%s)" % FAKE_VIN, FAKE_VIN + "\n"]
    kept = ["1.2345678901234567e-05", "-1.2345678901234567E+05", "0.30000000000000004", "9d495a70189d6490f6ed3226187c808ef9c5871a",
            "hpt_12360_cranking_ve_vs_map_vs_rpm", "ABCDEFGHJKLMNPRST", FAKE_VIN[:-1], FAKE_VIN + "1", "9d495a12345678901234567bd4"]
    with tempfile.TemporaryDirectory() as folder:
        g.write_csv(pathlib.Path(folder) / "h.csv", [FAKE_VIN], [])
        heading = (pathlib.Path(folder) / "h.csv").read_text(encoding="utf-8-sig")
    all_hold(("key", FAKE_VIN not in str(g.private({FAKE_VIN: {FAKE_VIN: 1}}))), ("heading of a CSV", FAKE_VIN not in heading), *((t.replace(FAKE_VIN, "<VIN>").replace(low, "<vin>") + " is shown", FAKE_VIN not in g.private(t).upper()) for t in hidden),
             ("a number as a label", g.private([12345678901234567, 5]) != [12345678901234567, 5] and g.private(5) == 5), *((t + " is taken for the number of a car", g.private(t) == t) for t in kept))


def private_in_unexpected_errors():
    """Whatever is wrong with the input, the tool ends with its own message: no number, no Python error, no folder of this computer."""
    cases = {"data_type": {"data_type": FAKE_VIN}, "cpu_address": {"cpu_address": FAKE_VIN}, "address as a number": {"cpu_address": 5}, "header_format": {"header_format": FAKE_VIN},
             "dimensions": {"dimensions": FAKE_VIN}, "scale": {"scale": FAKE_VIN}, "name": {"name": None}, "axis kind": {"axes": {"x": dict(sites(1, 2, 3), kind=FAKE_VIN)}},
             "axes": {"axes": FAKE_VIN}, "offset": {"offset": FAKE_VIN}, "flag": {"by_flag": {"cpu_address": FAKE_VIN, "when": {}}}}
    runs = {k: definitions(six(**{"axes": {}, **v})) for k, v in cases.items()}
    runs.update({"a missing field": definitions({k: v for k, v in six().items() if k != "units"}), "definitions that are a list": [FAKE_VIN], "no parameters": {"target_os": "99999999"},
                 "not UTF-8": b"\xff" + FAKE_VIN.encode(), "not JSON": b"{" + FAKE_VIN.encode(), "key of the parameters": {"target_os": "99999999", "parameters": {FAKE_VIN: 1}}})
    with tempfile.TemporaryDirectory() as folder:
        for what, defs in runs.items():
            code, said = tool(folder, defs)
            runs[what] = code == 2 and FAKE_VIN not in said and "Traceback" not in said and "gm_e92_extract.py" not in said
        left = (pathlib.Path(folder) / "o").exists()
        _, broken = tool(folder, b"{")
        _, missing = tool(folder, definitions(six()), out="f.bin/o")
        real, g.run = g.run, lambda *a: 1 / 0 if a[2] else {}["private text"]
        try:
            _, unknown = tool(folder, definitions(six()))
        finally:
            g.run = real
    all_hold(*runs.items(), ("the folder was made although nothing was written", not left), ("what is wrong with the JSON", "not valid JSON" in broken), ("what is wrong with the folder", "Cannot read or write" in missing),
             ("the text of an error nobody foresaw", "KeyError" in unknown and "private text" not in unknown))


def private_in_warnings():
    with tempfile.TemporaryDirectory() as folder:
        (pathlib.Path(folder) / "o" / (".unfinished-" + FAKE_VIN)).mkdir(parents=True)
        bad_sum = flash(lambda im: (two_by_three(im), put(im, 0x040000, "H", 1)))
        code, said = tool(folder, definitions(six()), image=bad_sum)
        checks = [s["checksum"] for s in bad_sum.segments]
    all_hold(("it runs", code == 0), ("the wrong checksum is named", "checksum not valid: System" in said and checks[0] == "not valid" and flash().segments[0]["checksum"] == "valid"),
             ("the number is in a warning", FAKE_VIN not in said), ("the interrupted run is named", "stopped while writing" in said))


def identity_area_has_exact_edges():
    f = flash(lambda im: im.__setitem__(slice(0x010000, 0x040000), b"\x41" * 0x30000))
    all_hold(("0x00FFFF", lambda: f.read(0x00FFFF, "B") == (0,)), ("0x010000", refuses(lambda: f.read(0x010000, "B"))), ("into 0x010000", refuses(lambda: f.read(0x00FFFF, "H"))),
             ("0x03FFFF", refuses(lambda: f.read(0x03FFFF, "B"))), ("0x040000", lambda: f.read(0x040000, "B") == (0,)), ("across", refuses(lambda: f.read(0x00FFFF, "196610s"))))


def tolerance_is_for_one_axis_and_unit():
    """A tolerance for rpm says nothing about volts."""
    d = six(axes={"x": sites(1000, 2000, 3000, unit="rpm"), "y": sites(10, 12, unit="V")})
    rpm, right = {"axis_tolerance": tolerances(x={"tolerance": 4, "unit": "rpm"})}, ([1000, 2000, 3000], [10, 12])
    got = lambda x, y, fix=rpm: result(d, fix, [shown(SIX, x, y, xu="rpm", yu="V")])
    all_hold(("equal", got(*right) == g.CONFIRMED), ("4 rpm", got([1004, 1996, 3000], [10, 12]) == g.CONFIRMED), ("4.1 rpm", got([1004.1, 2000, 3000], [10, 12]) == g.DIFFERS),
             ("4 V on the other axis", got(right[0], [14, 16]) == g.DIFFERS), ("0.01 V on the other axis", got(right[0], [10.01, 12]) == g.DIFFERS),
             ("tolerance for another unit", lambda: got(*right, {"axis_tolerance": {"x": {"tolerance": 4, "unit": "kPa"}}}) == "refused"),
             ("tolerance without a unit", lambda: got(*right, {"axis_tolerance": {"x": 4}}) == "refused"),
             ("negative tolerance", lambda: got(*right, {"axis_tolerance": {"x": {"tolerance": -1, "unit": "rpm"}}}) == "refused"),
             ("values of another unit", lambda: got(*right, {"value_tolerance": {"tolerance": 1, "unit": "rpm"}}) == "refused"),
             ("the result names it", lambda: "x sites within 4 rpm" in ran(d, rpm, [shown(SIX, *right, xu="rpm", yu="V")])["compared"]))


def tolerance_of_a_single_value():
    d = definition(0x060000, "uint16", [], units="rpm")
    got = lambda v, t=.5: result(d, {"hpt_value": v, "hpt_unit": "rpm", "tolerance": t}, values={"t": v}, fill=lambda im: put(im, 0x060000, "H", 100))
    all_hold(("equal", got(100) == g.CONFIRMED), ("0.5 away", got(100.5) == g.CONFIRMED), ("0.6 away", got(100.6) == g.DIFFERS), ("20 away", got(120) == g.DIFFERS),
             ("negative", got(100, -1) == "refused"), ("infinite", got(120, float("inf")) == "refused"), ("not a number", got(100, float("nan")) == "refused"))


def reference_numbers_are_finite():
    bad = [float("inf"), float("-inf"), float("nan")]
    text = lambda cell: "\t1\t2\t3\t\r\n1\t%s\t2\t3\r\n2\t4\t5\t6\r\n" % cell
    cases = [("cell %s" % v, result(six(), tables=[shown([[v, 2, 3], [4, 5, 6]], [1, 2, 3], [1, 2])]) == "refused") for v in bad]
    cases += [("copied cell %s" % v, result(six(), tables=[text(v)]) == "refused") for v in ("inf", "1e999", "nan")] + [("copied table", result(six(), tables=[text("1")]) == g.CONFIRMED)]
    cases += [("site %s" % v, result(six(), tables=[shown(SIX, [v, 2, 3], [1, 2])]) == "refused") for v in (*bad, "inf", "1e999", "nan")]
    cases += [("single value %s" % v, result(definition(0x060000, "uint16", []), {"hpt_value": v, "tolerance": 0}, values={"t": v}) == "refused") for v in bad]
    with tempfile.TemporaryDirectory() as folder:
        for v in ("Infinity", "NaN", "1e999"):
            code, said = tool(folder, json.dumps(definitions(six(scale=7.5))).replace("7.5", v).encode())
            cases.append(("%s in the definitions" % v, code == 2 and "not a finite number" in said))
            (pathlib.Path(folder) / "any.json").write_text('{"anything": %s}' % v, encoding="utf-8")
            cases.append(("%s anywhere in a file" % v, hasattr(g, "load") and refuses(lambda: g.load(pathlib.Path(folder) / "any.json"))))
    all_hold(*cases)


def stored_numbers_are_finite():
    cases = []
    with tempfile.TemporaryDirectory() as folder:
        for name, v in (("NaN", float("nan")), ("infinity", float("inf"))):
            for where, d in (("value", definition(0x060000, "float32", [2])), ("axis", definition(0x060100, "uint16", [2], axes={"x": memory(0x060000, "float32", 2)}))):
                code, said = tool(folder, definitions(d), image=flash(lambda im: put(im, 0x060000, "2f", v, 1)))
                left = sorted(p.name for p in pathlib.Path(folder).glob("o/*"))
                cases.append(("%s as %s: code %d, %d files left" % (name, where, code, len(left)), code == 2 and not left and "Traceback" not in said))
        code, _ = tool(folder, definitions(definition(0x060000, "float32", [2], scale=1e300)), image=flash(lambda im: put(im, 0x060000, "2f", 1e30, 1)))
        cases.append(("scaled beyond every number", code == 2))
    f = flash(lambda im: put(im, 0x060000, "2f", float("nan"), float("inf")))
    cases += [("refused where it is read, as %s" % what, refuses(call)) for what, call in (("value", lambda: g.extract(f, definition(0x060000, "float32", [2]))), ("axis", lambda: g.axis(f, memory(0x060000, "float32", 2))))]
    all_hold(*cases)


def empty_table_is_no_evidence():
    empty = {"heading only": "\t1\t2\t3\t", "heading and line end": "\t1\t2\t3\t\r\n", "nothing": "", "no rows": shown([], [1, 2, 3], []), "rows without cells": shown([[], []], [], [1, 2]),
             "empty cells": shown([[None] * 3] * 2, [1, 2, 3], [1, 2])}
    line_ends = "\t1\t2\t3\t\n1\t1\t2\t3\n2\t4\t5\t6\n"
    all_hold(*((k, lambda t=t: result(six(), tables=[t]) == g.NOT_COMPARED) for k, t in empty.items()), ("plain line ends are read", lambda: result(six(), tables=[line_ends]) == g.CONFIRMED),
             ("rows without a value", lambda: result(definition(0x060000, "uint16", [1, 3], axes={"x": sites(1, 2, 3), "y": sites(2)}), {"rows": [1]}, [shown([[1, 2, 3], [None] * 3], [1, 2, 3], [1, 2])]) == g.NOT_COMPARED),
             ("one table of two was read", lambda: result(six(), {"hpt": ["1", "2"], "hpt_name": "T"}, [shown(SIX, [1, 2, 3], [1, 2])]) == g.NOT_COMPARED),
             ("one empty table of two", lambda: result(six(), {"hpt": ["1", "2"]}, [shown(SIX, [1, 2, 3], [1, 2]), shown([], [], [])]) == g.NOT_COMPARED))


def report_says_whether_this_file_was_compared():
    f, words = flash(two_by_three), {}
    cover = {"id": 1, "name": "T", "category": "", "size": "", "unit": "", "extractedAs": "t", "state": "confirmed", "tuned": "no"}
    ref = reference(f, [shown(SIX, [1, 2, 3], [1, 2])], coverage=[cover])
    for what, r in (("compared", ref), ("other file", dict(ref, files={"0": ref["files"][f.sha]})), ("no reference", None)):
        with tempfile.TemporaryDirectory() as folder:
            g.write_outputs(pathlib.Path(folder), f, g.run(f, definitions(six()), r), definitions(six()), r)
            page = json.loads((pathlib.Path(folder) / "report.html").read_text(encoding="utf-8").split('id="d">')[1].split("</script>")[0])
            doc = json.loads((pathlib.Path(folder) / "extraction.json").read_text(encoding="utf-8"))
            words[what] = page["ui"]["note"], (doc["coverage"] or [{}])[0], doc["snapshot"].get("confirmations", {}), page["ui"]["tabs"].get("coverage", [0, 0, []])[2]
    claim = "comparison of this file"
    all_hold(("the compared file", claim in words["compared"][0]), ("a file never compared", claim not in words["other file"][0] and "was not compared with HP Tuners" in words["other file"][0]),
             ("no reference", words["no reference"][0] == "Not compared with HP Tuners."),
             ("coverage of the compared file", words["compared"][1].get("resultInThisFile") == "confirmed" == words["compared"][1].get("stateInComparedFiles")),
             ("coverage of the other file", words["other file"][1].get("resultInThisFile") == g.NOT_COMPARED and "state" not in words["other file"][1]),
             ("heading of the coverage", "State in the compared files" in words["other file"][3] and "Result in this file" in words["other file"][3]),
             ("machine-readable", words["compared"][2].get("fileComparedWithHpTuners") is True and words["other file"][2].get("fileComparedWithHpTuners") is False))


def exception_for_layers():
    """Approved: HP Tuners shows no sites for the layers of two settings. Everything else about them has to agree, and no other setting gets this."""
    d = lambda name, **axes: definition(0x060000, "uint16", [2, 1, 3], id=name, axes={"x": sites(1, 2, 3), "z": sites("a", "b"), **axes})
    layers = [shown([row], [1, 2, 3], [""]) for row in SIX]
    two, got = {"hpt": ["1", "2"]}, ran(d(VVE), {"hpt": ["1", "2"]}, layers)
    bare = dict(d(VVE), axes={"x": sites(1, 2, 3)})
    all_hold(("approved", got["hpTuners"] == LIMITED), ("named in the text", "z sites: not shown by HP Tuners" in got["compared"]), ("named for machines", len(got.get("limitations", [])) == 1),
             ("the other setting", result(d(KNOCK), two, layers) == LIMITED), ("no other setting", result(d("t"), two, layers) == g.INCOMPLETE and ran(d("t"), two, layers)["compared"] == g.GAPPED + "z axis"),
             ("without layers of its own", result(bare, two, layers) == g.INCOMPLETE),
             ("the reference cannot grant it", result(d("t"), {**two, "layers": "z is not shown"}, layers) == "refused"),
             ("wrong values", result(d(VVE), two, [layers[0], shown([[4, 5, 7]], [1, 2, 3], [""])]) == g.DIFFERS),
             ("wrong sites", result(d(VVE), two, [layers[0], shown([[4, 5, 6]], [1, 2, 4], [""])]) == g.DIFFERS),
             ("tables in another order", result(d(VVE), two, layers[::-1]) == g.DIFFERS),
             ("one table missing", result(d(VVE), {"hpt": "1"}, layers[:1]) == g.INCOMPLETE), ("a y site that is not known here", result(d(VVE), two, [dict(t, y=[7]) for t in layers]) == g.INCOMPLETE),
             ("a table too many", result(d(VVE), {"hpt": ["1", "2", "3"]}, layers + layers[:1]) == g.DIFFERS))


def exception_for_a_copied_axis():
    """Copied x sites are a limitation in every setting (owner, 2026-12-17); only an approved setting may have layers without a z axis in HP Tuners."""
    copied, two = dict(sites(1, 2, 3), source="HP Tuners"), {"hpt": ["1", "2"]}
    d = lambda name: definition(0x060000, "uint16", [2, 1, 3], id=name, axes={"x": copied, "z": sites("a", "b")})
    layers = [shown([row], [1, 2, 3], [""]) for row in SIX]
    got, vve = ran(d(KNOCK), two, layers), ran(d(VVE), two, layers)
    said = lambda i, k: " ".join(i.get(k, []))
    all_hold(("approved", got["hpTuners"] == LIMITED and "x sites: copied" in said(got, "limitations") and "z sites" in said(got, "limitations") and not got.get("notVerified", 1)),
             ("the other setting", vve["hpTuners"] == LIMITED and "x sites: copied" in said(vve, "limitations") and not vve.get("notVerified", 1)),
             ("wrong sites", result(d(KNOCK), two, [dict(t, x=[1, 2, 4]) for t in layers]) == g.DIFFERS))


def exception_for_units():
    """Approved: HP Tuners shows no unit for parts of five settings. Only those parts, only the units named, and only where nothing is shown."""
    fill = lambda im: put(im, 0x060000, "3H", 1, 2, 3)
    d = lambda name, unit, x: definition(0x060000, "uint16", [3], id=name, units=unit, axes={"x": sites(1, 2, 3, unit=x)})
    table = lambda u="", xu="", x=(1, 2, 3): [shown([[1, 2, 3]], x, [""], unit=u, xu=xu)]
    got = lambda *a, fix=None, **t: result(d(*a), fix, table(**t), fill=fill)
    iat, demand = ran(d(IAT, "degC", "Ohm"), tables=table("°C"), fill=fill), ran(d(DEMAND, "N·m at the axle", "km/h"), tables=table(), fill=fill)
    power = ran(d(DEMAND, "kW", "rpm"), tables=table(), fill=fill)                                   # group C3, RF-1
    all_hold(("sensor curve", iat["hpTuners"] == LIMITED and iat.get("limitations") == ["x unit: not shown by HP Tuners (here in Ohm)"]),
             ("demand table", demand["hpTuners"] == LIMITED and len(demand.get("limitations", [])) == 2 and "km/h" in demand["compared"] and "N·m at the axle" in demand["compared"]),
             ("demand table in kW", power["hpTuners"] == LIMITED and power["limitations"] == ["values unit: not shown by HP Tuners (here in kW)", "x unit: not shown by HP Tuners (here in rpm)"]),
             ("demand table in N·m, no longer allowed", got(DEMAND, "Nm", "km/h") == g.INCOMPLETE), ("kW for another setting", got("t", "kW", "Ohm") == got(IAT, "kW", "Ohm") == g.INCOMPLETE),
             ("kW for the axis", got(DEMAND, "kW", "kW") == g.INCOMPLETE), ("HP Tuners shows another quantity for kW", got(DEMAND, "kW", "km/h", u="N·m") == g.INCOMPLETE),
             ("another unit", got(IAT, "degC", "kPa", u="°C") == g.INCOMPLETE), ("another part", got(IAT, "Ohm", "Ohm") == g.INCOMPLETE), ("another setting", got("t", "degC", "Ohm", u="°C") == g.INCOMPLETE),
             ("HP Tuners shows another quantity", got(IAT, "degC", "Ohm", u="°C", xu="rpm") == g.INCOMPLETE),
             ("HP Tuners shows the unit, so nothing is left open", got(IAT, "degC", "Ohm", u="°C", xu="Ohm") == g.CONFIRMED),
             ("wrong sites", got(IAT, "degC", "Ohm", u="°C", x=(1, 2, 4)) == g.DIFFERS),
             ("the reference cannot grant it", got("t", "degC", "Ohm", u="°C", fix={"hpt_unit_not_stated": ["Ohm"]}) == "refused"),
             ("the unit of the axis for the values", got(DEMAND, "km/h", "km/h") == g.INCOMPLETE), ("the unit of the values for the axis", got(DEMAND, "N·m at the axle", "N·m at the axle") == g.INCOMPLETE))


def limitations_reach_every_output():
    f = flash(two_by_three)
    d = definition(0x060000, "uint16", [2, 1, 3], id=VVE, axes={"x": sites(1, 2, 3), "z": sites("a", "b")})
    ref, defs = reference(f, [shown([row], [1, 2, 3], [""]) for row in SIX], {"hpt": ["1", "2"]}, VVE), definitions(d, six(id="plain"))
    ref["parameters"]["plain"] = {"hpt": "3"}
    ref["tables"]["3"] = {"name": "P", "text": shown(SIX, [1, 2, 3], [1, 2])}
    with tempfile.TemporaryDirectory() as folder:
        code, said = tool(folder, defs, ref=ref, image=f)
        files = {p.name: p.read_text(encoding="utf-8-sig") for p in pathlib.Path(folder).glob("o/*")}
    doc = json.loads(files["extraction.json"])
    rows = {r["id"]: r for r in csv.DictReader(io.StringIO(files["calibrations.csv"]))}
    axes = {(r["id"], r["axis"]): r for r in csv.DictReader(io.StringIO(files["axes.csv"]))}
    count, want = doc["snapshot"].get("confirmations", {}), "z sites: not shown by HP Tuners (2 sites, A)"
    all_hold(("it runs", code == 0), ("JSON", lambda: doc["calibrations"][0]["limitations"] == [want] and doc["calibrations"][0]["comparison"]["evidence"] == "direct"),
             ("CSV", rows[VVE].get("limitations") == want and rows["plain"].get("limitations") == ""), ("axes", "not shown" in axes[VVE, "z"].get("verification", "") and axes["plain", "x"].get("verification") == "agrees"),
             ("report", want in files["report.html"] and '"Limitations"' in files["report.html"]),
             ("counted apart", count.get("settings") == {"unconditional": 1, "withLimitations": 1, "confirmedInAll": 2}),
             ("HP Tuners IDs", count.get("hpTunersIds") == {"unconditional": 1, "withLimitations": 2, "confirmedInAll": 3}),
             ("console", "1 without limitation, 1 with limitations" in said))


def unknown_labels_are_not_verified():
    d = lambda *labels: definition(0x060000, "uint16", [2, 3], axes={"x": sites(*labels), "y": sites(1, 2)})
    table = [shown(SIX, ["1st", "??", "??"], [1, 2])]
    ours, same = ran(d("1st", "unnamed slot 1", "unnamed slot 2"), tables=table), ran(d("1st", "??", "??"), tables=table)
    said = lambda i: " ".join(i.get("limitations", [])) + i["compared"]
    all_hold(("our labels stay", ours["axes"]["x"]["values"][1] == "unnamed slot 1" and ours["hpTuners"] == LIMITED), ("ours are named", "2 of 3" in said(ours)),
             ("?? on both sides", "2 of 3" in said(same) and "the axes agree" not in said(same)),
             ("a name of ours that HP Tuners does not know", result(d("1st", "2nd", "??"), tables=table) == g.INCOMPLETE),
             ("?? here and a name there", result(d("1st", "??", "??"), tables=[shown(SIX, ["1st", "2nd", "??"], [1, 2])]) == g.DIFFERS),
             ("other labels still count", result(d("2nd", "??", "??"), tables=table) == g.DIFFERS))


def copied_axes_are_no_independent_check():
    grid = {"name": "G", "units": "", "kind": "uniform", "min": 1, "max": 3, "length": 3}
    fill = lambda im: (two_by_three(im), put(im, 0x060100, "3H", 1, 2, 3))
    got = lambda x: ran(six(axes={"x": x, "y": sites(1, 2)}), tables=[shown(SIX, [1, 2, 3], [1, 2])], fill=fill)
    copied = {"labels": dict(sites(1, 2, 3), source="HP Tuners"), "an even grid": dict(grid, source="HP Tuners"), "an index": dict(grid, source="HP Tuners", basis="index, inferred"),
              "labels of unstated origin": {k: v for k, v in sites(1, 2, 3).items() if k != "source"}}
    own = {"labels of the firmware": sites(1, 2, 3), "a grid of the firmware": dict(grid, basis="generated by firmware code"), "read from the file": memory(0x060100, "uint16", 3)}
    named = lambda i: i["hpTuners"] == LIMITED and "no independent check" in " ".join(i.get("limitations", [])) and "no independent check" in i["axes"]["x"].get("verification", "")
    all_hold(*((k, lambda x=x: named(got(x)) and "x sites: " in got(x)["compared"] and "and the y axis agree" in got(x)["compared"]) for k, x in copied.items()),
             *((k, lambda x=x: got(x)["hpTuners"] == g.CONFIRMED and not got(x)["notVerified"] + got(x)["limitations"] and got(x)["axes"]["x"]["verification"] == "agrees") for k, x in own.items()))


def one_site_is_compared():
    """Sites HP Tuners shows where a setting has size 1."""
    row = definition(0x060000, "uint16", [3], axes={"x": sites(1, 2, 3)})
    cell, bare = definition(0x060000, "uint16", [1], axes={"x": sites(5)}), definition(0x060000, "uint16", [])
    line = lambda y, yu="": [shown([[1, 2, 3]], [1, 2, 3], y, yu=yu)]
    caption, column = ran(row, tables=line(["Torque"])), ran(row, tables=[shown([[1], [2], [3]], ["Torque"], [1, 2, 3])])
    one = lambda d, x, y: result(d, tables=[shown([[1]], x, y)])
    all_hold(("a number", result(row, tables=line([99])) == g.INCOMPLETE), ("a number and unit", result(row, tables=line([99], "rpm")) == g.INCOMPLETE), ("a unit alone", result(row, tables=line([""], "rpm")) == g.INCOMPLETE),
             ("nothing", not ran(row, tables=line([""])).get("notVerified", 1)), ("a caption", caption["hpTuners"] == g.CONFIRMED and "Torque" in caption["compared"] and not caption.get("notVerified", 1)),
             ("the caption of a column", column["hpTuners"] == g.CONFIRMED and "Torque" in column["compared"] and not column.get("notVerified", 1)),
             ("a number over a column", result(row, tables=[shown([[1], [2], [3]], [99], [1, 2, 3])]) == g.INCOMPLETE),
             ("one cell, other site", one(cell, [9], [5]) != g.CONFIRMED), ("one cell, same site", one(cell, [5], [""]) == g.CONFIRMED), ("a single value with sites", one(bare, [9], [""]) == g.INCOMPLETE))


def twin_files():
    """Two files with the same data in the tables; only the first is ever compared."""
    return flash(two_by_three), flash(lambda im: (two_by_three(im), put(im, 0x0C0000, "H", 1)))


def record_for(f, defs, ref, name):
    """The record of an earlier confirmation as the version under test keeps it."""
    item = g.run(f, defs, ref)[0]
    return [g.support(item, g.prepared(f, ref["parameters"][name]), ref["files"][f.sha], f.sha, f.os)] if hasattr(g, "support") else {g.digest(item): "file A"}


def inherited_confirmation_is_bound():
    """Another file with the same data confirms only while definition, data, HP Tuners evidence and the way it is compared are all the same."""
    there, here = twin_files()
    d, table, name = six(units="rpm", offset=0.0, defined_in="Round 5"), shown(SIX, [1, 2, 3], [1, 2], unit="rpm"), "t"
    ref = reference(there, [table])
    ref["digests"] = {name: record_for(there, definitions(d), ref, name)}
    base = ref["files"][there.sha]

    def got(now=None, fix=None, files=None):
        use = dict(ref, files={there.sha: base} if files is None else files, parameters={name: {"hpt": "1", **(fix or {})}})
        return g.run(here, definitions({**d, **(now or {})}), use)[0]["hpTuners"]

    other = lambda **k: {there.sha: dict(base, tables={"1": {"name": "T", "text": {**table, **k}}})}
    files = {"no capture at all": {}, "the capture is of another file": {"0" * 64: base}, "the capture is empty": {there.sha: dict(base, tables={})}, "another calibration": {there.sha: dict(base, calibration="file B")},
             "HP Tuners showed other values": other(cells=[[1, 2, 3], [4, 5, 7]]), "HP Tuners showed other sites": other(x=[1, 2, 4]), "HP Tuners showed another unit": other(unit="kPa")}
    x = lambda *a, **k: {"axes": {"x": {**sites(*(a or (1, 2, 3))), **k}, "y": sites(1, 2)}}
    reading = {"scale": {"scale": 10.0}, "offset": {"offset": 1.0}, "unit": {"units": "kPa"}, "name": {"name": "Other"}, "type": {"data_type": "int16"}, "scaling text": {"scaling_formula": "raw / 2"},
               "sites": x(1, 2, 4), "axis name": x(name="B"), "axis unit": x(units="rpm"), "axis origin": x(source="HP Tuners"), "an axis gone": {"axes": {"x": sites(1, 2, 3)}}}
    ways = {"tolerance": {"value_tolerance": {"tolerance": 5, "unit": "rpm"}}, "identity": {"identity": "shared"}}
    item = g.run(there, definitions(d), ref)[0] if hasattr(g, "rules") else None
    other_item = {k: lambda k=k: g.digest({**item, k: "other"}, there.os) != g.digest(item, there.os) for k in ("id", "name", "address", "storedType", "size", "stored", "scaling", "scale", "offset", "unit")}
    other_item["operating system"] = lambda: g.digest(item, "1") != g.digest(item, there.os)
    for k in ("basis", "address", "scale", "offset", "source", "values", "unit", "name"):
        other_item["axis " + k] = lambda k=k: g.digest({**item, "axes": {**item["axes"], "x": {**item["axes"]["x"], k: "other"}}}, there.os) != g.digest(item, there.os)
    for k in ("hpt", "hpt_value", "hpt_unit", "tolerance", "axis_tolerance", "value_tolerance", "rows", "display", "identity"):
        other_item["rule " + k] = lambda k=k: g.rules([], {k: "other"}) != g.rules([], {})
    all_hold(("unchanged", lambda: got() == g.IDENTICAL), *other_item.items(), *((k, lambda v=v: got(files=v) == g.NOT_COMPARED) for k, v in files.items()),
             *((k, lambda v=v: got(v) == g.NOT_COMPARED) for k, v in reading.items()), *((k, lambda v=v: got(fix=v) == g.NOT_COMPARED) for k, v in ways.items()))


def a_record_alone_confirms_nothing():
    """Even a record that fits is only a pointer: the comparison with the other file is made again."""
    there, here = twin_files()
    ref = reference(there, [shown([[1, 2, 3], [4, 5, 9]], [1, 2, 3], [1, 2])])
    ref["digests"] = {"t": record_for(there, definitions(six()), ref, "t")}
    got = g.run(here, definitions(six()), ref)[0]["hpTuners"]
    assert got == g.NOT_COMPARED, "the compared file differs from HP Tuners, and this one is " + got


def limitations_are_inherited():
    there, here = twin_files()
    d = definition(0x060000, "uint16", [2, 1, 3], id=VVE, axes={"x": dict(sites(1, 2, 3), source="HP Tuners"), "z": sites("a", "b")}, defined_in="Round 5")
    ref = reference(there, [shown([row], [1, 2, 3], [""]) for row in SIX], {"hpt": ["1", "2"]}, VVE)
    ref["digests"] = {VVE: record_for(there, definitions(d), ref, VVE)}
    a, b = (g.run(f, definitions(d), ref)[0] for f in (there, here))
    all_hold(("result", (a["hpTuners"], b["hpTuners"]) == (LIMITED, IDENTICAL_LIMITED)), ("limitations", lambda: b["limitations"] == a["limitations"] and len(a["limitations"]) == 2), ("no open parts", lambda: b["notVerified"] == a["notVerified"] == []),
             ("evidence", lambda: (a["comparison"]["evidence"], b["comparison"]["evidence"], b["comparison"]["calibration"]) == ("direct", "inherited", "file A")), ("text", NOT_VERIFIED in b["compared"]))


def every_axis_is_compared():
    """No axis is passed over because the setting has one layer, one value or trouble codes."""
    z = lambda **k: ran(six(axes={**FULL, "z": dict(sites(7777, unit="rpm"), **k)}), tables=[shown(SIX, [1, 2, 3], [1, 2])])["hpTuners"]
    one = definition(0x060000, "uint16", [1], axes={"x": sites(5, unit="rpm")})
    table = {"name": "C", "units": "", "kind": "dtc_code_table_u16", "cpu_address": "0x1C0000", "length": 2}
    codes = lambda n, *b, **more: lambda: g.run(flash(lambda im: (put(im, 0x1C0000, "2H", 5, 6), put(im, 0x060000, "%dB" % len(b), *b))),
                                                definitions(definition(0x060000, "uint8", n, axes={"x": table, **more})), None)
    all_hold(("one layer", z() == g.INCOMPLETE), ("one layer, copied", z(source="HP Tuners") == g.INCOMPLETE),
             ("one value with an axis", result(one, {"hpt_value": 1, "tolerance": 0}, values={"t": 1}) == g.INCOMPLETE),
             ("trouble codes in two rows", refuses(codes([2, 2], 0, 0, 7, 7, y=sites(1, 2)))), ("a bit no one knows", refuses(codes([2], 0, 0xF8))), ("trouble codes", lambda: len(codes([2], 0, 7)()) == 1))


def what_is_not_known_is_refused():
    grid = {"name": "G", "units": "", "kind": "uniform", "min": 1, "max": 3, "length": 3}
    d, table = six(), [shown(SIX, [1, 2, 3], [1, 2])]
    x = lambda **k: result(six(axes={"x": {**grid, **k}, "y": sites(1, 2)}), tables=table)
    flag = lambda **k: refuses(lambda: g.run(flash(two_by_three), definitions(dict(d, by_flag={"cpu_address": "0x060100", "when": {"0": k}})), None))
    ref = reference(flash(two_by_three), table)
    read = {"definition": {"ofset": 1}, "header": {"header_fromat": "none"}}
    cases = [(k, result(dict(d, **v), tables=table) == "refused") for k, v in read.items()]
    cases += [("axis entry", x(sorce="HP Tuners") == "refused")] + [("source %s" % s, x(source=s) == "refused") for s in ("hp tuners", "HP Tuners VCM")]
    cases += [("a grid said to be read from the file", x(source="HP Tuners", basis=g.READ) == "refused")]
    cases += [("tolerance for %s" % r, result(d, {"axis_tolerance": {r: {"tolerance": 1, "unit": ""}}}, table) == "refused") for r in ("X", "z")]
    cases += [("display", result(d, {"display": {"siez": [2, 3]}}, table) == "refused"), ("confidence by flag", flag(confidence="high")), ("id by flag", flag(id="u")), ("name by flag", not flag(name="N"))]
    cases += [("reference without a definition", refuses(lambda: g.run(flash(), definitions(six(id="u")), ref))), ("reference for another system", refuses(lambda: g.run(flash(), definitions(d), dict(ref, target_os="1")))),
              ("the labels nan", result(six(axes={"x": sites("nan", "inf", "c"), "y": sites(1, 2)}), tables=[shown(SIX, ["nan", "inf", "c"], [1, 2])]) == "refused"),
              ("next to nothing is not zero", result(definition(0x060000, "float32", [1]), tables=[shown([[0]], [""], [""])], fill=lambda im: put(im, 0x060000, "f", 9e-10)) == g.DIFFERS)]
    with tempfile.TemporaryDirectory() as folder:
        code, said = tool(folder, b'{"target_os": "99999999", "target_os": "99999999", "ecm_family": "E92", "parameters": []}')
        cases += [("an entry twice", code == 2 and "twice" in said)]
        bare = six()
        del bare["axes"]
        cases += [("no axes", tool(folder, definitions(dict(bare, dimensions=[], evidence="long " * 40000)))[0] == 0)]
    all_hold(*cases)


def an_inferred_grid_is_not_the_firmware():
    grid = {"name": "G", "units": "", "kind": "uniform", "min": 1, "max": 3, "length": 3}
    got = lambda **k: ran(six(axes={"x": {**grid, **k}, "y": sites(1, 2)}), tables=[shown(SIX, [1, 2, 3], [1, 2])])
    all_hold(("inferred", got()["axes"]["x"]["source"] == "not stated" and "unstated origin" in " ".join(got().get("limitations", []))),
             ("said to be of the firmware", got(source="firmware")["hpTuners"] == LIMITED),
             ("generated by code", got(basis="generated by firmware code")["axes"]["x"]["source"] == "firmware"))


def agreement_elsewhere_is_looked_up():
    there, here = twin_files()
    for identity, text in (("weak", "weak"), ("firmware", "firmware")):
        good, bad = (reference(there, [shown(c, [1, 2, 3], [1, 2])], {"identity": identity}) for c in (SIX, [[1, 2, 3], [4, 5, 9]]))
        say = lambda ref: g.run(here, definitions(six()), ref)[0]["compared"]
        all_hold((identity + ", agrees there", "agrees with HP Tuners on" in say(good)), (identity + ", differs there", "agrees" not in say(bad)), (identity + ", no data", "holds no" in say(dict(good, files={}))))


def an_empty_capture_is_no_comparison():
    f = flash(two_by_three)
    ref = reference(f, [])
    ref["tables"] = {"1": {"name": "T"}}
    with tempfile.TemporaryDirectory() as folder:
        tool(folder, definitions(six()), ref=ref, image=f)
        out = pathlib.Path(folder) / "o"
        assert json.loads((out / "extraction.json").read_text(encoding="utf-8"))["snapshot"]["confirmations"]["fileComparedWithHpTuners"] is False
        assert "was not compared with HP Tuners" in (out / "report.html").read_text(encoding="utf-8")


def one_id_is_counted_once():
    """An HP Tuners ID that belongs to a limited and to an unlimited setting is limited."""
    item = lambda k, **more: {"id": k, "hptId": "7", "hpTuners": g.CONFIRMED, "limitations": [], "notVerified": [], **more}
    got = g.summary([item("a"), item("b", hpTuners=LIMITED, limitations=["x"]), item("c", hptId="8"), item("d", hpTuners=g.AGREES, hptId="9"), item("e", hpTuners=IDENTICAL_LIMITED, hptId="10")], True)
    all_hold(("settings", got["settings"] == {"unconditional": 2, "withLimitations": 2, "confirmedInAll": 4}),
             ("IDs", got["hpTunersIds"] == {"unconditional": 1, "withLimitations": 2, "confirmedInAll": 3}))


def columns_hold_what_they_say():
    f = flash(lambda im: (put(im, 0x060000, "2B", 1, 6), put(im, 0x1C0000, "2H", 5, 6)))
    codes = definition(0x060000, "uint8", [2], id="c", axes={"x": {"name": "C", "units": "", "kind": "dtc_code_table_u16", "cpu_address": "0x1C0000", "length": 2}})
    scaled = definition(0x060000, "uint8", [2], id="s", scale=0.5, name="</script><b>")
    ref = reference(f, [], {"hpt": None}, "s", code_names={"P0005": "five"})
    ref["parameters"]["c"] = {"hpt": None}
    ref["coverage"] = [dict(id=1, name="N", category="C", size="1", unit="u", extractedAs="s", state="confirmed", tuned="no"), dict(tuned="yes", state="weak", extractedAs="", unit="V", size="2", category="D", name="M", id=2)]
    with tempfile.TemporaryDirectory() as folder:
        code, said = tool(folder, definitions(codes, scaled), ref=ref, image=f)
        files = {p.name: p.read_text(encoding="utf-8-sig") for p in pathlib.Path(folder).glob("o/*")}
    rows = lambda name: list(csv.DictReader(io.StringIO(files[name])))
    all_hold(("stored and value", [(r["stored"], r["value"]) for r in rows("tables.csv") if r["id"] == "s"] == [("1", "0.5"), ("6", "3.0")]),
             ("trouble codes", [(r["code"], r["description"], r["mode"], r["serviceEngineSoon"], r["stored"]) for r in rows("trouble-codes.csv")] == [("P0005", "five", g.MODES[1], "False", "1"), ("P0006", "", g.MODES[2], "True", "6")]),
             ("coverage", [(r["id"], r["name"], r["size"], r["unit"], r["tuned"]) for r in rows("coverage.csv")] == [("1", "N", "1", "u", "no"), ("2", "M", "2", "V", "yes")]),
             ("columns of the coverage", list(rows("coverage.csv")[0]) == ["id", "name", "category", "kind", "size", "unit", "extractedAs", "identifiedBy", "varies", "tuned", "stateInComparedFiles", "resultInThisFile"]),
             ("no name ends the script", "</script><b>" not in files["report.html"]))


def a_wrong_layer_count_is_named():
    d = definition(0x060000, "uint16", [2, 1, 3], axes={"x": sites(1, 2, 3), "z": sites("a", "b")})
    parts = ran(d, {"hpt": ["1", "2", "3"]}, [shown([r], [1, 2, 3], [""]) for r in (*SIX, SIX[0])]).get("comparison", {}).get("parts", [])
    assert any(p["part"] == "z sites" and "2 layers, HP Tuners 3 tables" in p["detail"] for p in parts)


@contextlib.contextmanager
def failing(target, name, after):
    """The call with this number, counted from 0, fails as on a full disk. With "after" None the name points nowhere."""
    real, calls = getattr(target, name), []

    def fake(*a, **k):
        calls.append(1)
        if len(calls) == after + 1:
            raise OSError(28, "No space left", "x")
        return real(*a, **k)
    setattr(target, name, fake if after is not None else pathlib.Path("no-such-folder"))
    try:
        yield
    finally:
        setattr(target, name, real)


def outputs_change_together_or_not_at_all():
    """Whatever fails, the folder holds the complete earlier result, or nothing."""
    names = {"calibrations.csv", "tables.csv", "axes.csv", "extraction.json", "report.html"}
    points = [("CSV %d" % n, g.csv, "writer", n) for n in range(3)] + [("JSON %d" % n, g.json, "dumps", n + 1) for n in range(2)] + [("report template", g, "ROOT", None)]
    cases = []
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        assert tool(folder, definitions(six()))[0] == 0
        (folder / "o" / "notes.txt").write_text("mine", encoding="utf-8")
        content = lambda: {p.name: p.read_bytes() for p in (folder / "o").iterdir()}
        before = content()
        for what, *point in points + [("swap %d" % n, os, "replace", n) for n in range(10)]:
            for out in ("o", "fresh/deeper") if what not in ("swap %d" % n for n in range(5, 10)) else ("o",):                   # a new folder needs five swaps only
                with failing(*point):
                    code, _ = tool(folder, definitions(six(name="Changed")), out=out)
                cases.append(("%s, %s" % (what, out), code == 2 and (content() == before if out == "o" else not (folder / "fresh").exists())))
        code, _ = tool(folder, definitions(six(name="Changed")))
        now = content()
        cases.append(("then it works", code == 0 and b"Changed" in now["calibrations.csv"] and now["notes.txt"] == b"mine" and now.keys() == names | {"notes.txt"}))
    all_hold(*cases)


def files_that_cannot_be_put_back_are_kept():
    real, calls = os.replace, []

    def fake(*a):
        calls.append(1)
        if len(calls) > 7:                                                               # five moved away, two placed, then the disk is gone for good
            raise OSError(28, "No space left", "x")
        return real(*a)
    with tempfile.TemporaryDirectory() as folder:
        tool(folder, definitions(six()))
        before = {p.name: p.read_bytes() for p in (pathlib.Path(folder) / "o").iterdir()}
        os.replace = fake
        try:
            code, said = tool(folder, definitions(six(name="Changed")))
        finally:
            os.replace = real
        kept = {p.name: p.read_bytes() for p in (pathlib.Path(folder) / "o").glob(".unfinished-*/before/*")}
    all_hold(("exit code", code == 2), ("the earlier files are kept", kept == before), ("and the message says where", ".unfinished-" in said))


def an_interruption_is_undone():
    real, calls = os.replace, []

    def fake(*a):
        calls.append(1)
        if len(calls) == 7:
            raise KeyboardInterrupt
        return real(*a)
    with tempfile.TemporaryDirectory() as folder:
        tool(folder, definitions(six()))
        content = lambda: {p.name: p.read_bytes() for p in (pathlib.Path(folder) / "o").iterdir()}
        before, os.replace = content(), fake
        try:
            tool(folder, definitions(six(name="Changed")))
        except KeyboardInterrupt:
            pass
        finally:
            os.replace = real
        assert len(calls) > 7 and content() == before


def damaged_files_are_noticed():
    real, cases = g.render, []
    damage = {"page": lambda o: (o / "report.html").write_text("<html>", encoding="utf-8"), "JSON": lambda o: (o / "extraction.json").write_text('{"calibrations": [], "coverage": []}', encoding="utf-8")}
    for what, hurt in damage.items():
        with tempfile.TemporaryDirectory() as folder:
            def broken(out, *a):
                got = real(out, *a)
                hurt(out)
                return got
            g.render = broken
            try:
                code, _ = tool(folder, definitions(six()))
            finally:
                g.render = real
            cases.append((what, code == 2 and not (pathlib.Path(folder) / "o").exists()))
    all_hold(*cases)


def written_files_are_read_back():
    """A file that is cut short is noticed before it replaces anything."""
    real = g.write_csv
    with tempfile.TemporaryDirectory() as folder:
        g.write_csv = lambda path, head, rows: real(path, head, list(rows)[:-1])
        try:
            code, _ = tool(folder, definitions(six()))
        finally:
            g.write_csv = real
        assert code == 2 and not (pathlib.Path(folder) / "o").exists(), "a table without its last row was accepted"


def earlier_files_do_not_stay():
    """Trouble codes or coverage of an earlier run beside new results would mix two extractions."""
    with tempfile.TemporaryDirectory() as folder:
        out = pathlib.Path(folder) / "o"
        out.mkdir()
        for name in ("trouble-codes.csv", "coverage.csv"):
            (out / name).write_text("old", encoding="utf-8")
        code, _ = tool(folder, definitions(six()))
        left = sorted(p.name for p in out.iterdir())
        blocked = pathlib.Path(folder) / "b" / "report.html"
        blocked.mkdir(parents=True)
        (blocked / "mine").write_text("", encoding="utf-8")
        refused, _ = tool(folder, definitions(six()), out="b")
        kept = sorted(p.name for p in blocked.parent.rglob("*"))
    all_hold(("only the new files", code == 0 and left == ["axes.csv", "calibrations.csv", "extraction.json", "report.html", "tables.csv"]), ("a folder of that name", refused == 2 and kept == ["mine", "report.html"]))


def input_classes_are_known():
    d, table, f = six(), [shown(SIX, [1, 2, 3], [1, 2])], flash()
    codes = definition(0x060000, "uint8", [2], axes={"x": {"name": "C", "units": "", "kind": "dtc_code_table_u16", "cpu_address": "0x1C0000", "length": 2}})
    all_hold(*(("identity %r" % i, lambda i=i: result(d, {"identity": i}, table) == "refused") for i in ("Weak", "", "confirmed", "strong")), *(("confidence %r" % c, lambda c=c: result(dict(d, confidence=c), tables=table) == "refused") for c in ("High", "", "certain")),
             *(("identity %s" % i, result(d, {"identity": i}, table) == want) for i, want in (("weak", g.AGREES), ("shared", g.SHARED), ("firmware", g.BY_CODE))),
             ("a setting defined twice", lambda: refuses(lambda: g.run(f, definitions(d, d), None))), ("twice through the reference", lambda: refuses(lambda: g.run(f, definitions(d), dict(reference(f, []), extra=[d])))),
             ("an HP Tuners ID twice", lambda: result(d, {"hpt": ["1", "1"]}, table) == "refused"), ("a misspelled entry", lambda: result(d, {"tolerence": 1}, table) == "refused"),
             ("a trouble code twice", lambda: refuses(lambda: g.extract(flash(lambda im: put(im, 0x1C0000, "2H", 5, 5)), codes))), ("two settings", lambda: len(g.run(f, definitions(d, dict(d, id="u")), None)) == 2))


def trouble_codes_are_compared_both_ways():
    d = definition(0x060000, "uint8", [2], axes={"x": {"name": "C", "units": "", "kind": "dtc_code_table_u16", "cpu_address": "0x1C0000", "length": 2}})
    off = [False, g.MODES[0]]
    got = lambda **codes: result(d, fill=lambda im: put(im, 0x1C0000, "2H", 5, 6), codes=codes)
    all_hold(("equal", got(P0005=off, P0006=off) == g.CONFIRMED), ("one missing there", got(P0005=off) == g.DIFFERS), ("one more there", got(P0005=off, P0006=off, P0007=off) == g.DIFFERS),
             ("another lamp", got(P0005=off, P0006=[True, off[1]]) == g.DIFFERS))


def units_without_a_dimension():
    got = lambda ours, theirs, n=1: result(definition(0x060000, "uint16", [], units=ours), tables=[shown([[n]], [""], [""], theirs)])
    all_hold(("AFR against EQ ratio", got("AFR", "EQ ratio") == g.INCOMPLETE), ("EQ ratio against none", got("EQ Ratio", "") == g.CONFIRMED), ("rpm against none", got("rpm", "") == g.INCOMPLETE),
             ("axle torque in lb·ft", got("N·m at the axle", "lb·ft", 1 / 1.3558179483) == g.CONFIRMED), ("axle torque against rpm", got("N·m at the axle", "rpm") == g.INCOMPLETE))


def factors_between_units():
    both = lambda n, a, b, want: abs(g.convert(n, a, b) - want) < 1e-5 and abs(g.convert(want, b, a) - n) < 1e-4
    all_hold(("torque rate", both(1, "lb·ft/s", "N·m/s", 1.355818)), ("mass flow", both(100, "lb/h", "g/s", 12.599788)), ("temperature", both(212, "°F", "°C", 100)), ("below zero", both(-40, "°F", "°C", -40)),
             ("speed", both(60, "mph", "km/h", 96.56064)))


def stacked_rows_need_their_distance():
    f = flash(lambda im: put(im, 0x060000, "4H4H", 3, 1, 2, 3, 3, 4, 5, 6))
    read = lambda form, **k: lambda: g.extract(f, definition(0x060000, "uint16", [2, 3], header_format=form, **k))
    all_hold(("8 bytes", lambda: read("stacked_u16_len_per_row", row_stride_bytes=8)()["stored"] == [SIX]), ("no distance", refuses(read("stacked_u16_len_per_row"))),
             ("a distance without stacked rows", refuses(read("none", row_stride_bytes=8))), ("unknown header", lambda: refuses(read("u32_len"))))
    f = flash(lambda im: put(im, 0x060000, "7H", 3, 3, 3, 3, 3, 3, 3))                                        # every row length fits, but the rows overlap
    all_hold(*(("rows %d bytes apart" % n, refuses(lambda: g.extract(f, definition(0x060000, "uint16", [2, 3], header_format="stacked_u16_len_per_row", row_stride_bytes=n)))) for n in (4, 6)))


# --- the comparison the baseline tests use ---

def changed(was, now):
    """Every field that is not the same, shapes and axis lengths included: name -> (before, now)."""
    flat = lambda i: {**{k: v for k, v in i.items() if k != "axes"}, **{"axes.%s.%s" % (r, k): v for r, a in i["axes"].items() for k, v in a.items()}}
    a, b = flat(was), flat(now)
    return {k: (a.get(k), b.get(k)) for k in a.keys() | b.keys() if a.get(k) != b.get(k) or (k in a) != (k in b)}


def baseline_comparison_sees_shapes():
    axes = {"x": {"unit": "", "values": [1, 2, 3]}, "y": {"unit": "", "values": [1, 2]}}
    was, turned = {"id": "t", "size": "2 x 3", "stored": [SIX], "values": [SIX], "axes": axes}, [[[1, 2], [3, 4], [5, 6]]]
    assert changed(was, was) == {}
    assert set(changed(was, dict(was, size="3 x 2", stored=turned, values=turned))) == {"size", "stored", "values"}
    assert set(changed(was, dict(was, axes=dict(axes, x={"unit": "", "values": [1, 2, 3, 4]})))) == {"axes.x.values"}
    assert set(changed(was, dict(was, axes={"x": axes["x"]}))) == {"axes.y.unit", "axes.y.values"}


# --- findings of the independent review of 0.5.2 (AG-R6A-01 to 07) and the owner's policy of 2026-12-17 ---

GRID = {"name": "G", "units": "", "kind": "uniform", "min": 1, "max": 3, "length": 3}
LIMIT_OF = {"copied labels": "copied", "copied grid": "copied", "copied index": "copied", "labels without an origin": "unstated", "inferred grid": "unstated", "place from HP Tuners": "not traced",
            "place from its values": "not traced", "names HP Tuners does not give": "not all sites", "another axis shown": "another axis", "use marked as untraced": "untraced"}


def kinds_of_evidence():
    """One made-up setting for every kind of part the policy names: what its x axis is, what HP Tuners shows, and more for the reference."""
    unstated, there = {k: v for k, v in sites(1, 2, 3).items() if k != "source"}, lambda s: memory(0x060100, "uint16", 3, source=s)
    return {"copied labels": (dict(sites(1, 2, 3), source="HP Tuners"), {}, {}), "copied grid": (dict(GRID, source="HP Tuners"), {}, {}),
            "copied index": (dict(GRID, source="HP Tuners", basis="index, inferred"), {}, {}), "labels without an origin": (unstated, {}, {}), "inferred grid": (GRID, {}, {}),
            "place from HP Tuners": (there("HP Tuners"), {}, {}), "place from its values": (there("found by its values"), {}, {}),
            "names HP Tuners does not give": (sites("1st", "??", "??"), {"x": ["1st", "??", "??"]}, {}),
            "another axis shown": (memory(0x060100, "uint16", 3), {"x": [7, 8, 9]}, {"display": {"axes": {"x": dict(GRID, min=7, max=9)}}}),
            "use marked as untraced": (memory(0x060100, "uint16", 3, ghidra_axis_verified=False), {}, {})}


def with_axis(x, table=None, fix=None, **more):
    fill = lambda im: (two_by_three(im), put(im, 0x060100, "3H", 1, 2, 3))
    return ran(six(**{"axes": {"x": x, "y": sites(1, 2)}, **more}), fix, [shown(SIX, **{"x": [1, 2, 3], "y": [1, 2], **(table or {})})], fill=fill)


def every_confirmation_follows_the_policy():
    """Each kind of part without an independent check gives "confirmed with limitations" and names itself; nothing else does."""
    got = {k: with_axis(*v) for k, v in kinds_of_evidence().items()}

    def codes(**more):
        x = {"name": "C", "units": "", "kind": "dtc_code_table_u16", "cpu_address": "0x1C0000", "length": 2, **more}
        i = ran(definition(0x060000, "uint8", [2], axes={"x": x}), fill=lambda im: (put(im, 0x1C0000, "2H", 5, 6), put(im, 0x060000, "2B", 1, 6)), codes={"P0005": [False, g.MODES[1]], "P0006": [True, g.MODES[2]]})
        return i["hpTuners"], i["limitations"]
    own = {"read from the file": memory(0x060100, "uint16", 3), "read and traced": memory(0x060100, "uint16", 3, ghidra_axis_verified=True), "made by the code": dict(GRID, basis="generated by firmware code"), "labels of the firmware": sites(1, 2, 3)}
    all_hold(*((k, i["hpTuners"] == LIMITED and len(i.get("limitations", [])) == 1 and LIMIT_OF[k] in i["limitations"][0] and i["limitations"][0] in i["compared"] and not i["notVerified"]) for k, i in got.items()),
             *(("verification: " + k, LIMIT_OF[k] in i["axes"]["x"].get("verification", "")) for k, i in got.items()),
             *((k, lambda x=x: with_axis(x)["hpTuners"] == g.CONFIRMED and not with_axis(x)["limitations"]) for k, x in own.items()),
             ("wrong sites", with_axis(memory(0x060100, "uint16", 3, source="found by its values"), {"x": [1, 2, 4]})["hpTuners"] == g.DIFFERS),
             ("what it was before", got["copied grid"].get("comparison", {}).get("confirmedAs") == g.CONFIRMED),
             ("a correction", lambda: with_axis(GRID, fix={"correction": "c"})["comparison"]["confirmedAs"] == g.CORRECTED and g.CORRECTED in with_axis(GRID, fix={"correction": "c"})["compared"]),
             ("shared data", lambda: with_axis(GRID, fix={"identity": "shared"})["comparison"]["confirmedAs"] == g.SHARED),
             ("trouble codes at a place found by their values", lambda: codes(source="found by its values")[0] == LIMITED and "not traced" in codes(source="found by its values")[1][0] and codes() == (g.CONFIRMED, [])),
             ("not a confirmation", lambda: (with_axis(GRID, fix={"identity": "weak"})["hpTuners"], with_axis(GRID, fix={"identity": "weak"})["limitations"]) == (g.AGREES, [])))


def a_finding_no_one_classified_confirms_nothing():
    """The policy is a list. A kind of finding that is not on it leaves the setting unconfirmed."""
    kept = g.QUALIFIES
    try:
        g.QUALIFIES = tuple(k for k in kept if k != g.COPIED)
        i = with_axis(dict(GRID, source="HP Tuners"))
        assert (i["hpTuners"], i["limitations"]) == (g.INCOMPLETE, []) and "copied" in " ".join(i["notVerified"]) and i["comparison"]["confirmedAs"] == "", i["hpTuners"]
        assert g.summary([i], True)["settings"]["confirmedInAll"] == 0
        both = with_axis(dict(GRID, source="HP Tuners"), axes={"x": dict(GRID, source="HP Tuners"), "y": dict(GRID, max=2, length=2)})
        assert both["hpTuners"] == g.INCOMPLETE and len(both["notVerified"]) == 2, "an accepted finding hides it"
    finally:
        g.QUALIFIES = kept


def units_that_are_no_ratio():
    """"threshold", "EQ/step" and "counts" are not free of a dimension. They are let stand in one setting each, and named."""
    one = lambda k, unit: ran(definition(0x060000, "uint16", [], id=k, units=unit), {"hpt_value": 1, "tolerance": 0}, values={k: 1})
    row = lambda k, unit: ran(definition(0x060000, "uint16", [2, 3], id=k, axes={"x": sites(1, 2, 3, unit=unit), "y": sites(1, 2)}), tables=[shown(SIX, [1, 2, 3], [1, 2])])
    step, counts, limit = one("fuel_pe_ramp_out_rate", "EQ/step"), row("hpt_14100_iat_sensor_curve", "counts"), "%s unit: not shown by HP Tuners (here in %s)"
    all_hold(("EQ/step", step["hpTuners"] == LIMITED and step.get("limitations") == [limit % ("values", "EQ/step")]), ("counts", counts["hpTuners"] == LIMITED and counts.get("limitations") == [limit % ("x", "counts")]),
             ("wrong value", lambda: ran(definition(0x060000, "uint16", [], id="fuel_pe_ramp_out_rate", units="EQ/step"), {"hpt_value": 2, "tolerance": 0.5}, values={"fuel_pe_ramp_out_rate": 2})["hpTuners"] == g.DIFFERS),
             *((u + " of another setting", one("t", u)["hpTuners"] == g.INCOMPLETE and row("t", u)["hpTuners"] == g.INCOMPLETE) for u in ("threshold", "EQ/step", "counts")),
             *((u, one("t", u)["hpTuners"] == g.CONFIRMED and not one("t", u)["limitations"] and u in one("t", u)["compared"]) for u in ("enum", "cylinders", "EQ ratio", "AFR", "MAP/Baro ratio")))


def the_knock_table_names_all_its_limits():
    grid = lambda n, **more: {"name": "G", "units": "rpm", "kind": "uniform", "min": 1, "max": n, "length": n, **more}
    d = definition(0x060000, "uint16", [2, 1, 3], id=KNOCK, units="threshold", axes={"x": grid(3, source="HP Tuners"), "y": grid(1), "z": sites("a", "b")})
    i = ran(d, {"hpt": ["1", "2"]}, [shown([row], [1, 2, 3], [1], xu="rpm", yu="rpm") for row in SIX])
    parts = sorted(x.split(":")[0] for x in i.get("limitations", []))
    all_hold(("all four", parts == ["values unit", "x sites", "y sites", "z sites"]), ("the y axis", "unstated origin" in " ".join(i["limitations"]) and g.EVEN in " ".join(i["limitations"])),
             ("the unit", "threshold" in " ".join(i["limitations"])), ("nothing left open", i["hpTuners"] == LIMITED and not i["notVerified"]),
             ("the list", g.APPROVED == {VVE: {"z sites": ()}, KNOCK: {"z sites": (), "y sites": (), "x sites": (), "values unit": ("threshold",)}, "fuel_pe_ramp_out_rate": {"values unit": ("EQ/step",)},
                                          "hpt_14100_iat_sensor_curve": {"x unit": ("counts",)}, IAT: {"x unit": ("Ohm",)},
                                          **{"driver_demand_torque_mode_" + c: {"values unit": ("kW", "N·m at the axle"), "x unit": ("km/h", "rpm")} for c in "abcd"}}))


def a_caption_is_a_description():
    """The curve of the intake air sensor: its caption is told and is no limitation."""
    d = definition(0x060000, "uint16", [3], id=IAT, axes={"x": sites(1, 2, 3, unit="Ohm")})
    i = ran(d, tables=[shown([[1, 2, 3]], [1, 2, 3], ["Temperature"])])
    all_hold(("limitation", i.get("limitations") == ["x unit: not shown by HP Tuners (here in Ohm)"]), ("caption", "Temperature" in i["compared"]), ("not open", i.get("notVerified") == []),
             ("for machines", any(p["part"] == "y sites" and p["detail"] == "Temperature" for p in i["comparison"]["parts"])))


def a_caption_is_one_text():
    row, cell = definition(0x060000, "uint16", [3], axes={"x": sites(1, 2, 3)}), definition(0x060000, "uint16", [1])
    got = lambda *y: ran(row, tables=[shown([[1, 2, 3]], [1, 2, 3], list(y))])
    all_hold(("second text", got("", "Extra")["hpTuners"] == g.INCOMPLETE and "2 sites" in got("", "Extra")["compared"]), ("two texts", got("A", "B")["hpTuners"] == g.INCOMPLETE),
             ("over a value", result(cell, tables=[shown([[1]], ["A", "B"], [""])]) == g.INCOMPLETE), ("one text", got("A")["hpTuners"] == g.CONFIRMED and "(A)" in got("A")["compared"]),
             ("only spaces", got(" ")["hpTuners"] == g.CONFIRMED and "caption" not in got(" ")["compared"]))


def tolerances_and_limits_are_inherited():
    """What has to be read together with "agrees" is the same in the compared file and in one that takes the result over."""
    def both(d, table, fix=None, values=None):
        twins = [flash(lambda im, n=n: (two_by_three(im), put(im, 0x060100, "3H", 1, 2, 3), put(im, 0x0C0000, "H", n))) for n in (0, 1)]
        ref = reference(twins[0], table, fix, d["id"])
        ref["tables"].setdefault("1", {"name": "T"})
        ref["files"][twins[0].sha]["values"] = values or {}
        ref["digests"] = {d["id"]: record_for(twins[0], definitions(d), ref, d["id"])}
        return [g.run(f, definitions(d), ref)[0] for f in twins]
    later, rpm, rule = dict(defined_in="Round 5"), lambda *v, **k: dict(sites(*v, unit="rpm"), **k), lambda n, unit: {"tolerance": n, "unit": unit}
    d = six(units="V", axes={"x": rpm(1, 2, 3), "y": rpm(1, 2)}, **later)
    near = [shown([[1, 2, 3], [4, 5, 7]], [1, 2, 5], [1, 4], unit="V", xu="rpm", yu="rpm")]
    ways = {"value_tolerance": rule(1, "V"), "axis_tolerance": {"x": rule(3, "rpm"), "y": rule(2, "rpm")}}
    one = definition(0x060000, "uint16", [], units="V", **later)
    cases = {"all three": (both(d, near, ways), ["values within 1 V", "x sites within 3 rpm", "y sites within 2 rpm"]),
             "a copied axis": (both(dict(d, axes={"x": rpm(1, 2, 3, source="HP Tuners"), "y": rpm(1, 2)}), near, ways), ["values within 1 V", "x sites within 3 rpm", "y sites within 2 rpm", "copied"]),
             "a single value": (both(one, [], {"hpt_value": 1, "hpt_unit": "V", "tolerance": 0.5}, {"t": 1.25}), ["values within 0.5 V"]),
             "a single value that fits exactly": (both(one, [], {"hpt_value": 1, "hpt_unit": "V", "tolerance": 0.5}, {"t": 1}), [])}
    for k, (x, table, fix) in kinds_of_evidence().items():
        cases[k] = both(six(axes={"x": x, "y": sites(1, 2)}, **later), [shown(SIX, **{"x": [1, 2, 3], "y": [1, 2], **table})], fix), [LIMIT_OF[k]]
    for k, unit in (("a ratio", "AFR"),):
        cases[k] = both(six(units=unit, **later), [shown(SIX, [1, 2, 3], [1, 2])]), ["here " + unit]
    same = lambda a, b: a["limitations"] == b["limitations"] and a["notVerified"] == b["notVerified"] and a["comparison"]["parts"] == b["comparison"]["parts"] and a["comparison"]["confirmedAs"] == b["comparison"]["confirmedAs"]
    verified = lambda i: [x["verification"] for x in i["axes"].values()]
    all_hold(*((k, b["comparison"]["evidence"] == "inherited" and all(t in a["compared"] and t in b["compared"] for t in texts)) for k, ((a, b), texts) in cases.items()),
             *((k + ", parts", lambda a=a, b=b: same(a, b) and verified(a) == verified(b)) for k, ((a, b), _) in cases.items()),
             *((k + ", result", (a["hpTuners"] == LIMITED) == (b["hpTuners"] == IDENTICAL_LIMITED) == bool(k in LIMIT_OF or "copied" in k)) for k, ((a, b), _) in cases.items()),
             ("it agrees, and within what", lambda: cases["all three"][0][0]["compared"].startswith("all 6 values and the axes agree; ") and cases["all three"][0][1]["axes"]["x"]["verification"] == "agrees; within 3 rpm"),
             ("no tolerance where none was needed", "within" not in cases["a single value that fits exactly"][0][0]["compared"] + cases["a single value that fits exactly"][0][1]["compared"]))


def a_size_is_a_number():
    f = flash(lambda im: (two_by_three(im), put(im, 0x060100, "4H", 3, 1, 2, 3), put(im, 0x060200, "BBB6b", 3, 2, 1, *range(6)), put(im, 0x060300, "H", 1)))
    got = lambda size, **k: refuses(lambda: g.extract(f, definition(0x060000, "uint16", size, **k)))
    stored = lambda n: got([3], axes={"x": memory(0x060100, "uint16", 3, header_bytes=n)})
    shift = lambda n: refuses(lambda: g.extract(f, definition(0x060200, "int8", [2, 3], header_format="u8_nx_ny_shift", header_shift=n)))
    table = [shown(SIX, [1, 2, 3], [1, 2])]
    all_hold(("true by two", lambda: got([True, 2])), ("two by true", lambda: got([2, True])), ("true", lambda: got([True])), ("a size", lambda: not got([2, 3])), ("a length", refuses(lambda: g.axis(f, dict(GRID, length=True)))),
             *(("header of %s bytes" % n, lambda n=n: stored(n)) for n in (True, False, 1, 4, "2")), ("header of 2 bytes", not stored(2)), ("a shift", not shift(1)), ("a shift that is true", lambda: shift(True)),
             *(("rows at a distance of %s" % n, lambda n=n: refuses(lambda: g.extract(f, definition(0x060300, "uint16", [1, 1], header_format="stacked_u16_len_per_row", row_stride_bytes=n)))) for n in (True, "10")),
             ("shown size", lambda: result(six(), {"display": {"axes": {}, "size": [True, 6]}}, table) == "refused"), *(("rows %s" % n, lambda n=n: result(six(), {"rows": n}, table) == "refused") for n in ([-1], [True], 1)),
             ("the scale of an axis", lambda: refuses(lambda: g.axis(f, memory(0x060102, "uint16", 3, scale="2")))), *(("trace %s" % v, refuses(lambda v=v: g.axis(f, memory(0x060102, "uint16", 3, ghidra_axis_verified=v)))) for v in (1, "yes")))


def a_flag_needs_an_address():
    good = {"cpu_address": "0x060100", "when": {"0": {"name": "N"}}}
    d = lambda rule: definition(0x060000, "uint16", [2, 3], by_flag=rule)
    wrong = {"no address at all": {"when": good["when"]}, "a number as address": dict(good, cpu_address=0x060100), "not hexadecimal": dict(good, cpu_address="NOT_HEX"), "empty": dict(good, cpu_address=""),
             "negative": dict(good, cpu_address="-0x10"), "outside the file": dict(good, cpu_address="0x7FFFFFFF"), "identity area": dict(good, cpu_address="0x010000"), "no cases": {"cpu_address": "0x060100"},
             "cases as a list": dict(good, when=[]), "a case that is no group": dict(good, when={"0": "N"}), "not a group": "0x060100", "an unknown entry": dict(good, cpu_adress="x")}
    with tempfile.TemporaryDirectory() as folder:
        code, said = tool(folder, definitions(d(wrong["not hexadecimal"])))
    all_hold(("a good flag", lambda: g.extract(flash(two_by_three), d(good))["name"] == "N"), *((k, lambda v=v: refuses(lambda: g.extract(flash(two_by_three), d(v)))) for k, v in wrong.items()),
             *(("axis: " + k, lambda v=v: refuses(lambda: g.axis(flash(two_by_three), dict(GRID, by_flag=v)))) for k, v in wrong.items()), ("told plainly", code == 2 and "NOT_HEX" in said and "unexpected" not in said))


def a_plain_unit_in_an_approved_setting():
    """An exception is for the unit it names. Another unit at the same place is judged like in any other setting."""
    i = ran(definition(0x060000, "uint16", [3], id=IAT, axes={"x": sites(1, 2, 3, unit="AFR")}), tables=[shown([[1, 2, 3]], [1, 2, 3], [""])])
    assert i["hpTuners"] == g.CONFIRMED and not i["limitations"] and "here AFR" in i["compared"], i["compared"]


def the_trace_of_an_axis_is_told():
    got = {v: g.axis(flash(two_by_three), memory(0x060000, "uint16", 3, **({} if v == "none" else {"ghidra_axis_verified": v}))).get("trace") for v in (True, False, "none")}
    f = flash(two_by_three)
    with tempfile.TemporaryDirectory() as folder:
        tool(folder, definitions(six(axes={"x": memory(0x060000, "uint16", 3, ghidra_axis_verified=False), "y": sites(1, 2)})), image=f)
        rows = list(csv.DictReader(io.StringIO((pathlib.Path(folder) / "o" / "axes.csv").read_text(encoding="utf-8-sig"))))
    all_hold(("traced", got[True] == "traced in the firmware code"), ("not traced", got[False] == "not traced in the firmware code"), ("nothing known", got["none"] == "no trace recorded"),
             ("CSV", [r.get("trace") for r in rows] == ["not traced in the firmware code", ""]))


def who_may_read(path):
    """The access rights of a file or folder in a form that can be compared: on Windows the access list, elsewhere the mode."""
    if os.name != "nt":
        return path.stat().st_mode & 0o777
    said = subprocess.run(["icacls", str(path)], capture_output=True, check=True).stdout.replace(str(path).encode("mbcs"), b"")
    return sorted(line.strip() for line in said.splitlines()[:-1] if line.strip())


def outputs_are_open_like_any_file():
    """The files are written in a folder of their own and moved. They must get the rights of the target folder and not those of a private temporary one."""
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        if os.name == "nt":                                                              # a right that only the target folder hands down: everyone may read
            subprocess.run(["icacls", str(folder), "/grant", "*S-1-1-0:(OI)(CI)R"], capture_output=True, check=True)
        (folder / "plain").mkdir()
        (folder / "plain" / "file").write_text("x")
        want_folder, want = who_may_read(folder / "plain"), who_may_read(folder / "plain" / "file")
        for turn in ("new", "replaced"):
            assert tool(folder, definitions(six()))[0] == 0
            made = sorted((folder / "o").iterdir())
            assert len(made) == 5 and who_may_read(folder / "o") == want_folder, turn
            closed = [p.name for p in made if who_may_read(p) != want]
            assert not closed, "%s: other rights than an ordinary file: %s" % (turn, ", ".join(closed))


# --- private files ---------------------------------------------------------------

BASELINE_040, BASELINE_050, BASELINE_051 = (LOCAL / n for n in ("extracted-r4", "extracted-r5", "extracted-r6a"))
BASELINE_052 = LOCAL / "extracted-r6ac"                                                  # what these tools wrote for the ten files
REJECTED = (213, 221, 226, 3131, 6974, 7040, 8052, 8053, 20211, 26461)            # the code contradicts the name Round 5 gives; 2480 found elsewhere (group C3)
OTHER_AXES = {"6801", "12063", "12429", "12440", "12587", "12620", "12622", "12624", "12625", "12628", "12662", "12668", "12718", "12741", "12744", "14019",
              "17091", "17093", "26410", "26411", "26412", "26419", "26463", "32950", "32951", "33207", "33906"}

# Every axis that is not the same as in 0.4.0, with the largest change of a site.
AXES_SINCE_040 = {  # HP Tuners rounds or misprints these; since 0.5.0 they come from the firmware
                  ("12361", "x"): 0.5, ("12418", "x"): 4, ("12650", "x"): 4, ("12654", "x"): 4, ("12764", "x"): 4, ("12783", "x"): 4, ("14110", "x"): 18,
                  ("12650", "y"): 0.001, ("12651", "y"): 0.001, ("12706", "y"): 1e-12,
                  ("12546", "x"): 1e-12, ("12547", "x"): 1e-12, ("12548", "x"): 1e-12, ("12549", "x"): 1e-12, ("12583", "x"): 1e-12, ("12675", "x"): 1e-12,
                  ("17081", "x"): 1e-12,
                  # HP Tuners shows other axes than the firmware uses; 0.5.0 holds those of the firmware
                  ("12429", "x"): 116, ("12440", "x"): 6248, ("12440", "y"): 60, ("12587", "x"): 3848, ("12620", "x"): 4, ("12620", "y"): 32, ("12622", "x"): 2400,
                  ("12625", "x"): 4, ("12625", "y"): 20, ("12628", "x"): 32, ("12662", "x"): 128, ("12668", "x"): 2400, ("12718", "x"): 800, ("12741", "x"): 25,
                  ("17093", "x"): 6984, ("26410", "x"): 5360, ("26410", "y"): 5360, ("26411", "x"): 5360, ("26411", "y"): 5360, ("26412", "x"): 5360,
                  ("26412", "y"): 5360, ("26419", "x"): 5360, ("26419", "y"): 5360, ("26463", "x"): 5869, ("26463", "y"): 5869, ("32950", "y"): 2600,
                  ("32951", "y"): 2600, ("6801", "x"): 6, ("12744", "x"): 6600, ("12744", "y"): 7800, ("12063", "y"): 10, ("12624", "x"): 20,
                  # no numbers to compare: 33906 turned from 5 x 9 to 9 x 5 in 0.5.0
                  ("33906", "x"): None, ("33906", "y"): None}
# Everything that is not the same as in 0.5.0, (setting, field) -> what it is now or begins with. First what holds in all ten files.
SINCE_050 = {("airflow_maf_secondary_enable", "hpTuners"): g.ABSENT, ("airflow_maf_secondary_enable", "limit"): "No HP Tuners setting is known for this flag.",
             ("rpm_limit_hysteresis", "hpTuners"): g.ABSENT, ("rpm_limit_hysteresis", "hptId"): "", ("rpm_limit_hysteresis", "hptName"): "",
             ("hpt_2946_intercooler_pump_ert_min", "unit"): "s",
             ("hpt_12070_rpm_limit_torque_vs_rpm_delta_vs_gear", "firmware"): "medium-high",
             ("hpt_12073_rpm_limit_torque_vs_rpm_vs_gear", "firmware"): "medium-high",
             ("hpt_12683_cranking_spark", "firmware"): "medium-high",
             ("hpt_2201_cot_min_enrichment", "firmware"): "medium-high",
             ("hpt_2297_cfco_enable_vss", "firmware"): "medium-high",
             ("hpt_5310_c_a_g_s_min_coolant_temp", "firmware"): "medium-high"}
# What changes only in the seven files HP Tuners was read for. "suppliedResult" is about the definitions of Rounds 1 and 2 before their correction.
NO_UNIT = "not compared: "
SINCE_050_CAPTURED = {("rpm_limit_fuel_cut_hysteresis", "compared"): "HP Tuners shows 550 rpm",
                      ("rpm_limit_fuel_cut_by_gear", "suppliedResult"): "does not fit the file: x axis with 11 sites, size [13]",
                      ("airflow_vve_coeff0_primary", "suppliedResult"): NO_UNIT,
                      ("driver_demand_torque_mode_a", "suppliedResult"): NO_UNIT, ("driver_demand_torque_mode_b", "suppliedResult"): NO_UNIT,
                      ("driver_demand_torque_mode_c", "suppliedResult"): NO_UNIT, ("driver_demand_torque_mode_d", "suppliedResult"): NO_UNIT,
                      ("injector_di_flow_offset_railp_mode0", "suppliedResult"): NO_UNIT, ("injector_di_flow_offset_railp_mode1", "suppliedResult"): NO_UNIT,
                      ("injector_di_flow_offset_railp_mode2", "suppliedResult"): NO_UNIT, ("injector_di_soi_primary", "suppliedResult"): NO_UNIT,
                      ("knock_burst_delta_airmass_thresh", "suppliedResult"): NO_UNIT, ("knock_sensor_global_gain_vs_rpm", "suppliedResult"): NO_UNIT,
                      ("spark_min_or_torque_v8", "suppliedResult"): NO_UNIT, ("spark_modifier_blend_a", "suppliedResult"): NO_UNIT,
                      ("spark_modifier_blend_b", "suppliedResult"): NO_UNIT}
# What 0.5.2 and 0.5.3 say in addition, the text they word anew, and the 19 label and inferred axes that no longer claim the firmware as their origin.
ADDED = {"scale", "offset", "comparison", "limitations", "notVerified", "verification", "trace"}
GEAR_SETTINGS = {"torque_driveline_gear_limit", "rpm_limit_fuel_cut_by_gear"}
NOW_LIMITED = {(a, LIMITED) for a in (g.CONFIRMED, g.CORRECTED, g.SHARED)} | {(g.IDENTICAL, IDENTICAL_LIMITED)}


def finding(text):
    """What a comparison found, without what has to be read together with it."""
    return text.split("; ")[0].split(" agree")[0].split(" values")[0]


def since_051(was, i):
    """Changes since 0.5.1 by rule: what may change, and into what. Returns the fields left, which have to be none."""
    diff = {k: v for k, v in changed(was, i).items() if k.split(".")[-1] not in ADDED}
    for k, (a, b) in list(diff.items()):
        if k == "hpTuners":
            fine = (a, b) in NOW_LIMITED and i["limitations"]
        elif k == "compared":
            fine = finding(a) == finding(b) or a.startswith("the definition agrees") and b == g.ELSEWHERE["weak" if i["hpTuners"] == g.UNPROVEN else "firmware"]
        elif k == "axes.x.values" and i["id"] in GEAR_SETTINGS:
            fine = a[:11] == b[:11] and (a[11:], b[11:]) == (["??", "??"], ["unnamed slot 11", "unnamed slot 12"])
        else:
            fine = k.endswith(".source") and (a, b) == ("firmware", "not stated") and i["axes"][k[5]]["basis"] in (g.FIXED, g.EVEN)
        if fine:
            del diff[k]
    return diff


def saved(folder, version, count):
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*/extraction.json"))]
    assert len(runs) == 10 and all(r["snapshot"]["toolVersion"] == version and len(r["calibrations"]) == count for r in runs)
    return {r["snapshot"]["sourceSha256"]: r["calibrations"] for r in runs}


BASELINE_054 = LOCAL / "extracted-r6ag"                                                 # what the accepted 0.5.4 wrote for the ten files
GROUP_B_NEW = 1069 - 1065 + 7                                                            # work group B adds eleven settings and takes seven out
BASELINE_061 = LOCAL / "extracted-r6c"                                                  # what the accepted 0.6.1 (commit e7cf91e) wrote for the ten files
GROUP_C_FIELDS = {"displayConversion"}                                                  # the field 0.7.0 adds to every setting (D-C4, 05 R6)
GROUP_C = {               # setting -> what group C1 changes in it, against the outputs of 0.6.1 (GM-E92-Group-C1-Implementation-Review 02, SC-3)
    "hpt_6970_base_fuel_pump_duty_cycle": {"axes.y.trace", "axes.y.verification", "compared", "comparison", "firmwareEvidence", "hpTuners", "limitations"},
    "hpt_6975_max_desired_pressure": {"axes.x.trace", "axes.x.verification", "compared", "comparison", "firmwareEvidence", "hpTuners", "limitations"},
    "hpt_17062_fuel_pump_leading_edge_angle": {"axes.y.trace", "axes.y.verification", "compared", "comparison", "firmwareEvidence", "hpTuners", "limitations"},
    "hpt_33491_turbo_overspeed_max_pressure_ratio": {"axes.x.trace", "axes.x.verification", "compared", "comparison", "firmwareEvidence", "hpTuners", "limitations"},
    "hpt_33740_idle_external_load": {"axes.x.trace", "axes.x.verification", "compared", "comparison", "firmwareEvidence", "hpTuners", "limitations"},
    "hpt_12361_cranking_ve_baro_mult": {"axes.y.trace", "axes.y.verification", "compared", "comparison", "firmwareEvidence", "hpTuners", "limitations"},
    "hpt_12541_open_loop_ivt_gain_clo_alcohol": {"axes.x.trace", "axes.x.verification", "compared", "comparison", "firmwareEvidence", "hpTuners", "limitations"},
    "hpt_19532_pedal_progression_neutral_state": {"axes.x.source", "axes.x.trace", "axes.x.verification", "axes.y.trace", "axes.y.verification", "compared",
                                                  "comparison", "firmwareEvidence", "limitations"},          # still limited (SCALED, D-B1): no new result
    "hpt_190_forced_induction_actuator_type_turbo_a2": {"limit"}, "hpt_191_forced_induction_actuator_type_turbo_b": {"limit"},     # D-C3, 04 §4.3
    "hpt_5016_driven_tire_pulses_per_rev": {"limit"}, "hpt_5017_non_driven_tire_pulses_per_rev": {"limit"},
    "hpt_2242_idle_predicted_prop_deadband": "(removed)", "hpt_2245_idle_integral_deadband": "(removed)",                       # D-C1
    "hpt_2140_rollback_idle_disable_vss": "(new)", "hpt_2141_rollback_idle_enable_vss": "(new)", "hpt_2139_rollback_idle_rpm": "(new)",   # D-C2 for 2139
    "hpt_2437_dod_enable_ect_hyst": "(new)"}                                                                                   # D-C4


BASELINE_070 = LOCAL / "extracted-r7"                                                   # what the accepted 0.7.0 (commit 93eafc2) wrote for the ten files
GROUP_C2 = {              # setting -> what group C2 changes in it, against the outputs of 0.7.0 (GM-E92-Group-C2-Consolidated-Research 03)
    "hpt_2242_idle_predicted_prop_deadband": "(new)", "hpt_2245_idle_integral_deadband": "(new)",                                 # §1.1
    "hpt_438_front_wheel_drive": {"address", "dataAddress", "fileOffset", "evidenceKind", "firmwareEvidence", "compared", "hpTuners", "identifiedBy",
                                  "limit"},                                                                                      # §1.2
    "hpt_8143_diagnostic_minimum_voltage_low": "(removed)",                                                                    # §1.3, D-1
    "hpt_5016_driven_tire_pulses_per_rev": {"evidenceKind", "firmwareEvidence", "compared", "hpTuners", "identifiedBy", "limit"},  # §1.4
    "hpt_5017_non_driven_tire_pulses_per_rev": {"evidenceKind", "firmwareEvidence", "compared", "hpTuners", "identifiedBy", "limit"},
    "hpt_8149_diagnostic_boost_voltage_max_time": {"firmware", "firmwareEvidence", "compared", "hpTuners", "identifiedBy", "limit"},
    "hpt_2456_dod_fuel_cut_delay": {"evidenceKind", "firmwareEvidence", "compared", "hpTuners", "identifiedBy", "limit"},       # D-2
    "hpt_191_forced_induction_actuator_type_turbo_b": {"firmwareEvidence"},                                                    # §1.5
    "vehicle_speed_limiter_reverse": {"firmwareEvidence", "limit"}, "hpt_9653_decel_hazard_predicted_axle_torque": {"firmwareEvidence", "limit"},
    "hpt_8056_desired_ect_mech": {"firmwareEvidence", "limit"},
    "hpt_189_forced_induction_actuator_type_turbo_a1": {"firmwareEvidence", "storedType"},                                     # §1.6, D-3
    "hpt_190_forced_induction_actuator_type_turbo_a2": {"firmwareEvidence", "storedType"},
    "hpt_19532_pedal_progression_neutral_state": {"unit", "firmwareEvidence", "identifiedBy", "limit", "compared", "comparison", "limitations",
                                                  "scaling"}}                                                                  # §1.7; scaling: F-1 (0.8.1)


BASELINE_081 = LOCAL / "extracted-r8b"                                                  # what the accepted 0.8.1 (commit 91fa833) wrote for the ten files
DRIVER_DEMAND = {"driver_demand_torque_mode_" + c: h for c, h in zip("abcd", ("33050", "33051", "33052", "33053"))}
N2480, N2481 = "hpt_2480_dod_vss_hysteresis", "hpt_2481_dod_minimum_vss"
COMPANION = "fw_dod_enable_companion_seg5"
GROUP_C3 = {              # setting -> what group C3 changes in it, against the outputs of 0.8.1 (GM-E92-Group-C3-Research 05)
    **{k: {"scaling", "firmwareEvidence", "correction", "limit", "suppliedResult", "unit", "compared", "comparison", "limitations"} for k in DRIVER_DEMAND},   # RF-1
    "hpt_246_dod_enable": {"limit"}, COMPANION: {"name", "firmwareEvidence", "limit"},                                          # C3-01, texts only; the name: 0.9.1
    N2480: "(new)", N2481: "(new)"}                                                                                            # C3-02


class Private:
    def __init__(self, defs=None, ref=None):
        read = lambda name: json.loads((LOCAL / name).read_text(encoding="utf-8"))
        self.defs, self.ref = defs or read("definitions-r9b.json"), ref or read("hpt-reference-r9.json")       # 0.9.1; the reference is that of group C3 (0.9.0)
        self.flashes = [g.Flash(pathlib.Path(p).read_bytes()) for p in sorted(glob.glob(str(LOCAL / "source" / "bin" / "*.bin")))]
        self.defined = {d["id"]: d for d in self.defs["parameters"] + self.ref["extra"]}
        self.items = {f.sha: {i["id"]: i for i in g.run(f, self.defs, self.ref)} for f in self.flashes}
        self.was081 = {sha: {i["id"]: i for i in was} for sha, was in saved(BASELINE_081, "0.8.1", 1072).items()}
        self.as081 = as_081(self)
        self.as070 = as_070(self)
        self.as061 = as_061(self)
        r7, r8 = (read("definitions-r7.json"), read("hpt-reference-r7.json")), (read("definitions-r8b.json"), read("hpt-reference-r8b.json"))
        view = lambda r, items: types.SimpleNamespace(defs=r[0], ref=r[1], defined={d["id"]: d for d in r[0]["parameters"] + r[1]["extra"]}, flashes=self.flashes,
                                                      items=items, as070=self.as070, as061=self.as061)
        self.v070, self.v081 = view(r7, self.as070), view(r8, self.as081)
        self.chain = Chain(self)


def as_081(p):
    """The settings as the accepted 0.8.1 gave them, for the tests of earlier baselines: what group C3 changes is taken from the outputs of 0.8.1, and
    everything else from this run. That the rest of this run is 0.8.1 field by field is held by baseline_081_is_kept."""
    return {sha: {k: (i if k in GROUP_C3 else p.items[sha][k]) for k, i in was.items()} for sha, was in p.was081.items()}


def as_070(p):
    """The settings as the accepted 0.7.0 gave them, for the tests of earlier baselines: what group C2 changes is taken from the outputs of 0.7.0, and
    everything else from this run. That the rest of this run is 0.7.0 field by field is held by baseline_070_is_kept."""
    return {sha: {i["id"]: (i if i["id"] in GROUP_C2 else p.as081[sha][i["id"]]) for i in was} for sha, was in saved(BASELINE_070, "0.7.0", 1071).items()}


def as_061(p):
    """The settings as the accepted 0.6.1 gave them, for the tests of earlier baselines: what group C1 changes is taken from the outputs of 0.6.1, and
    everything else from this run, without the field 0.7.0 adds. That the rest of this run is 0.6.1 field by field is held by baseline_061_is_kept."""
    return {sha: {i["id"]: (i if i["id"] in GROUP_C else {k: v for k, v in p.as070[sha][i["id"]].items() if k not in GROUP_C_FIELDS}) for i in was}
            for sha, was in saved(BASELINE_061, "0.6.1", 1069).items()}


class Chain:
    """The settings as the accepted 0.5.4 gave them, for the tests of earlier baselines: what work group B changes is taken from the outputs of 0.5.4,
    and everything else from this run. That the rest of this run is 0.5.4 field by field is held by baseline_054_is_kept."""
    def __init__(self, p):
        old = saved(BASELINE_054, "0.5.4", 1065)
        self.ref, self.flashes = p.ref, p.flashes
        self.items = {sha: {i["id"]: (i if i["id"] in GROUP_B else {k: v for k, v in p.as061[sha][i["id"]].items() if k not in GROUP_B_FIELDS}) for i in was}
                      for sha, was in old.items()}


def all_files_extract(p):
    assert len(p.flashes) == 10 and {len(i) for i in p.items.values()} == {1074}                   # group C3: 1,072 + 2; group C2: 1,071 + 2 added - 1 removed; group C1: 1,069 + 4 - 2; group B: 1,065 + 11 - 7


def captures_agree(p):
    assert len(p.ref["files"]) == 7
    for sha in p.ref["files"]:
        count = collections.Counter(i["hpTuners"] for i in p.items[sha].values())
        assert not [k for k, i in p.items[sha].items() if i["hpTuners"] in (g.DIFFERS, g.INCOMPLETE, g.NOT_COMPARED)]
        assert (count[g.CONFIRMED] + count[g.CORRECTED], count[g.SHARED], count[g.LIMITED], count[g.BY_CODE], count[g.AGREES], count[g.ABSENT]) == (248, 216, 138, 425, 15, 32)   # group C3: 2480, 2481
        # group C2 (0.7.0: 421, 16): 2242 and 2245 added, 438, 5016, 5017 and 2456 raised (D-2), 8149 lowered, 8143 withdrawn (D-1)
        # group C1 (0.6.1: 241, 216, 145, 419): seven axes traced, so seven settings lose their only limitation; 2139, 2140, 2141, 2437 added, 2242, 2245 removed
        # group B (0.5.4: 244, 216, 142, 372, 59, 32): 33471, 33482 and 17567 confirmed with limitations (D-B3); 36 names raised and 11 found by the firmware code;
        # 7 names given up (D-B2)
        before = collections.Counter(i["comparison"]["confirmedAs"] for i in p.items[sha].values())     # what they were before the limitations
        assert (before[g.CONFIRMED] + before[g.CORRECTED], before[g.SHARED], before[""]) == (377, 225, 472)  # group C3: 470 + 2; group C2: 469 + 2 - 1; group C1: 467 + 4 - 2; 0.5.4: 463


def uncaptured_files_claim_no_proof(p):
    weak = {k for k, f in p.ref["parameters"].items() if f.get("identity") in ("weak", "firmware")}
    for sha in p.items.keys() - p.ref["files"].keys():
        items = p.items[sha].values()
        assert {i["id"] for i in items if i["hpTuners"] in (g.UNPROVEN, g.BY_CODE_UNREAD)} == weak
        assert sum(i["hpTuners"] == g.IDENTICAL_LIMITED for i in items) == 138 and not any(i["hpTuners"] == g.NOT_COMPARED for i in items)   # group C1; 0.6.1: 145
        assert all(i["comparison"]["evidence"] == ("inherited" if i["hpTuners"] in (g.IDENTICAL, g.IDENTICAL_LIMITED) else "none") for i in items)
        claims = [i["id"] for i in items if i["hpTuners"] in AGREEMENT - {g.IDENTICAL} | {g.DIFFERS}]
        assert not claims, "a comparison result without a comparison: " + ", ".join(claims)


def confidence_identity_and_result_stay_apart(p):
    """Firmware confidence is about address, type and scaling, support is what the name rests on, and identity says which result agreement gives."""
    by_result = {None: (g.CONFIRMED, g.CORRECTED, g.LIMITED), "shared": (g.SHARED, g.LIMITED), "weak": (g.AGREES,), "firmware": (g.BY_CODE,)}
    for sha, items in p.items.items():
        for k, i in items.items():
            fix = p.ref["parameters"][k]
            assert i["identifiedBy"] == fix["support"] and (fix.get("identity") == "firmware") == (fix["support"] == "firmware code"), k
            assert i["firmware"] != "high" or fix["support"] not in ("values only", "place in the file and values"), "%s: high without firmware evidence" % k
            assert i["firmware"] in ("low", "medium") or fix.get("identity") != "weak", "%s: not proven, at most medium" % k
            if sha in p.ref["files"]:
                assert i["hpTuners"] in (by_result[fix.get("identity")] if i["hptId"] else (g.ABSENT,)), k


def trouble_codes_agree(p):
    for sha, seen in p.ref["files"].items():
        item = p.items[sha]["diag_master_dtc_list_complete"]
        assert {c["code"]: [c["serviceEngineSoon"], c["mode"]] for c in item["codes"]} == seen["codes"] and len(seen["codes"]) == 1133


def coverage_is_complete(p):
    rows = p.ref["coverage"]
    assert len(rows) == 1143 and sum(not r["extractedAs"] for r in rows) == 93                  # group C3: 95 - 2; group C2: 96 - 2 added + 1 withdrawn; group C1: 98 - 4 + 2; group B: 102 - 11 + 7
    assert sum(r["state"].startswith("HP Tuners operating system patch") for r in rows) == 3
    assert {r["id"] for r in rows if r["state"] == "the code contradicts the Round 5 place"} == set(REJECTED)
    listed = {str(r["id"]) for r in rows if r["extractedAs"]}
    for items in p.items.values():                                                       # what HP Tuners does not have is kept out of its coverage
        only = [i for i in items.values() if not i["hptId"]]
        assert len(only) == 32 and not {i["id"] for i in only} & {k for r in rows for k in r["extractedAs"].split(", ")}
        assert {h for i in items.values() for h in i["hptId"].split(", ") if h} == listed
    assert sum(r["tuned"] == "yes" for r in rows) == 85 and all(r["extractedAs"] for r in rows if r["tuned"] == "yes")


def coverage_states_are_the_results(p):
    """The state in the compared files is what the seven comparisons gave, and the accounting of the 1,143 IDs stays: 610 confirmed, 151 of them with limitations."""
    count = collections.Counter(r["state"] for r in p.ref["coverage"])
    assert (count[g.CONFIRMED], count[g.SHARED], count[g.LIMITED], count[g.BY_CODE], count[g.AGREES]) == (247, 216, 147, 425, 15) and 247 + 216 + 147 == 610   # group C3 (0.8.1: 13); group C2 (0.7.0: 421, 16); group C1 (0.6.1: 240, 216, 154, 419); 0.5.4: 243, 216, 151, 372, 59
    for sha in p.ref["files"]:
        for r in p.ref["coverage"]:
            for k in filter(None, r["extractedAs"].split(", ")):
                assert r["state"] == {g.CORRECTED: g.CONFIRMED}.get(p.items[sha][k]["hpTuners"], p.items[sha][k]["hpTuners"]), r["id"]


def confirmations_are_counted_apart(p):
    for sha, items in p.items.items():
        got = g.summary(list(items.values()), sha in p.ref["files"])
        assert got["settings"] == {"unconditional": 464, "withLimitations": 138, "confirmedInAll": 602}, got           # group C1 (06 §1 run C); 0.6.1: 457, 145; 0.5.4: 460, 142
        assert got["hpTunersIds"] == {"unconditional": 463, "withLimitations": 147, "confirmedInAll": 610}, got        # 0.6.1: 456, 154; 0.5.4: 459, 151


def policy_of(p, k):
    """The limitations a setting must have, worked out from the definition, the reference and what HP Tuners showed, and not from what the tool says of it."""
    fix, seen = p.ref["parameters"][k], [f["tables"] for f in p.ref["files"].values()]
    axes, want = dict(p.defined[k].get("axes") or {}), {(part, "not shown") for part in {
        VVE: ["z sites"], KNOCK: ["z sites", "values unit"], IAT: ["x unit"], "fuel_pe_ramp_out_rate": ["values unit"], "hpt_14100_iat_sensor_curve": ["x unit"],
        **{"driver_demand_torque_mode_" + c: ["values unit", "x unit"] for c in "abcd"}}.get(k, [])}
    axes.update({r: a for r, a in (fix.get("axes") or {}).items() if a})
    for r, a in axes.items():
        stored, origin = a["kind"] in ("memory", "dtc_code_table_u16"), a.get("source")
        if (r + " sites", "not shown") in want:
            continue
        if r in fix.get("display", {}).get("axes", {}):
            want.add((r + " sites", "another axis"))
        elif origin in ("HP Tuners", "found by its values"):
            want.add((r + " sites", "not traced" if stored else "copied"))
        elif not stored and a.get("basis") != "generated by firmware code" and origin != "firmware":
            want.add((r + " sites", "unstated"))
        elif stored and a.get("ghidra_axis_verified") is False:                      # read from the file; its use is marked as untraced
            want.add((r + " sites", "untraced"))
        shown = [g.parse(t[h]["text"]) for t in seen for h in g.hpt_ids(fix) if h in t and "text" in t[h]]
        if isinstance(a.get("labels", [0])[0], str) and any("??" in t[side] and len(t[side]) == len(a["labels"]) for t in shown for side in "xy"):
            want.add((r + " sites", "not all sites"))
    if k in OWNER_SCALES:                                                             # D-B1, D-B3: HP Tuners shows the values with another scale
        want.add(("values", "HP Tuners' scale"))
    return want


OWNER_SCALES = {"hpt_33471_supercharger_knock_max_airmass", "hpt_33482_turbocharger_knock_max_airmass", "hpt_17567_minimum_desired_fuel_pressure",
                "hpt_19532_pedal_progression_neutral_state", "hpt_12580_multi_pulse_spark_extra_pulses"}


def every_setting_has_the_class_the_policy_gives(p):
    """All 602 confirmed settings, in the seven files that were compared and in the three that inherit, against a second way of working it out."""
    kinds = ("not shown", "another axis", "not traced", "untraced", "copied", "unstated", "not all sites", "HP Tuners' scale")
    for sha, items in p.items.items():
        sure = [i for i in items.values() if i["comparison"]["confirmedAs"]]
        assert len(sure) == 602 and all(not i["notVerified"] for i in sure) and not any(i["limitations"] for i in items.values() if not i["comparison"]["confirmedAs"])
        for i in sure:
            said = {(x.split(":")[0], kind) for x in i["limitations"] for kind in kinds if kind in x.split(" (")[0]}
            want = policy_of(p, i["id"])
            assert said == want and len(i["limitations"]) == len(want), "%s: %s, expected %s" % (i["id"], sorted(said), sorted(want))
            assert i["hpTuners"] in ((LIMITED, IDENTICAL_LIMITED) if want else (g.CONFIRMED, g.CORRECTED, g.SHARED, g.IDENTICAL)), i["id"]
            assert i["comparison"]["evidence"] == ("direct" if sha in p.ref["files"] else "inherited"), i["id"]
            assert all(x in i["compared"] for x in i["limitations"]), i["id"]


def the_groups_behind_the_limits(p):
    """How many confirmed settings have each kind of part."""
    for items in p.items.values():
        told = {k: i["comparison"]["parts"] for k, i in items.items() if i["comparison"]["confirmedAs"]}
        having = lambda *r: {k for k, parts in told.items() if any(x["result"] in r for x in parts)}
        count = {r: len(having(r)) for r in (g.COPIED, g.UNNAMED, g.DISPLAY, g.UNSHOWN, g.UNSTATED, g.LOCATED, g.UNTRACED, g.CAPTION, g.PLAIN_UNIT, g.SCALED)}
        assert list(count.values()) == [68, 9, 15, 9, 4, 43, 0, 119, 14, 4], count            # group C1 (0.6.1: 44 located, 8 untraced): 19532 x from the code, eight axes traced
        assert len(having(*g.QUALIFIES)) == 138                                           # group C1; 0.6.1: 145
        found = [a["trace"] for k in told for a in items[k]["axes"].values() if "trace" in a and a["source"] != "firmware"]
        assert len(found) == 49 and set(found) == {"no trace recorded"}                  # none of the places found through HP Tuners has a trace; 0.6.1: 50


def inherited_text_keeps_tolerances_and_limits(p):
    """The three files HP Tuners was not read for, against the compared file each result comes from."""
    by_name = {f["calibration"]: p.items[sha] for sha, f in p.ref["files"].items()}
    files = [items for sha, items in p.items.items() if sha not in p.ref["files"]]
    assert len(files) == 3
    for items in files:
        close = set()
        for k, i in items.items():
            if i["comparison"]["confirmedAs"]:
                there = by_name[i["comparison"]["calibration"]][k]
                assert i["comparison"]["parts"] == there["comparison"]["parts"] and i["limitations"] == there["limitations"], k
                for x in there["comparison"]["parts"]:
                    if x["result"] == g.TOLERANCE:
                        close.add(k)
                        assert "; %s within %s" % (x["part"], x["detail"]) in i["compared"] and "; %s within %s" % (x["part"], x["detail"]) in there["compared"], k
        assert len(close) == 37, len(close)


def inferred_axes_are_marked(p):
    items = next(iter(p.items.values())).values()
    count = collections.Counter(a["basis"] for i in items for a in i["axes"].values())
    assert count["generated by firmware code"] == 186 and count[g.EVEN] == 6 and count["index, inferred"] == 0
    # group B (0.5.4: 173, 7, 14): 18 axis rows from the code, + 12448 (2) + 33380 (1) + 12447 x (1), - 12440, 12587, 12662, 12741 (5); 18047 to 18049 are fixed labels


def axes_of_the_firmware(p):
    """The settings where HP Tuners shows other axes than the code uses, with the sites the code uses."""
    for items in p.items.values():
        by = {i["hptId"]: i["axes"] for i in items.values()}
        assert {h for h, axes in by.items() if any("hpTunersAxis" in a for a in axes.values())} == OTHER_AXES - set(GIVEN_UP)       # group B: 22
        ends = lambda h, r: (by[h][r]["values"][0], by[h][r]["values"][-1])
        assert ends("12620", "y") == ends("12625", "y") == ends("12628", "x") == ends("12624", "x") == (-40, 152)
        assert by["32950"]["y"]["values"] == by["32951"]["y"]["values"] and by["32950"]["y"]["values"][:3] == [0, 600, 800] and ends("32950", "y") == (0, 6000)
        assert ends("26410", "x") == (-7, 140) and ends("26410", "y") == (1000, 5500)        # HP Tuners has these two the other way round
        assert by["12652"]["x"]["values"] == [512 * n for n in range(17)]                    # HP Tuners shows 7170 and 7684
        assert all(len(set(row)) == 1 for row in items["hpt_33906_injector_soi_ect_offset_mult"]["values"][0])


def firmware_scales_are_kept(p):
    for items in p.items.values():
        by = {i["hptId"]: i for i in items.values()}
        for h in ("12360", "33493"):                                                         # 1/32768 in the code, 1/32767 in HP Tuners
            assert [[len(r) for r in z] for z in by[h]["stored"]] == [[len(r) for r in z] for z in by[h]["values"]] and len(by[h]["values"]) == 1
            for stored, shown in zip(by[h]["stored"][0], by[h]["values"][0]):
                assert all(abs(b - a * 100 / 32768) < 1e-5 for a, b in zip(stored, shown))
        assert max(v for r in by["12360"]["values"][0] for v in r) == 100


def values_are_plausible(p):
    """Integers read as floating point give numbers far too small; that is how three wrong tables of 0.3 were found."""
    for items in p.items.values():
        for i in items.values():
            if i["storedType"] == "float32" and i["id"] != "hpt_20090_trans_gear_ratios":       # its unused gears hold such a value
                assert all(not v or 1e-12 < abs(v) < 1e12 for layer in i["stored"] for row in layer for v in row), i["id"]


def baseline_040_is_kept(p):
    """The 904 settings of tool 0.4.0 in all ten files: stored data, values, sizes, units, trouble codes and axes. Every exception is named."""
    p = p.chain                                                                         # the 0.5.4 chain
    flat = lambda v: [x for layer in v for row in layer for x in row]
    allowed = {"hpt_2946_intercooler_pump_ert_min": {"unit"},                                # missing until 0.5.1
               "hpt_33493_turbo_max_ve": {"values"},                                         # its scale is corrected to the one in the code
               "hpt_33906_injector_soi_ect_offset_mult": {"size", "stored", "values"}}       # 5 x 9 read as 9 x 5, the cells in the same order
    for sha, before in saved(BASELINE_040, "0.4.0", 904).items():
        now, moved = p.items[sha], {}
        for was in before:
            if was["id"] == "fw_dod_torque_margin_nm":                                       # now known as HP Tuners 2851
                i = next(i for i in now.values() if i["hptId"] == "2851")
            else:
                i = now[was["id"]]
            diff = changed(was, i)
            assert diff.keys() & {"stored", "values", "size", "dataAddress", "unit", "codes"} <= allowed.get(was["id"], set()), "%s: %s" % (was["id"], sorted(diff))
            assert was["axes"].keys() == i["axes"].keys(), was["id"]
            if "size" in allowed.get(was["id"], ()):
                assert (was["size"], i["size"]) == ("5 x 9", "9 x 5") and all(flat(was[k]) == flat(i[k]) for k in ("stored", "values"))
            moved.update({(i["hptId"], k[5]): v for k, v in diff.items() if k in ("axes.x.values", "axes.y.values", "axes.z.values")})
        assert moved.keys() == AXES_SINCE_040.keys(), sorted(moved.keys() ^ AXES_SINCE_040.keys())
        for key, (a, b) in moved.items():
            if AXES_SINCE_040[key] is not None:
                assert len(a) == len(b) and max(abs(x - y) for x, y in zip(a, b)) <= AXES_SINCE_040[key], key


def baseline_050_is_kept(p):
    """Every field of all 1,065 settings of tool 0.5.0 in all ten files. Each change has to be listed above, and each listed change has to be there."""
    p = p.chain                                                                         # the 0.5.4 chain
    before_051 = saved(BASELINE_051, "0.5.1", 1065)
    for sha, before in saved(BASELINE_050, "0.5.0", 1065).items():
        assert [i["id"] for i in before] == list(p.items[sha])
        later = {(i["id"], k) for i in before_051[sha] for k in changed(i, p.items[sha][i["id"]])}                # held by the next test
        diff = {(was["id"], k): v[1] for was in before for k, v in changed(was, p.items[sha][was["id"]]).items()}
        listed = {**SINCE_050, **(SINCE_050_CAPTURED if sha in p.ref["files"] else {})}
        assert {k for k in diff.keys() - listed.keys() if k not in later} == set() == listed.keys() - diff.keys(), sorted(listed.keys() - diff.keys())
        for key in listed:
            assert diff[key] == listed[key] or listed[key] and isinstance(diff[key], str) and diff[key].startswith(listed[key]), key


def baseline_051_is_kept(p):
    """Every field of the reviewed candidate 0.5.1 in all ten files."""
    p = p.chain                                                                         # the 0.5.4 chain
    anew = collections.Counter()                                                         # comparison texts that are worded anew, in compared files and in the others
    for sha, before in saved(BASELINE_051, "0.5.1", 1065).items():
        assert [i["id"] for i in before] == list(p.items[sha])
        count = collections.Counter()
        for was in before:
            i = p.items[sha][was["id"]]
            count.update(k if k in ("hpTuners", "compared") else k[7:] for k in changed(was, i) if k.split(".")[-1] not in ADDED)
            assert not since_051(was, i), "%s: %s" % (was["id"], sorted(since_051(was, i)))
        anew[sha in p.ref["files"]] += count.pop("compared")
        assert count == {"hpTuners": 142, "source": 19, "values": 2}, count
    assert anew == {True: 3049, False: 2040}, anew


def baseline_052_is_kept(p):
    """Every field of the reviewed candidate 0.5.2 in all ten files. Only results, their wording and what is listed as limitation may change."""
    p = p.chain                                                                         # the 0.5.4 chain
    for sha, before in saved(BASELINE_052, "0.5.2", 1065).items():
        assert [i["id"] for i in before] == list(p.items[sha])
        for was in before:
            i = p.items[sha][was["id"]]
            diff = {k: v for k, v in changed(was, i).items() if not k.startswith(("comparison", "limitations", "notVerified")) and k.split(".")[-1] not in ("trace", "verification")}
            assert set(diff) <= {"hpTuners", "compared"}, "%s: %s" % (was["id"], sorted(diff))
            assert diff.get("hpTuners", (g.CONFIRMED, LIMITED)) in NOW_LIMITED and finding(was["compared"]) == finding(i["compared"]), was["id"]
            named = {x.split(":")[0] for x in was["limitations"] + [x for x in was["notVerified"] if g.CAPTION not in x]}
            assert named <= {x.split(":")[0] for x in i["limitations"] + i["notVerified"]}, "%s: a part that was named is not any more" % was["id"]


# --- the owner's decision on axes whose use is marked as untraced (0.5.4) ---

UNTRACED_AXES = {"hpt_6970_base_fuel_pump_duty_cycle": "y", "hpt_6975_max_desired_pressure": "x", "hpt_12361_cranking_ve_baro_mult": "y",
                 "hpt_12541_open_loop_ivt_gain_clo_alcohol": "x", "hpt_17062_fuel_pump_leading_edge_angle": "y", "hpt_19532_pedal_progression_neutral_state": "y",
                 "hpt_33491_turbo_overspeed_max_pressure_ratio": "x", "hpt_33740_idle_external_load": "x"}


def an_untraced_axis_is_limited():
    """Sites read from the file whose use the definitions mark as untraced: the origin stays "firmware", the limitation is named, and nothing else changes."""
    axis = lambda **more: memory(0x060100, "uint16", 3, **more)
    plain, marked, traced = with_axis(axis()), with_axis(axis(ghidra_axis_verified=False)), with_axis(axis(ghidra_axis_verified=True))
    timed = [with_axis(axis(units="s", **more), {"xu": "s"}) for more in ({}, {"ghidra_axis_verified": False})]     # an axis with a unit HP Tuners shows
    two = ran(six(axes={"x": axis(ghidra_axis_verified=False), "y": memory(0x060200, "uint16", 2, ghidra_axis_verified=False)}), None, [shown(SIX, [1, 2, 3], [1, 2])],
              fill=lambda im: (two_by_three(im), put(im, 0x060100, "3H", 1, 2, 3), put(im, 0x060200, "2H", 1, 2)))
    there = with_axis(axis(source="HP Tuners", ghidra_axis_verified=False))
    kept = g.QUALIFIES
    try:
        g.QUALIFIES = tuple(k for k in kept if k != g.UNTRACED)
        closed = with_axis(axis(ghidra_axis_verified=False))
    finally:
        g.QUALIFIES = kept
    keys = ("values", "stored", "size", "address", "unit", "firmware", "identifiedBy")
    all_hold(("limited", marked["hpTuners"] == LIMITED and marked["limitations"] == ["x sites: %s (firmware, 0x060100)" % g.UNTRACED]),
             ("named in the text", marked["limitations"][0] in marked["compared"] and not marked["notVerified"]),
             ("the axis still agrees", marked["compared"] == plain["compared"] + "; not verified: " + marked["limitations"][0]),
             ("only the sites are limited", [x for x in timed[1]["comparison"]["parts"] if x["result"] != g.UNTRACED] == [x for x in timed[0]["comparison"]["parts"] if x["part"] != "x sites"]
              and any(x["part"] == "x unit" and x["result"] == g.SAME for x in timed[1]["comparison"]["parts"])),
             ("origin stays firmware", marked["axes"]["x"]["source"] == "firmware" and marked["axes"]["x"]["trace"] == g.TRACE[False]),
             ("verification of the axis", marked["axes"]["x"].get("verification") == g.UNTRACED),
             ("what it was before", marked["comparison"]["confirmedAs"] == g.CONFIRMED),
             ("values and places unchanged", all(marked[k] == plain[k] for k in keys) and marked["axes"]["x"]["values"] == plain["axes"]["x"]["values"]),
             ("no trace recorded", plain["hpTuners"] == g.CONFIRMED and not plain["limitations"]),
             ("traced", traced["hpTuners"] == g.CONFIRMED and not traced["limitations"]),
             ("two axes, two limitations", sorted(x.split(":")[0] for x in two.get("limitations", [])) == ["x sites", "y sites"]),
             ("a place from HP Tuners is named once", there["hpTuners"] == LIMITED and len(there["limitations"]) == 1 and "not traced" in there["limitations"][0] and g.UNTRACED not in there["compared"]),
             ("wrong sites", with_axis(axis(ghidra_axis_verified=False), {"x": [1, 2, 4]})["hpTuners"] == g.DIFFERS),
             ("not a confirmation", lambda: (with_axis(axis(ghidra_axis_verified=False), fix={"identity": "weak"})["hpTuners"], with_axis(axis(ghidra_axis_verified=False), fix={"identity": "weak"})["limitations"]) == (g.AGREES, [])),
             ("off the list, not confirmed", closed["hpTuners"] == g.INCOMPLETE and closed["comparison"]["confirmedAs"] == "" and "untraced" in " ".join(closed["notVerified"])),
             ("counted apart", (g.summary([marked], True)["settings"], g.summary([plain], True)["settings"]) == ({"unconditional": 0, "withLimitations": 1, "confirmedInAll": 1}, {"unconditional": 1, "withLimitations": 0, "confirmedInAll": 1})))


def the_untraced_axes_are_the_eight(p):
    """Group C1 (04 A1 to A8): the eight axes that 0.5.4 to 0.6.1 marked as untraced are traced now. No axis is marked as untraced, the eight are marked
    as traced, read from the firmware, and no setting is limited for an untraced axis in any of the ten files. 0.6.1: exactly these eight were limited."""
    flagged = {(d["id"], r) for d in p.defs["parameters"] for r, a in (d.get("axes") or {}).items() if a.get("ghidra_axis_verified") is False}
    assert not flagged, sorted(flagged)
    for sha, items in p.items.items():
        assert not [k for k, i in items.items() for x in i["limitations"] + i["notVerified"] if g.UNTRACED in x], sha[:8]
        for k, r in UNTRACED_AXES.items():
            a = items[k]["axes"][r]
            assert a["source"] == "firmware" and a["trace"] == g.TRACE[True] and a["basis"] == g.READ, k


BASELINE_053 = LOCAL / "extracted-r6af"


def baseline_053_is_kept(p):
    """Every field of the candidate 0.5.3 in all ten files. Only the eight settings with an untraced axis change, and only in their result: seven become
    "confirmed with limitations", and 19532, limited already, names one limitation more."""
    p = p.chain                                                                         # the 0.5.4 chain
    moved = set(UNTRACED_AXES)
    for sha, before in saved(BASELINE_053, "0.5.3", 1065).items():
        assert [i["id"] for i in before] == list(p.items[sha])
        for was in before:
            i = p.items[sha][was["id"]]
            diff = changed(was, i)
            if was["id"] not in moved:
                assert not diff, "%s: %s" % (was["id"], sorted(diff))
                continue
            assert set(diff) <= {"hpTuners", "compared", "limitations", "comparison", "axes.%s.verification" % UNTRACED_AXES[was["id"]]}, "%s: %s" % (was["id"], sorted(diff))
            assert {k: v for k, v in was["comparison"].items() if k != "parts"} == {k: v for k, v in i["comparison"].items() if k != "parts"}, was["id"]
            assert [x for x in i["comparison"]["parts"] if x["result"] != g.UNTRACED] == [x for x in was["comparison"]["parts"] if x["part"] != UNTRACED_AXES[was["id"]] + " sites" or x["result"] != g.SAME], was["id"]
            limit = "%s sites: %s (firmware, %s)" % (UNTRACED_AXES[was["id"]], g.UNTRACED, i["axes"][UNTRACED_AXES[was["id"]]]["address"])
            assert diff.get("hpTuners", (LIMITED, LIMITED)) in NOW_LIMITED | {(LIMITED, LIMITED), (IDENTICAL_LIMITED, IDENTICAL_LIMITED)} and i["limitations"] == was["limitations"] + [limit], was["id"]
            assert ("hpTuners" in diff) == (not was["limitations"]), was["id"]
            added = "; not verified: " + limit if not was["limitations"] else "; " + limit
            told = "; " + i["comparison"]["confirmedAs"] if i["comparison"]["confirmedAs"] in (g.CORRECTED, g.SHARED) and not was["limitations"] else ""   # said once a limitation is there
            assert i["compared"].replace(added, "", 1).replace(told, "", 1) == was["compared"] != i["compared"], was["id"]                 # only the limitation is added


# --- work group B (0.6.0): the register of 2026-12-18 and the owner's decisions D-B1 to D-B6 ---

GROUP_B_FIELDS = {"evidenceKind", "hpTunersAxisMark"}                                 # fields 0.6.0 adds to every setting
GROUP_B = {                                  # setting -> what work group B changes in it, against the outputs of 0.5.4 (register, section 10, item 10)
    'fw_temp_threshold_a_fun1bea40': {'firmware', 'firmwareEvidence', 'limit', 'name'},
    'fw_temp_threshold_b_fun1bea40': {'firmware', 'firmwareEvidence', 'limit', 'name'},
    'hpt_12429_open_loop_eq_fuel_pressure_gain': '(removed)',
    'hpt_12440_open_loop_airflow_gain_vs_map_vs_rpm': '(removed)',
    'hpt_12446_open_loop_air_enrich': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'firmwareEvidence', 'notVerified'},
    'hpt_12447_open_loop_air_gain': {'address', 'axes.x.basis', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'dataAddress', 'definedIn', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit', 'notVerified', 'scale', 'scaling', 'stored', 'storedType'},
    'hpt_12448_open_loop_air_airflow_gain': '(new)',
    'hpt_12470_closed_loop_integrator_delay_vs_airflow_mode': {'firmwareEvidence'},
    'hpt_12472_closed_loop_integrator_delay_mult_vs_rpm': {'firmwareEvidence'},
    'hpt_12531_o2_sensor_b2_r_l_vs_airflow_mode': {'axes.x.basis', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'firmwareEvidence', 'notVerified'},
    'hpt_12544_open_loop_ivt_gain_zones': '(removed)',
    'hpt_12580_multi_pulse_spark_extra_pulses': {'compared', 'comparison', 'firmwareEvidence', 'limit', 'notVerified', 'scale', 'scaling', 'unit'},
    'hpt_12587_multi_pulse_spark_dwell_time': '(removed)',
    'hpt_12662_max_torque_timing_egr_adder': '(removed)',
    'hpt_12703_minimum_final_spark_reduced_power_mode': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_12741_knock_retard_amount_baro_multiplier': '(removed)',
    'hpt_13431_dynamic_airflow_base_gain': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'correction', 'firmwareEvidence', 'limitations'},
    'hpt_13432_dynamic_airflow_current_gain': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'correction', 'firmwareEvidence', 'limitations'},
    'hpt_13433_dynamic_airflow_old_gain': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'correction', 'firmwareEvidence', 'limitations'},
    'hpt_13434_dynamic_airflow_map_current_gain': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'correction', 'firmwareEvidence', 'limitations'},
    'hpt_13435_dynamic_airflow_map_old_gain': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'correction', 'firmwareEvidence', 'limitations'},
    'hpt_13436_dynamic_airflow_map_old2_gain': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'correction', 'firmwareEvidence', 'limitations'},
    'hpt_13437_dynamic_airflow_tps_current_gain': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'correction', 'firmwareEvidence', 'limitations'},
    'hpt_13438_dynamic_airflow_tps_old_gain': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'correction', 'firmwareEvidence', 'limitations'},
    'hpt_13439_dynamic_airflow_tps_old2_gain': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'correction', 'firmwareEvidence', 'limitations'},
    'hpt_17080_crank_proportional_gain': {'firmwareEvidence'},
    'hpt_17567_minimum_desired_fuel_pressure': {'compared', 'comparison', 'firmwareEvidence', 'hpTuners', 'limit', 'limitations', 'scale', 'scaling', 'shown', 'unit', 'values'},
    'hpt_18047_fan_output_1_vs_current_state': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'firmwareEvidence', 'notVerified'},
    'hpt_18048_fan_output_2_vs_current_state': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'firmwareEvidence', 'notVerified'},
    'hpt_18049_fan_output_3_vs_current_state': {'axes.x.basis', 'axes.x.name', 'axes.x.source', 'axes.x.verification', 'compared', 'comparison', 'firmwareEvidence', 'notVerified'},
    'hpt_18160_desired_ect_torque_zones': {'axes.y.basis', 'axes.y.name', 'axes.y.source', 'axes.y.verification', 'compared', 'comparison', 'correction', 'firmwareEvidence', 'limitations'},
    'hpt_190_forced_induction_actuator_type_turbo_a2': {'address', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'limit'},
    'hpt_191_forced_induction_actuator_type_turbo_b': '(new)',
    'hpt_19532_pedal_progression_neutral_state': {'compared', 'comparison', 'firmwareEvidence', 'limit', 'limitations', 'scale', 'scaling', 'shown', 'values'},
    'hpt_2001_cylinder_volume': {'firmwareEvidence'},
    'hpt_20200_ve_use_temp_correction': {'firmwareEvidence'},
    'hpt_20201_maf_2_diag_enable': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_20215_noise_control_hp_pump_pulse': '(new)',
    'hpt_20216_noise_control_low_current': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_206_intercooler_pump_fitted': {'firmwareEvidence'},
    'hpt_215_forced_induction_type': {'firmwareEvidence'},
    'hpt_216_forced_induction_actuator_type': {'firmwareEvidence'},
    'hpt_2246_idle_torque_limit_offset': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2312_dfco_disable_high_cat_temp': {'firmwareEvidence'},
    'hpt_2313_dfco_disable_high_cat_temp_low_vss': '(new)',
    'hpt_2315_dfco_enable_high_cat_temp': {'firmwareEvidence'},
    'hpt_2316_dfco_enable_low_cat_temp': {'firmwareEvidence'},
    'hpt_23570_pass_by_torque_disable_max_speed': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_242_use_airflow_mode_at_idle': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2452_dod_max_v4_time_upper': {'firmwareEvidence'},
    'hpt_2455_dod_enable_delay_max_v4': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2485_dod_disable_brake_vac': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2486_dod_enable_brake_vac': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2487_dod_oil_pressure_lower': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2488_dod_oil_pressure_upper': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2490_dod_oil_temp_upper': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_259_open_loop_ivt_gain_axis_select': {'firmwareEvidence'},
    'hpt_27388_lubrication_protection': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2811_trans_output_torque_limit': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2812_front_axle_torque_limit': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2813_front_propshaft_torque_limit': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2814_rear_axle_torque_limit': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_2815_rear_propshaft_torque_limit': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_28331_oil_high_pressure_engine_speed_hysteresis': {'firmwareEvidence'},
    'hpt_2996_ve_base_temp': '(new)',
    'hpt_3002_backup_airflow_filter_coefficient': {'firmwareEvidence'},
    'hpt_3055_short_pulse_limit': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_3148_composition_change_transition_volume': '(removed)',
    'hpt_3307_supercharger_fail_airmass_limit': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_3308_supercharger_dc_min': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_33131_exhaust_cam_ect_correction_b': {'axes.y.basis', 'axes.y.source', 'axes.y.verification', 'compared', 'comparison', 'firmwareEvidence', 'notVerified'},
    'hpt_33371_split_factor_clo': {'firmwareEvidence'},
    'hpt_33373_split_factor_crank_high_pressure_autostart': '(new)',
    'hpt_33374_split_factor_crank_low_pressure_autostart': '(new)',
    'hpt_33380_injector_offset_temperature_adder': '(new)',
    'hpt_33381_injector_offset_temperature_adder_multiplier': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_33471_supercharger_knock_max_airmass': {'compared', 'comparison', 'firmwareEvidence', 'hpTuners', 'limit', 'limitations', 'scale', 'scaling', 'shown', 'values'},
    'hpt_33482_turbocharger_knock_max_airmass': {'compared', 'comparison', 'firmwareEvidence', 'hpTuners', 'limit', 'limitations', 'scale', 'scaling', 'shown', 'values'},
    'hpt_33694_idle_integ_limit_max': {'firmwareEvidence'},
    'hpt_33695_idle_integ_limit_min': {'firmwareEvidence'},
    'hpt_4002_maf_freq_test_ert_min': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_4005_maf_freq_test_enable_delay': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_439_ecm_transmission_type': {'firmwareEvidence'},
    'hpt_490_reverse_inhibit_solenoid': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_6977_pressure_sensor_offset': {'firmwareEvidence'},
    'hpt_6978_pressure_sensor_gain': {'firmwareEvidence'},
    'hpt_7020_cranking_pressure_transition_rate': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_7021_high_flow_pressure_transition_rate': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_7022_low_flow_pressure_transition_rate': '(new)',
    'hpt_7023_cold_pressure_transition_rate': '(new)',
    'hpt_7024_normal_pressure_transition_rate': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_7025_default_pressure_transition_rate': {'firmwareEvidence'},
    'hpt_7026_hot_fuel_pressure_transition_rate': '(new)',
    'hpt_7030_high_flow_fuel_pressure': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_7031_low_flow_fuel_pressure': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_7032_cold_fuel_pressure': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_7034_default_fuel_pressure': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_7035_fault_fuel_pressure': {'address', 'compared', 'dataAddress', 'fileOffset', 'firmwareEvidence', 'history', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_7072_noise_control_pump_pulse_rpm_hi': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_7073_noise_control_pump_pulse_rpm_lo': {'compared', 'firmwareEvidence', 'hpTuners', 'identifiedBy', 'limit'},
    'hpt_8062_ignition_off_fan_run_time_max': {'firmwareEvidence'},
    'hpt_9051_drive_sprocket_ratio': {'firmwareEvidence'},
    'rpm_limit_cold_temp_2d': {'axes.x.basis', 'axes.x.hpTunersAxis', 'axes.x.hpTunersSites', 'axes.x.source', 'axes.x.values', 'axes.x.verification', 'compared', 'comparison', 'correction', 'limitations'},
    'rpm_limit_hysteresis': {'firmwareEvidence', 'limit', 'name'},
    'vehicle_speed_limiter_reverse': {'firmwareEvidence'},
}
GIVEN_UP = {"3148": "hpt_3148_composition_change_transition_volume", "12429": "hpt_12429_open_loop_eq_fuel_pressure_gain", "12440": "hpt_12440_open_loop_airflow_gain_vs_map_vs_rpm",
            "12544": "hpt_12544_open_loop_ivt_gain_zones", "12587": "hpt_12587_multi_pulse_spark_dwell_time", "12662": "hpt_12662_max_torque_timing_egr_adder",
            "12741": "hpt_12741_knock_retard_amount_baro_multiplier"}
assert {k for k, v in GROUP_B.items() if v == "(removed)"} == set(GIVEN_UP.values())
RAISED = [242, 490, 2246, 2455, 2485, 2486, 2487, 2488, 2490, 2811, 2812, 2813, 2814, 2815, 3055, 3307, 3308, 4002, 4005, 7020, 7021, 7024, 7030, 7031, 7032, 7034, 7035,
          7072, 7073, 12447, 12703, 20201, 20216, 23570, 27388, 33381]                       # from "agrees, not proven", 14 of them at another place
FOUND = [191, 2313, 2996, 7022, 7023, 7026, 12448, 20215, 33373, 33374, 33380]
RESCALED_IDS = ["17567", "33471", "33482"]                                               # D-B3: confirmed with limitations
CLASSES_060 = {"agrees, identified by firmware code": 419, "confirmed": 240, "confirmed, same data as another setting": 216, "confirmed with limitations": 154,
               "not located": 65, "agrees, not proven": 16, "the code contradicts the Round 5 place": 11,
               "one value throughout in all seven files, so it cannot be located by value": 10, "the code contradicts the name (Round 6)": 7,
               "HP Tuners operating system patch, not a calibration": 3, "the Round 4 place failed its check": 2}
OWNER_7022 = ("hpt_7022_low_flow_pressure_transition_rate", "hpt_7023_cold_pressure_transition_rate", "hpt_7026_hot_fuel_pressure_transition_rate")


def owner_tolerance_has_exact_edges():
    """D-B5: 0.07 kPa for 7022, 7023 and 7026 and for no other setting; its edge holds on both sides, and no other tolerance is taken for these three."""
    d = lambda k=OWNER_7022[0]: definition(0x060000, "uint16", [], id=k, units="kPa", evidence_kind=g.EVIDENCE_KINDS[0])
    got = lambda v, t=0.07, k=OWNER_7022[0], unit="kPa": result(d(k), {"hpt_value": v, "hpt_unit": unit, "tolerance": t, "identity": "firmware"}, values={k: v},
                                                                 fill=lambda im: put(im, 0x060000, "H", 0))
    all_hold(*(("%s at 0.07" % k[4:8], got(0.07, k=k) == g.BY_CODE) for k in OWNER_7022),
             ("at -0.07", got(-0.07) == g.BY_CODE), ("equal", got(0) == g.BY_CODE),
             ("just above", got(0.0701) == g.DIFFERS), ("just below", got(-0.0701) == g.DIFFERS), ("0.0625 inside", got(0.0625) == g.BY_CODE),
             ("a wider tolerance", got(0, 0.08) == "refused"), ("a narrower tolerance", got(0, 0.05) == "refused"), ("in another unit", got(0, 0.07, unit="Pa") == "refused"),
             ("compared as a table", result(dict(d(), dimensions=[2, 3]), {"identity": "firmware"}, values={}) == "refused"),
             ("another setting does not get it", g.OWNER_TOLERANCE.keys() == set(OWNER_7022)),
             ("another setting keeps its own rule", result(definition(0x060000, "uint16", [], id="hpt_7024_x", units="kPa"), {"hpt_value": 0.07, "hpt_unit": "kPa", "tolerance": 0.05},
                                                           values={"hpt_7024_x": 0.07}, fill=lambda im: put(im, 0x060000, "H", 0)) == g.DIFFERS))


def a_scale_of_hp_tuners_is_named():
    """D-B1, D-B3: a setting read with the firmware's scale is compared with HP Tuners' numbers through its listed factor, only for the listed settings,
    and is confirmed with limitations that name HP Tuners' scale."""
    quarter = [[v / 4 for v in r] for r in SIX]
    k = "hpt_19532_pedal_progression_neutral_state"
    one = lambda key=k, cells=quarter, unit="", fix=None, **more: ran(six(id=key, **more), fix, [shown(cells, [1, 2, 3], [1, 2], unit=unit)])
    named, plain = one(), ran(six(), None, [shown(SIX, [1, 2, 3], [1, 2])])
    pressure = ran(six(id="hpt_17567_minimum_desired_fuel_pressure", units="MPa"), None, [shown([[v * 64 for v in r] for r in SIX], [1, 2, 3], [1, 2], unit="kPa")])
    kept = g.QUALIFIES
    try:
        g.QUALIFIES = tuple(x for x in kept if x != g.SCALED)
        closed = one()
    finally:
        g.QUALIFIES = kept
    all_hold(("limited", named["hpTuners"] == LIMITED and len(named["limitations"]) == 1 and g.SCALED in named["limitations"][0]),
             ("HP Tuners' scale is told", "times 0.25" in named["limitations"][0] and named["limitations"][0] in named["compared"]),
             ("values stay the firmware's", named["values"] == plain["values"] and named["comparison"]["confirmedAs"] == g.CONFIRMED),
             ("another unit", pressure["hpTuners"] == LIMITED and "times 64 (its comparison factor), in kPa" in pressure["limitations"][0]),
             ("unscaled numbers differ", one(cells=SIX)["hpTuners"] == g.DIFFERS),
             ("a setting not listed", one(key="t")["hpTuners"] == g.DIFFERS),
             ("HP Tuners in another unit", one(unit="kPa")["hpTuners"] not in (g.CONFIRMED, LIMITED, g.CORRECTED)),
             ("one value differs", one(cells=[[0.25, 0.5, 0.75], [1, 1.25, 2]])["hpTuners"] == g.DIFFERS),
             ("not a confirmation", (lambda i: (i["hpTuners"], i["limitations"]))(one(fix={"identity": "weak"})) == (g.AGREES, [])),
             ("off the list, not confirmed", closed["hpTuners"] == g.INCOMPLETE),
             ("no single value", result(definition(0x060000, "uint16", [], id=k), {"hpt_value": 1, "tolerance": 0}, values={k: 1}) == "refused"),
             ("no tolerance", result(six(id=k), {"value_tolerance": 0.1}, tables=[shown(quarter, [1, 2, 3], [1, 2])]) == "refused"),
             ("counted apart", g.summary([named], True)["settings"] == {"unconditional": 0, "withLimitations": 1, "confirmedInAll": 1}),
             ("only the owner's five", set(g.RESCALED) == {"hpt_33471_supercharger_knock_max_airmass", "hpt_33482_turbocharger_knock_max_airmass", k,
                                                         "hpt_17567_minimum_desired_fuel_pressure", "hpt_12580_multi_pulse_spark_extra_pulses"}))


def evidence_kind_and_axis_marks_are_checked():
    """R6-GR-04 and AG-R6-27: a name from the firmware code says what its evidence is; a mark needs the axes HP Tuners shows."""
    code = {"identity": "firmware"}
    shows = {"display": {"axes": {"x": sites(4, 5, 6)}}}
    with_kind = lambda kind: result(six(evidence_kind=kind), code, tables=[shown(SIX, [1, 2, 3], [1, 2])])
    all_hold(("without a kind", ran(six(), code, [shown(SIX, [1, 2, 3], [1, 2])])["evidenceKind"] == ""),
             *(("kind: " + k, with_kind(k) == g.BY_CODE) for k in g.EVIDENCE_KINDS), ("unknown kind", with_kind("read somewhere") == "refused"),
             ("kind in the output", ran(six(evidence_kind=g.EVIDENCE_KINDS[1]), code, [shown(SIX, [1, 2, 3], [1, 2])])["evidenceKind"] == g.EVIDENCE_KINDS[1]),
             *(("mark: " + m, ran(six(), dict(shows, axis_mark=m), [shown(SIX, [4, 5, 6], [1, 2])])["hpTunersAxisMark"] == m) for m in g.MARKS),
             ("unknown mark", result(six(), dict(shows, axis_mark="moved"), tables=[shown(SIX, [4, 5, 6], [1, 2])]) == "refused"),
             ("a mark without the axes HP Tuners shows", result(six(), {"axis_mark": g.MARKS[0]}, tables=[shown(SIX, [1, 2, 3], [1, 2])]) == "refused"))


def group_b_files():
    """Group C1: the tests of group B's data read group B's own files, which 0.7.0 keeps unchanged; group C1's are read by the tests of group C1."""
    read = lambda name: json.loads((LOCAL / name).read_text(encoding="utf-8"))
    defs, ref = read("definitions-r6b.json"), read("hpt-reference-r6c.json")
    return {d["id"]: d for d in defs["parameters"] + ref["extra"]}, ref


def group_b_classes_are_fixed(p):
    """Register 10.1 and 10.12: the class of every HP Tuners ID, each ID once; only the listed IDs change class, and only as listed."""
    defined, ref = group_b_files()
    old = {str(c["id"]): c for c in json.loads((LOCAL / "hpt-reference-r6ag.json").read_text(encoding="utf-8"))["coverage"]}
    now = {str(c["id"]): c for c in ref["coverage"]}
    assert len(ref["coverage"]) == len(now) == len(old) == 1143 and now.keys() == old.keys()
    assert collections.Counter(c["state"] for c in now.values()) == CLASSES_060
    moved = {h: (old[h]["state"], now[h]["state"]) for h in now if old[h]["state"] != now[h]["state"]}
    expect = {**{str(h): g.BY_CODE for h in RAISED + FOUND}, **{h: "the code contradicts the name (Round 6)" for h in GIVEN_UP}, **{h: LIMITED for h in RESCALED_IDS}}
    assert {h: b for h, (a, b) in moved.items()} == expect, sorted(moved.keys() ^ expect.keys())
    assert all(old[h]["state"] == g.AGREES for h in map(str, RAISED)) and all(old[h]["state"] == g.CONFIRMED for h in RESCALED_IDS)
    hp = collections.Counter({g.CONFIRMED: "confirmed", g.SHARED: "confirmed", LIMITED: "confirmed", g.BY_CODE: "code", g.AGREES: "weak"}.get(c["state"], "missing")
                             for c in now.values() if c["state"] != "HP Tuners operating system patch, not a calibration")
    assert hp == {"confirmed": 610, "code": 419, "weak": 16, "missing": 95}, hp
    assert len(defined) == 1069


def group_b_names_its_instructions(p):
    """Register 10.2: every name group B raises or adds cites an instruction, and every name from the firmware code says what its evidence is."""
    defined, ref = group_b_files()
    for h in RAISED + FOUND + [190]:
        d = defined[next(c["extractedAs"] for c in ref["coverage"] if str(c["id"]) == str(h))]
        assert d["evidence_kind"] == g.EVIDENCE_KINDS[0] and d["code_references"] and re.search(r"0x[0-9A-F]{6}", d["evidence"].split("Round 6")[1]), h
    code = [k for k, f in ref["parameters"].items() if f.get("identity") == "firmware"]
    assert len(code) == 419 and all(defined[k].get("evidence_kind") in g.EVIDENCE_KINDS for k in code)
    kinds = collections.Counter(defined[k]["evidence_kind"] for k in code)
    assert kinds == {g.EVIDENCE_KINDS[0]: 289, g.EVIDENCE_KINDS[1]: 130}, kinds
    vague = re.compile(r"(FUN_[0-9a-f]{8}|0x[0-9A-Fa-f]{6}|instruction)")
    assert all(vague.search(defined[k]["evidence"]) for k in code), [k for k in code if not vague.search(defined[k]["evidence"])]


def group_b_places_agree(p):
    """Register 10.3 to 10.5: the moved and new settings agree in all seven captured files; places do not collide; the given-up names are gone."""
    by = lambda h: next(c["extractedAs"] for c in p.ref["coverage"] if str(c["id"]) == str(h))
    at = lambda h: p.defined[by(h)]["cpu_address"]
    for sha in p.ref["files"]:
        items = p.items[sha]
        for h in RAISED + FOUND:
            assert items[by(h)]["hpTuners"] == g.BY_CODE and not items[by(h)]["notVerified"], (h, items[by(h)]["compared"])
        for k in OWNER_7022:
            assert items[k]["compared"].endswith("within 0.07 kPa") and abs(items[k]["values"][0][0][0]) <= 0.0625, k
        for h, n in (("12447", 561), ("12448", 561), ("33380", 289)):
            assert items[by(h)]["compared"] == "all %d values and the axes agree" % n, (h, items[by(h)]["compared"])
    assert len({at(h) for h in (189, 190, 191)}) == 3 and len({at(h) for h in (20214, 20215, 20216)}) == 3
    singles = [h for h in RAISED if p.defined[by(h)]["dimensions"] == []]
    assert len({at(h) for h in singles}) == len(singles) and (at(2246), at(33740)) == ("0x066608", "0x0668C8")
    rows = {("LT4" in p.ref["files"][s]["calibration"], tuple(p.items[s][by(33380)]["axes"]["y"]["values"])) for s in p.ref["files"]}
    assert len(rows) == 2 and {e for e, _ in rows} == {True, False}, "33380 has other rows (rail pressure sites) for LT1 and LT4"
    gone = set(GIVEN_UP.values())
    assert not gone & set(p.defined) and all(not c["extractedAs"] for c in p.ref["coverage"] if str(c["id"]) in GIVEN_UP)
    assert sum(c["state"] == "the code contradicts the Round 5 place" for c in p.ref["coverage"]) == 10      # group C3: 2480 found elsewhere
    record = json.loads((LOCAL / "research-record-r6c.json").read_text(encoding="utf-8"))
    assert {e["setting"] for e in record["entries"]} == gone | {"hpt_12447_open_loop_air_gain"} and all(e["definition"]["cpu_address"] for e in record["entries"])
    assert {e["hptId"] for e in record["entries"] if e.get("ownerDecision") == "D-B2"} == {"12429", "12587", "12662", "12741"}


def group_b_axes_scales_marks_texts(p):
    """Register 10.6 to 10.9."""
    by = lambda h: next(c["extractedAs"] for c in p.ref["coverage"] if str(c["id"]) == str(h))
    for sha, items in p.items.items():
        i = items[by(18160)]
        assert i["axes"]["y"]["values"] == [1, 2, 3, 4, 5, 6] and i["axes"]["y"]["source"] == "firmware"
        assert all(items[by(h)]["axes"]["x"]["values"] == list(range(30)) for h in range(13431, 13440))
        cold = items["rpm_limit_cold_temp_2d"]
        assert cold["axes"]["x"]["values"][-1] == 85 and cold["axes"]["x"]["basis"] == g.MADE
        if sha in p.ref["files"]:
            shown_end = "%s s" % p.ref["parameters"]["rpm_limit_cold_temp_2d"]["display"]["axes"]["x"]["labels"][-1]    # HP Tuners' end, from the reference
            assert any(x.startswith("x sites: " + g.DISPLAY) and shown_end in x for x in cold["limitations"])
            for h in (12446, 12447, 12531, 18047, 18048, 18049, 33131):
                role = "y" if h == 33131 else "x"
                part = [x for x in items[by(h)]["comparison"]["parts"] if x["part"] == role + " sites"]
                assert part and all(x["result"] in (g.SAME, g.TOLERANCE) for x in part), (h, part)
            for k in ("hpt_33471_supercharger_knock_max_airmass", "hpt_33482_turbocharger_knock_max_airmass", "hpt_17567_minimum_desired_fuel_pressure", "hpt_19532_pedal_progression_neutral_state"):
                assert items[k]["hpTuners"] == LIMITED and any(g.SCALED in x and "times" in x for x in items[k]["limitations"]), k
            assert any(g.SCALED in x for x in items["hpt_12580_multi_pulse_spark_extra_pulses"]["notVerified"])
        flat = lambda k: [v for r in items[k]["values"][0] for v in r]
        assert all(v == round(v) for v in flat("hpt_12580_multi_pulse_spark_extra_pulses")) and items["hpt_12580_multi_pulse_spark_extra_pulses"]["unit"] == "pulses"
        assert min(flat("hpt_17567_minimum_desired_fuel_pressure")) == min(flat("fuel_railp_desired_base"))
        marks = collections.Counter(i.get("hpTunersAxisMark", "") for i in items.values())
        assert marks == {"": 1074 - 22, g.MARKS[0]: 6, g.MARKS[1]: 16}, marks             # group C3: 1,074 settings
        assert items["hpt_33906_injector_soi_ect_offset_mult"]["size"] == "9 x 5" and "9 rows of 5" in items["hpt_33906_injector_soi_ect_offset_mult"]["correction"]
        assert "reverse" not in items["vehicle_speed_limiter_reverse"]["firmwareEvidence"].lower()
        assert not any("probable" in items[k]["name"] for k in ("fw_temp_threshold_a_fun1bea40", "fw_temp_threshold_b_fun1bea40"))
        assert items["rpm_limit_hysteresis"]["name"] == "Engine Speed Limit Addition in Mode 2" and "when 0x04028E is 2" in items["rpm_limit_hysteresis"]["limit"]
    seen = {v for s in p.items for k in ("hpt_33471_supercharger_knock_max_airmass", "hpt_33482_turbocharger_knock_max_airmass")
            for r in p.items[s][k]["values"][0] for v in r}
    assert {210, 900, 2000} <= seen, sorted(seen)[:5]
    old = {r["snapshot"]["sourceSha256"]: {i["id"]: i for i in r["calibrations"]} for r in
           (json.loads(x.read_text(encoding="utf-8")) for x in sorted(BASELINE_040.glob("*/extraction.json")))}
    for sha, was in old.items():
        a, b = was["vehicle_speed_limiter_reverse"], p.items[sha]["vehicle_speed_limiter_reverse"]
        assert (a["stored"], a["address"], a["values"]) == (b["stored"], b["address"], b["values"]) and b["hptId"] == "9015"


def baseline_054_is_kept(p):
    """Register 10.10: every field of all settings of the accepted 0.5.4 in all ten files. Only the settings in GROUP_B change, each in exactly the fields
    listed; seven are taken out and eleven added at the end. The two new fields are on every setting."""
    for sha, before in saved(BASELINE_054, "0.5.4", 1065).items():
        now = p.as061[sha]                                                               # group C1: 0.6.1 as baseline_061_is_kept holds it
        assert [i["id"] for i in before if GROUP_B.get(i["id"]) != "(removed)"] == [k for k in now if GROUP_B.get(k) != "(new)"]
        at = [n for n, k in enumerate(now) if GROUP_B.get(k) == "(new)"]
        assert len(at) == 11 and at == list(range(at[0], at[0] + 11)) and len(now) - at[-1] - 1 == 5                  # one block, before the five extra definitions
        assert {k for k in now if k not in {i["id"] for i in before}} == {k for k, v in GROUP_B.items() if v == "(new)"}
        seen = collections.defaultdict(set)
        for was in before:
            if GROUP_B.get(was["id"]) == "(removed)":
                assert was["id"] not in now
                continue
            i = now[was["id"]]
            assert GROUP_B_FIELDS <= i.keys()
            seen[was["id"]] |= {k for k in changed(was, {k: v for k, v in i.items() if k not in GROUP_B_FIELDS})}
        for k in [k for k in seen if seen[k]]:
            assert k in GROUP_B and seen[k] <= GROUP_B[k], "%s: %s" % (k, sorted(seen[k] - GROUP_B.get(k, set())))
        p.__dict__.setdefault("seen054", collections.defaultdict(set))
        for k, v in seen.items():
            p.seen054[k] |= v
    listed = {k: v for k, v in GROUP_B.items() if isinstance(v, set)}
    assert {k: p.seen054[k] for k in listed} == listed, sorted(k for k in listed if p.seen054[k] != listed[k])


def two_runs_give_the_same_bytes(p):
    """Register 10.10: the outputs of two runs are identical, byte for byte."""
    source = sorted(glob.glob(str(LOCAL / "source" / "bin" / "*.bin")))[0]
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b, contextlib.redirect_stdout(io.StringIO()):
        for out in (a, b):
            assert g.main([source, "--out", str(pathlib.Path(out) / "o"), "--definitions", str(LOCAL / "definitions-r7.json"), "--reference", str(LOCAL / "hpt-reference-r7.json")]) in (0, None)   # group C1
        for name in g.FILES:
            assert (pathlib.Path(a) / "o" / name).read_bytes() == (pathlib.Path(b) / "o" / name).read_bytes(), name


def outputs_carry_kind_and_mark():
    """The kind of evidence and the axis mark reach the written files: two columns of calibrations.csv, and the notes of the report."""
    f = flash(two_by_three)
    fix = {"identity": "firmware", "display": {"axes": {"x": sites(4, 5, 6)}}, "axis_mark": g.MARKS[0]}
    with tempfile.TemporaryDirectory() as folder:
        code, said = tool(folder, definitions(dict(six(evidence_kind=g.EVIDENCE_KINDS[1]), defined_in="Round 5")), ref=reference(f, [shown(SIX, [4, 5, 6], [1, 2])], fix), image=f)
        files = {p.name: p.read_text(encoding="utf-8-sig") for p in pathlib.Path(folder).glob("o/*")}
    rows = list(csv.DictReader(io.StringIO(files.get("calibrations.csv", ""))))
    all_hold(("written", code == 0 and len(rows) == 1), ("the two columns before the last", list(rows[0])[-3:-1] == ["evidenceKind", "hpTunersAxisMark"] if rows else False),     # group C1: displayConversion is last
             ("kind", rows and rows[0]["evidenceKind"] == g.EVIDENCE_KINDS[1]), ("mark", rows and rows[0]["hpTunersAxisMark"] == g.MARKS[0]),
             ("mark in the notes of the report", "axes " + g.MARKS[0] in files.get("report.html", "")))


def the_rejections_and_the_copies_of_246_stay(p):
    """Register rows B-NC (AG-R6-09, R6-GR-10, AG-R6-12, R6-GR-07): no change. The 10 Round 5 rejections left (2480 is found elsewhere, group C3) have no setting; 246 at 0x066668 and the diagnostic
    enable at 0x04B3D1 both stay in every output, and their stored bytes are equal in all ten files, so a difference between them would be reported here."""
    rows = [c for c in p.ref["coverage"] if c["state"] == "the code contradicts the Round 5 place"]
    assert len(rows) == 10 and not any(c["extractedAs"] for c in rows) and {c["id"] for c in rows} == set(REJECTED)
    for sha, items in p.items.items():
        a, b = items["hpt_246_dod_enable"], items["fw_dod_enable_companion_seg5"]
        assert (a["address"], b["address"], a["hptId"]) == ("0x066668", "0x04B3D1", "246"), sha[:8]
        assert a["stored"] == b["stored"], "246 and the byte at 0x04B3D1 differ in a file"


# --- corrective work (0.6.1): AG-GB-01 / R-GB-03 and R-GB-02 of the reviews of 0.6.0 ---

def scale_words_name_four_quantities():
    """AG-GB-01 / R-GB-03: a setting read with the firmware's scale names apart the stored numbers, the values extracted here, HP Tuners' factor and
    the numbers HP Tuners displays; the factor applies to the extracted values, not to the stored numbers."""
    k = "hpt_19532_pedal_progression_neutral_state"
    half = ran(six(id=k, scale=0.5), None, [shown([[v * 0.5 * 0.25 for v in r] for r in SIX], [1, 2, 3], [1, 2])])
    words = half["limitations"][0] if half["limitations"] else ""
    all_hold(("limited", half["hpTuners"] == LIMITED),
             ("the values extracted here", "the values extracted here are the stored numbers times 0.5, without a unit (the firmware's scale)" in words),
             ("the factor applies to them", "HP Tuners displays the values extracted here times 0.25 (its comparison factor), without a unit" in words),
             ("and so to the stored numbers", words.endswith("which is the stored numbers times 0.125)")),
             ("not the old words", "shows the stored numbers times" not in words and "values here times" not in words),
             ("an offset", g.scale_words(2, 1, "V", 3, "mV").endswith("which is (the stored numbers times 2 plus 1) times 3")),
             ("a unit", g.scale_words(0.0625, 0, "mg", 1 / 1024, "g") == "the values extracted here are the stored numbers times 0.0625, in mg (the firmware's scale); "
              "HP Tuners displays the values extracted here times 0.0009765625 (its comparison factor), in g, which is the stored numbers times 6.103515625e-05"),
             ("written in full", (g.exact(1 / 1024), g.exact(64.0), g.exact(2 ** -18)) == ("0.0009765625", "64", "3.814697265625e-06")))


def rescaled_wording_in_written_outputs(p):
    """AG-GB-01 / R-GB-03: in extraction.json, calibrations.csv and report.html of a captured file, run with the files the tool reads by default, the five
    rescaled settings carry the same words in their limit and their limitations; the words agree with the numbers; the words of 0.6.0 are gone."""
    source = next(s for s in sorted(glob.glob(str(LOCAL / "source" / "bin" / "*.bin"))) if g.Flash(pathlib.Path(s).read_bytes()).sha in p.ref["files"])
    with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
        assert g.main([source, "--out", str(pathlib.Path(out) / "o")]) in (0, None)                  # the files 0.6.1 reads unless told otherwise
        files = {n: (pathlib.Path(out) / "o" / n).read_text(encoding="utf-8-sig") for n in g.FILES}
    items = {i["id"]: i for i in json.loads(files["extraction.json"])["calibrations"]}
    rows = {r["id"]: r for r in csv.DictReader(io.StringIO(files["calibrations.csv"]))}
    for k, (factor, unit) in g.RESCALED.items():
        i, d = items[k], p.defined[k]
        words = g.scale_words(d["scale"], d.get("offset", 0.0), g.UNITS.get(d["units"], d["units"]), factor, unit)      # group C2: 19532 "Nm" is N·m
        assert (i["scale"], i["unit"]) == (d["scale"], g.UNITS.get(d["units"], d["units"])) and words in i["limit"] and words in rows[k]["limit"], k
        if i["hpTuners"] == LIMITED:
            scaled = [x for x in i["limitations"] if x.startswith("values: ")]                        # 19532 has limits of its axes too
            assert scaled == ["values: %s (%s)" % (g.SCALED, words)] and rows[k]["limitations"] == "; ".join(i["limitations"]), k
        else:
            assert i["hpTuners"] == g.BY_CODE and k == "hpt_12580_multi_pulse_spark_extra_pulses", k
        assert words in files["report.html"], k
        said = float(re.search(r"which is the stored numbers times (\S+)$", words).group(1))
        assert said == d["scale"] * factor and all(v == s * d["scale"] for a, b in zip(i["values"], i["stored"]) for ra, rb in zip(a, b) for v, s in zip(ra, rb)), k
    for name, text in files.items():
        assert "shows the stored numbers times" not in text and "shows the values here times" not in text, name


def research_record_keeps_12447(p):
    """R-GB-02: the research record names the coverage state 12447 had in the accepted 0.5.4 and the file it is recovered from."""
    record = json.loads((LOCAL / "research-record-r6c.json").read_text(encoding="utf-8"))
    old = json.loads((LOCAL / "hpt-reference-r6ag.json").read_text(encoding="utf-8"))
    e = [x for x in record["entries"] if x["hptId"] == "12447"]
    assert len(e) == 1 and json.loads(e[0]["coverage"]) == next(c for c in old["coverage"] if str(c["id"]) == "12447")
    assert json.loads(e[0]["coverage"])["state"] == "agrees, not proven" and "hpt-reference-r6ag.json" in e[0]["coverageSource"]
    assert hashlib.sha256((LOCAL / "hpt-reference-r6ag.json").read_bytes()).hexdigest() in e[0]["coverageSource"]
    before = json.loads((LOCAL / "research-record-r6b.json").read_text(encoding="utf-8"))
    assert [{k: v for k, v in x.items() if k not in ("coverage", "coverageSource")} if x["hptId"] == "12447" else x for x in record["entries"]] == before["entries"]


GROUP_B_SYNTHETIC = [owner_tolerance_has_exact_edges, a_scale_of_hp_tuners_is_named, evidence_kind_and_axis_marks_are_checked, outputs_carry_kind_and_mark,
                     scale_words_name_four_quantities]
GROUP_B_PRIVATE = [group_b_classes_are_fixed, group_b_names_its_instructions, group_b_places_agree, group_b_axes_scales_marks_texts, baseline_054_is_kept,
                   two_runs_give_the_same_bytes, the_rejections_and_the_copies_of_246_stay,
                   rescaled_wording_in_written_outputs, research_record_keeps_12447]


SYNTHETIC = [address_translation, numeric_conversion, display_units, dimensions_and_axis_order, headers, trouble_codes_decode,
             axis_basis, comparison_finds_differences, firmware_axes_and_display_axes, whole_run]
DEFECTS = [private_in_any_case, private_in_every_output, private_in_messages, identity_area_is_never_read, result_needs_a_capture,
           empty_capture_is_no_result, text_follows_the_result, axis_that_does_not_fit_is_refused, missing_axis_is_not_confirmed,
           layers_without_an_axis_are_not_confirmed, label_axes_are_compared_in_full, units_of_one_quantity_only, unit_left_out_by_hp_tuners,
           blank_axis_is_not_compared, display_size_keeps_every_cell, display_axis_needs_its_role, layer_count_is_checked_first,
           every_row_has_its_length, header_shift_is_checked, sizes_and_headers_fit, addresses_stay_in_the_file, one_site_is_an_axis,
           unknown_flag_is_refused, one_value_does_not_confirm_a_table, later_rounds_are_not_early_definitions]
REVIEWED = [private_joined_to_other_letters, private_in_unexpected_errors, private_in_warnings, identity_area_has_exact_edges,
            tolerance_is_for_one_axis_and_unit, tolerance_of_a_single_value, reference_numbers_are_finite, stored_numbers_are_finite,
            empty_table_is_no_evidence, report_says_whether_this_file_was_compared, exception_for_layers, exception_for_a_copied_axis,
            exception_for_units, limitations_reach_every_output, unknown_labels_are_not_verified, copied_axes_are_no_independent_check,
            one_site_is_compared, inherited_confirmation_is_bound, a_record_alone_confirms_nothing, limitations_are_inherited,
            outputs_change_together_or_not_at_all, files_that_cannot_be_put_back_are_kept, written_files_are_read_back, an_interruption_is_undone, damaged_files_are_noticed,
            earlier_files_do_not_stay, input_classes_are_known, trouble_codes_are_compared_both_ways, units_without_a_dimension,
            factors_between_units, stacked_rows_need_their_distance, every_axis_is_compared, what_is_not_known_is_refused, an_inferred_grid_is_not_the_firmware,
            agreement_elsewhere_is_looked_up, an_empty_capture_is_no_comparison, one_id_is_counted_once, columns_hold_what_they_say,
            a_wrong_layer_count_is_named]
FINAL = [every_confirmation_follows_the_policy, a_finding_no_one_classified_confirms_nothing, units_that_are_no_ratio, the_knock_table_names_all_its_limits,
         a_caption_is_a_description, a_caption_is_one_text, tolerances_and_limits_are_inherited, a_size_is_a_number, a_flag_needs_an_address,
         a_plain_unit_in_an_approved_setting, the_trace_of_an_axis_is_told, outputs_are_open_like_any_file]
UNTRACED = [an_untraced_axis_is_limited]
SYNTHETIC += [*DEFECTS, *REVIEWED, *FINAL, *UNTRACED, baseline_comparison_sees_shapes, *GROUP_B_SYNTHETIC]
# --- group C1 (0.7.0): GM-E92-Group-C-Consolidated-Research 07, as corrected by GM-E92-Group-C1-Implementation-Review 02 ---------------------------

AF = "hpt_2437_dod_enable_ect_hyst"
R4 = ("the value extracted here is the stored number times 1, a temperature difference in °C; HP Tuners displays the value extracted here times 1.8 "
      "plus 32, in °F, which is the conversion of an absolute temperature applied to a temperature difference; as a difference in °F it would be "
      "the value extracted here times 1.8")                                                       # 05 R4, word for word
P19532 = "hpt_19532_pedal_progression_neutral_state"
ROLLBACK = {"2140": "hpt_2140_rollback_idle_disable_vss", "2141": "hpt_2141_rollback_idle_enable_vss", "2139": "hpt_2139_rollback_idle_rpm"}
GONE_C1 = {"2242": "hpt_2242_idle_predicted_prop_deadband", "2245": "hpt_2245_idle_integral_deadband"}
LIMIT_TEXTS = {                                                                                     # 04 §4.3, word for word
    "191": "Element 2 of the array at 0x06DCFC. Direct: read once, at 0x1AC050 in FUN_001abc44, which returns unless 215 (0x06E2C4) is 3. "
           "Inferred: that this mode is two turbos and that the element is Turbo B, from HP Tuners' names. Elements 1 and 2 hold the same value "
           "in every file, so the values cannot separate them.",
    "190": "Element 1 of the array at 0x06DCFC, reached only by index (FUN_001a368c). The name rests on elimination and on HP Tuners' order: "
           "element 0 is the array's first element (189 Turbo A1) and element 2 is the one used only when 215 is 3 (191); HP Tuners lists Turbo "
           "A2 between them. Elements 1 and 2 hold the same value in every file.",
    "5016": "One value throughout, the same in all seven files, so the comparison cannot identify it. Direct: FUN_0036b830 copies it to the "
            "divisor of wheel-speed channel A (FUN_0036aad4). Inferred: that the divisor is pulses per revolution, from HP Tuners' name. "
            "Unresolved: which channel is driven.",
    "5017": "One value throughout, the same in all seven files, so the comparison cannot identify it. Direct: FUN_0036b830 copies it to the "
            "divisor of wheel-speed channel B (FUN_0036b09c). Inferred: that the divisor is pulses per revolution, from HP Tuners' name. "
            "Unresolved: which channel is driven."}


def affine_case(v=10.0, shown=50.0, tolerance=0.05, d=None, fix=None, captured=True, kind="f"):
    """One made-up 2437 on a made-up operating system: stored v (float32), HP Tuners showing `shown` °F."""
    f = flash(lambda im: put(im, 0x060000, kind, v))
    d = {"defined_in": "Round 5", **definition(0x060000, "float32", [], id=AF, units="°C difference", evidence_kind=g.EVIDENCE_KINDS[0],
                                               code_references=["0x060000 32 bit"]), **(d or {})}
    fix = {"hpt": "1", "hpt_value": shown, "hpt_unit": "°F", "tolerance": tolerance, "identity": "firmware", **(fix or {})}
    ref = {"source": "", "calibration": "", "extra": [], "round1": {}, "digests": {}, "code_names": {}, "coverage": [], "tables": {"1": {"name": "T"}},
           "parameters": {d["id"]: fix}, "files": {f.sha: {"calibration": "file A", "tables": {}, "values": {d["id"]: shown}}} if captured else {}}
    return f, {"target_os": "99999999", "ecm_family": "E92", "parameters": [d]}, ref


def affine_result(*a, **k):
    f, defs, ref = affine_case(*a, **k)
    try:
        return g.run(f, defs, ref)[0]
    except g.Refusal as e:
        return {"hpTuners": "refused", "why": str(e)}


def refused_for(words, call):
    """Refused, and for the reason given: a refusal for another reason would hide what is tested."""
    try:
        call()
    except g.Refusal as e:
        return words in str(e)
    return False


def patched(name, value, call):
    """Runs call with one of the tool's lists changed, and puts the list back."""
    old = getattr(g, name)
    setattr(g, name, value)
    try:
        return call()
    finally:
        setattr(g, name, old)


def display_conversion_units():
    """T-AF-06, T-AF-07, T-AF-08, T-RB-02: a temperature difference is its own quantity; °C to °F and km/h to mph are the conversions there were."""
    c, near = g.convert, lambda a, b: abs(a - b) <= 1e-12 * max(1, abs(b))
    speed = {u: q for u, q in g.QUANTITY.items() if q[0] == "speed"}
    all_hold(("°C difference to °F difference is times 1.8", near(c(10.0, "°C difference", "°F difference"), 18.0)),
             ("no offset", c(0.0, "°C difference", "°F difference") == 0.0), ("negative", near(c(-5.0, "°C difference", "°F difference"), -9.0)),
             ("back again", near(c(18.0, "°F difference", "°C difference"), 10.0)), ("to itself", c(7.25, "°C difference", "°C difference") == 7.25),
             ("°C difference to °F refused", refused_for("no conversion", lambda: c(1.0, "°C difference", "°F"))),
             ("°C to °C difference refused", refused_for("no conversion", lambda: c(1.0, "°C", "°C difference"))),
             ("°F difference to °C refused", refused_for("no conversion", lambda: c(1.0, "°F difference", "°C"))),
             ("°C to °F unchanged", near(c(100.0, "°C", "°F"), 212.0) and near(c(-40.0, "°C", "°F"), -40.0)),
             ("speed units", speed == {"km/h": ("speed", 1, 0), "mph": ("speed", 1.609344, 0)}), ("km/h to mph", near(c(1.609344, "km/h", "mph"), 1.0)))


def display_conversion_compares_affinely():
    """T-AF-09, T-AF-10, T-AF-11, T-RB-04: agreement within the tolerance of value × 1.8 + 32 (2437) and of km/h in mph (a speed), on made-up numbers."""
    cases = []
    for v in (10.0, 0.0, -4.0, -40.0, 1e30, -1e30):
        x = struct.unpack(">f", struct.pack(">f", v))[0]
        e = x * 1.8 + 32.0
        shown = e + max(0.05, abs(e) * 1e-9)
        t = abs(e - shown)                                                       # exactly at the tolerance
        beyond = math.nextafter(shown, math.inf)                                 # one step further
        cases += [("%g at the tolerance" % v, affine_result(v, shown, t)["hpTuners"] == g.BY_CODE),
                  ("%g one step beyond" % v, affine_result(v, beyond, t)["hpTuners"] == g.DIFFERS),
                  ("%g below by the tolerance" % v, affine_result(v, e - t, t)["hpTuners"] == g.BY_CODE)]
        if abs(v) < 1e6:                                                         # T-AF-11: a true difference in °F is not what HP Tuners shows
            cases.append(("%g times 1.8 alone differs" % v, affine_result(v, x * 1.8, 0.05)["hpTuners"] == g.DIFFERS))
    for v in (float("nan"), float("inf"), float("-inf")):
        cases += [("stored %s refused" % v, affine_result(v)["hpTuners"] == "refused"), ("shown %s refused" % v, affine_result(10.0, v)["hpTuners"] == "refused")]
    d = {"id": "t", "units": "km/h", "evidence_kind": g.EVIDENCE_KINDS[0], "code_references": ["0x060000 32 bit"]}
    e = g.convert(3.0, "km/h", "mph")
    t = abs(e - 2.0)
    speed = lambda shown: affine_result(3.0, shown, t, d=d, fix={"hpt_unit": "mph"})["hpTuners"]
    cases += [("km/h at the tolerance", speed(2.0) == g.BY_CODE), ("km/h one step beyond", speed(math.nextafter(2.0, math.inf)) == g.DIFFERS),
              ("km/h shown in rpm", affine_result(3.0, 2.0, t, d=d, fix={"hpt_unit": "rpm"})["hpTuners"] == g.INCOMPLETE)]
    all_hold(*cases)


def display_conversion_is_checked():
    """T-AF-12 to T-AF-17, T-AF-20: what the input checks refuse, each for its own reason."""
    def checked(words, **k):
        f, defs, ref = affine_case(**{x: v for x, v in k.items() if x in ("d", "fix", "captured")})
        for change in k.get("then", ()):
            change(defs, ref)
        return refused_for(words, lambda: g.check_inputs(defs, ref))
    other = definition(0x060010, "uint16", [], id="t2", defined_in="Round 5")
    with_other = lambda key: (lambda defs, ref: (defs["parameters"].append(other), ref["parameters"].__setitem__("t2", {"hpt": "2", key: "x"})))
    f, defs, ref = affine_case()
    as_os = dict(defs, target_os=g.AFFINE_OS, parameters=[])
    twin = flash(lambda im: (put(im, 0x060000, "f", 10.0), put(im, 0x0C0000, "H", 1)))
    unread = g.run(twin, defs, ref)[0]
    rescaled, owner = dict(g.RESCALED, **{AF: (1.0, "°C difference")}), dict(g.OWNER_TOLERANCE, **{AF: (0.07, "°F")})
    add_2436 = dict(g.DISPLAY_AFFINE, hpt_2436_dod_enable_ect=g.DISPLAY_AFFINE[AF])
    f36, defs36, ref36 = affine_case(d={"id": "hpt_2436_dod_enable_ect", "units": "°C"})
    all_hold(("the case itself passes", lambda: g.check_inputs(defs, ref) is None),
             *(("shown in %s" % u, checked("needs one value of HP Tuners in °F", fix={"hpt_unit": u})) for u in ("°C", "°F difference", "K", "")),
             ("no value of HP Tuners", checked("needs one value", then=[lambda d, r: r["parameters"][AF].pop("hpt_value")])),
             *(("defined in %s" % u, checked("a display conversion from °C difference", d={"units": u})) for u in ("°C", "°F", "°F difference", "")),
             *(("reference key %s on 2437" % key, checked("names a display conversion", fix={key: "x"})) for key in sorted(g.AFFINE_KEYS)),
             *(("reference key %s on another setting" % key, checked("names a display conversion", then=[with_other(key)])) for key in sorted(g.AFFINE_KEYS)),
             *(("reference key %s at the top" % key, checked("names a display conversion", then=[lambda d, r, key=key: r.__setitem__(key, {})])) for key in sorted(g.AFFINE_KEYS)),
             ("a table", checked("single value", d={"dimensions": [2]})),
             ("a setting with an axis", checked("single value", d={"dimensions": [3], "axes": {"x": memory(0x060100, "uint16", 3)}})),
             ("not defined on its operating system", refused_for("not defined", lambda: g.check_inputs(as_os, None))),
             ("not defined, named by the reference", refused_for("not defined", lambda: g.check_inputs(dict(defs, parameters=[]), ref))),
             ("also rescaled", patched("RESCALED", rescaled, lambda: refused_for("another rule", lambda: g.check_inputs(defs, ref)))),
             ("also an owner tolerance", patched("OWNER_TOLERANCE", owner, lambda: refused_for("another rule", lambda: g.check_inputs(defs, ref)))),
             *(("identity %s" % i, checked("identified by firmware code", fix={"identity": i})) for i in (None, "weak", "shared", "")),
             ("identity left out", checked("identified by firmware code", then=[lambda d, r: r["parameters"][AF].pop("identity")])),
             ("an inheritance record", checked("no inheritance record", then=[lambda d, r: r["digests"].__setitem__(AF, [])])),
             ("without one, no file inherits", (unread["hpTuners"], unread["comparison"]["evidence"]) == (g.BY_CODE_UNREAD, "none")),
             ("uncaptured: where compared", unread["displayConversion"] == "where compared: " + R4),
             ("2436 added to the list (°C)", patched("DISPLAY_AFFINE", add_2436, lambda: refused_for("a display conversion from °C difference", lambda: g.check_inputs(defs36, ref36)))))


def display_conversion_is_described():
    """T-AF-01, T-AF-03, T-AF-05 and T-AF-21 on made-up numbers: one part, the field, the text; the conversion can only limit a confirmation, never make one."""
    i = affine_result()
    part = [p for p in i["comparison"]["parts"] if p["part"] == "values unit"]
    plain = affine_result(d={"id": "t"})                                       # the same numbers, a setting not in the list: no conversion
    f, defs, ref = affine_case(fix={"identity": None})
    confirmed = patched("check_inputs", lambda *a: None, lambda: g.run(f, defs, ref)[0])     # a test-only identity of None (SC-9)
    limit = "values unit: %s (%s)" % (g.DISPLAY_CONVERSION, R4)
    unchecked = lambda **k: patched("check_inputs", lambda *a: None, lambda: g.run(*affine_case(**k))[0])        # R3 without the input checks of R8
    as_difference = unchecked(shown=18.0, fix={"hpt_unit": "°F difference"})       # 10 °C difference shown as 18 °F difference: the existing rule
    as_absolute = unchecked(d={"units": "°C"})                                      # 10 °C shown as 50 °F: the existing rule
    rule_used = lambda i: any(p["result"] == g.DISPLAY_CONVERSION for p in i["comparison"]["parts"]) or i["displayConversion"]
    all_hold(("by code", i["hpTuners"] == g.BY_CODE), ("one values unit part, the conversion", part == [{"part": "values unit", "result": g.DISPLAY_CONVERSION, "detail": R4}]),
             ("the field", i["displayConversion"] == R4), ("no limitation, nothing unverified", i["limitations"] == [] and i["notVerified"] == []),
             ("for information", "; for information: " + limit in i["compared"]), ("exact: no tolerance named", i["compared"].startswith("HP Tuners shows 50 °F; for information")),
             ("near: the tolerance named", "values within 0.05 °F" in affine_result(10.0, 50.04)["compared"]), ("in QUALIFIES, not in DESCRIBES", g.DISPLAY_CONVERSION in g.QUALIFIES and g.DISPLAY_CONVERSION not in g.DESCRIBES),
             ("another setting is not converted", plain["hpTuners"] == g.INCOMPLETE and "no conversion" in plain["compared"] and plain["displayConversion"] == ""),
             ("confirmed only with the limitation", (confirmed["hpTuners"], confirmed["limitations"], confirmed["notVerified"]) == (LIMITED, [limit], [])),
             ("without a reference: where compared", g.run(f, defs, None)[0]["displayConversion"] == "where compared: " + R4),
             ("R3: shown in °F difference, the rule is not used", as_difference["hpTuners"] == g.BY_CODE and not rule_used(as_difference)),
             ("R3: defined in °C, the rule is not used", as_absolute["hpTuners"] == g.BY_CODE and not rule_used(as_absolute)))


def display_conversion_is_written():
    """T-AF-02, T-AF-05 and 05 R6: the field in calibrations.csv (the last column), extraction.json and report.html; empty for every other setting."""
    f, defs, ref = affine_case()
    defs["parameters"].append(definition(0x060010, "uint16", [], id="t2", defined_in="Round 5"))
    with tempfile.TemporaryDirectory() as folder:
        code, said = tool(folder, defs, ref, image=f)
        out = pathlib.Path(folder) / "o"
        rows = list(csv.reader(open(out / "calibrations.csv", encoding="utf-8-sig", newline="")))
        doc = json.loads((out / "extraction.json").read_text(encoding="utf-8"))
        page = (out / "report.html").read_text(encoding="utf-8")
        items = g.run(f, defs, ref)
        checked = g.check_written(out, items) is None
        shown_data = json.loads(re.search(r'<script type="application/json" id="d">(.*?)</script>', page, re.S).group(1))
        tab = shown_data["ui"]["tabs"]["calibrations"][1:3]
        text = (out / "calibrations.csv").read_text(encoding="utf-8-sig")
        (out / "calibrations.csv").write_text(text.replace(R4, ""), encoding="utf-8-sig")                 # a field lost after writing
        lost = refused_for("display conversions written", lambda: g.check_written(out, items))
    by = {r[0]: r for r in rows[1:]}
    all_hold(("written", code in (0, None)), ("last column", rows[0][-1] == "displayConversion"), ("csv", by[AF][-1] == R4 and by["t2"][-1] == ""),
             ("json", {c["id"]: c["displayConversion"] for c in doc["calibrations"]} == {AF: R4, "t2": ""}),
             ("report column", "HP Tuners display" in page), ("report text", R4 in page or json.dumps(R4)[1:-1] in page),
             ("read back", checked), ("a lost field is noticed", lost), ("version", doc["snapshot"]["toolVersion"] == "0.9.1"),
             ("report: the column after Unit, under its heading", tab[0].index("displayConversion") == tab[0].index("unit") + 1 and len(tab[0]) == len(tab[1])
              and tab[1][tab[0].index("displayConversion")] == "HP Tuners display"),
             ("report: the field for 2437 alone", {c["id"]: c["displayConversion"] for c in shown_data["calibrations"]} == {AF: R4, "t2": ""}))


def one_place_each(defs):
    """T-RB-08: the places held by more than one active setting."""
    seen = collections.Counter(int(d["cpu_address"], 16) for d in defs["parameters"])
    return sorted(a for a, n in seen.items() if n > 1)


def c1_definitions_differ_only_as_listed(p):
    """T-AX-01, T-AX-02, T-AX-03: the definitions differ from the accepted r6b only as 04 A1 to A15 says, field by field."""
    old = {d["id"]: d for d in json.loads((LOCAL / "definitions-r6b.json").read_text(encoding="utf-8"))["parameters"]}
    now = {d["id"]: d for d in p.defs["parameters"]}
    flat = lambda d: {**{k: v for k, v in d.items() if k != "axes"}, **{"axes.%s.%s" % (r, k): v for r, a in (d.get("axes") or {}).items() for k, v in a.items()}}
    assert old.keys() - now.keys() == set(GONE_C1.values()) and now.keys() - old.keys() == set(ROLLBACK.values()) | {AF}
    for k in old.keys() & now.keys():
        a, b = flat(old[k]), flat(now[k])
        diff = {x for x in a.keys() | b.keys() if a.get(x) != b.get(x)}
        want = set()
        if k in UNTRACED_AXES:
            want = {"axes.%s.ghidra_axis_verified" % UNTRACED_AXES[k], "evidence"} | ({"axes.x.ghidra_axis_verified", "axes.x.source"} if k == P19532 else set())
            assert now[k]["evidence"].startswith(old[k]["evidence"] + " Group C: "), k
        assert diff == want, (k, sorted(diff ^ want))
    assert all(now[k]["axes"][r]["ghidra_axis_verified"] is True for k, r in UNTRACED_AXES.items())
    x, was = now[P19532]["axes"]["x"], old[P19532]["axes"]["x"]
    assert (x["source"], was["source"], x["cpu_address"]) == ("firmware", "found by its values", "0x068320")
    assert {k: v for k, v in x.items() if k not in ("source", "ghidra_axis_verified")} == {k: v for k, v in was.items() if k not in ("source", "ghidra_axis_verified")}


def c1_axis_results(p):
    """T-AX-04: in each captured file the seven are confirmed without a limitation; 19532 keeps one, SCALED (D-B1)."""
    for sha in p.ref["files"]:
        items = p.items[sha]
        for k in UNTRACED_AXES:
            if k != P19532:
                plain = g.CORRECTED if p.ref["parameters"][k].get("correction") else g.CONFIRMED          # 12541 keeps its earlier correction
                assert (items[k]["hpTuners"], items[k]["limitations"], items[k]["notVerified"]) == (plain, [], []), (k, items[k]["hpTuners"])
        i = items[P19532]
        assert i["hpTuners"] == LIMITED and len(i["limitations"]) == 1 and i["limitations"][0].startswith("values: %s (" % g.SCALED) and not i["notVerified"]


def c1_inheritance_records(p):
    """T-IN-01, T-IN-02, T-IN-03: four records differ, all of 19532; each is what support() gives on its own file after a direct comparison."""
    flat = lambda ds: {(k, n): r for k, v in ds.items() for n, r in enumerate(v)}
    a, b = flat(json.loads((LOCAL / "hpt-reference-r6c.json").read_text(encoding="utf-8"))["digests"]), flat(p.ref["digests"])
    assert a.keys() == b.keys() and len(a) == 1111
    assert {key for key in a if a[key] != b[key]} == {(P19532, n) for n in range(4)}
    by = {f.sha: f for f in p.flashes}
    for n in range(4):
        was, now = a[(P19532, n)], b[(P19532, n)]
        assert now["data"] != was["data"] and all(now[x] == was[x] for x in ("evidence", "calibration", "file"))
        sha, fix = now["file"], p.ref["parameters"][P19532]
        item = p.items[sha][P19532]
        assert (item["comparison"]["evidence"], item["hpTuners"]) == ("direct", LIMITED)
        assert g.support(item, g.prepared(by[sha], fix), p.ref["files"][sha], sha, by[sha].os) == now
    unread = [sha for sha in p.items if sha not in p.ref["files"]]
    assert len(unread) == 3
    for sha in unread:
        i = p.items[sha][P19532]
        assert (i["hpTuners"], i["comparison"]["evidence"], len(i["limitations"])) == (IDENTICAL_LIMITED, "inherited", 1)


def c1_old_records_fail(p):
    """T-IN-04: with the four old records, the files without a capture do not inherit 19532, and 601 settings are confirmed in them."""
    old = json.loads((LOCAL / "hpt-reference-r6c.json").read_text(encoding="utf-8"))["digests"][P19532]
    ref = dict(p.ref, digests={**p.ref["digests"], P19532: old})
    for f in p.flashes:
        if f.sha not in p.ref["files"]:
            items = g.run(f, p.defs, ref)
            assert {i["id"]: i for i in items}[P19532]["hpTuners"] == g.NOT_COMPARED
            assert g.summary(items, False)["settings"]["confirmedInAll"] == 601


def c1_one_changed_byte(p):
    """T-IN-05: one stored byte of 19532 changed in memory (no file is written, so no modified flash image exists) breaks inheritance for that file only."""
    f = next(f for f in p.flashes if f.sha not in p.ref["files"])
    data = bytearray(f.data)
    data[int(p.items[f.sha][P19532]["fileOffset"], 16)] ^= 1
    items = {i["id"]: i for i in g.run(g.Flash(bytes(data)), p.defs, p.ref)}
    assert items[P19532]["hpTuners"] == g.NOT_COMPARED
    assert [k for k in items if items[k] != p.items[f.sha][k]] == [P19532]
    assert all(p.items[s][P19532]["hpTuners"] == IDENTICAL_LIMITED for s in p.items if s not in p.ref["files"])


def c1_coverage_classes(p):
    """T-CN-02: 610 confirmed, 421 identified by firmware code, 16 not proven, 93 missing, 3 patches, 1,143 in all (D-C2 approved)."""
    kind = lambda s: ("confirmed" if s in (g.CONFIRMED, g.SHARED, g.LIMITED) else "code" if s == g.BY_CODE else "weak" if s == g.AGREES
                      else "patch" if s.startswith("HP Tuners operating system patch") else "missing")
    got = collections.Counter(kind(c["state"]) for c in p.ref["coverage"])
    assert got == {"confirmed": 610, "code": 421, "weak": 16, "missing": 93, "patch": 3}, got


def baseline_061_is_kept(p):
    """T-CN-03 as corrected (02 SC-3): every field of every setting of the accepted 0.6.1 in all ten files. Only the settings in GROUP_C change, each in
    exactly the fields listed; two are taken out and four added, in one block before the five extra definitions. displayConversion is on every setting."""
    seen = collections.defaultdict(set)
    for sha, before in saved(BASELINE_061, "0.6.1", 1069).items():
        now = p.items[sha]
        assert [i["id"] for i in before if GROUP_C.get(i["id"]) != "(removed)"] == [k for k in now if GROUP_C.get(k) != "(new)"]
        at = [n for n, k in enumerate(now) if GROUP_C.get(k) == "(new)"]
        assert len(at) == 4 and at == list(range(at[0], at[0] + 4)) and len(now) - at[-1] - 1 == 5
        for was in before:
            if GROUP_C.get(was["id"]) == "(removed)":
                assert was["id"] not in now
                continue
            i = now[was["id"]]
            assert GROUP_C_FIELDS <= i.keys() and i["displayConversion"] == ""
            seen[was["id"]] |= set(changed(was, {k: v for k, v in i.items() if k not in GROUP_C_FIELDS}))
    assert {k for k in seen if seen[k]} <= {k for k, v in GROUP_C.items() if isinstance(v, set)}
    listed = {k: v for k, v in GROUP_C.items() if isinstance(v, set)}
    assert {k: seen[k] for k in listed} == listed, sorted(k for k in listed if seen[k] != listed[k])


def c1_rollback_idle(p):
    """T-RB-01, T-RB-05, T-RB-06, T-RB-09: 2140 and 2141 in mph through km/h, 2139 in rpm; all by firmware code; their evidence as 03 classes it."""
    for sha, items in p.items.items():
        for h, k in ROLLBACK.items():
            i = items[k]
            if sha not in p.ref["files"]:
                assert i["hpTuners"] == g.BY_CODE_UNREAD, (h, i["hpTuners"])
                continue
            assert i["hpTuners"] == g.BY_CODE and i["unit"] == ("rpm" if h == "2139" else "km/h"), (h, i["hpTuners"])
            if h != "2139":
                assert " mph" in i["compared"] and {"part": "values unit", "result": "agrees", "detail": "HP Tuners shows mph, here km/h"} in i["comparison"]["parts"]
    fix = p.ref["parameters"][ROLLBACK["2139"]]
    assert fix["identity"] == "firmware" and "cannot identify it" in fix["limit"]
    f = next(f for f in p.flashes if f.sha in p.ref["files"])
    for other in (None, "weak"):                                     # the result follows the identity: this test would see another one
        ref = dict(p.ref, parameters={**p.ref["parameters"], ROLLBACK["2139"]: {**fix, "identity": other}})
        assert {i["id"]: i for i in g.run(f, p.defs, ref)}[ROLLBACK["2139"]]["hpTuners"] in (g.CONFIRMED, g.AGREES)
    for k in ROLLBACK.values():
        e = p.defined[k]["evidence"]
        assert all(w in e for w in ("FUN_0031115c", "r15-0xCE4", "FUN_00369600", "FUN_0030d5e0", "Direct firmware evidence", "Native corroboration", "Not traced")), k
        assert p.defined[k]["evidence_kind"] == g.EVIDENCE_KINDS[0] and p.defined[k]["code_references"], k


def c1_two_settings_out(p):
    """T-RB-07, T-RB-08: 2242 and 2245 are out; 0x0A2474 is 2141's alone and 0x0A2468 no one's; with 2245 put back the check finds the shared place."""
    assert not set(GONE_C1.values()) & (p.defined.keys() | p.ref["parameters"].keys())
    rows = {str(c["id"]): c for c in p.ref["coverage"]}
    assert all((rows[h]["state"], rows[h]["extractedAs"], rows[h]["identifiedBy"]) == ("not located", "", "") for h in GONE_C1)
    at = lambda a: [d["id"] for d in p.defs["parameters"] if int(d["cpu_address"], 16) == a]
    assert at(0x0A2474) == [ROLLBACK["2141"]] and at(0x0A2468) == [] and one_place_each(p.defs) == []
    old = json.loads((LOCAL / "definitions-r6b.json").read_text(encoding="utf-8"))["parameters"]
    assert one_place_each(dict(p.defs, parameters=p.defs["parameters"] + [d for d in old if d["id"] == GONE_C1["2245"]])) == [0x0A2474]
    kept = json.loads((LOCAL / "research-record-r7.json").read_text(encoding="utf-8"))["entries"]
    assert {e["hptId"] for e in kept} >= set(GONE_C1) and all(e["definition"]["id"] == GONE_C1[e["hptId"]] for e in kept if e["hptId"] in GONE_C1)


def c1_display_conversion(p):
    """T-AF-01, T-AF-03, T-AF-04, T-AF-05, T-AF-08, T-AF-17, T-AF-22 on the ten files."""
    assert AF not in p.ref["digests"]
    for sha, items in p.items.items():
        i = items[AF]
        if sha in p.ref["files"]:
            parts = [x for x in i["comparison"]["parts"] if x["part"] == "values unit"]
            assert i["hpTuners"] == g.BY_CODE and i["displayConversion"] == R4 and parts == [{"part": "values unit", "result": g.DISPLAY_CONVERSION, "detail": R4}]
            assert not i["limitations"] and not i["notVerified"] and "for information: values unit: %s (%s)" % (g.DISPLAY_CONVERSION, R4) in i["compared"]
            e = items["hpt_2436_dod_enable_ect"]
            assert e["hpTuners"] == g.CONFIRMED and {"part": "values unit", "result": "agrees", "detail": "HP Tuners shows °F, here °C"} in e["comparison"]["parts"]
        else:
            assert (i["hpTuners"], i["displayConversion"]) == (g.BY_CODE_UNREAD, "where compared: " + R4)
        assert [k for k, x in items.items() if x["displayConversion"]] == [AF]
        assert g.summary(list(items.values()), sha in p.ref["files"]) == g.summary([x for k, x in items.items() if k != AF], sha in p.ref["files"])


def c1_evidence_texts(p):
    """T-EV-01, T-EV-02, T-EV-03: the four limit texts of 04 §4.3, word for word; identities and results unchanged; no claim beyond the code."""
    old = json.loads((LOCAL / "hpt-reference-r6c.json").read_text(encoding="utf-8"))["parameters"]
    rows = {str(c["id"]): c for c in p.ref["coverage"]}
    for h, text in LIMIT_TEXTS.items():
        k = rows[h]["extractedAs"]
        fix = p.ref["parameters"][k]
        assert fix["limit"] == text and fix.get("identity") == old[k].get("identity") == ("firmware" if h in ("190", "191") else "weak"), h
        assert not re.search(r"(?i)\bpro(of|ve|ven)\b", text), h
        for s in re.split(r"(?<=\.) ", text):
            if re.search(r"pulses per rev|Turbo (A2|B)", s):
                assert re.search(r"Inferred|rests on|HP Tuners", s), (h, s)
        for sha in p.items:
            assert p.items[sha][k]["hpTuners"] == p.as061[sha][k]["hpTuners"], h


C1_SYNTHETIC = [display_conversion_units, display_conversion_compares_affinely, display_conversion_is_checked, display_conversion_is_described,
                display_conversion_is_written]
def on_070(test):
    """Group C2: the tests of group C1's data read group C1's own files (r7), which 0.8.0 keeps unchanged, and the settings as 0.7.0 gave them (as_070);
    group C2's are read by the tests of group C2."""
    def run(p):
        with demand_081():
            return test(p.v070)
    run.__name__ = test.__name__
    return run


@contextlib.contextmanager
def demand_081():
    """The files before group C3 give the driver demand tables in N·m where the flag is 0; their tests run with the exception as it was then."""
    now = g.DEMAND["values unit"]
    g.DEMAND["values unit"] = ("N·m", "N·m at the axle")
    try:
        yield
    finally:
        g.DEMAND["values unit"] = now


def on_081(test):
    """Group C3: the tests of group C2's data and of 0.8.1 read their own files (r8b), which 0.9.0 keeps unchanged, and the settings as 0.8.1 gave them."""
    def run(p):
        with demand_081():
            return test(p.v081)
    run.__name__ = test.__name__
    return run


C1_PRIVATE = [on_070(t) for t in (c1_definitions_differ_only_as_listed, c1_axis_results, c1_inheritance_records, c1_old_records_fail, c1_one_changed_byte,
              c1_coverage_classes, baseline_061_is_kept, c1_rollback_idle, c1_two_settings_out, c1_display_conversion, c1_evidence_texts)]
SYNTHETIC += C1_SYNTHETIC



# --- group C2 (0.8.0): GM-E92-Group-C2-Consolidated-Research 03 and 07 -----------------------------------------------------------------------------

C2_NEW = {"2242": ("hpt_2242_idle_predicted_prop_deadband", "0x0A2E0C", 10.0), "2245": ("hpt_2245_idle_integral_deadband", "0x06E1F4", 3.0)}
C2_8143 = "hpt_8143_diagnostic_minimum_voltage_low"
C2_CN = "the code contradicts the name"                                                     # owner decision D-1, option A
C2_R8 = {"8a2164ceffcf": "d67ee34ae82cbe99b89c7a025801d8d410d00da1f7f29a80c9acd368cb2416f9",   # 03 §1.7; replaced in 0.8.1 (F-1) by F1_R8B
         "f38ee864bf3f": "ef570461659ba0c35aaed8e6e3f50a24956eb4610d74cf71e5c7d0c61030941d",
         "53cb9daf1737": "57654d35a97d4fa2f2d3568cfb5e632193f8c214104219979c56f93c103e370c",
         "1896370a5b63": "7874713b50c42000cfe97298928d63b8b3e1feda17e35836100d74ed2fcb3fde"}
F1_R8B = {"8a2164ceffcf": "89588c2dbc2535e373b1b101ed928b79744f704b18691ee60ff9a579b71a9552",  # the records with the corrected scaling formula
          "f38ee864bf3f": "e4309d0447ce83d9f4df507d0570b3131acc0bbcffa0b58da4c1697671e5883c",
          "53cb9daf1737": "b3f3cf7c42987200d5ad4bf2d38838058bdcb341decff761a59f409adf7b2109",
          "1896370a5b63": "ed9c05ef31f57947f6f73b04d59e00306880845a30b7c9f2fd7b679c6beb8c28"}


def c2_scalar(v, captured=1.5):
    item = {"id": "t", "values": [[[v]]], "size": "1", "axes": {}, "unit": "", "scale": 1.0, "offset": 0.0}
    return g.settle(item, {"hpt_value": 1.5, "tolerance": 0.05}, captured)


def c2_table(v, k="t"):
    item = {"id": k, "values": [[[1.5, 1.5], [v, 1.5]]], "size": "2 x 2", "axes": {}, "unit": "", "scale": 0.25, "offset": 0.0}
    return g.compare(item, {"cells": [[1.5, 1.5], [1.5, 1.5]], "x": [], "y": [], "unit": "", "xUnit": "", "yUnit": ""})


def c2_nonfinite_scalar():
    """S-1 to S-5 and S-11 (T-9, T-10): a non-finite extracted value is refused in settle(), naming the setting; finite ones as 0.7.0."""
    inf = float("inf")
    all_hold(("S-1 agrees", c2_scalar(1.5)["result"] == g.CONFIRMED), ("S-2 differs", c2_scalar(-1.5)["result"] == g.DIFFERS),
             *(("S-%d %s refused" % (n, v), refused_for("t: %s is not a finite number" % v, lambda v=v: c2_scalar(v)))
               for n, v in ((3, float("nan")), (4, inf), (5, -inf))),
             ("S-11 captured NaN refused", refused_for("t: nan is not a finite number", lambda: c2_scalar(1.5, float("nan")))))


def c2_nonfinite_table():
    """S-6 to S-10 and S-12 (T-9b, T-10b): a non-finite extracted cell is refused in compare(), before the RESCALED path; finite ones as 0.7.0."""
    inf = float("inf")
    values = lambda found: [x for x in found if "values" in x]
    all_hold(("S-6 agrees", values(c2_table(1.5)) == []), ("S-7 differs", values(c2_table(-1.5)) == ["1 of 4 values differ"]),
             *(("S-%d %s refused" % (n, v), refused_for("t: %s is not a finite number" % v, lambda v=v: c2_table(v)))
               for n, v in ((8, float("nan")), (9, inf), (10, -inf))),
             ("S-12 rescaled refused", refused_for("%s: nan is not a finite number" % P19532, lambda: c2_table(float("nan"), P19532))))


def baseline_070_is_kept(p):
    """T-11: every field of every setting of the accepted 0.7.0 in all ten files. Only the settings in GROUP_C2 change, each in exactly the fields listed;
    one is taken out and two added, in one block before the five extra definitions. No extracted value, axis, scale or stored number changes."""
    seen = collections.defaultdict(set)
    for sha, before in saved(BASELINE_070, "0.7.0", 1071).items():
        now = p.items[sha]
        assert [i["id"] for i in before if GROUP_C2.get(i["id"]) != "(removed)"] == [k for k in now if GROUP_C2.get(k) != "(new)"]
        at = [n for n, k in enumerate(now) if GROUP_C2.get(k) == "(new)"]
        assert len(at) == 2 and at == [at[0], at[0] + 1] and len(now) - at[-1] - 1 == 5
        for was in before:
            if GROUP_C2.get(was["id"]) == "(removed)":
                assert was["id"] not in now
                continue
            seen[was["id"]] |= {f.split(".")[0] for f in changed(was, now[was["id"]])}
            assert all(was[f] == now[was["id"]][f] for f in ("values", "stored", "axes", "scale", "offset", "size")), was["id"]
    listed = {k: v for k, v in GROUP_C2.items() if isinstance(v, set)}
    assert {k for k in seen if seen[k]} <= listed.keys()
    assert {k: seen[k] for k in listed} == listed, sorted(k for k in listed if seen[k] != listed[k])


def c2_idle_deadbands(p):
    """T-1, T-2: 2242 at 0x0A2E0C, 10 rpm, and 2245 at 0x06E1F4, 3 rpm, in all ten files; identified by firmware code where compared."""
    for h, (k, at, value) in C2_NEW.items():
        d = p.defined[k]
        assert (d["cpu_address"], d["data_type"], g.UNITS.get(d["units"], d["units"])) == (at, "float32", "rpm") and p.ref["parameters"][k]["identity"] == "firmware"
        for sha, items in p.items.items():
            i = items[k]
            assert i["values"] == [[[value]]] and i["hpTuners"] == (g.BY_CODE if sha in p.ref["files"] else g.BY_CODE_UNREAD), (h, i["hpTuners"])
    assert all(w in p.defined[C2_NEW["2242"][0]]["evidence"] for w in ("0x313462", "0x31347C", "0x313474"))
    assert all(w in p.defined[C2_NEW["2245"][0]]["evidence"] for w in ("0x313B70", "0x30E6F4", "r15+0x1EE0"))


def c2_front_wheel_drive(p):
    """T-3: 438 from 0x0668B4, uint8, 0 (Disable) in all ten files, identified by firmware code; nothing reads 0x04808E."""
    k = "hpt_438_front_wheel_drive"
    assert (p.defined[k]["cpu_address"], p.defined[k]["data_type"]) == ("0x0668B4", "uint8")
    assert not [d["id"] for d in p.defs["parameters"] + p.ref["extra"] if int(d["cpu_address"], 16) == 0x04808E]
    for sha, items in p.items.items():
        assert items[k]["values"] == [[[0]]] and items[k]["hpTuners"] == (g.BY_CODE if sha in p.ref["files"] else g.BY_CODE_UNREAD)


def c2_8143_withdrawn(p):
    """T-4: no definition reads 0x044F9C; coverage extractedAs is empty with the D-1 label, which is not the Round 6 label; no voltage for 0x044F9C."""
    assert not [d["id"] for d in p.defs["parameters"] + p.ref["extra"] if int(d["cpu_address"], 16) == 0x044F9C]
    assert C2_8143 not in p.ref["parameters"] and all(C2_8143 not in f["values"] for f in p.ref["files"].values())
    row = next(c for c in p.ref["coverage"] if str(c["id"]) == "8143")
    assert (row["extractedAs"], row["state"]) == ("", C2_CN) and "(Round 6)" not in row["state"]
    assert sum(c["state"] == "the code contradicts the name (Round 6)" for c in p.ref["coverage"]) == 7
    assert all(C2_8143 not in items for items in p.items.values())
    kept = json.loads((LOCAL / "research-record-r8.json").read_text(encoding="utf-8"))["entries"]
    assert [e["definition"]["cpu_address"] for e in kept if e["hptId"] == "8143"] == ["0x044F9C"]


def c2_8149(p):
    """T-5: 8149 agrees, not proven; its evidence names the enabling dwell and says the identity rests on the value."""
    k = "hpt_8149_diagnostic_boost_voltage_max_time"
    assert next(c["state"] for c in p.ref["coverage"] if str(c["id"]) == "8149") == g.AGREES and p.ref["parameters"][k]["identity"] == "weak"
    assert "enabling dwell" in p.defined[k]["evidence"] and "rests on the value" in p.defined[k]["evidence"] and "rests on the value" in p.ref["parameters"][k]["limit"]
    assert all(items[k]["hpTuners"] == g.AGREES for sha, items in p.items.items() if sha in p.ref["files"])


def c2_19532_unit(p):
    """T-6: N·m in all ten files, no by_flag and no axle wording, scale 0.25 and int16 kept, RESCALED kept, SCALED in all seven captures; the limit says
    engine N·m and keeps the D-B1 sentence."""
    d, fix = p.defined[P19532], p.ref["parameters"][P19532]
    assert (d["units"], d["scale"], d["data_type"]) == ("Nm", 0.25, "int16") and "by_flag" not in json.dumps(d) and g.RESCALED[P19532] == (0.25, "")
    assert "engine torque" in fix["limit"] and "(Round 6, owner decision D-B1)" in fix["limit"] and "axle" not in fix["limit"]
    for sha, items in p.items.items():
        i = items[P19532]
        assert i["unit"] == "N·m" and "axle" not in i["limit"] and i["values"] == p.as070[sha][P19532]["values"]
        if sha in p.ref["files"]:
            assert i["hpTuners"] == LIMITED and [x for x in i["limitations"] if x.startswith("values: ")] == [
                "values: %s (%s)" % (g.SCALED, g.scale_words(0.25, 0.0, "N·m", 0.25, ""))]


def c2_19532_inheritance(p):
    """T-6b: the four records hold the data digests of 0.8.1 (F-1; those of 03 §1.7 bound the stale formula) and the unchanged evidence digests; the 0.7.0 data digests are gone; the three
    uncaptured files inherit 19532 with SCALED; the other 1,107 records, 19049's among them, are unchanged; with the 0.7.0 records none inherits."""
    old = json.loads((LOCAL / "hpt-reference-r7.json").read_text(encoding="utf-8"))["digests"]
    now = p.ref["digests"]
    assert {r["file"][:12]: r["data"] for r in now[P19532]} == F1_R8B and [r["evidence"] for r in now[P19532]] == [r["evidence"] for r in old[P19532]]
    assert not {r["data"] for r in old[P19532]} & {r["data"] for r in now[P19532]}
    assert {k: v for k, v in now.items() if k != P19532} == {k: v for k, v in old.items() if k != P19532} and len(now["hpt_19049_speed_limit_axle_torque"]) == 3
    unread = [f for f in p.flashes if f.sha not in p.ref["files"]]
    assert len(unread) == 3
    for f in unread:
        i = p.items[f.sha][P19532]
        assert (i["hpTuners"], i["comparison"]["evidence"], len(i["limitations"])) == (IDENTICAL_LIMITED, "inherited", 1)
        ref = dict(p.ref, digests={**now, P19532: old[P19532]})
        assert {x["id"]: x for x in g.run(f, p.defs, ref)}[P19532]["hpTuners"] == g.NOT_COMPARED


def c2_types_and_texts(p):
    """T-7: 189 and 190 int16, 191 int16; values unchanged; 190 cites 0x1A36F2, not 0x1A36EE; 191 keeps Direct and Inferred apart; 5016 and 5017 cite
    their loads and the 0.95 scale 0x0492DC."""
    by = lambda h: next(c["extractedAs"] for c in p.ref["coverage"] if str(c["id"]) == h)
    assert [p.defined[by(h)]["data_type"] for h in ("189", "190", "191")] == ["int16"] * 3
    for sha in p.items:
        assert all(p.items[sha][by(h)]["values"] == p.as070[sha][by(h)]["values"] for h in ("189", "190", "191"))
    e190, e191 = p.defined[by("190")]["evidence"], p.defined[by("191")]["evidence"]
    assert "0x1A36F2" in e190 and "0x1A36EE" not in e190
    assert "Direct:" in e191 and "Inferred:" in e191 and e191.index("Direct:") < e191.index("Inferred:") and "twin" not in e191.lower()
    assert "two turbos" not in e191[:e191.index("Inferred:")]
    for h, at in (("5016", "0x36B868"), ("5017", "0x36B87E")):
        assert at in p.defined[by(h)]["evidence"] and "0x0492DC" in p.defined[by(h)]["evidence"] and "0.95" in p.defined[by(h)]["evidence"], h


def c2_counts(p):
    """T-8 (D-2 accepted): 425 identified by firmware code, 13 not proven, 61 not located, 92 missing in all (not located among them), 610 confirmed,
    3 patches, 1,143 IDs; 1,048 IDs extracted by 1,072 active definitions."""
    kind = lambda s: ("confirmed" if s in (g.CONFIRMED, g.SHARED, g.LIMITED) else "code" if s == g.BY_CODE else "weak" if s == g.AGREES
                      else "patch" if s.startswith("HP Tuners operating system patch") else "missing")
    got = collections.Counter(kind(c["state"]) for c in p.ref["coverage"])
    assert got == {"confirmed": 610, "code": 425, "weak": 13, "missing": 92, "patch": 3}, got
    assert sum(c["state"] == "not located" for c in p.ref["coverage"]) == 61 and len(p.ref["coverage"]) == 1143
    assert sum(1 for c in p.ref["coverage"] if c["extractedAs"]) == 1048 and len(p.defined) == 1072


def c2_identity_area(p):
    """T-12: no definition reads below 0x040000, and reading there is refused."""
    assert min(int(d["cpu_address"], 16) for d in p.defined.values()) >= 0x040000
    assert refused_for("identity of the ECU", lambda: p.flashes[0].read(0x020000, "B"))


def c2_register(p):
    """T-13: the C2-06 row of the backlog names the four D-B2 places and no longer the old register addresses."""
    text = (ROOT / "ENGINEERING_BACKLOG.md").read_text(encoding="utf-8")
    row = re.search(r"C2-06:(.*?)(?=\n\s*- C2-07)", text, re.S).group(1)
    assert all(a in row for a in ("0x0818A0", "0x0AA24E", "0x0AA262", "0x08EDF6")) and not re.search(r"0x074F6C|0x074FBA|0x075008|0x075056", row)


def c2_2456(p):
    """T-14 (D-2 accepted): identified by firmware code; the evidence names the leaf at 0x354E98, the 0.0125 step, the reset in FUN_0035411c and the
    inhibit at 0x355544, and not FUN_00354df4 as the user."""
    k = "hpt_2456_dod_fuel_cut_delay"
    e = p.defined[k]["evidence"]
    assert all(w in e for w in ("0x354E98", "0.0125", "FUN_0035411c", "0x355544")) and "after FUN_00354df4" in e and "in FUN_00354df4" not in e
    assert p.ref["parameters"][k]["identity"] == "firmware" and next(c["state"] for c in p.ref["coverage"] if str(c["id"]) == "2456") == g.BY_CODE


def c2_8056(p):
    """T-15: agrees, not proven; the text names the ECT copy to r15-0xCAC and the bypass in FUN_0032ff98; "Fan ECT threshold" is gone."""
    k = "hpt_8056_desired_ect_mech"
    e = p.defined[k]["evidence"]
    assert "r15-0xCAC" in e and "FUN_0032ff98" in e and "fan ect threshold" not in (e + p.ref["parameters"][k]["limit"]).lower()
    assert p.ref["parameters"][k]["identity"] == "weak" and next(c["state"] for c in p.ref["coverage"] if str(c["id"]) == "8056") == g.AGREES


def c2_9015_9653(p):
    """T-16: 9015 carries the three-state range with 4WD Low marked as inference; 9653 carries the two parallel monitors."""
    a, b = p.ref["parameters"]["vehicle_speed_limiter_reverse"]["limit"], p.ref["parameters"]["hpt_9653_decel_hazard_predicted_axle_torque"]["limit"]
    assert "three-state range" in a and re.search(r"Inferred: that this state is 4WD Low", a) and "C4-01" in a
    assert "two parallel monitors" in b and "0x075158" in b and "does not say which" in b


def c2_2241(p):
    """T-17: 2241 stays not located; nothing reads 0x0A3720 or 0x0A2210."""
    assert next(c for c in p.ref["coverage"] if str(c["id"]) == "2241")["state"] == "not located"
    assert not [d["id"] for d in p.defined.values() if int(d["cpu_address"], 16) in (0x0A3720, 0x0A2210)]


# --- corrective work (0.8.1): F-1 of Grok's implementation review of 0.8.0 ---

BASELINE_080 = LOCAL / "extracted-r8"                                                   # what the candidate 0.8.0 wrote for the ten files
F1_FORMULA = "raw * 0.25 N·m"
UNIT_DOUBTED = re.compile(r"\bunits? (?:is |are |was )?(?:not (?:yet )?(?:proven|known|shown|established)|un(?:proven|known))|\bunproven unit|no proven unit", re.I)


def f1_doubt_words_are_found():
    """The pattern the F-1 tests look with finds the words of 0.8.0 and not the words of 0.8.1 or of HP Tuners' missing unit."""
    all_hold(*(("found: " + s, UNIT_DOUBTED.search(s)) for s in ("raw * 0.25 (unit not proven)", "; the unit is not proven (D-B1).", "Unit unknown", "no proven unit")),
             *(("left: " + s, not UNIT_DOUBTED.search(s)) for s in (F1_FORMULA, "Unit N·m, engine, in both configurations.",
               "HP Tuners displays the values extracted here times 0.25 (its comparison factor), without a unit")))


def f1_19532_metadata(p):
    """F-1: the formula and the evidence of 19532 name N·m and no longer doubt it; type, scale, D-B1 and the class stay; the limit keeps the firmware's
    scale (0.25, N·m) apart from HP Tuners' comparison factor (0.25, no unit; 0.0625 of the stored numbers)."""
    d, fix = p.defined[P19532], p.ref["parameters"][P19532]
    assert d["scaling_formula"] == F1_FORMULA and "Unit N·m, engine, in both configurations." in d["evidence"]
    assert "factor 0.25 (0x3E800000) at 0x1D5C50 to 0x1D5C7C. Group C:" in d["evidence"]                 # the rest of the Round 6 sentence stays
    assert not [k for k, v in [*d.items(), *fix.items()] if isinstance(v, str) and UNIT_DOUBTED.search(v)]
    assert (d["units"], d["data_type"], d["scale"], d["offset"], g.RESCALED[P19532]) == ("Nm", "int16", 0.25, 0.0, (0.25, "")) and "by_flag" not in d
    assert g.scale_words(0.25, 0.0, "N·m", 0.25, "") in fix["limit"] and "stored numbers times 0.0625" in fix["limit"]
    assert next(c for c in p.ref["coverage"] if c["id"] == 19532)["state"] == LIMITED
    for sha, items in p.items.items():
        assert (items[P19532]["scaling"], items[P19532]["unit"]) == (F1_FORMULA, "N·m")
        assert items[P19532]["hpTuners"] == (LIMITED if sha in p.ref["files"] else IDENTICAL_LIMITED)


def f1_no_unit_is_doubted_and_given(p):
    """F-1 for every setting: one with a unit does not say in its formula, evidence or limits that the unit is not proven; a coverage row carries the
    label of its setting."""
    for sha, items in p.items.items():
        bad = [(k, f) for k, i in items.items() if i["unit"] for f, v in i.items() if isinstance(v, str) and UNIT_DOUBTED.search(v)]
        assert not bad, "%s: %s" % (sha[:8], bad)
    assert not [(c["id"], k) for c in p.ref["coverage"] for k in c["extractedAs"].split(", ")
                if k in p.ref["parameters"] and c["identifiedBy"] != p.ref["parameters"][k]["support"]]


def f1_records_are_fresh(p):
    """F-1: each of the four records is what support() gives now, on its own file, after a direct comparison with no record of 19532 at hand; the records
    of 0.8.0 match no file any more; the other 1,107 are those of 0.8.0, in their order."""
    old, now = json.loads((LOCAL / "hpt-reference-r8.json").read_text(encoding="utf-8"))["digests"], p.ref["digests"]
    assert {k: v for k, v in now.items() if k != P19532} == {k: v for k, v in old.items() if k != P19532}
    assert sum(len(v) for k, v in now.items() if k != P19532) == 1107 and len(now[P19532]) == 4
    assert {r["file"][:12]: r["data"] for r in old[P19532]} == C2_R8
    fix, bare = p.ref["parameters"][P19532], dict(p.ref, digests={k: v for k, v in now.items() if k != P19532})
    for r in now[P19532]:
        f = next(x for x in p.flashes if x.sha == r["file"])
        i = {x["id"]: x for x in g.run(f, p.defs, bare)}[P19532]
        assert (i["hpTuners"], i["comparison"]["evidence"]) == (LIMITED, "direct")
        assert g.support(g.extract(f, g.merged(p.defined[P19532], fix)), fix, p.ref["files"][f.sha], f.sha, f.os) == r
    for f in p.flashes:
        if f.sha not in p.ref["files"]:
            assert {x["id"]: x for x in g.run(f, p.defs, dict(p.ref, digests={**now, P19532: old[P19532]}))}[P19532]["hpTuners"] == g.NOT_COMPARED


def baseline_080_is_kept(p):
    """Against the candidate 0.8.0 in all ten files, 0.8.1 changes the scaling and the evidence text of 19532 and nothing else."""
    for sha, before in saved(BASELINE_080, "0.8.0", 1072).items():
        assert [i["id"] for i in before] == list(p.items[sha])
        got = {i["id"]: set(changed(i, p.items[sha][i["id"]])) for i in before}
        assert {k: v for k, v in got.items() if v} == {P19532: {"scaling", "firmwareEvidence"}}, sha[:8]


def f1_written_outputs(p):
    """F-1 in the files as written, for a captured and an uncaptured file, read by default: JSON, CSV and report give 19532 the same formula, unit, evidence,
    limit and label, tables.csv the unit, the coverage row the label; the words of 0.8.0 are in none of the files."""
    sources = {g.Flash(pathlib.Path(s).read_bytes()).sha: s for s in glob.glob(str(LOCAL / "source" / "bin" / "*.bin"))}
    for sha in (min(p.ref["files"]), min(sources.keys() - p.ref["files"].keys())):
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            assert g.main([sources[sha], "--out", str(pathlib.Path(out) / "o")]) in (0, None)
            files = {n: (pathlib.Path(out) / "o" / n).read_text(encoding="utf-8-sig") for n in g.FILES}
        rows = lambda n: list(csv.DictReader(io.StringIO(files[n])))
        doc = json.loads(files["extraction.json"])
        page = json.loads(re.search(r'<script type="application/json" id="d">(.*?)</script>', files["report.html"], re.S).group(1))
        j, h, c = (next(i for i in x if i["id"] == P19532) for x in (doc["calibrations"], page["calibrations"], rows("calibrations.csv")))
        for f in ("scaling", "unit", "storedType", "firmwareEvidence", "limit", "identifiedBy", "hpTuners"):
            assert j[f] == h[f] == c[f] == p.items[sha][P19532][f], f
        assert (j["scaling"], j["unit"], j["storedType"], j["scale"], h["scale"]) == (F1_FORMULA, "N·m", "int16", 0.25, 0.25)
        cells = [r for r in rows("tables.csv") if r["id"] == P19532]
        assert len(cells) == 81 and all(r["unit"] == "N·m" and float(r["value"]) == int(r["stored"]) * 0.25 for r in cells)
        assert next(r for r in rows("coverage.csv") if r["id"] == "19532")["identifiedBy"] == j["identifiedBy"]
        assert not [n for n, t in files.items() if "unit not proven" in t or "the unit is not proven" in t]


F1_PRIVATE = [on_081(t) for t in (f1_19532_metadata, f1_records_are_fresh, baseline_080_is_kept)] + [f1_no_unit_is_doubted_and_given, f1_written_outputs]
SYNTHETIC += [f1_doubt_words_are_found]

C2_SYNTHETIC = [c2_nonfinite_scalar, c2_nonfinite_table]
C2_PRIVATE = [on_081(t) for t in (baseline_070_is_kept, c2_idle_deadbands, c2_front_wheel_drive, c2_8143_withdrawn, c2_8149, c2_19532_unit, c2_19532_inheritance,
              c2_types_and_texts, c2_counts, c2_identity_area, c2_register, c2_2456, c2_8056, c2_9015_9653, c2_2241)]
SYNTHETIC += C2_SYNTHETIC


# --- group C3 (0.9.0): GM-E92-Group-C3-Research 05 and 07 -----------------------------------------------------------------------------------------

MANUAL = {"8a2164ce": 363.0, "db1cc236": 363.0, "b9c84801": 363.0, "53cb9daf": 528.0}                                          # 0x066B48 is 0; largest value of 33050
AXLE = {"46b84f3e": 10081.1, "f38ee864": 10081.1, "60193a56": 10081.1, "589c98e9": 13455.5, "1896370a": 13455.5, "880e50fa": 13455.5}
C3_FORMULA = "value = float32 (kW; N·m at the axle if 0x066B48=1)"


def c3_units_follow_the_flag(p):
    """T-C3-01, T-C3-03: 33050 to 33053 are in kW in the four manual files, where 0x066B48 is 0, and in N·m at the axle in the six automatic ones; the
    class stays confirmed with limitations, because HP Tuners shows no unit; the largest values are those of the research."""
    assert {f.sha[:8] for f in p.flashes} == MANUAL.keys() | AXLE.keys()
    for f in p.flashes:
        s, flag = f.sha[:8], f.read(0x066B48, "B")[0]
        unit, x = ("N·m at the axle" if s in AXLE else "kW"), ("rpm" if s == "53cb9daf" else "km/h")
        assert flag == (s in AXLE), s
        for k, h in DRIVER_DEMAND.items():
            i = p.items[f.sha][k]
            assert (i["hptId"], i["unit"], i["axes"]["x"]["unit"], i["scaling"]) == (h, unit, x, C3_FORMULA), (s, k)
            limits = ["values unit: not shown by HP Tuners (here in %s)" % unit, "x unit: not shown by HP Tuners (here in %s)" % x]
            assert i["limitations"] == limits and all(w in i["compared"] for w in limits) and not i["notVerified"], (s, k)
            assert (i["hpTuners"], i["comparison"]["evidence"]) == ((LIMITED, "direct") if f.sha in p.ref["files"] else (IDENTICAL_LIMITED, "inherited")), (s, k)
        assert round(max(v for r in p.items[f.sha]["driver_demand_torque_mode_a"]["values"][0] for v in r), 1) == {**MANUAL, **AXLE}[s]


def c3_tables_keep_their_data(p):
    """T-C3-02: stored numbers, values, address, type, scale, offset, size and axes of the four tables are those of 0.8.1 in all ten files, and the values
    are the stored numbers: the unit is another name for them, not another scale."""
    for sha, was in p.was081.items():
        for k in DRIVER_DEMAND:
            a, b = was[k], p.items[sha][k]
            assert all(a[f] == b[f] for f in ("name", "address", "dataAddress", "fileOffset", "storedType", "scale", "offset", "size", "stored", "values", "axes", "firmware")), k
            assert b["storedType"] == "float32" and (b["scale"], b["offset"]) == (1.0, 0.0)


def c3_metadata_agree(p):
    """RF-1, P1 and P4: definition, reference and coverage of 33050 to 33053 say the same: kW when the flag is 0, N·m at the axle when it is 1, no unit
    shown by HP Tuners. None calls the values newton metres without the axle, except for the engine torque the code makes of them."""
    for k, h in DRIVER_DEMAND.items():
        d, fix = p.defined[k], p.ref["parameters"][k]
        assert (d["units"], d["scaling_formula"]) == ("kW (N·m at the axle if 0x066B48=1)", C3_FORMULA)
        assert fix["by_flag"] == {"cpu_address": "0x066B48", "when": {"0": {"units": "kW"}, "1": {"units": "N·m at the axle"}}} and "units" not in fix
        text = " ".join([d["units"], d["scaling_formula"], d["evidence"], fix["correction"], fix["limit"]])
        assert not re.search(r"\bNm\b|[Nn]ewton|torque unit", text), k
        assert all(w in d["evidence"] for w in ("363.0 kW", "528.0 kW", "10081.1 N·m at the axle", "13455.5 N·m at the axle", "0x1D1556", "30000/(π·rpm)", "FUN_0034bdcc")), k
        assert "shows no unit for the values" in fix["limit"] and "kW when" in fix["limit"] and "N·m at the axle when" in fix["limit"]
        assert "N·m" not in re.sub(r"engine torque in N·m only if|N·m at the axle", "", text), k
        row = next(c for c in p.ref["coverage"] if str(c["id"]) == h)
        assert (row["extractedAs"], row["state"], row["unit"], row["identifiedBy"]) == (k, LIMITED, "", fix["support"])


def c3_records_are_fresh(p):
    """T-C3-06 to T-C3-08: each of the 16 records is what support() gives now, on its own file, after a direct comparison with no record of the four at hand;
    only its data digest is new; the other 1,095 records are those of 0.8.1, in their order; with a record of 0.8.1 no other file inherits."""
    old, now = p.v081.ref["digests"], p.ref["digests"]
    rest = lambda x: [(k, v) for k, v in x.items() if k not in DRIVER_DEMAND]
    assert list(old) == list(now) and rest(old) == rest(now) and sum(len(v) for _, v in rest(now)) == 1095
    bare = dict(p.ref, digests=dict(rest(now)))
    for f in p.flashes:
        items = {i["id"]: i for i in g.run(f, p.defs, bare)}
        stale = {i["id"]: i for i in g.run(f, p.defs, dict(p.ref, digests=old))} if f.sha not in p.ref["files"] else {}
        for k in DRIVER_DEMAND:
            assert [r["file"] for r in old[k]] == [r["file"] for r in now[k]] and len(now[k]) == 4
            assert all(a["data"] != b["data"] and {**a, "data": ""} == {**b, "data": ""} for a, b in zip(old[k], now[k])), k
            if stale:
                assert stale[k]["hpTuners"] == items[k]["hpTuners"] == g.NOT_COMPARED and p.items[f.sha][k]["hpTuners"] == IDENTICAL_LIMITED, k
            for r in (r for r in now[k] if r["file"] == f.sha):
                assert (items[k]["hpTuners"], items[k]["comparison"]["evidence"]) == (LIMITED, "direct")
                assert g.support(g.extract(f, g.merged(p.defined[k], p.ref["parameters"][k])), p.ref["parameters"][k], p.ref["files"][f.sha], f.sha, f.os) == r


def c3_246_stays_open(p):
    """T-C3-09, C3-01: 246 stays at 0x066668 and the byte at 0x04B3D1 stays a setting of its own without an HP Tuners ID; both bytes are equal in all ten
    files. No text says which byte HP Tuners reads or writes; both say that an experiment with a licensed editor remains necessary."""
    k = "hpt_246_dod_enable"
    assert (p.defined[k]["cpu_address"], p.defined[COMPANION]["cpu_address"], p.ref["parameters"][COMPANION]["hpt"]) == ("0x066668", "0x04B3D1", None)
    row = next(c for c in p.ref["coverage"] if c["id"] == 246)
    assert (row["extractedAs"], row["state"]) == (k, g.BY_CODE)
    for f in p.flashes:
        want = 0 if f.sha[:8] in ("db1cc236", "589c98e9") else 1
        assert (f.read(0x066668, "B")[0], f.read(0x04B3D1, "B")[0]) == (want, want) and all(p.items[f.sha][x]["values"] == [[[want]]] for x in (k, COMPANION))
        for i in (p.items[f.sha][x] for x in (k, COMPANION)):
            text = i["limit"] + " " + i["firmwareEvidence"] + " " + i["correction"]
            assert "Which byte HP Tuners reads or writes is not known." in text and "an experiment with a licensed VCM Editor remains necessary" in text, i["id"]
            assert not re.search(r"by HP Tuners|HP Tuners (appears to )?(writes?|reads?|changes?|toggles?)\b|writes? both|reads? both", text.replace("Which byte HP Tuners reads or writes is not known.", "")), i["id"]


def c3_2480_2481(p):
    """T-C3-10, T-C3-11, T-C3-13: 2480 at 0x0AE54C is 2 km/h and 2481 at 0x0AE550 is 8 km/h in all ten files; named by what the code does with them, both agree by
    value and are not proven; the texts say that HP Tuners' two names stand crosswise. 0x0AE458, the width of an oil temperature limit, is read as nothing."""
    want = {N2480: ("2480", "DoD Vehicle Speed Hysteresis", "0x0AE54C", 2.0, "DoD Minimum VSS", 1), N2481: ("2481", "DoD Minimum Vehicle Speed", "0x0AE550", 8.0, "DoD Minimum VSS Hyst", 5)}
    for k, (h, name, at, value, theirs, mph) in want.items():
        d, fix = p.defined[k], p.ref["parameters"][k]
        assert (d["name"], d["cpu_address"], d["data_type"], d["units"], d["defined_in"], d["confidence"]) == (name, at, "float32", "km/h", "Group C3", "medium")
        assert (fix["hpt"], fix["hpt_name"], fix["hpt_value"], fix["hpt_unit"], fix["identity"]) == (h, theirs, mph, "mph", "weak") and k not in p.ref["digests"]
        assert "agreement by value, not proven identity" in fix["limit"] and "crosswise to the code" in fix["limit"] and theirs in fix["limit"] and "FUN_00355180" in d["evidence"]
        assert fix["support"] == "values; the firmware code gives the other role"
        row = next(c for c in p.ref["coverage"] if str(c["id"]) == h)
        assert (row["extractedAs"], row["state"], row["identifiedBy"], row["name"]) == (k, g.AGREES, fix["support"], theirs)
        for f in p.flashes:
            i = p.items[f.sha][k]
            assert i["values"] == [[[value]]] and (i["unit"], i["hptName"], i["address"]) == ("km/h", theirs, at)
            assert i["hpTuners"] == (g.AGREES if f.sha in p.ref["files"] else g.UNPROVEN) and i["comparison"]["confirmedAs"] == "" and i["limit"] == fix["limit"]
    assert "hysteresis added to the minimum speed" in p.defined[N2480]["evidence"] and "is the minimum speed" in p.defined[N2481]["evidence"]
    assert not [d["id"] for d in p.defined.values() if "0x0AE458" in (d["cpu_address"], d.get("data_cpu_address"))]


def c3_2480_2481_exchanged(p):
    """T-C3-12: with the two addresses exchanged, both differ from what HP Tuners shows in every captured file, so the seven files tell the two apart."""
    swap = {N2480: "0x0AE550", N2481: "0x0AE54C"}
    defs = dict(p.defs, parameters=[dict(d, cpu_address=swap[d["id"]], data_cpu_address=swap[d["id"]]) for d in p.defs["parameters"] if d["id"] in swap])
    ref = dict(p.ref, parameters={k: v for k, v in p.ref["parameters"].items() if k in swap}, extra=[], coverage=[], digests={},
               files={s: dict(f, values={k: v for k, v in f["values"].items() if k in swap}) for s, f in p.ref["files"].items()})
    for f in p.flashes:
        if f.sha in p.ref["files"]:
            for k, d in ((d["id"], d) for d in defs["parameters"]):
                i = g.extract(f, g.merged(d, ref["parameters"][k]))
                assert g.settle(i, ref["parameters"][k], ref["files"][f.sha]["values"][k])["result"] == g.DIFFERS, k


def c3_counts(p):
    """T-C3-14: 610 confirmed, 425 identified by firmware code, 15 not proven, 90 missing (60 of them not located), 3 patches, 1,143 IDs; 1,050 IDs extracted
    by 1,074 active definitions. Against 0.8.1 the state of 2480 and of 2481 changes, and of no other ID."""
    kind = lambda s: ("confirmed" if s in (g.CONFIRMED, g.SHARED, g.LIMITED) else "code" if s == g.BY_CODE else "weak" if s == g.AGREES
                      else "patch" if s.startswith("HP Tuners operating system patch") else "missing")
    rows = p.ref["coverage"]
    got = collections.Counter(kind(c["state"]) for c in rows)
    assert got == {"confirmed": 610, "code": 425, "weak": 15, "missing": 90, "patch": 3} and len(rows) == len({c["id"] for c in rows}) == 1143, got
    assert sum(c["state"] == "not located" for c in rows) == 60 and sum(1 for c in rows if c["extractedAs"]) == 1050 and len(p.defined) == 1074
    assert {a["id"]: a["state"] for a, b in zip(p.v081.ref["coverage"], rows) if a != b} == {2480: "the code contradicts the Round 5 place", 2481: "not located"}


def baseline_081_is_kept(p):
    """T-C3-15: every field of every setting of the accepted 0.8.1 in all ten files. Only the settings in GROUP_C3 change, each in exactly the fields listed:
    the unit follows only where the flag is 0, and the result of the first definition is kept only where HP Tuners was read. Two are added, before the five extra ones."""
    follows = {"unit", "compared", "comparison", "limitations"}
    for sha, before in p.was081.items():
        now = p.items[sha]
        assert list(before) == [k for k in now if GROUP_C3.get(k) != "(new)"] and list(now)[-7:-5] == [N2480, N2481]
        got = {k: {f.split(".")[0] for f in changed(i, now[k])} for k, i in before.items()}
        want = {k: v for k, v in GROUP_C3.items() if v != "(new)"}
        for k in DRIVER_DEMAND:
            want[k] = want[k] - (follows if sha[:8] in AXLE else set()) - (set() if sha in p.ref["files"] else {"suppliedResult"})
        assert {k: v for k, v in got.items() if v} == want, sha[:8]


def c3_segments_keep_their_names(p):
    """Deferred by the owner: the names of the segments, their limits, part numbers and checksums are those of 0.8.1."""
    assert [s[1] for s in g.SEGMENTS] == ["System", "Diagnostics", "Fuel system", "Engine operation", "Engine calibration"]
    old = {r["snapshot"]["sourceSha256"]: r["segments"] for r in (json.loads(x.read_text(encoding="utf-8")) for x in BASELINE_081.glob("*/extraction.json"))}
    assert len(old) == 10 and all(json.loads(json.dumps(f.segments)) == old[f.sha] for f in p.flashes)


def c3_written_outputs(p):
    """In the files as written, read by default, for a manual and an automatic captured file and a manual one that inherits: JSON, CSV and report give the seven
    settings group C3 touches the same fields; tables.csv the unit; coverage.csv the row. A report never says N·m for the values of a manual file."""
    sources = {g.Flash(pathlib.Path(s).read_bytes()).sha: s for s in glob.glob(str(LOCAL / "source" / "bin" / "*.bin"))}
    for sha in (s for s in sources if s[:8] in ("53cb9daf", "f38ee864", "b9c84801")):
        with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
            assert g.main([sources[sha], "--out", str(pathlib.Path(out) / "o")]) in (0, None)
            files = {n: (pathlib.Path(out) / "o" / n).read_text(encoding="utf-8-sig") for n in g.FILES}
        rows = {n: list(csv.DictReader(io.StringIO(files[n]))) for n in ("calibrations.csv", "tables.csv", "coverage.csv")}
        doc = json.loads(files["extraction.json"])
        page = json.loads(re.search(r'<script type="application/json" id="d">(.*?)</script>', files["report.html"], re.S).group(1))
        j, h, c = ({i["id"]: i for i in x} for x in (doc["calibrations"], page["calibrations"], rows["calibrations.csv"]))
        assert doc["snapshot"]["toolVersion"] == "0.9.1" and j.keys() == h.keys() == c.keys() and len(j) == 1074
        cover = {r["id"]: r for r in rows["coverage.csv"]}
        for k in GROUP_C3:
            for f in ("name", "address", "unit", "storedType", "scaling", "firmwareEvidence", "limit", "correction", "identifiedBy", "hpTuners", "hptId", "hptName", "compared", "suppliedResult"):
                assert j[k][f] == h[k][f] == c[k][f] == p.items[sha][k][f], (k, f)
            assert "; ".join(j[k]["limitations"]) == c[k]["limitations"] and "; ".join(j[k]["limitations"]) == h[k]["limitations"], k
            if j[k]["hptId"]:
                r = cover[j[k]["hptId"]]
                assert (r["extractedAs"], r["identifiedBy"]) == (k, j[k]["identifiedBy"]), k
        for k in DRIVER_DEMAND:
            cells = [r for r in rows["tables.csv"] if r["id"] == k]
            assert len(cells) == 289 and {r["unit"] for r in cells} == {j[k]["unit"]} == {"N·m at the axle" if sha[:8] in AXLE else "kW"}
        assert not [n for n, t in files.items() if "Newton metres comes from" in t or "HP Tuners appears to write both" in t or "(here in N·m)" in t]


def c3_register(p):
    """The backlog says what is done (RF-1, C3-02), what stays open (C3-01, with a licensed editor) and what is deferred (segment names, R-12, C4)."""
    text = re.sub(r"\s+", " ", (ROOT / "ENGINEERING_BACKLOG.md").read_text(encoding="utf-8"))
    part = text[text.index("**Work group C3 (0.9.0"):]
    part = part[:part.index("**Round 6 work group C4")]
    assert all(w in part for w in ("RF-1", "C3-02", "C3-01 stays open", "licensed VCM Editor", "agrees, not proven", "segment names", "R-12", "acceptance gate"))


C3_PRIVATE = [c3_units_follow_the_flag, c3_tables_keep_their_data, c3_metadata_agree, c3_records_are_fresh, c3_246_stays_open, c3_2480_2481, c3_2480_2481_exchanged,
              c3_counts, baseline_081_is_kept, c3_segments_keep_their_names, c3_written_outputs, c3_register]

# --- reliability closeout (0.9.1): R-12, N-1 and the name of 0x04B3D1 -----------------------------------------------------------------------------------

NOT_NUMBERS = [float("nan"), float("inf"), float("-inf")]
X3, Y2, CELLS = [10.0, 20.0, 30.0], [1.0, 2.0], [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]


def v091_axis(values, unit="rpm", **more):
    return {"name": "A", "unit": unit, "source": "firmware", "basis": g.READ, "address": "0x060100", "scale": 1.0, "offset": 0.0, "values": list(values), **more}


def v091_item(layers=None, **more):
    """A made-up setting as extract() gives it, but with numbers extract() would refuse: the comparison has to refuse them by itself."""
    return {"id": "t", "name": "T", "values": layers or [CELLS], "stored": [], "size": "2 x 3", "unit": "", "scale": 1.0, "offset": 0.0, "address": "0x060000",
            "storedType": "float32", "scaling": "", "axes": {"x": v091_axis(X3), "y": v091_axis(Y2)}, "comparison": {}, **more}


def v091_table(rows=CELLS, x=X3, y=Y2, xu="rpm", yu="rpm"):
    return shown([list(r) for r in rows], x, y, xu=xu, yu=yu)


def v091_outer(item, seen=None, **fix):
    g.against_hpt(item, None, {"hpt": "1", **fix}, {"tables": {"1": {"name": "T"}}, "files": {}, "digests": {}}, seen or {"tables": {}, "values": {}, "calibration": ""}, "1")
    return item


def v091_refused(what, call):
    """Refused, and the message says where the number is and which one it is, not what else was found."""
    return [("%s, %s" % (what, v), refused_for("%s: %s is not a finite number" % (what.split(":")[0], v), lambda v=v: call(v))) for v in NOT_NUMBERS]


TURNED = [[1, 2], [3, 4], [5, 6]]


def r12_axis_sites_are_finite():
    """R-12: compare() refuses NaN and infinity on the x, y and z axis, first and last site, whatever else it would find: agreement, another number or
    count of sites, sites or a unit HP Tuners does not show, a tolerance, or the approved exception for a z axis, which passed them without a word."""
    two, cases = [CELLS, CELLS], []
    for n in (0, -1):
        def one(role, values, v, n=n):
            values = list(values); values[n] = v
            axes = {"x": v091_axis(X3), "y": v091_axis(Y2), **({"z": v091_axis([0, 1])} if role == "z" else {})}
            return v091_item(two if role == "z" else None, axes={**axes, role: v091_axis(values)})
        for role, good in (("x", X3), ("y", Y2), ("z", [0, 1])):
            where = "t, %s axis" % role
            cases += v091_refused(where + ": HP Tuners shows numbers", lambda v: g.compare(one(role, good, v), v091_table()))
            cases += v091_refused(where + ": blank in HP Tuners", lambda v: g.compare(one(role, good, v), v091_table(x=[""] * 3, y=[""] * 2)))
            cases += v091_refused(where + ": not there in HP Tuners", lambda v: g.compare(one(role, good, v), v091_table(x=[], y=[], xu="", yu="")))
            cases += v091_refused(where + ": other counts of sites", lambda v: g.compare(one(role, good, v), v091_table(x=X3[:2], y=[1])))
            cases += v091_refused(where + ": other units", lambda v: g.compare(one(role, good, v), v091_table(xu="kPa", yu="kPa")))
            cases += v091_refused(where + ": the widest tolerance", lambda v: g.compare(one(role, good, v), v091_table(), 0, {r: {"tolerance": 1e308, "unit": "rpm"} for r in "xy"}))
            cases += v091_refused(where + ": the values differ too", lambda v: g.compare(one(role, good, v), v091_table([[9, 9, 9]] * 2)))
        cases += v091_refused("airflow_vve_coeff0_primary, z axis: approved exception", lambda v: g.compare(dict(one("z", [0, 1], v), id="airflow_vve_coeff0_primary"), v091_table()))
    all_hold(*cases)


def r12_axes_compare_never_sees():
    """R-12: settle() refuses them where compare() is not called or is given other axes: a single value with an axis, trouble codes, and an axis for which
    HP Tuners shows another one, which was "confirmed with limitations" with a NaN among its own sites."""
    codes = [{"code": "P0005", "serviceEngineSoon": True, "mode": "m"}]
    other = {"display": {"axes": {"x": v091_axis(X3, source="HP Tuners")}}}
    replaced = lambda v: v091_item(axes={"x": v091_axis([10.0, v, 30.0], hpTunersAxis="B"), "y": v091_axis(Y2)})
    all_hold(*v091_refused("t, x axis: single value", lambda v: g.settle(v091_item([[[1.5]]], size="1", axes={"x": v091_axis([v])}), {"hpt_value": 1.5, "tolerance": 0.05}, 1.5)),
             *v091_refused("t, x axis: trouble codes", lambda v: g.settle(v091_item([[[5]]], codes=codes, axes={"x": v091_axis([v])}), {}, {"P0005": [True, "m"]})),
             *v091_refused("t, x axis: another axis shown", lambda v: g.settle(replaced(v), other, [v091_table()])),
             ("another axis shown, good sites", g.settle(replaced(20.0), other, [v091_table()])["result"] == LIMITED))


def n1_size_hides_no_value():
    """N-1: the values are looked at before the size: a table of another shape, more layers than tables, a size of HP Tuners that does not hold the values and
    a table compared as one value all hid NaN and infinity in compare() or settle(). For good numbers each still says what it said."""
    bad = lambda v: [[1.0, 2.0, 3.0], [4.0, 5.0, v]]
    wrong = {"display": {"size": [4, 2], "axes": {}}}
    one = {"hpt_value": 1.5, "tolerance": 0.05}
    pair = lambda v: v091_item([[[1.5, v]]], size="2", axes={})
    all_hold(*v091_refused("t: turned table", lambda v: g.compare(v091_item([bad(v)]), v091_table(TURNED))),
             *v091_refused("t: a row short", lambda v: g.compare(v091_item([bad(v)]), v091_table(CELLS[:1]))),
             *v091_refused("t: same size", lambda v: g.compare(v091_item([bad(v)]), v091_table())),
             *v091_refused("t: cell HP Tuners does not show", lambda v: g.compare(v091_item([bad(v)]), v091_table([[1, 2, 3], [4, 5, None]]))),
             *v091_refused("t, x axis: turned table", lambda v: g.compare(v091_item(axes={"x": v091_axis([v, 20, 30])}), v091_table(TURNED))),
             *v091_refused("t: layer without a table", lambda v: g.settle(v091_item([CELLS, bad(v)]), {}, [v091_table()])),
             *v091_refused("t: layer without a table of this size", lambda v: g.settle(v091_item([CELLS, bad(v)]), {}, [v091_table(TURNED)])),
             *v091_refused("t: size shown does not hold the values", lambda v: g.settle(v091_item([bad(v)]), wrong, [v091_table()])),
             *v091_refused("t: second of two values", lambda v: g.settle(pair(v), one, 1.5)),
             ("turned table, good numbers", g.compare(v091_item(), v091_table(TURNED)) == ["size 2 x 3, HP Tuners 3 x 2"]),
             ("size shown, good numbers", refused_for("t: HP Tuners size 4 x 2 does not hold the 6 values", lambda: g.settle(v091_item(), wrong, [v091_table()]))),
             ("one value of two, good numbers", g.settle(pair(2.0), one, 1.5)["text"] == "HP Tuners shows 1.5; not compared: one value for a table or an axis"))


def n1_nothing_to_compare_with_hides_no_number():
    """R-12, N-1: against_hpt() returns early for a setting HP Tuners does not have, one without data in this file and one that is not proven. A number that
    is none is refused there too, on the axes as among the values."""
    cell, site = lambda v: v091_item([[[1.0, v, 3.0], CELLS[1]]]), lambda v: v091_item(axes={"x": v091_axis(X3), "y": v091_axis([v, 2.0])})
    cases = []
    for name, fix, good in (("no ID", {"hpt": None}, g.ABSENT), ("no data", {}, g.NOT_COMPARED), ("not proven", {"identity": "weak"}, g.UNPROVEN), ("by code", {"identity": "firmware"}, g.BY_CODE_UNREAD)):
        cases += v091_refused("t: " + name, lambda v: v091_outer(cell(v), **fix)) + v091_refused("t, y axis: " + name, lambda v: v091_outer(site(v), **fix))
        cases += [(name + ", good numbers", v091_outer(v091_item(), **fix)["hpTuners"] == good)]
    all_hold(*cases)


def r12_labels_and_missing_data_stay():
    """R-12: labels are no numbers and pass as before, "nan" as a text is refused as in axis(), and what HP Tuners does not show is still a gap, not a refusal."""
    labels = lambda *v: v091_item(axes={"x": v091_axis(X3), "y": v091_axis(v, "")})
    seen = lambda *v: v091_table(y=v, yu="")
    gap = lambda **k: g.compare(v091_item(), v091_table(**k))
    whole = ["Park", "1", "P0005", "", "-", "nano", "infinite", "N/A", "1.5 bar", "NaN%"]
    all_hold(*(("label %r" % v, g.compare(labels("first", v), seen("first", v)) == []) for v in whole),
             ("another label", g.compare(labels("P", "R"), seen("P", "N")) == ["y axis differs"]),
             ("a label HP Tuners does not name", g.compare(labels("P", "R"), seen("P", "??")) == [g.GAPPED + "y axis, a site named here and not by HP Tuners"]),
             *(("the text %s" % v, refused_for("t, y axis: %s is not a finite number" % float(v), lambda v=v: g.compare(labels("P", v), seen("P", v)))) for v in ("nan", "NaN", "inf", "-Infinity", "1e999")),
             *(("the text %s, axis() by itself" % v, refuses(lambda v=v: g.axis(flash(), sites("P", v)))) for v in ("nan", "inf", "1e999")),      # without a reference there is no other guard
             ("a label, axis() by itself", g.axis(flash(), sites("P", "nano"))["values"] == ["P", "nano"]),
             ("agrees", gap() == []), ("a site differs", gap(x=[10, 20, 31]) == ["x axis differs"]),
             ("blank sites", gap(x=[""] * 3) == [g.GAPPED + "x axis, not shown by HP Tuners"]),
             ("no unit", gap(xu="") == [g.GAPPED + "x axis, no conversion from no unit to rpm"]),
             ("empty cell", gap(rows=[[1, None, 3], [4, 5, 6]]) == [g.GAPPED + "1 of 6 values HP Tuners does not show"]),
             ("within the tolerance", g.compare(v091_item(), v091_table(x=[10, 20, 31]), 0, {"x": {"tolerance": 1, "unit": "rpm"}}) == []))


V091_SYNTHETIC = [r12_axis_sites_are_finite, r12_axes_compare_never_sees, n1_size_hides_no_value, n1_nothing_to_compare_with_hides_no_number, r12_labels_and_missing_data_stay]
SYNTHETIC += V091_SYNTHETIC

BASELINE_090 = LOCAL / "extracted-r9"                                                   # what the accepted 0.9.0 (commit 02d5b85) wrote for the ten files
DIAGNOSTIC = "DoD Diagnostic Enable"


def v091_baseline_090_is_kept(p):
    """Every field of every setting of the accepted 0.9.0 in all ten files, in its order: only the name and the evidence of the byte at 0x04B3D1 change."""
    for sha, before in saved(BASELINE_090, "0.9.0", 1074).items():
        now = p.items[sha]
        assert [i["id"] for i in before] == list(now)
        got = {i["id"]: changed(i, now[i["id"]]) for i in before}
        assert {k: set(v) for k, v in got.items() if v} == {COMPANION: {"name", "firmwareEvidence"}}, sha[:8]


def v091_diagnostic_enable(p):
    """The byte at 0x04B3D1 is named by what the code does with it. Address, type, scale and values stay, it has no HP Tuners ID, nothing calls it a copy of
    246, and C3-01 stays open: 246 is at 0x066668, and which byte HP Tuners reads is not known."""
    d, fix = p.defined[COMPANION], p.ref["parameters"][COMPANION]
    assert (d["name"], d["cpu_address"], d["data_cpu_address"], d["data_type"], d["scale"], d["offset"], d["units"], d["scaling_formula"], d["dimensions"], d["axes"]) == \
        (DIAGNOSTIC, "0x04B3D1", "0x04B3D1", "uint8", 1, 0, "", "raw", [], {})
    assert [x["id"] for x in p.defined.values() if x["name"] == DIAGNOSTIC] == [COMPANION] and fix["hpt"] is None and p.defined["hpt_246_dod_enable"]["cpu_address"] == "0x066668"
    assert all(w in d["evidence"] for w in ("0x1B1C20 (FUN_001b1c14)", "0x1B1D54 (FUN_001b1d50)", "allow or block a DoD diagnostic", "equal values do not show that it is a copy of 246"))
    for x in [*p.defined.values(), *p.ref["parameters"].values(), *p.ref["coverage"]]:
        text = json.dumps(x, ensure_ascii=False).replace("equal values do not show that it is a copy of 246", "")
        assert not re.search(r"[Ss]econd [Cc]opy|(copy|duplicate) of (246|DoD Enable)", text), text[:80]
    assert "C3-01 stays open" in fix["limit"] and "C3-01 stays open" in p.ref["parameters"]["hpt_246_dod_enable"]["limit"]


def v091_written_outputs(p):
    """In the files as written, read by default: JSON, calibrations.csv, tables.csv and the report give 0x04B3D1 the same new name; the old one is in none."""
    source = next(s for s in glob.glob(str(LOCAL / "source" / "bin" / "*.bin")) if g.Flash(pathlib.Path(s).read_bytes()).sha.startswith("db1cc236"))
    with tempfile.TemporaryDirectory() as out, contextlib.redirect_stdout(io.StringIO()):
        assert g.main([source, "--out", str(pathlib.Path(out) / "o")]) == 0
        files = {n: (pathlib.Path(out) / "o" / n).read_text(encoding="utf-8-sig") for n in g.FILES}
    doc, page = json.loads(files["extraction.json"]), json.loads(re.search(r'<script type="application/json" id="d">(.*?)</script>', files["report.html"], re.S).group(1))
    rows = [next(i for i in x if i["id"] == COMPANION) for x in (doc["calibrations"], page["calibrations"], *(csv.DictReader(io.StringIO(files[n])) for n in ("calibrations.csv", "tables.csv")))]
    assert [r["name"] for r in rows] == [DIAGNOSTIC] * 4 and (rows[0]["values"], rows[3]["value"]) == ([[[0]]], "0") and doc["snapshot"]["toolVersion"] == "0.9.1"
    assert len({r["firmwareEvidence"] for r in rows[:3]}) == 1 and not [n for n, t in files.items() if "Second Copy" in t]


def v091_register(p):
    """The backlog says that R-12, N-1 and the name are done in 0.9.1, that C3-01 stays open, and where the work stops."""
    text = re.sub(r"\s+", " ", (ROOT / "ENGINEERING_BACKLOG.md").read_text(encoding="utf-8"))
    part = text[text.index("**Reliability closeout (0.9.1"):]
    part = part[:part.index("**Round 6 work group C4")]
    assert all(w in part for w in ("R-12", "N-1", DIAGNOSTIC, "C3-01 stays open", "246 stays at 0x066668", "Mutation harness", "acceptance gate"))


V091_PRIVATE = [v091_baseline_090_is_kept, v091_diagnostic_enable, v091_written_outputs, v091_register]


PRIVATE = [all_files_extract, captures_agree, uncaptured_files_claim_no_proof, confidence_identity_and_result_stay_apart,
           trouble_codes_agree,            coverage_is_complete, coverage_states_are_the_results, confirmations_are_counted_apart,
           every_setting_has_the_class_the_policy_gives, the_groups_behind_the_limits, inherited_text_keeps_tolerances_and_limits, inferred_axes_are_marked, axes_of_the_firmware, firmware_scales_are_kept, values_are_plausible,
           baseline_040_is_kept,            baseline_050_is_kept, baseline_051_is_kept, baseline_052_is_kept, the_untraced_axes_are_the_eight, baseline_053_is_kept, *GROUP_B_PRIVATE, *C1_PRIVATE, *C2_PRIVATE, *F1_PRIVATE, *C3_PRIVATE, *V091_PRIVATE]


def main():
    failed = 0
    jobs = [(t, ()) for t in SYNTHETIC]
    if (LOCAL / "definitions-r9b.json").is_file():
        try:
            p = Private()
            jobs += [(t, (p,)) for t in PRIVATE]
        except g.Refusal as e:
            print("FAIL     private files: %s" % e)
            failed += 1
    for test, args in jobs:
        try:
            test(*args)
            print("PASS     " + test.__name__)
        except Exception as e:                                                          # report every test
            failed += 1
            print("FAIL     %s: %s %s" % (test.__name__, type(e).__name__, g.private(str(e))))
    for test in PRIVATE if len(jobs) == len(SYNTHETIC) else []:
        print("NOT RUN  %s (private files absent)" % test.__name__)
    print("%d passed, %d failed" % (len(jobs) - failed, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
