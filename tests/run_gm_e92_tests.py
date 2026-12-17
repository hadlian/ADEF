#!/usr/bin/env python3
"""Tests for tools/gm_e92_extract.py.

    python tests/run_gm_e92_tests.py

The first group runs on a made-up flash image. The second runs on the private
files under local/gm-e92 and is reported as NOT RUN when they are absent.
"""
import collections
import csv
import glob
import io
import json
import pathlib
import struct
import sys
import tempfile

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
            "dimensions": size, "axes": {}, "scaling_formula": "", "confidence": "", "evidence": "", **more}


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
    assert g.same(100, 212, "°F") and g.same(-40, -40, "°F") and not g.same(100, 213, "°F")
    assert g.same(100, 73.7562149277, "lb·ft") and g.same(40, 0.04, "g") and g.same(160.9344, 100, "mph")
    assert g.same(3.785411784, 1, "gal") and g.same(473.5, 762.024384, "mi⁻¹")
    assert not g.same(0.000002, 0.000001, "")            # small coefficients are not lost in the tolerance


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
    assert read(0x060100, "int8", "u8_nx_ny_shift")["values"] == [[[-3, -2, -1], [0, 1, 2]]]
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
    t = g.extract(f, definition(0x060000, "uint16", [2, 3], axes={"x": {"name": "X", "units": "", "kind": "explicit_labels", "labels": ["0", "1", "2"]}}))
    seen = lambda **k: {"unit": "", "x": [0, 1, 2], "xUnit": "", "y": ["a", "b"], "yUnit": "", "cells": [[0, 1, 2], [3, 4, 5]], **k}
    assert g.compare(t, seen()) == []
    assert g.compare(t, seen(cells=[[0, 1, 2], [3, 4, 6]])) == ["1 of 6 values differ"]
    assert g.compare(t, seen(cells=[[0, 3], [1, 4], [2, 5]]))[0].startswith("size")          # a turned table does not pass
    assert g.compare(t, seen(x=[0, 2, 1])) == ["x axis differs"]


def firmware_axes_and_display_axes():
    """Where HP Tuners shows other axes, another row length or a rounded scale, the output keeps what the firmware uses and says so."""
    f = flash(lambda im: (put(im, 0x060000, "6H", *range(5), 32768), put(im, 0x060100, "3H", 0, 600, 800)))
    axes = {"x": memory(0x060100, "uint16", 3), "y": {"name": "Y", "units": "", "kind": "explicit_labels", "labels": [1, 2]}}
    d = definition(0x060000, "uint16", [2, 3], axes=axes, defined_in="Round 5")
    labels = lambda *v: {"name": "Shown", "units": "rpm", "kind": "explicit_labels", "labels": list(v), "source": "HP Tuners"}
    table = {"name": "T", "text": {"unit": "", "x": [0, 500], "xUnit": "rpm", "y": [1, 2, 3], "yUnit": "", "cells": [[0, 1], [2, 3], [4, 32769]]}}
    fix = {"hpt": "1", "value_tolerance": 1, "display": {"size": [3, 2], "axes": {"x": labels(0, 500), "y": labels(1, 2, 3)}}}
    ref = {"extra": [], "round1": {}, "digests": {}, "tables": {"1": table}, "parameters": {"t": fix}, "files": {f.sha: {"tables": {"1": table}, "values": {}}}}
    run = lambda: g.run(f, {"target_os": "99999999", "parameters": [d]}, ref)[0]
    item = run()
    assert item["hpTuners"] == g.CONFIRMED and item["compared"] == "all 6 values agree, HP Tuners shows other axes than the firmware uses"
    assert item["values"] == [[[0, 1, 2], [3, 4, 32768]]] and item["axes"]["x"]["values"] == [0, 600, 800] and item["axes"]["x"]["basis"] == g.READ
    assert item["axes"]["x"]["hpTunersAxis"] == "Shown, 0 to 500 rpm" and item["axes"]["x"]["hpTunersSites"] == [0, 500]
    table["text"]["x"] = [0, 400]                                                        # HP Tuners shows something not on record
    assert run()["hpTuners"] == g.DIFFERS
    table["text"]["x"], fix["value_tolerance"] = [0, 500], 0
    assert run()["compared"] == "1 of 6 values differ"


def whole_run():
    """Definitions, reference, trouble codes and coverage through to the written files."""
    def fill(im):
        put(im, 0x060000, "4H", 1, 2, 3, 4)
        put(im, 0x060010, "3B", 0, 5, 6)
        put(im, 0x1C0000, "3H", 0x0005, 0x0016, 0x0036)
        im[0x1D0000:0x1D0011] = FAKE_VIN.encode()
    f = flash(fill)
    codes = {"name": "Code", "units": "", "kind": "dtc_code_table_u16", "cpu_address": "0x1C0000", "length": 3}
    defs = {"target_os": "99999999", "ecm_family": "E92", "parameters": [
        definition(0x060000, "uint16", [2, 2], id="a", defined_in="Round 3", evidence="seen in " + FAKE_VIN),
        definition(0x060000, "uint16", [2, 2], id="b", defined_in="Round 3"),
        definition(0x060010, "uint8", [3], id="codes", defined_in="Round 3", axes={"x": codes})]}
    table = {"name": "Table", "text": {"unit": "", "x": ["", ""], "xUnit": "", "y": ["", ""], "yUnit": "", "cells": [[1, 2], [3, 4]]}}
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
    assert other == [g.UNREAD, g.UNPROVEN, g.UNREAD]
    ref["parameters"]["b"]["identity"] = "firmware"
    assert g.run(f, defs, ref)[1]["hpTuners"] == g.BY_CODE
    assert g.run(f, defs, dict(ref, files={}))[1]["hpTuners"] == g.BY_CODE_UNREAD


# --- private files ---------------------------------------------------------------

BASELINE = LOCAL / "extracted-r4"                                                       # what tool 0.4.0 wrote for the ten files
REJECTED = (213, 221, 226, 2480, 3131, 6974, 7040, 8052, 8053, 20211, 26461)            # the code contradicts the name Round 5 gives
OTHER_AXES = {"6801", "12063", "12429", "12440", "12587", "12620", "12622", "12624", "12625", "12628", "12662", "12668", "12718", "12741", "12744", "14019",
              "17091", "17093", "26410", "26411", "26412", "26419", "26463", "32950", "32951", "33207", "33906"}


class Private:
    def __init__(self):
        read = lambda name: json.loads((LOCAL / name).read_text(encoding="utf-8"))
        self.defs, self.ref = read("definitions-r5.json"), read("hpt-reference-r5.json")
        self.flashes = [g.Flash(pathlib.Path(p).read_bytes()) for p in sorted(glob.glob(str(LOCAL / "source" / "bin" / "*.bin")))]
        self.items = {f.sha: {i["id"]: i for i in g.run(f, self.defs, self.ref)} for f in self.flashes}


def all_files_extract(p):
    assert len(p.flashes) == 10 and {len(i) for i in p.items.values()} == {1065}


def captures_agree(p):
    assert len(p.ref["files"]) == 7
    for sha in p.ref["files"]:
        count = collections.Counter(i["hpTuners"] for i in p.items[sha].values())
        assert [k for k, i in p.items[sha].items() if i["hpTuners"] == g.DIFFERS] == ["rpm_limit_hysteresis"]
        assert (count[g.CONFIRMED] + count[g.CORRECTED], count[g.SHARED], count[g.BY_CODE], count[g.AGREES]) == (377, 225, 372, 60)


def uncaptured_files_claim_no_proof(p):
    weak = {k for k, f in p.ref["parameters"].items() if f.get("identity") in ("weak", "firmware")}
    for sha in p.items.keys() - p.ref["files"].keys():
        items = p.items[sha].values()
        assert {i["id"] for i in items if i["hpTuners"] in (g.UNPROVEN, g.BY_CODE_UNREAD)} == weak
        assert not any(i["hpTuners"] == g.UNREAD for i in items)
    confidence = {d["id"]: d["confidence"] for d in p.defs["parameters"]}
    assert not [k for k, f in p.ref["parameters"].items() if f.get("identity") == "weak" and confidence.get(k) == "high"]


def trouble_codes_agree(p):
    for sha, seen in p.ref["files"].items():
        item = p.items[sha]["diag_master_dtc_list_complete"]
        assert {c["code"]: [c["serviceEngineSoon"], c["mode"]] for c in item["codes"]} == seen["codes"] and len(seen["codes"]) == 1133


def coverage_is_complete(p):
    rows = p.ref["coverage"]
    assert len(rows) == 1143 and sum(not r["extractedAs"] for r in rows) == 102
    assert sum(r["state"].startswith("HP Tuners operating system patch") for r in rows) == 3
    assert {r["id"] for r in rows if r["state"] == "the code contradicts the Round 5 place"} == set(REJECTED)
    listed = {str(r["id"]) for r in rows if r["extractedAs"]}
    for items in p.items.values():                                                       # what HP Tuners does not have is kept out of its coverage
        only = [i for i in items.values() if not i["hptId"]]
        assert len(only) == 31 and not {i["id"] for i in only} & {k for r in rows for k in r["extractedAs"].split(", ")}
        assert {h for i in items.values() for h in i["hptId"].split(", ") if h} == listed
    assert sum(r["tuned"] == "yes" for r in rows) == 85 and all(r["extractedAs"] for r in rows if r["tuned"] == "yes")


def inferred_axes_are_marked(p):
    items = next(iter(p.items.values())).values()
    count = collections.Counter(a["basis"] for i in items for a in i["axes"].values())
    assert count["generated by firmware code"] == 173 and count[g.EVEN] == 7 and count["index, inferred"] == 14


def axes_of_the_firmware(p):
    """The settings where HP Tuners shows other axes than the code uses, with the sites the code uses."""
    for items in p.items.values():
        by = {i["hptId"]: i["axes"] for i in items.values()}
        assert {h for h, axes in by.items() if any("hpTunersAxis" in a for a in axes.values())} == OTHER_AXES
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
            for stored, shown in zip(by[h]["stored"][0], by[h]["values"][0]):
                assert all(abs(b - a * 100 / 32768) < 1e-5 for a, b in zip(stored, shown))
        assert max(v for r in by["12360"]["values"][0] for v in r) == 100


def values_are_plausible(p):
    """Integers read as floating point give numbers far too small; that is how three wrong tables of 0.3 were found."""
    for items in p.items.values():
        for i in items.values():
            if i["storedType"] == "float32" and i["id"] != "hpt_20090_trans_gear_ratios":       # its unused gears hold such a value
                assert all(not v or 1e-12 < abs(v) < 1e12 for layer in i["stored"] for row in layer for v in row), i["id"]


def baseline_is_kept(p):
    """Same 904 settings, stored data, values and trouble codes as tool 0.4.0 gave in all ten files, from its saved output."""
    flat = lambda v: [x for layer in v for row in layer for x in row]
    saved = sorted(BASELINE.glob("*/extraction.json"))
    assert len(saved) == 10
    for path in saved:
        base = json.loads(path.read_text(encoding="utf-8"))
        now = p.items[base["snapshot"]["sourceSha256"]]
        assert base["snapshot"]["toolVersion"] == "0.4.0" and len(base["calibrations"]) == 904
        for was in base["calibrations"]:
            if was["id"] == "fw_dod_torque_margin_nm":                                       # now known as HP Tuners 2851
                i = next(i for i in now.values() if i["hptId"] == "2851")
                assert (i["stored"], i["dataAddress"]) == (was["stored"], was["dataAddress"])
                continue
            i = now[was["id"]]
            assert flat(i["stored"]) == flat(was["stored"]) and (i["dataAddress"], i["unit"], i.get("codes")) == (was["dataAddress"], was["unit"], was.get("codes"))
            if was["id"] != "hpt_33493_turbo_max_ve":                                        # its scale is corrected to the one in the code
                assert flat(i["values"]) == flat(was["values"]), was["id"]
            for r, a in was["axes"].items():                                                 # HP Tuners misprints up to 18 rpm; otherwise its sites are rounded
                if i["hptId"] not in OTHER_AXES:
                    assert all(x == y or abs(x - y) <= (18 if a["unit"] == "rpm" else 0.5) for x, y in zip(i["axes"][r]["values"], a["values"])), was["id"]


SYNTHETIC = [address_translation, numeric_conversion, display_units, dimensions_and_axis_order, headers, trouble_codes_decode,
             axis_basis, comparison_finds_differences, firmware_axes_and_display_axes, whole_run]
PRIVATE = [all_files_extract, captures_agree, uncaptured_files_claim_no_proof, trouble_codes_agree, coverage_is_complete, inferred_axes_are_marked,
           axes_of_the_firmware, firmware_scales_are_kept, values_are_plausible, baseline_is_kept]


def main():
    failed = 0
    jobs = [(t, ()) for t in SYNTHETIC]
    if (LOCAL / "definitions-r5.json").is_file():
        try:
            p = Private()
        except g.Refusal as e:
            print("FAIL     private files: %s" % e)
            return 1
        jobs += [(t, (p,)) for t in PRIVATE]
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
