#!/usr/bin/env python3
"""T1-T12 from the E1 proposal, plus negative/mutation tests (N1-N4) added
during the E1.1 correction, run against this slice. Prints the measured
number for every test, pass or fail; never hides a shortfall.

Where a test's "ADEF side" is concerned, it reads the actual canonical JSON
run_slice.py wrote under out/ (produced here via the same generic registry
dispatch run_slice.py itself uses), not an in-memory adapter call and not a
raw Garage parser call mislabeled as ADEF's own output (E1.1 item 8).

Exits nonzero if any test failed (E1.1 item 9) - see main()/_exit_code_for.
This file is the evidence for REPORT.md; a failing run is not something to
silence, it's the point of running it.

    python tests/run_tests.py
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
GARAGE = ROOT / "vendor" / "garage-snapshot"

import adef.adapters  # noqa: E402,F401  (import-for-side-effect: registers every adapter)
import adef.run_slice as run_slice  # noqa: E402
from adef.core import registry  # noqa: E402
from adef.core.registry import AdapterManifest  # noqa: E402
from adef.core.envelope import (  # noqa: E402
    CanonicalItem, build_envelope, canonical_bytes, sha256_hex, _extraction_status,
    _default_limitations,
)
from parsers import motec_e35 as _e35  # noqa: E402
from parsers import maxxecu_save as _mx  # noqa: E402
from parsers import motec_pdm as _pdm  # noqa: E402

RESULTS = []


def report(test_id, label, passed, measured, status=None):
    """`status` lets a test report SKIPPED - distinct from PASS, and not a
    failure either (E2.3 review, finding 6: missing evidence must be
    reported as SKIPPED, not silently folded into PASS). Every existing
    caller that does not pass `status` keeps its old PASS/FAIL behaviour
    unchanged, derived from `passed` exactly as before."""
    if status is None:
        status = "PASS" if passed else "FAIL"
    RESULTS.append((test_id, label, status, measured))
    print(f"[{status}] {test_id}  {label}")
    print(f"       {measured}")


def sha256_file(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def _normalize_for_compare(v):
    """Mirror canonical_bytes' own JSON defaulting (sets -> sorted lists,
    tuples -> lists) on the INDEPENDENT/parser side of a comparison, so a
    round trip is judged on value equality, not on container type."""
    if isinstance(v, (set, frozenset)):
        return sorted(v)
    if isinstance(v, (tuple, list)):
        return [_normalize_for_compare(x) for x in v]
    if isinstance(v, dict):
        return {k: _normalize_for_compare(x) for k, x in v.items()}
    return v


def _load_envelope_for(adapter_id: str, path) -> dict:
    """Read the ACTUAL canonical JSON run_slice.py wrote for this file under
    out/ - the real artifact, not a fresh in-memory adapter call. Mirrors
    run_slice.py's own identity choice (E2.3 review, finding 2): an adapter
    that supplies AdapterManifest.identity is keyed by that hash, not the
    plain source-bytes hash, because that is what run_slice.py actually
    named the output file with."""
    manifest = registry.for_path(str(path))
    if manifest is not None and manifest.identity is not None:
        sha = manifest.identity(str(path))
    else:
        sha = sha256_file(path)
    out_path = ROOT / "out" / adapter_id / (sha[:16] + ".json")
    return json.loads(out_path.read_text(encoding="utf-8"))


def _envelope_round_trip_items(path: str) -> dict:
    """Build an envelope through the generic registry (same path run_slice.py
    takes), serialize it with the production encoder, deserialize it back,
    and return {item id: full item dict}. T5 checks recovered values
    against this, not against the in-memory adapter output."""
    data = pathlib.Path(path).read_bytes()
    manifest = registry.for_path(path)
    items, level_counts, warnings, verification = manifest.extract(path)
    env = build_envelope(manifest.adapter_id, manifest.adapter_version,
                          sha256_hex(data), items, level_counts, warnings,
                          verification=verification)
    recovered = json.loads(canonical_bytes(env).decode("utf-8"))
    return {i["id"]: i for i in recovered["content"]["items"]}


E35_DIR = GARAGE / "cars" / "z4" / "source"
E35_FILES = sorted(E35_DIR.rglob("*.e35"))
MAXX_FILES = [
    GARAGE / "cars" / "porsche-914" / "source" / "2024-5-13.MaxxECU-save",
    GARAGE / "cars" / "porsche-914" / "source" / "tunes" / "2023-4-26 after dyno.MaxxECU-save",
]
HTT_FILE = GARAGE / "cars" / "c7-corvette" / "source" / "c7-corvette-torque-management.htt"
HTT_NAMES = GARAGE / "cars" / "c7-corvette" / "source" / "c7-corvette-torque-management-names.csv"
PDM_FILE = GARAGE / "cars" / "z4" / "source" / "BMW_Z4_18_2026_01_01_diff-pump_reverse.pdm"
ALL_SOURCE_FILES = E35_FILES + MAXX_FILES + [HTT_FILE, HTT_NAMES, PDM_FILE]


# --------------------------------------------------------------------- T1
def t1_parsers_untouched():
    expected = {
        "parsers/test_e35.py": "178 checks passed",
        "parsers/test_maxxecu.py": "all 55 checks passed",
        "parsers/test_hp_tuners_htt.py": "37 checks passed",
        "parsers/test_hp_tuners_htt_compare.py": "15 checks passed",
        "parsers/test_registry.py": "270 checks passed",
    }
    lines = []
    ok = True
    for script, want in expected.items():
        r = subprocess.run([sys.executable, "-I", script], cwd=GARAGE,
                            capture_output=True, text=True)
        got = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "(no output)"
        match = want in got
        ok = ok and match and r.returncode == 0
        lines.append(f"{script}: {got!r} (expected to contain {want!r}) "
                     f"rc={r.returncode}")
    report("T1", "Parsers untouched (5 existing suites, run with shims present)",
            ok, "; ".join(lines))


# --------------------------------------------------------------------- T2
def t2_originals_untouched(pre_hashes):
    post_hashes = {str(p): sha256_file(p) for p in ALL_SOURCE_FILES}
    diffs = [p for p in pre_hashes if pre_hashes[p] != post_hashes[p]]
    report("T2", "Originals untouched (SHA-256 before vs after every run)",
            not diffs, f"{len(pre_hashes)} source files hashed; {len(diffs)} changed")


# --------------------------------------------------------------------- T3
FORBIDDEN_TOKENS = ["motec", "e35", "maxx", "htt", "hp_tuners", "haltech",
                     "nsp", "pdm", "aim", "xrk", "synthwidget", "widget"]

# The envelope schema every adapter's output must share, regardless of
# manufacturer - this is what "core is manufacturer-free" means at the
# output level, not just in core/*.py's own source text.
_ENVELOPE_CONTENT_KEYS = {
    "adapter", "adapterVersion", "sourceSha256", "extractionStatus",
    "verification", "coverage", "items", "warnings", "limitations",
}


def t3_core_manufacturer_free():
    import re
    core_files = sorted((ROOT / "adef" / "core").glob("*.py"))
    hits = []
    for f in core_files:
        text = f.read_text(encoding="utf-8").lower()
        for tok in FORBIDDEN_TOKENS:
            # word-boundary match: a bare substring hit (e.g. "nsp" inside
            # "inspect", "aim" inside "claims") is an English word, not a
            # manufacturer token, and would be a false positive here.
            if re.search(rf"\b{re.escape(tok)}\b", text):
                hits.append(f"{f.name}: contains {tok!r}")
    # core source identical regardless of how many/which adapters are
    # imported - import combinations and hash core files each time.
    import importlib
    hashes = set()
    combos = [
        ["adef.adapters.motec_e35_adapter"],
        ["adef.adapters.motec_e35_adapter", "adef.adapters.maxxecu_adapter"],
        ["adef.adapters.motec_e35_adapter", "adef.adapters.maxxecu_adapter",
         "adef.adapters.hp_tuners_htt_adapter"],
        ["adef.adapters.motec_e35_adapter", "adef.adapters.maxxecu_adapter",
         "adef.adapters.hp_tuners_htt_adapter", "adef.adapters.motec_pdm_adapter"],
        ["adef.adapters.motec_e35_adapter", "adef.adapters.maxxecu_adapter",
         "adef.adapters.hp_tuners_htt_adapter", "adef.adapters.motec_pdm_adapter",
         "adef.adapters.synthetic_adapter"],
    ]
    for combo in combos:
        for mod in combo:
            importlib.import_module(mod)
        h = hashlib.sha256(b"".join(f.read_bytes() for f in core_files)).hexdigest()
        hashes.add(h)

    # ACTUAL ADEF OUTPUT check: every envelope written under out/ this run -
    # 5 different adapters, 5 different formats - has the exact same
    # top-level content schema. The core produced every one of them without
    # ever branching on which adapter it was.
    out_dir = ROOT / "out"
    schema_mismatches = []
    envelope_files = [p for p in out_dir.rglob("*.json") if p.name != "manifest.json"]
    for jf in envelope_files:
        keys = set(json.loads(jf.read_text(encoding="utf-8"))["content"].keys())
        if keys != _ENVELOPE_CONTENT_KEYS:
            schema_mismatches.append(f"{jf.relative_to(ROOT)}: {keys}")

    ok = not hits and len(hashes) == 1 and not schema_mismatches
    report("T3", "Core is manufacturer-free: no forbidden token; core bytes "
                 "identical across adapter counts; every actual written "
                 "envelope (5 adapters) shares the identical content schema",
            ok,
            f"forbidden-token hits: {hits or 'none'}; "
            f"core byte-hash across {len(combos)} adapter combinations: "
            f"{len(hashes)} distinct hash(es) ({next(iter(hashes))[:12]}...); "
            f"{len(envelope_files)} written envelopes checked, "
            f"{len(schema_mismatches)} schema mismatch(es)")


# --------------------------------------------------------------------- T4
def t4_repeatability():
    targets = [str(E35_FILES[0]), str(MAXX_FILES[0]), str(HTT_FILE)]
    bad = []
    for path in targets:
        manifest = registry.for_path(path)
        data = pathlib.Path(path).read_bytes()
        hashes = set()
        for _ in range(3):
            items, level_counts, warnings, verification = manifest.extract(path)
            env = build_envelope(manifest.adapter_id, manifest.adapter_version,
                                  sha256_hex(data), items, level_counts, warnings,
                                  verification=verification)
            hashes.add(env["runMetadata"]["contentHash"])
        if len(hashes) != 1:
            bad.append(f"{manifest.adapter_id}: {len(hashes)} distinct hashes "
                       f"across 3 runs")

    # order independence: run all 20 e35 files in two different orders
    # (through the registry, same as production), confirm each file's own
    # hash is unaffected by which order it ran in.
    def _hash_via_registry(p):
        manifest = registry.for_path(str(p))
        data = p.read_bytes()
        items, level_counts, warnings, verification = manifest.extract(str(p))
        env = build_envelope(manifest.adapter_id, manifest.adapter_version,
                              sha256_hex(data), items, level_counts, warnings,
                              verification=verification)
        return env["runMetadata"]["contentHash"]

    order_a = list(E35_FILES)
    order_b = list(reversed(E35_FILES))
    hashes_a = {str(p): _hash_via_registry(p) for p in order_a}
    hashes_b = {str(p): _hash_via_registry(p) for p in order_b}
    order_diffs = [p for p in hashes_a if hashes_a[p] != hashes_b[p]]
    if order_diffs:
        bad.append(f"{len(order_diffs)} file(s) changed hash when run in a "
                    f"different order")
    report("T4", "Repeatability (hash identical across 3 runs and across file "
                 "order, dispatched generically through the registry each time)",
            not bad, f"checked {len(targets)} adapters x3 runs, "
                     f"{len(E35_FILES)} e35 files x2 orders; issues: {bad or 'none'}")


# --------------------------------------------------------------------- T5
def t5_lossless_round_trip():
    """Real serialize -> deserialize -> value-recovery round trip (E1.1 item
    2): every comparison below reads `by_id`, which came from JSON bytes
    that were actually produced by canonical_bytes() and then parsed back
    with json.loads(), not from the adapter's in-memory return value."""
    total, mismatches = 0, []

    for p in E35_FILES:
        by_id = _envelope_round_trip_items(str(p))
        data = p.read_bytes()
        tables = _e35.read_tables(data)
        for name, t in tables.items():
            if not t["rows"] or t["warnings"]:
                continue
            for r, row in enumerate(t["rows"]):
                for c, v in enumerate(row):
                    total += 1
                    rec = by_id.get(f"table/{name}/y{r}/x{c}")
                    if rec is None or rec["value"] != v:
                        mismatches.append(f"{p.name}:{name}[{r}][{c}]")
            for axis_label in ("x", "y"):
                axis = t[axis_label]
                for i, v in enumerate(axis["values"]):
                    total += 1
                    rec = by_id.get(f"table/{name}/axis/{axis_label}/{i}")
                    if rec is None or rec["value"] != v:
                        mismatches.append(f"{p.name}:{name}/axis/{axis_label}/{i}")
        all_recs = _e35.load_schema(include_conflicts=True)
        clean_recs = [r for r in all_recs if not r.get("conflicts_anchor")]
        for rec in clean_recs:
            block = _e35.read_block(data, rec)
            total += 1
            got = by_id.get(f"schema/0x{rec['e35']:05x}")
            if got is None or got["value"] != _normalize_for_compare(block):
                mismatches.append(f"{p.name}:schema/0x{rec['e35']:05x}")

    for p in MAXX_FILES:
        by_id = _envelope_round_trip_items(str(p))
        parsed = _mx.parse(str(p))
        for name, v in parsed["settings"].items():
            total += 1
            rec = by_id.get(f"setting/{name}")
            if rec is None or rec["value"] != _normalize_for_compare(v):
                mismatches.append(f"{p.name}:setting/{name}")
        for t in parsed["tables"]:
            if not t["shape_ok"]:
                continue
            for r, row in enumerate(t["rows"]):
                for c, v in enumerate(row):
                    total += 1
                    rec = by_id.get(f"table/{t['name']}/y{r}/x{c}")
                    if rec is None or rec["value"] != v:
                        mismatches.append(f"{p.name}:{t['name']}[{r}][{c}]")
            for axis_name, axis in t["axes"].items():
                for i, v in enumerate(axis["values"]):
                    total += 1
                    rec = by_id.get(f"table/{t['name']}/axis/{axis_name}/{i}")
                    if rec is None or rec["value"] != v:
                        mismatches.append(f"{p.name}:{t['name']}/axis/{axis_name}/{i}")

    by_id = _envelope_round_trip_items(str(HTT_FILE))
    from parsers import hp_tuners_htt as _htt
    parsed = _htt.parse(str(HTT_FILE), names_csv=str(HTT_NAMES))
    for s in parsed["scalars"]:
        total += 1
        rec = by_id.get(f"scalar/{s['parameter_id']}")
        if rec is None or rec["value"] != s["value"]:
            mismatches.append(f"htt:scalar/{s['parameter_id']}")
    for t in parsed["tables"]:
        total += 1
        rec = by_id.get(f"table/{t['parameter_id']}")
        if rec is None or rec["value"] != _normalize_for_compare(t["rows"]):
            mismatches.append(f"htt:table/{t['parameter_id']}")
        total += 1
        rec_text = by_id.get(f"table-text/{t['parameter_id']}")
        if rec_text is None or rec_text["value"] != t["text"]:
            mismatches.append(f"htt:table-text/{t['parameter_id']}")

    ratio = 1 - len(mismatches) / total if total else 0
    report("T5", "Lossless round trip: canonical_bytes() -> json.loads() "
                 "recovered value == parser's own value, across table "
                 "cells, axis sites and typed schema blocks",
            not mismatches, f"{total} items checked through an actual "
                             f"serialize/deserialize cycle, "
                             f"{len(mismatches)} mismatch(es), {ratio*100:.3f}% exact")


# --------------------------------------------------------------------- T6
def t6_e35_accuracy():
    sweep_ok = True
    sweep_detail = []
    for p in E35_FILES:
        env = _load_envelope_for("motec-e35-shim", p)["content"]
        tables_cov = env["coverage"]["tables"]
        table_warnings = [w for w in env["warnings"] if w.startswith("table ")]
        if tables_cov["extracted"] != 8 or tables_cov["unknown"] != 0 or table_warnings:
            sweep_ok = False
            sweep_detail.append(f"{p.name}: extracted={tables_cov['extracted']}/8, "
                                  f"warnings={table_warnings}")

    anchors_ok = True
    anchor_detail = []

    baseline = next(p for p in E35_FILES if p.name == "Z4 config 12_19_25test.e35"
                     and p.parent == E35_DIR)
    bt_by_id = {i["id"]: i["value"] for i in
                _load_envelope_for("motec-e35-shim", baseline)["content"]["items"]}
    # shape only (row/col counts), never used for the compared VALUE - the
    # compared value always comes from the actual written envelope above.
    bt_shape = _e35.read_tables(baseline.read_bytes())
    n_rows = len(bt_shape["Fuel Main"]["rows"])
    n_cols = len(bt_shape["Fuel Main"]["rows"][0])
    checks = [
        ("baseline Fuel Main bottom-left",
         round(bt_by_id["table/Fuel Main/y0/x0"], 3), 16.5),
        ("baseline Fuel Main top-right",
         round(bt_by_id[f"table/Fuel Main/y{n_rows - 1}/x{n_cols - 1}"], 3), 54.4),
        ("baseline Ign Main anchor",
         round(bt_by_id["table/Ign Main/y0/x0"], 3), 11.0),
    ]

    start_path = E35_DIR / "m800-tunes" / "Start.e35"
    start_by_id = {i["id"]: i["value"] for i in
                    _load_envelope_for("motec-e35-shim", start_path)["content"]["items"]}
    start_shape = _e35.read_tables(start_path.read_bytes())
    ign_rows = len(start_shape["Ign Main"]["rows"])
    ign_cols = len(start_shape["Ign Main"]["rows"][0])
    ign_vals = sorted({start_by_id[f"table/Ign Main/y{r}/x{c}"]
                        for r in range(ign_rows) for c in range(ign_cols)})
    fuel_row0 = [start_by_id[f"table/Fuel AT Comp/y0/x{c}"] for c in range(6)]
    checks += [
        ("factory Ign Main flat value", ign_vals, [10.0]),
        ("factory Fuel AT Comp row0[:6]", fuel_row0,
         [10.0, 8.0, 4.0, 0.0, -4.0, -8.0]),
    ]

    # Identified by content hash, not filename: this file's name embeds a
    # real person's name, and this test's source is committed to the repo.
    FOUR_LITRE_SHA256 = ("9afdc979e910b47a35ceac0433764fee6fd2c8482bb19c238"
                         "17e18aeba7365ac")
    four_litre = next((p for p in E35_FILES
                        if hashlib.sha256(p.read_bytes()).hexdigest()
                        == FOUR_LITRE_SHA256), None)
    if four_litre is not None:
        four_litre_by_id = {i["id"]: i["value"] for i in
                              _load_envelope_for("motec-e35-shim", four_litre)
                              ["content"]["items"]}
        four_litre_shape = _e35.read_tables(four_litre.read_bytes())
        n_y = len(four_litre_shape["Ign Main"]["y"]["values"])
        y_axis_vals = [four_litre_by_id[f"table/Ign Main/axis/y/{i}"]
                       for i in range(n_y)]
        checks.append(("4.0 tune Ign Main y axis", y_axis_vals,
                        [0.0, 20.0, 40.0, 60.0, 70.0, 80.0, 90.0, 100.0]))
    else:
        anchors_ok = False
        anchor_detail.append("4.0-litre tune (by content hash) not found in corpus")

    for label, got, want in checks:
        if got != want:
            anchors_ok = False
            anchor_detail.append(f"{label}: got {got!r} want {want!r}")

    report("T6", "e35 accuracy (from ACTUAL written envelopes): 8/8 tables, "
                 "0 warnings on all 20; screenshot-anchored cells on 3 of 20 "
                 "match exactly (parser agreement vs demonstrated accuracy - "
                 "see REPORT.md)",
            sweep_ok and anchors_ok,
            f"structural sweep over {len(E35_FILES)} written envelopes: "
            f"{'all 8/8 clean' if sweep_ok else sweep_detail}; "
            f"screenshot anchors checked on 3 files (baseline, factory, "
            f"4.0-litre): {len(checks)} pinned values, "
            f"{'all exact' if anchors_ok else anchor_detail}")


# --------------------------------------------------------------------- T7
def t7_e35_partial_delivery():
    all_recs = _e35.load_schema(include_conflicts=True)
    clean_recs = [r for r in all_recs if not r.get("conflicts_anchor")]
    bytes_described = sum(r["rows"] * r["cols"] * r["size"] for r in clean_recs)
    file_size = E35_FILES[0].stat().st_size
    ratio = bytes_described / file_size

    # 0 unknown-to-verified promotions, checked against the ACTUAL written
    # envelope for this file, not a fresh in-memory extract() call.
    env = _load_envelope_for("motec-e35-shim", E35_FILES[0])["content"]
    schema_ids = {i["id"] for i in env["items"] if i["level"] == "schema-records"}
    conflict_offsets = {f"schema/0x{r['e35']:05x}" for r in all_recs
                         if r.get("conflicts_anchor")}
    promoted = schema_ids & conflict_offsets

    ok = (round(ratio, 3) == 0.586) and not promoted
    report("T7", "e35 partial delivery: typed share == schema's 58.6%; "
                 "0 unknown-to-verified promotions in the actual written output",
            ok, f"{bytes_described}/{file_size} bytes = {ratio*100:.2f}% typed "
                f"(schema declares 58.6%); {len(conflict_offsets)} conflict-flagged "
                f"records excluded; {len(promoted)} promoted into extracted items")


# --------------------------------------------------------------------- T8
def _settings_accounted(extracted: int, unknown: int, independent: int) -> bool:
    """The accounting rule T8 (and N3) check: ADEF's own declared
    extracted+unknown must add up to the independent count. A gap here
    means some element was silently dropped instead of being counted as
    unknown."""
    return extracted + unknown == independent


def t8_maxxecu_completeness():
    diffs = []
    details = []
    ok = True
    for p in MAXX_FILES:
        root = ET.fromstring(_mx.read_text(p))
        n_settings_indep = sum(1 for _ in root.iter("ECUSettingsItem"))
        n_tables_indep = sum(1 for _ in root.iter("DynamicTable"))

        env = _load_envelope_for("maxxecu-save-shim", p)["content"]
        settings_cov = env["coverage"]["settings"]
        tables_cov = env["coverage"]["tables"]

        settings_accounted = _settings_accounted(
            settings_cov["extracted"], settings_cov["unknown"], n_settings_indep)
        tables_accounted = _settings_accounted(
            tables_cov["extracted"], tables_cov["unknown"], n_tables_indep)
        details.append(f"{p.name}: settings extracted={settings_cov['extracted']} "
                        f"unknown={settings_cov['unknown']} independent={n_settings_indep}; "
                        f"tables extracted={tables_cov['extracted']} "
                        f"unknown={tables_cov['unknown']} independent={n_tables_indep}")
        if not settings_accounted or not tables_accounted:
            ok = False
            diffs.append(f"{p.name}: settings_accounted={settings_accounted}, "
                          f"tables_accounted={tables_accounted}")
        # a real, unexplained shortfall must be visible in the envelope's own
        # warnings, not silently absorbed into "unknown" with no explanation
        if settings_cov["unknown"] > 0 and not any(
                "independent XML count" in w for w in env["warnings"]):
            ok = False
            diffs.append(f"{p.name}: settings unknown>0 but no explanatory warning")

    report("T8", "MaxxECU completeness: ADEF's own declared coverage "
                 "(extracted+unknown) accounts for every independently-"
                 "counted XML element, and any shortfall is explained in a "
                 "warning rather than passing unconditionally",
            ok, "; ".join(details) + (f"; discrepancies: {diffs}" if diffs else
                                        "; fully accounted on both files"))


# --------------------------------------------------------------------- T9
def t9_htt_completeness():
    env = _load_envelope_for("hp-tuners-htt-shim", HTT_FILE)["content"]
    cov = env["coverage"]
    extracted = (cov["enumerations"]["extracted"], cov["scalars"]["extracted"],
                 cov["tables"]["extracted"])
    declared = (cov["enumerations"]["expected"], cov["scalars"]["expected"],
                cov["tables"]["expected"])
    catalog_cov = cov.get("catalog", {})
    bound_by_position = sum(1 for i in env["items"] if i["level"] == "catalog")
    post_items = [i for i in env["items"] if i["id"] == "file/trailer"]
    ok = extracted == declared and bound_by_position == 0
    report("T9", "htt completeness: ADEF's own coverage counts (extracted "
                 "from the actual written envelope) == declared section "
                 "counts; 0 catalog names bound by position in the actual "
                 "canonical output",
            ok, f"enum/scalar/table extracted={extracted} declared={declared}; "
                f"catalog rows expected={catalog_cov.get('expected')} "
                f"items-at-catalog-level={bound_by_position}; "
                f"post-table item present={bool(post_items)}")


# The two files in this corpus whose filename embeds a real person's name,
# identified by content hash so neither name is ever a literal string in
# this committed file. Other filenames (Start.e35, "diff-pump_reverse",
# "torque-management", ...) are ordinary engineering terms that legitimately
# recur in canonical output too, so widening this check to every filename
# in the corpus produces false positives rather than catching anything real.
_NAMED_FILE_SHA256 = {
    "b8f96810122065d085a2a1b29a5c47cf42e4b0250a6e2ca1adb38d4195d12e38",
    "9afdc979e910b47a35ceac0433764fee6fd2c8482bb19c23817e18aeba7365ac",
}


def _filename_derived_tokens():
    """Forbidden substrings, computed from the REAL local filenames of the
    two known-risky files at test time - never hardcoded as a name here."""
    import re
    named = [p for p in E35_FILES
             if hashlib.sha256(p.read_bytes()).hexdigest() in _NAMED_FILE_SHA256]
    return {tok for p in named for tok in re.split(r"[^A-Za-z]+", p.stem)
            if len(tok) >= 4}


# --------------------------------------------------------------------- T10
def t10_output_privacy():
    forbidden_values = []
    for p in MAXX_FILES:
        parsed = _mx.parse(str(p))
        if parsed.get("serial"):
            forbidden_values.append((f"maxxecu unit serial ({p.name})", parsed["serial"]))
    if PDM_FILE.exists():
        pdm_parsed = _pdm.parse_pdm(str(PDM_FILE))
        if pdm_parsed.get("serial"):
            forbidden_values.append(("pdm device serial", pdm_parsed["serial"]))
    forbidden_tokens = _filename_derived_tokens()

    out_dir = ROOT / "out"
    offenders = []

    # 1. every canonical JSON + manifest.json actually written under out/
    json_files = list(out_dir.rglob("*.json"))
    for jf in json_files:
        text = jf.read_text(encoding="utf-8", errors="replace")
        for label, val in forbidden_values:
            if val and val in text:
                offenders.append(f"{jf.relative_to(ROOT)}: contains {label}")
        for tok in forbidden_tokens:
            if re.search(rf"{re.escape(tok)}", text):
                offenders.append(f"{jf.relative_to(ROOT)}: contains {tok!r} "
                                  f"(from a real source filename)")
        if jf.name != "manifest.json":
            if not all(c in "0123456789abcdef" for c in jf.stem):
                offenders.append(f"{jf.relative_to(ROOT)}: filename is not a bare hash")

    # 2. the orchestrator's ACTUAL console output on a real rerun, captured
    #    as a subprocess (not assumed clean because the source claims to be)
    #    - a prior version of this script leaked two real names exactly
    #    this way; this check is what would have caught it.
    proc = subprocess.run([sys.executable, "-I", "adef/run_slice.py"], cwd=ROOT,
                           capture_output=True, text=True)
    console_text = proc.stdout + proc.stderr
    if proc.returncode != 0:
        offenders.append(f"run_slice.py exited {proc.returncode} on rerun: "
                          f"{proc.stderr[-500:]}")
    for label, val in forbidden_values:
        if val and val in console_text:
            offenders.append(f"console output: contains {label}")
    for tok in forbidden_tokens:
        if re.search(rf"{re.escape(tok)}", console_text):
            offenders.append(f"console output: contains {tok!r} "
                              f"(from a real source filename)")

    # 3. every expected output must actually exist - a missing output is a
    #    failure path to catch, not something to pass silently.
    expected_adapters = {"motec-e35-shim", "maxxecu-save-shim",
                          "hp-tuners-htt-shim", "synthetic-widget-shim",
                          "haltech-nsp-axis-copy-shim",
                          "haltech-nsp-scalar-page-shim",
                          "haltech-nsp-listbox-shim",
                          "haltech-nsp-definition-shim"}  # synthetic fixtures always present
    if PDM_FILE.exists():
        expected_adapters.add("motec-pdm-shim")
    present_adapters = {d.name for d in out_dir.iterdir() if d.is_dir()}
    missing_adapters = expected_adapters - present_adapters
    if missing_adapters:
        offenders.append(f"missing expected output directories: {sorted(missing_adapters)}")

    manifest_path = out_dir / "manifest.json"
    if not manifest_path.exists():
        offenders.append("manifest.json missing")
    else:
        manifest_summary = json.loads(manifest_path.read_text(encoding="utf-8"))
        bad_entries = [e for e in manifest_summary["entries"]
                        if e["status"] == "ok" and e["outPath"] is None]
        if bad_entries:
            offenders.append(f"{len(bad_entries)} manifest entries have "
                              f"status=ok but no outPath")

    report("T10", "Output privacy + completeness: both MaxxECU unit serials, "
                  "the PDM device serial, and personal-name tokens absent from "
                  "every file under out/ AND from the orchestrator's actual "
                  "console output on a real subprocess rerun; every expected "
                  "adapter output directory and the manifest actually exist",
            not offenders,
            f"{len(json_files)} json files scanned, console output scanned "
            f"({len(console_text)} chars, rerun rc={proc.returncode}), "
            f"{len(offenders)} offender(s): {offenders or 'none'}")


# --------------------------------------------------------------------- T11
def t11_revision_diff():
    env_old = _load_envelope_for("maxxecu-save-shim", MAXX_FILES[1])["content"]  # 2023
    env_new = _load_envelope_for("maxxecu-save-shim", MAXX_FILES[0])["content"]  # 2024
    settings_old = {i["id"][len("setting/"):]: i["value"] for i in env_old["items"]
                     if i["id"].startswith("setting/")}
    settings_new = {i["id"][len("setting/"):]: i["value"] for i in env_new["items"]
                     if i["id"].startswith("setting/")}
    keys_a, keys_b = set(settings_old), set(settings_new)
    added = keys_b - keys_a
    removed = keys_a - keys_b
    changed = {k for k in keys_a & keys_b if settings_old[k] != settings_new[k]}

    # independent diff: straight off the raw XML text values, bypassing the
    # parser's and the adapter's type coercion entirely
    def raw_settings(p):
        root = ET.fromstring(_mx.read_text(p))
        return {el.get("name"): (el.text or "").strip()
                for el in root.iter("ECUSettingsItem")}
    ra, rb = raw_settings(MAXX_FILES[1]), raw_settings(MAXX_FILES[0])
    r_added = set(rb) - set(ra)
    r_removed = set(ra) - set(rb)
    r_changed = {k for k in set(ra) & set(rb) if ra[k] != rb[k]}

    agree = (added, removed, changed) == (r_added, r_removed, r_changed)
    report("T11", "Revision diff: the diff over ADEF's ACTUAL written "
                   "canonical output agrees with an independent raw-XML-text "
                   "diff",
            agree, f"canonical (from out/): +{len(added)} -{len(removed)} "
                   f"~{len(changed)}; raw-text: +{len(r_added)} -{len(r_removed)} "
                   f"~{len(r_changed)}")


# --------------------------------------------------------------------- T12
def t12_consumer_usefulness():
    from adef.consumer import describe
    out_dir = ROOT / "out"
    tried, ok = 0, 0
    for jf in sorted(out_dir.rglob("*.json")):
        if jf.name == "manifest.json":
            continue
        env = json.loads(jf.read_text(encoding="utf-8"))
        try:
            text = describe(env)
            assert "canonical items" in text
            assert "extraction status" in text
            assert "verification scope" in text
            ok += 1
        except Exception as e:
            print(f"       consumer failed on {jf}: {e}")
        tried += 1
    report("T12", "Consumer usefulness: answers what/how-sure/what's-missing, "
                  "including extraction status and verification scope, from "
                  "canonical content + run metadata alone, for every actual "
                  "written file",
            ok == tried, f"{ok}/{tried} files produced a usable consumer view")


# --------------------------------------------------------------------- T13
HALTECH_NSP_FILE = ROOT / "local" / "haltech-nsp" / "maserati" / "maserati.nsp-axis-table-copies.json"
HALTECH_NSP_SYNTHETIC_FILE = (ROOT / "fixtures" / "haltech_nsp_synthetic"
                               / "synthetic.nsp-axis-table-copies.json")


def t13_haltech_nsp_axis_copy():
    """E2/E2.3: the application-driven adapter (haltech_nsp_adapter.py),
    read from ADEF's ACTUAL written output under out/ (E1.1 item 8), not a
    fresh extract() call. Real evidence under local/ is machine-local and
    git-ignored (README's E2 reproduction instructions say how to recapture
    it) - absent, this reports SKIPPED, not PASS (E2.3 review, finding 6:
    T14 below is the always-on counterpart that needs no real evidence)."""
    if not HALTECH_NSP_FILE.exists():
        report("T13", "Haltech NSP axis-copy adapter: every captured table's "
                      "shape matches map-ids.json and every cell/axis agrees "
                      "exactly with Garage's own unlocked map.xml decode",
                True, "no local/haltech-nsp evidence on this machine (see "
                      "README; T14 runs unconditionally against a synthetic "
                      "fixture instead)", status="SKIPPED")
        return
    env = _load_envelope_for("haltech-nsp-axis-copy-shim", HALTECH_NSP_FILE)
    c = env["content"]
    manifest_table_count = len(json.loads(HALTECH_NSP_FILE.read_text(encoding="utf-8-sig"))["tables"])
    table_items = [i for i in c["items"] if i["kind"] == "axis-table"]
    # A table absent from map-ids.json entirely (E2.3 continuation: most of
    # the newly-captured O2 Control/Transient Throttle tables, and the two
    # "not_located" Corrections tables) reports shapeAgreesWithMapIds=None -
    # "no claim made", not a disagreement - so None must not fail this
    # check the way an actual False (in map-ids, but the wrong shape) would.
    shapes_agree = all(i["value"]["shapeAgreesWithMapIds"] in (True, None) for i in table_items)
    v = c["verification"] or {}
    rounded = v.get("roundedCompare", {})
    exact = v.get("exactIntegerCompare", {})
    fully_verified = sorted(rounded.get("fullyVerifiedTables", []))
    expected_tables = sorted(i["id"].split("/", 1)[1] for i in table_items)
    # Only tables map-ids.json actually located ("named" provenance) can
    # ever appear in fullyVerifiedTables (hm.compare() needs a spec's
    # divide_by to convert cells at all) - the many "typed-unknown" tables
    # captured this continuation are expected to be ABSENT from that list,
    # not a verification shortfall.
    named_tables = sorted(i["id"].split("/", 1)[1] for i in table_items
                           if i["provenance"] == "named")
    all_cells_agree = (rounded.get("cellsChecked", 0) > 0
                       and rounded.get("cellsAgree") == rounded.get("cellsChecked"))
    all_cells_exact = (exact.get("cellsChecked", 0) > 0
                        and exact.get("cellsExactMatch") == exact.get("cellsChecked"))
    all_tables_verified = fully_verified == named_tables
    calibration_cov = c["coverage"].get("calibration", {})
    # Capture-set completeness (every table THIS manifest named) is expected
    # to be complete; calibration completeness (every table map-ids.json has
    # actually located) is NOT, honestly, while only 3 of ~56 located tables
    # have been captured (E2.3 review, finding 3) - that the overall status
    # reads "partial" here is the correction working, not a regression.
    status_honest = (c["extractionStatus"] == "partial"
                      and calibration_cov.get("unknown", 0) > 0)
    ok = (len(table_items) == manifest_table_count and shapes_agree and all_cells_agree
          and all_cells_exact and all_tables_verified and status_honest)
    report("T13", "Haltech NSP axis-copy adapter: every captured table's "
                  "shape matches map-ids.json and every cell/axis agrees "
                  "exactly with Garage's own unlocked map.xml decode",
            ok, f"{len(table_items)} table(s): {expected_tables}; shapes "
                f"agree: {shapes_agree}; rounded cells agree: "
                f"{rounded.get('cellsAgree')}/{rounded.get('cellsChecked')}; "
                f"exact-integer cells agree: {exact.get('cellsExactMatch')}/"
                f"{exact.get('cellsChecked')}; fully verified: {fully_verified}; "
                f"extractionStatus={c['extractionStatus']!r} "
                f"(honestly partial - calibration coverage "
                f"{calibration_cov.get('extracted')}/{calibration_cov.get('expected')}); "
                f"warnings={c['warnings']}")


# --------------------------------------------------------------------- T15
HALTECH_NSP_SCALAR_FILE = ROOT / "local" / "haltech-nsp" / "maserati" / "maserati.nsp-scalar-pages.json"
HALTECH_NSP_SCALAR_SYNTHETIC_FILE = (ROOT / "fixtures" / "haltech_nsp_scalar_synthetic"
                                      / "synthetic.nsp-scalar-pages.json")


def t15_haltech_nsp_scalar_page():
    """E2.3 continuation: the scalar/enum/checkbox adapter
    (haltech_nsp_scalar_adapter.py), read from ADEF's ACTUAL written output
    under out/ (E1.1 item 8), not a fresh extract() call. Real evidence
    under local/ is machine-local and git-ignored - absent, this reports
    SKIPPED, not PASS (same discipline as T13/T14: T16 below is the
    always-on counterpart that needs no real evidence)."""
    if not HALTECH_NSP_SCALAR_FILE.exists():
        report("T15", "Haltech NSP scalar-page adapter: every captured "
                      "page's fields extract with the right kind (scalar/"
                      "enum/checkbox) and numeric parsing",
                True, "no local/haltech-nsp scalar-page evidence on this "
                      "machine (see README; T16 runs unconditionally "
                      "against a synthetic fixture instead)", status="SKIPPED")
        return
    env = _load_envelope_for("haltech-nsp-scalar-page-shim", HALTECH_NSP_SCALAR_FILE)
    c = env["content"]
    manifest_page_count = len(json.loads(
        HALTECH_NSP_SCALAR_FILE.read_text(encoding="utf-8-sig"))["pages"])
    page_items = [i for i in c["items"] if i["level"] == "fields"]
    pages_cov = c["coverage"]["pages"]
    ok = (pages_cov["extracted"] == manifest_page_count and pages_cov["unknown"] == 0
          and len(page_items) > 0
          and all(i["value"].get("controlType") in ("Edit", "ComboBox", "CheckBox")
                  for i in page_items))
    report("T15", "Haltech NSP scalar-page adapter: every captured page's "
                  "fields extract with the right kind (scalar/enum/"
                  "checkbox) and numeric parsing",
            ok, f"{pages_cov['extracted']}/{manifest_page_count} pages "
                f"extracted, {pages_cov['unknown']} unknown; "
                f"{len(page_items)} field(s); "
                f"warnings={c['warnings']}")


def t16_haltech_nsp_scalar_synthetic_fixture():
    """Always-on counterpart to T15 (mirrors T14's rationale): exercises the
    same adapter against an invented, committed, non-sensitive fixture
    (fixtures/haltech_nsp_scalar_synthetic/), so this adapter's own
    correctness - Edit/ComboBox numeric+string value capture, CheckBox
    toggleStateRaw/note capture, and the 'fields' level's honest
    expected=None denominator - is checked on every machine, never skipped."""
    env = _load_envelope_for("haltech-nsp-scalar-page-shim", HALTECH_NSP_SCALAR_SYNTHETIC_FILE)
    c = env["content"]
    by_id = {i["id"]: i for i in c["items"]}
    checks = [
        ("both synthetic pages extracted, 0 unknown",
         c["coverage"]["pages"]["extracted"] == 2 and c["coverage"]["pages"]["unknown"] == 0),
        ("'fields' level has no invented independent denominator",
         c["coverage"]["fields"]["expected"] is None),
        ("Edit field 'Engine Capacity' captured as scalar with numeric value",
         by_id["scalarpage/Synthetic Engine Configuration/Engine Capacity"]["kind"] == "scalar"
         and by_id["scalarpage/Synthetic Engine Configuration/Engine Capacity"]
             ["value"]["valueNumeric"] == 2.495),
        ("ComboBox field 'Engine Type' captured as enum with its resolved "
         "display string, not coerced to a number",
         by_id["scalarpage/Synthetic Engine Configuration/Engine Type"]["kind"] == "enum"
         and by_id["scalarpage/Synthetic Engine Configuration/Engine Type"]
             ["value"]["valueRaw"] == "Piston 4 Stroke"
         and by_id["scalarpage/Synthetic Engine Configuration/Engine Type"]
             ["value"]["valueNumeric"] is None),
        ("CheckBox field captured with raw toggleState and the fidelity caveat note",
         by_id["scalarpage/Synthetic Lambda Corrections/Generic Correction"]["kind"] == "checkbox"
         and by_id["scalarpage/Synthetic Lambda Corrections/Generic Correction"]
             ["value"]["toggleStateRaw"] == "Off"
         and "note" in by_id["scalarpage/Synthetic Lambda Corrections/Generic Correction"]["value"]),
    ]
    ok = all(result for _, result in checks)
    report("T16", "Haltech NSP scalar-page adapter, synthetic fixture "
                  "(always runs, no real evidence needed): Edit/ComboBox/"
                  "CheckBox field kinds, numeric parsing and the honest "
                  "'fields' denominator all check out against a hand-built, "
                  "committed fixture",
            ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}"
                           for label, result in checks))


# --------------------------------------------------------------------- T17
RECONCILE_SCRIPT = ROOT / "tools" / "reconcile_garage_evidence.py"


def t17_garage_evidence_reconciliation():
    """E2.3 continuation (round 3): tools/reconcile_garage_evidence.py
    cross-checks ADEF's own captured tables against TWO of Garage's
    pre-existing, independently human-read sources (nsp-fuel-tuning.json,
    nsp-functions.json), using shape + a cell-derived implied divide_by (not
    a name alias) as the identity proof. This test does not re-derive that
    logic; it runs the actual script's own main() (same code this project's
    REPORT.md cites) and asserts on its returned verdict lists, so a future
    regression in either the script or the real local evidence it reads is
    caught, not just eyeballed once. Needs the same real local/ evidence as
    T13/T15 - SKIPPED, not PASS, when absent (same discipline throughout)."""
    if not HALTECH_NSP_FILE.exists():
        report("T17", "Garage-evidence reconciliation: ADEF's captured "
                      "tables agree with Garage's own independent OLD-method "
                      "evidence (shape + implied divide_by, not name alone)",
                True, "no local/haltech-nsp evidence on this machine (see "
                      "README)", status="SKIPPED")
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("reconcile_garage_evidence", RECONCILE_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        spec.loader.exec_module(mod)
        result = mod.main()
    n_confirmed = len(result["confirmed"])
    n_mismatch = len(result["mismatch"])
    base_ign_path = result["legacy_paths"].get("Base Ignition Angle")
    # Pinned to what this round actually found (REPORT.md): at least 53
    # tables independently confirmed (ratio-consistent, an exact rounded
    # round-trip where Garage's own rounding precision dominates a small-
    # magnitude table, or - E2.5 - a known, already-established conversion
    # function applied directly rather than a ratio fitted to these cells)
    # - 50 from E2.3/E2.4 (see history below), plus 3 more from E2.5: Target
    # Lambda/Base Fuel/Base Ignition Angle upgraded from PATH_ONLY once
    # their legacy .nsptables entries turned out to carry a real cell-data
    # file, not just a path (REPORT.md §25-era finding, generalized via
    # table_known_conversion/kind "legacy" - §25.4/§25.5's own net of
    # changes also gained this for free). History: 21 from the original
    # Fuel Tuning-scoped reconciliation (E2.3 round 3), 12 more from E2.4's
    # extension into Ignition Tuning and Engine Configuration, 10 more from
    # Engine Functions' Idle Control and Main Limiter, 3 more from Vehicle
    # Functions' Launch Control, 4 more from Transmission's Flat Shift (1
    # true table + 3 settings-scalar readings) - zero mismatches throughout,
    # and Base Ignition Angle's true path corrected to Ignition Tuning -
    # NOT Fuel Tuning, contrary to this project's own earlier (E2.3
    # continuation round 2) coverage inventory.
    ok = (n_mismatch == 0 and n_confirmed >= 53 and base_ign_path == "Ignition Tuning / Base")
    report("T17", "Garage-evidence reconciliation: ADEF's captured tables "
                  "agree with Garage's own independent OLD-method evidence "
                  "(shape + implied divide_by, not name alone)",
            ok, f"{n_confirmed} confirmed, {n_mismatch} mismatch, "
                f"{len(result['inconclusive'])} inconclusive, "
                f"{len(result['path_only'])} path-only; "
                f"Base Ignition Angle resolved path={base_ign_path!r}")


# --------------------------------------------------------------------- T18
FP_MIATA_NSP_FILE = ROOT / "local" / "haltech-nsp" / "fp-miata" / "fp-miata.nsp-axis-table-copies.json"


def t18_haltech_nsp_cross_model_generalization():
    """E2.5: the SAME adapter code as T13 (haltech_nsp_adapter.py), given
    this project's SECOND Haltech vehicle/ECU/firmware (FP Miata, Elite
    1000 V3.01.2, vs. Maserati's Elite 750 V3.07.1) with zero code change -
    only a new manifest dropped under local/haltech-nsp/fp-miata/ (E2.5
    section 4's "no application-code edit to switch vehicles" requirement).
    Checks two different things from T13: (1) map-ids.json-driven shape
    resolution still works correctly for THIS car's own, different table
    dimensions (Base Fuel 19x21 and Base Ignition Angle 19x20 here, vs.
    Maserati's 19x16/19x22 - a real cross-model structural difference, not
    a bug); (2) given a manifest that deliberately has NO map_xml key (this
    car's unlocked map XML was deleted and is not in the pinned Garage
    snapshot - see the manifest's own "about" text), the adapter honestly
    reports NO verification claim (envelope.py's generic "none-supplied"
    scope) rather than fabricating or reusing Maserati's exact-integer
    verification. SKIPPED, not PASS, on a machine without this real
    evidence (same discipline as T13/T15/T17)."""
    if not FP_MIATA_NSP_FILE.exists():
        report("T18", "Haltech NSP axis-copy adapter generalizes, unmodified, "
                      "to a second vehicle/ECU/firmware (FP Miata Elite 1000 "
                      "V3.01.2), and honestly claims no exact-integer "
                      "verification when no map.xml is supplied",
                True, "no local/haltech-nsp/fp-miata evidence on this "
                      "machine (see README)", status="SKIPPED")
        return
    env = _load_envelope_for("haltech-nsp-axis-copy-shim", FP_MIATA_NSP_FILE)
    c = env["content"]
    manifest_table_count = len(json.loads(FP_MIATA_NSP_FILE.read_text(encoding="utf-8-sig"))["tables"])
    table_items = [i for i in c["items"] if i["kind"] == "axis-table"]
    by_name = {i["id"].split("/", 1)[1]: i for i in table_items}
    shapes_agree = all(i["value"]["shapeAgreesWithMapIds"] in (True, None) for i in table_items)
    base_fuel = by_name.get("Base Fuel", {}).get("value", {})
    base_ign = by_name.get("Base Ignition Angle", {}).get("value", {})
    base_fuel_shape = (len(base_fuel.get("axisValues1Raw", [])), len(base_fuel.get("axisValues2Raw", [])))
    base_ign_shape = (len(base_ign.get("axisValues1Raw", [])), len(base_ign.get("axisValues2Raw", [])))
    v = c["verification"] or {}
    no_verification_claimed = (v.get("scope") == "none-supplied"
                                and "roundedCompare" not in v and "exactIntegerCompare" not in v)
    calibration_cov = c["coverage"].get("calibration", {})
    status_honest = (c["extractionStatus"] == "partial" and calibration_cov.get("unknown", 0) > 0)
    ok = (len(table_items) == manifest_table_count and shapes_agree
          and base_fuel_shape == (19, 21) and base_ign_shape == (19, 20)
          and no_verification_claimed and status_honest)
    report("T18", "Haltech NSP axis-copy adapter generalizes, unmodified, "
                  "to a second vehicle/ECU/firmware (FP Miata Elite 1000 "
                  "V3.01.2), and honestly claims no exact-integer "
                  "verification when no map.xml is supplied",
            ok, f"{len(table_items)} table(s); shapes agree: {shapes_agree}; "
                f"Base Fuel shape={base_fuel_shape} (expect 19x21, vs. "
                f"Maserati's 19x16); Base Ignition Angle shape={base_ign_shape} "
                f"(expect 19x20, vs. Maserati's 19x22); verification claimed: "
                f"{not no_verification_claimed} (expect False - no map.xml for "
                f"this car); extractionStatus={c['extractionStatus']!r} "
                f"(calibration coverage {calibration_cov.get('extracted')}/"
                f"{calibration_cov.get('expected')})")


FP_MIATA_SCALAR_FILE = ROOT / "local" / "haltech-nsp" / "fp-miata" / "fp-miata.nsp-scalar-pages.json"


def t19_haltech_nsp_scalar_cross_model_generalization():
    """E2.5: the SAME scalar/enum/checkbox adapter as T15
    (haltech_nsp_scalar_adapter.py), given FP Miata's own manifest, zero
    code change. FP Miata's Sensors overview page has a different sensor
    complement than Maserati's (74 fields here, all CheckBox - vs.
    Maserati's 57 mixed-kind overview), so this specifically checks the
    adapter resolves a different field COUNT and set correctly for the
    second vehicle, not just replaying the same numbers. The manifest has
    since grown past that one page (E2.5 priority 3's Transmission
    sub-function sweep added more scalar pages alongside it - mixed Edit/
    ComboBox/CheckBox kinds, unlike the all-CheckBox Sensors overview) -
    this test scopes its Sensors-overview-specific assertions to that one
    page's own items by id prefix, and separately checks that EVERY page
    in the manifest (not just that one) extracts with 0 unknown. SKIPPED,
    not PASS, without real evidence (same discipline as T13/T15/T17/T18)."""
    if not FP_MIATA_SCALAR_FILE.exists():
        report("T19", "Haltech NSP scalar-page adapter generalizes, "
                      "unmodified, to FP Miata's own, differently-sized "
                      "Sensors overview page",
                True, "no local/haltech-nsp/fp-miata scalar-page evidence "
                      "on this machine (see README)", status="SKIPPED")
        return
    env = _load_envelope_for("haltech-nsp-scalar-page-shim", FP_MIATA_SCALAR_FILE)
    c = env["content"]
    manifest = json.loads(FP_MIATA_SCALAR_FILE.read_text(encoding="utf-8-sig"))
    manifest_page_count = len(manifest["pages"])
    sensors_overview_name = manifest["pages"][0]["name"]
    sensors_overview_prefix = f"scalarpage/{sensors_overview_name}/"
    sensors_overview_items = [i for i in c["items"]
                               if i["level"] == "fields"
                               and i["id"].startswith(sensors_overview_prefix)]
    all_field_items = [i for i in c["items"] if i["level"] == "fields"]
    pages_cov = c["coverage"]["pages"]
    ok = (pages_cov["extracted"] == manifest_page_count and pages_cov["unknown"] == 0
          and len(sensors_overview_items) == 74
          and all(i["kind"] == "checkbox" and i["value"].get("controlType") == "CheckBox"
                  for i in sensors_overview_items)
          and len(all_field_items) >= 74)
    report("T19", "Haltech NSP scalar-page adapter generalizes, unmodified, "
                  "to FP Miata's own, differently-sized Sensors overview page",
            ok, f"{pages_cov['extracted']}/{manifest_page_count} pages extracted, "
                f"{pages_cov['unknown']} unknown; Sensors overview page "
                f"({sensors_overview_name!r}): {len(sensors_overview_items)} "
                f"field(s) (expect 74, all checkbox - FP Miata's richer sensor "
                f"complement vs. Maserati's 57 mixed-kind overview); "
                f"{len(all_field_items)} field(s) total across all pages")


# --------------------------------------------------------------------- T20
def t20_fp_miata_garage_evidence_reconciliation():
    """E2.5: the SAME reconciliation script and comparison logic as T17
    (tools/reconcile_garage_evidence.py), given FP Miata's own
    per-car config (CARS["fp-miata"] - its own Garage source files, its
    own legacy .nsptables, its own captured-name -> Garage-name mapping),
    not Maserati's. Also exercises a generalization T17 doesn't: two of
    these tables (Fuel Cranking, Transient Throttle Fuel Enrichment Rate)
    need an affine/non-ratio conversion (table_known_conversion, reusing
    haltech_map_xml.py's own CONVERT function) that this script never
    needed for any Maserati table. SKIPPED, not PASS, without real FP
    Miata evidence (same discipline as T13/T15/T17/T18/T19)."""
    if not FP_MIATA_NSP_FILE.exists():
        report("T20", "FP Miata Garage-evidence reconciliation: ADEF's "
                      "captured tables agree with Garage's own independent "
                      "evidence for this car",
                True, "no local/haltech-nsp/fp-miata evidence on this "
                      "machine (see README)", status="SKIPPED")
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("reconcile_garage_evidence", RECONCILE_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        spec.loader.exec_module(mod)
        result = mod.main("fp-miata")
    n_confirmed = len(result["confirmed"])
    n_mismatch = len(result["mismatch"])
    n_no_gt = len(result["no_gt"])
    base_fuel_path = result["legacy_paths"].get("Base Fuel")
    # Pinned to what this round actually found: 47 captured tables
    # accounted for - 41 confirmed, 0 path-only, 3 inconclusive (Transient
    # Throttle Ignition Correction, Idle Control Proportional Gain, Knock
    # Control Bank 1 Long Term Trim - each genuinely all-zero on both
    # independent sources, two of them adaptive/learned-value tables with
    # nothing yet learned on this tune), 0 mismatch, and exactly 8
    # no-ground-truth: Fuel Tuning Stage 2's Base Fuel/Firing Angle
    # BTDC/Dead Time (confirmed genuinely absent from every FP Miata
    # Garage source file, REPORT.md §25.14/§25.17/§25.18) PLUS five
    # Transmission Control tables found this round (Auto Mode Shift
    # Points, RPM Shift Point, Shift Inhibit, Shift Duration, Flat Shift
    # Link Delay) - Garage's own nsp-transmission.json transcribed only
    # the top-level Transmission settings page and never walked into the
    # Transmission Control/Line Pressure Control/Torque Converter/Paddle
    # Shift Inputs function subtree that NSP's own UI reveals once each
    # function's own child pages are opened (REPORT.md E2.5 priority-3
    # live spot-check). All 8 captured live anyway as new evidence Garage
    # does not have, deliberately left unmapped rather than force-compared
    # against anything. The 2026-12-08 round's instruction-driven sweep
    # (REPORT.md §25.13 continuation) added the whole previously-
    # uncaptured Engine Functions subtree (14 tables across Decel/Main
    # Limiter/RPM Limiter Corrections/Fuel Pump/Idle Control/Knock/
    # Thermofan), Vehicle Functions in full (Pit Lane Speed Limiter, Aux
    # Limiter), two more Engine Configuration single-cell settings, the
    # Stage 2 discovery, and (this round) the Transmission subtree sweep.
    ok = (n_mismatch == 0 and n_no_gt == 8 and n_confirmed >= 41
          and base_fuel_path == "Fuel Tuning / Base")
    report("T20", "FP Miata Garage-evidence reconciliation: ADEF's captured "
                  "tables agree with Garage's own independent evidence for "
                  "this car",
            ok, f"{n_confirmed} confirmed, {n_mismatch} mismatch, "
                f"{len(result['inconclusive'])} inconclusive, "
                f"{len(result['path_only'])} path-only, {n_no_gt} "
                f"no-ground-truth; Base Fuel resolved path={base_fuel_path!r}")


# --------------------------------------------------------------------- T21
HALTECH_NSP_DEFINITION_FILE = (ROOT / "local" / "haltech-nsp" / "maserati"
                                / "maserati.nsp-definition-extraction.json")
HALTECH_NSP_DEFINITION_FP_MIATA_FILE = (
    ROOT / "local" / "haltech-nsp" / "fp-miata"
    / "fp-miata.nsp-definition-extraction.json")
HALTECH_NSP_DEFINITION_SYNTHETIC_FILE = (
    ROOT / "fixtures" / "haltech_definition_synthetic"
    / "synthetic.nsp-definition-extraction.json")
HALTECH_NSP_DEFINITION_MASERATI_V3_FILE = (
    ROOT / "local" / "haltech-nsp" / "maserati"
    / "maserati-v2schema.nsp-definition-extraction.json")
HALTECH_NSP_DEFINITION_PER_DATAID_REFERENCE_FILE = (
    ROOT / "local" / "haltech-nsp" / "r002c-equ-per-dataid-reference.json")
HALTECH_NSP_DEFINITION_SYNTHETIC_V3_FILE = (
    ROOT / "fixtures" / "haltech_definition_synthetic_v3"
    / "synthetic-v3.nsp-definition-extraction.json")
HALTECH_NSP_LISTBOX_FILE = ROOT / "local" / "haltech-nsp" / "fp-miata" / "fp-miata.nsp-listbox-pages.json"
HALTECH_NSP_LISTBOX_SYNTHETIC_FILE = (ROOT / "fixtures" / "haltech_nsp_listbox_synthetic"
                                       / "synthetic.nsp-listbox-pages.json")


def t21_haltech_nsp_listbox_fp_miata():
    """E2.5 priority 1 (2026-12-08 instruction: "Integrate the new ListBox
    extraction capability into the production capture workflow and
    canonical output, with regression tests"). The listbox adapter
    (haltech_nsp_listbox_adapter.py), read from ADEF's ACTUAL written
    output under out/, against FP Miata's real Datalog capture. Checks the
    one thing this capability exists to prove: NSP's own "Channels in Group
    1" list, captured independently via UI Automation (no clipboard, no
    manual transcription), matches Garage's own hand-read
    nsp-datalog.json transcription exactly, in both membership and order -
    "RPM, Throttle Position, Manifold Pressure, Coolant Temperature, Intake
    Air Temperature, Battery Voltage, Ignition 1 Angle, Injector Output 1
    Duty Cycle". Real evidence under local/ is machine-local and
    git-ignored - absent, this reports SKIPPED, not PASS (same discipline
    as T13/T15: T22 below is the always-on synthetic counterpart)."""
    if not HALTECH_NSP_LISTBOX_FILE.exists():
        report("T21", "Haltech NSP listbox adapter: FP Miata's captured "
                      "Datalog 'Channels in Group 1' list matches Garage's "
                      "own transcription exactly",
                True, "no local/haltech-nsp listbox evidence on this "
                      "machine (see README; T22 runs unconditionally "
                      "against a synthetic fixture instead)", status="SKIPPED")
        return
    env = _load_envelope_for("haltech-nsp-listbox-shim", HALTECH_NSP_LISTBOX_FILE)
    c = env["content"]
    group1 = next((i for i in c["items"]
                    if i["id"] == "listboxpage/Datalog/Channels in Group 1"), None)
    expected_group1 = ["RPM", "Throttle Position", "Manifold Pressure",
                       "Coolant Temperature", "Intake Air Temperature",
                       "Battery Voltage", "Ignition 1 Angle",
                       "Injector Output 1 Duty Cycle"]
    # NSP's own UI renders "Battery Voltage" with a trailing space in this
    # list (confirmed on screen, not a capture bug) - stripped before
    # comparing, since Garage's own hand transcription has no trailing space
    # and the two are the same channel.
    actual_group1 = [s.strip() for s in group1["value"]["items"]] if group1 else None
    available = next((i for i in c["items"]
                       if i["id"] == "listboxpage/Datalog/Available Channels"), None)
    ok = (group1 is not None and actual_group1 == expected_group1
          and group1["value"]["countLabelAgrees"] is True
          and available is not None
          # "Available Channels" has no on-screen counter of its own - the
          # adapter must not fabricate a cross-check for it (fixed this
          # pass after the first live capture showed a false match).
          and available["value"]["countLabel"] is None
          and c["coverage"]["pages"]["unknown"] == 0)
    report("T21", "Haltech NSP listbox adapter: FP Miata's captured "
                  "Datalog 'Channels in Group 1' list matches Garage's "
                  "own transcription exactly",
            ok, f"Group 1 items match Garage: {actual_group1 == expected_group1}; "
                f"countLabel agrees: {group1['value']['countLabelAgrees'] if group1 else None}; "
                f"Available Channels correctly has no fabricated countLabel: "
                f"{available['value']['countLabel'] is None if available else None}; "
                f"warnings={c['warnings']}")


def t22_haltech_nsp_listbox_synthetic_fixture():
    """Always-on counterpart to T21 (mirrors T14/T16's rationale): exercises
    the same adapter against an invented, committed, non-sensitive fixture
    (fixtures/haltech_nsp_listbox_synthetic/), so this adapter's own
    correctness - position-based labelling, the honest 'groups' expected=
    None denominator, and the countLabel cross-check (including a
    DELIBERATE disagreement, to prove a genuine mismatch is reported as
    countLabelAgrees=False rather than silently accepted) - is checked on
    every machine, never skipped."""
    env = _load_envelope_for("haltech-nsp-listbox-shim", HALTECH_NSP_LISTBOX_SYNTHETIC_FILE)
    c = env["content"]
    by_id = {i["id"]: i for i in c["items"]}
    checks = [
        ("both synthetic pages extracted, 0 unknown",
         c["coverage"]["pages"]["extracted"] == 2 and c["coverage"]["pages"]["unknown"] == 0),
        ("'groups' level has no invented independent denominator",
         c["coverage"]["groups"]["expected"] is None),
        ("leftmost group labelled 'Available Channels' by position, full "
         "5-item membership captured",
         by_id["listboxpage/Synthetic Datalog/Available Channels"]["value"]["labelMethod"]
             == "position"
         and len(by_id["listboxpage/Synthetic Datalog/Available Channels"]["value"]["items"]) == 5),
        ("second group labelled 'Channels in Group 1', countLabel agrees "
         "with actual count (3)",
         by_id["listboxpage/Synthetic Datalog/Channels in Group 1"]["value"]["count"] == 3
         and by_id["listboxpage/Synthetic Datalog/Channels in Group 1"]
             ["value"]["countLabelAgrees"] is True),
        ("a DELIBERATELY disagreeing countLabel (9 claimed vs 2 actual "
         "items) is reported as countLabelAgrees=False, not silently "
         "accepted",
         by_id["listboxpage/Synthetic Datalog Group 2/Channels in Group 1"]
             ["value"]["count"] == 2
         and by_id["listboxpage/Synthetic Datalog Group 2/Channels in Group 1"]
             ["value"]["countLabelAgrees"] is False),
    ]
    ok = all(result for _, result in checks)
    report("T22", "Haltech NSP listbox adapter, synthetic fixture (always "
                  "runs, no real evidence needed): position-based labelling, "
                  "the honest 'groups' denominator and the countLabel "
                  "cross-check (agreement AND a deliberate disagreement) "
                  "all check out against a hand-built, committed fixture",
            ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}"
                           for label, result in checks))


def t23_haltech_definition_synthetic_fixture():
    """R002-A (2026-12-08 instruction): the new definition-driven adapter
    (haltech_definition_adapter.py), exercised against an invented,
    committed, non-sensitive fixture (fixtures/haltech_definition_synthetic/)
    - no real Haltech DataIds, table names, or calibration values anywhere
    in it (instruction priority 9: "independently constructed synthetic
    definition fixtures that contain no proprietary material"). Checks the
    distinctions priority 4 explicitly asks for, all in one small fixture:
    a table with no enable_on is unconditionally active; one gated on a
    scalar that reads false is inactive but still STORED (distinct from a
    table whose DataId is simply absent from the map, which is neither
    active nor inactive - unknown/unstored); an axis-less table reads its
    full declared size, not a silently-truncated 1x1; and the validation
    cross-check (priority 6) distinguishes a uniquely-identified match from
    an ambiguous one (two tables sharing one capture's exact values) and a
    genuine non-match, all three deliberately present in this fixture."""
    env = _load_envelope_for("haltech-nsp-definition-shim", HALTECH_NSP_DEFINITION_SYNTHETIC_FILE)
    c = env["content"]
    by_id = {i["id"]: i for i in c["items"]}
    v = c["verification"] or {}
    checks = [
        ("4 of 5 synthetic tables stored, 1 correctly unknown (absent from map)",
         c["coverage"]["tables"]["extracted"] == 4 and c["coverage"]["tables"]["unknown"] == 1),
        ("both synthetic function enablers read (one on, one off)",
         c["coverage"]["functions"]["extracted"] == 2
         and by_id["definition/function/9100"]["value"]["enabled"] is True
         and by_id["definition/function/9101"]["value"]["enabled"] is False),
        ("table with no enable_on is unconditionally active",
         by_id["definition/table/9001"]["value"]["activeOnThisCar"] is True),
        ("table gated on a false scalar condition is inactive but still "
         "stored (distinct from an absent one)",
         by_id["definition/table/9003"]["value"]["activeOnThisCar"] is False
         and by_id["definition/table/9003"]["value"]["stored"] is True),
        ("table absent from the map is unstored, not guessed at",
         by_id["definition/table/9004"]["value"]["stored"] is False
         and by_id["definition/table/9004"]["value"]["grid"] is None),
        ("an axis-less table reads its full declared 1x2 size, not a "
         "truncated 1x1",
         by_id["definition/table/9003"]["value"]["grid"] == [[7, 8]]),
        ("unit-type lookup resolves divide_by from the externally-supplied "
         "schema, not a hardcoded constant",
         by_id["definition/table/9001"]["value"]["divideBy"] == 10
         and by_id["definition/table/9002"]["value"]["divideBy"] == 1),
        ("validation cross-check: 1 uniquely identified, 1 ambiguous "
         "(two tables share one capture's exact values), 1 genuine no-match",
         v.get("uniquelyIdentified") == 1 and v.get("ambiguousSiblingMatches") == 1
         and v.get("noMatch") == 1),
        ("R002-C priority 5: the ambiguous capture's own tying candidate "
         "DataIds (9001/9005) are named, not just counted",
         len(v.get("ambiguousDetails") or []) == 1
         and v["ambiguousDetails"][0]["candidateDataIds"] == [9001, 9005]),
    ]
    ok = all(result for _, result in checks)
    report("T23", "Haltech definition-driven adapter, synthetic fixture "
                  "(always runs, no real evidence or proprietary material "
                  "needed): active/inactive/unstored distinction, axis-less "
                  "table sizing, unit lookup and the uniquely-identified-vs-"
                  "ambiguous validation cross-check all check out",
            ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}"
                           for label, result in checks))


def t24_haltech_definition_maserati_reproduction():
    """R002-A priority 3 (2026-12-08 instruction: "Reproduce the 258-table
    Maserati extraction and 142 function-enabler evaluations through ADEF
    itself, rather than relying solely on the Antigravity prototype").
    Needs a manifest under local/haltech-nsp/maserati/ pointing at an
    externally-supplied schema + unit-type JSON (never shipped with ADEF -
    see haltech_definition_adapter.py's own docstring) plus Garage's own
    vendored, already-unlocked Maserati map.xml. Absent, this reports
    SKIPPED, not PASS - same discipline as every other real-evidence test
    here (T23 above is the always-on synthetic counterpart). When present,
    checks this adapter's OWN code reproduces the same headline figures
    independently confirmed by running Antigravity's own prototype script
    directly (REPORT.md S27.1): all 258 schema tables accounted for, all
    142 function enablers evaluated, and the SAME 49 uniquely-identified /
    19 ambiguous / 0 no-match split this project found when it ran that
    external script - computed here by this project's own adapter code
    against the same 68 ADEF clipboard captures, not restated from memory."""
    if not HALTECH_NSP_DEFINITION_FILE.exists():
        report("T24", "Haltech definition-driven adapter: reproduces the "
                      "258-table/142-function-enabler Maserati extraction "
                      "through ADEF's own adapter code",
                True, "no local/haltech-nsp/maserati definition-extraction "
                      "manifest on this machine (needs an externally-supplied "
                      "schema+unit-type JSON this project never ships - see "
                      "README; T23 runs unconditionally against a synthetic "
                      "fixture instead)", status="SKIPPED")
        return
    env = _load_envelope_for("haltech-nsp-definition-shim", HALTECH_NSP_DEFINITION_FILE)
    c = env["content"]
    v = c["verification"] or {}
    # E2.6 F06 ("strengthen T24 to assert extracted counts as well as
    # expected counts"): expected==extracted alone was previously enough
    # to look complete even if the stricter E2.6 F01 completeness check
    # (full-byte-length table/function reads, not merely 'DataId present')
    # had silently downgraded some of these 258/142 to 'unknown' - this
    # would have passed before E2.6 purely on the 'expected' assertion.
    #
    # E2 final closure finding 1/2 ("a substituted active dimension must
    # not count as a complete extraction"): this manifest's own v1 schema
    # genuinely does not know, from the map alone, whether 5 real tables'
    # RowAxis is even enabled (no stored Enabled scalar, no FixedValue -
    # confirmed by direct inspection: DataIds 4040, 8967, 9366, 9456,
    # 9477). Before this fix, those 5 tables' full byte read at their
    # declared MAXIMUM size still counted as "extracted" - exactly the
    # gap this finding names. 258 stays the correct denominator (all 258
    # tables are still accounted for, byte-complete-at-maximum-size data
    # preserved); 253/5 is the new, honest extracted/unknown split. This
    # is unchanged on the regenerated v3 schema T27 uses (258/258/0 there
    # - see T27), so the gap is specific to this older, deliberately-
    # untouched v1 schema file, not a regression in the adapter's own
    # axis-reading logic.
    ok = (c["coverage"]["tables"]["expected"] == 258
          and c["coverage"]["tables"]["extracted"] == 253
          and c["coverage"]["tables"]["unknown"] == 5
          and c["coverage"]["functions"]["expected"] == 142
          and c["coverage"]["functions"]["extracted"] == 142
          and c["coverage"]["functions"]["unknown"] == 0
          and v.get("uniquelyIdentified") == 49
          and v.get("ambiguousSiblingMatches") == 19
          and v.get("noMatch") == 0)
    report("T24", "Haltech definition-driven adapter: reproduces the "
                  "258-table/142-function-enabler Maserati extraction "
                  "through ADEF's own adapter code",
            ok, f"tables expected/extracted/unknown="
                f"{c['coverage']['tables']['expected']}/"
                f"{c['coverage']['tables']['extracted']}/"
                f"{c['coverage']['tables']['unknown']}; "
                f"functions expected/extracted/unknown="
                f"{c['coverage']['functions']['expected']}/"
                f"{c['coverage']['functions']['extracted']}/"
                f"{c['coverage']['functions']['unknown']}; "
                f"validation={v}")


def t25_haltech_definition_fp_miata_reproduction():
    """R002-B revised objective 1 ("independently reproduce R002-B's
    reported results") + objective 8 ("distinguish complete definition
    enumeration from independently verified value coverage"). FP Miata had
    NO previously-unlocked map.xml at the end of R001 (REPORT.md S27.3) -
    R002-B's whole point is that this is no longer required, because the
    externally-supplied 'map_entries' companion (adef_haltech_map_entries,
    see haltech_definition_adapter.py OPTIONAL EXTERNAL INPUT 5) is read
    directly from the original .nexmap, never from a previously-unlocked
    XML. SKIPPED, not PASS, when that externally-produced evidence is
    absent from this machine - same discipline as T24. When present,
    checks ADEF's OWN adapter code (not a restatement of the research
    report's own console output) reproduces: all 334 schema tables and all
    161 function enablers accounted for, and all 52 of ADEF's own FP Miata
    clipboard captures (47 manifest + 5 extra transmission tables, per
    REPORT.md S29) matched exactly with ZERO no-match - the FixedValue
    axis fallback (S29) is what gets this to 0, not 3, no-matches; 3 of
    the 52 captures are exactly the Transmission Control tables whose row
    axis is a structure.xml-declared constant rather than a per-car stored
    value (R002-B S3.1.4)."""
    if not HALTECH_NSP_DEFINITION_FP_MIATA_FILE.exists():
        report("T25", "Haltech definition-driven adapter: reproduces the "
                      "334-table/161-function-enabler FP Miata extraction "
                      "through ADEF's own adapter code, from the original "
                      ".nexmap directly (no previously-unlocked map.xml)",
                True, "no local/haltech-nsp/fp-miata definition-extraction "
                      "manifest on this machine (needs an externally-supplied "
                      "schema+unit-type+map_entries JSON this project never "
                      "ships - see README; T23 runs unconditionally against "
                      "a synthetic fixture instead)", status="SKIPPED")
        return
    env = _load_envelope_for("haltech-nsp-definition-shim", HALTECH_NSP_DEFINITION_FP_MIATA_FILE)
    c = env["content"]
    v = c["verification"] or {}
    ok = (c["coverage"]["tables"]["expected"] == 334
          and c["coverage"]["tables"]["extracted"] == 334
          and c["coverage"]["functions"]["expected"] == 161
          and c["coverage"]["functions"]["extracted"] == 161
          and v.get("totalCaptures") == 52
          and v.get("exactMatches") == 52
          and v.get("noMatch") == 0)
    report("T25", "Haltech definition-driven adapter: reproduces the "
                  "334-table/161-function-enabler FP Miata extraction "
                  "through ADEF's own adapter code, from the original "
                  ".nexmap directly (no previously-unlocked map.xml)",
           ok, f"tables expected/extracted={c['coverage']['tables']['expected']}"
               f"/{c['coverage']['tables']['extracted']}, "
               f"functions expected/extracted={c['coverage']['functions']['expected']}"
               f"/{c['coverage']['functions']['extracted']}, "
               f"captures exact/total={v.get('exactMatches')}/{v.get('totalCaptures')} "
               f"(unique={v.get('uniquelyIdentified')}, "
               f"ambiguous={v.get('ambiguousSiblingMatches')}), "
               f"noMatch={v.get('noMatch')}")


def t26_haltech_definition_enableon_resolution_fp_miata():
    """R002-C priority 1 (2026-12-08 instruction: "Investigate the
    difference between Antigravity's reported complete EnableOn evaluation
    and ADEF's current 14-17% resolution rate"). Root cause (REPORT.md
    S30): the schema generator was never attempting to parse the
    MAJORITY-SHAPE Haltech `equ=` leaf expressions at all - defaulting
    every one of them to `equ_unsupported` even though most are the exact
    same semantic shape the already-supported `cmp` node already handled,
    just written via a different XML attribute. This test checks ADEF's
    own adapter code, run against the SAME local evidence as T25 but with
    the schema regenerated (R002-C) to use the generalized v3 ValueNode/
    BoolNode grammar (arithmetic, bitwise, shift, ternary, indexed element
    references, in addition to plain comparisons), resolves EVERY one of
    FP Miata's 334 tables' EnableOn conditions to a definite True/False,
    zero left undetermined - exactly matching R002-B's own claimed 31
    true / 303 false / 0 unknown breakdown, and the independent leaf-by-
    leaf JS cross-validation against the external research tool's own
    unmodified evaluator (334/334 agreement, 0 disagreements). SKIPPED,
    not PASS, when that externally-produced evidence is absent from this
    machine - same discipline as T24/T25."""
    if not HALTECH_NSP_DEFINITION_FP_MIATA_FILE.exists():
        report("T26", "Haltech definition-driven adapter: v3 generalized "
                      "EnableOn grammar resolves all 334 FP Miata tables "
                      "to a definite True/False (R002-C priority 1)",
                True, "no local/haltech-nsp/fp-miata definition-extraction "
                      "manifest on this machine - see T25", status="SKIPPED")
        return
    env = _load_envelope_for("haltech-nsp-definition-shim", HALTECH_NSP_DEFINITION_FP_MIATA_FILE)
    c = env["content"]
    counts = {True: 0, False: 0, None: 0}
    by_id = {}
    for item in c["items"]:
        if item.get("level") == "tables":
            v = item["value"].get("activeOnThisCar")
            counts[v] += 1
            by_id[item["value"]["dataId"]] = v
    ok = (counts[True] == 31 and counts[False] == 303 and counts[None] == 0)
    # E2.6 F06 ("strengthen T26/T27 with per-DataId conditional-state
    # comparisons against external reference evidence"): the original
    # 334/334 cross-validation against the external tool's own unmodified
    # equ-expression evaluator only left an AGGREGATE agreement count on
    # record (local/haltech-nsp/r002c-equ-crossvalidation.json), not a
    # per-DataId one. This round re-ran that SAME external evaluator
    # (read-only call into extract_calibration.mjs - nothing in the
    # Antigravity research workspace was created or modified) to capture
    # its enable_on_active verdict for every one of FP Miata's 334 tables
    # individually, saved as HALTECH_NSP_DEFINITION_PER_DATAID_REFERENCE_FILE
    # (git-ignored, same discipline as every other local evidence file).
    # ADEF's own per-DataId result is now diffed against it directly - a
    # bug that flips two tables' results while preserving the SAME
    # aggregate 31/303/0 split (which the count-only check above cannot
    # catch) would be caught here.
    # E2 final closure finding 4 ("correct T26/T27 reporting so absent
    # external per-DataId reference evidence is explicitly reported as
    # not verified"): before this fix, when
    # HALTECH_NSP_DEFINITION_PER_DATAID_REFERENCE_FILE was simply absent
    # from this machine, `per_dataid_mismatches` stayed the empty list it
    # was initialized to, and the report text's own
    # "'all 334 agree' if not per_dataid_mismatches else ..." expression
    # printed "all 334 agree" regardless - presenting an UNVERIFIED
    # per-DataId check as a verified one, exactly the failure mode this
    # finding names. `per_dataid_verified` now distinguishes "checked and
    # agreed" from "not checked at all" explicitly.
    per_dataid_mismatches = []
    per_dataid_verified = HALTECH_NSP_DEFINITION_PER_DATAID_REFERENCE_FILE.exists()
    if per_dataid_verified:
        ref = json.loads(HALTECH_NSP_DEFINITION_PER_DATAID_REFERENCE_FILE
                          .read_text(encoding="utf-8"))["fp_miata"]
        for data_id_str, expected in ref.items():
            got = by_id.get(int(data_id_str))
            if got is not expected:
                per_dataid_mismatches.append(
                    f"dataId {data_id_str}: external={expected!r} ADEF={got!r}")
        ok = ok and not per_dataid_mismatches and len(ref) == 334
    if per_dataid_verified:
        per_dataid_text = "all 334 agree" if not per_dataid_mismatches else per_dataid_mismatches
    else:
        per_dataid_text = ("NOT VERIFIED - no external per-DataId reference "
                            "evidence on this machine (only the aggregate "
                            "31/303/0 count above was checked)")
    report("T26", "Haltech definition-driven adapter: v3 generalized "
                  "EnableOn grammar resolves all 334 FP Miata tables "
                  "to a definite True/False (R002-C priority 1)",
           ok, f"activeOnThisCar true/false/unknown={counts[True]}/"
               f"{counts[False]}/{counts[None]} (expected 31/303/0); "
               f"per-DataId vs external reference: {per_dataid_text}")


def t27_haltech_definition_enableon_resolution_maserati():
    """Same check as T26, on the second car (Maserati Biturbo), using a
    local-only test manifest (maserati-v2schema.nsp-definition-extraction
    .json, never committed) that points at the v3-regenerated schema
    instead of the committed v1 one T24 still uses - T24 is left
    deliberately untouched (2026-12-08 instruction priority 9: "preserve
    all existing extraction adapters and independent validation methods"),
    this test is the new, additional one. Expects the same 58 true / 200
    false / 0 unknown breakdown independently confirmed by the JS cross-
    validation (258/258 agreement, 0 disagreements) and R002-B's own
    report. SKIPPED, not PASS, without that local evidence."""
    if not HALTECH_NSP_DEFINITION_MASERATI_V3_FILE.exists():
        report("T27", "Haltech definition-driven adapter: v3 generalized "
                      "EnableOn grammar resolves all 258 Maserati tables "
                      "to a definite True/False (R002-C priority 1)",
                True, "no local/haltech-nsp/maserati v3-schema test "
                      "manifest on this machine - see T24/T26", status="SKIPPED")
        return
    env = _load_envelope_for("haltech-nsp-definition-shim", HALTECH_NSP_DEFINITION_MASERATI_V3_FILE)
    c = env["content"]
    counts = {True: 0, False: 0, None: 0}
    by_id = {}
    for item in c["items"]:
        if item.get("level") == "tables":
            v = item["value"].get("activeOnThisCar")
            counts[v] += 1
            by_id[item["value"]["dataId"]] = v
    ok = (counts[True] == 58 and counts[False] == 200 and counts[None] == 0)
    # E2.6 F06: same per-DataId strengthening as T26, see its comment.
    # E2 final closure finding 4: same "not verified when absent" fix as
    # T26, see its comment.
    per_dataid_mismatches = []
    per_dataid_verified = HALTECH_NSP_DEFINITION_PER_DATAID_REFERENCE_FILE.exists()
    if per_dataid_verified:
        ref = json.loads(HALTECH_NSP_DEFINITION_PER_DATAID_REFERENCE_FILE
                          .read_text(encoding="utf-8"))["maserati"]
        for data_id_str, expected in ref.items():
            got = by_id.get(int(data_id_str))
            if got is not expected:
                per_dataid_mismatches.append(
                    f"dataId {data_id_str}: external={expected!r} ADEF={got!r}")
        ok = ok and not per_dataid_mismatches and len(ref) == 258
    if per_dataid_verified:
        per_dataid_text = "all 258 agree" if not per_dataid_mismatches else per_dataid_mismatches
    else:
        per_dataid_text = ("NOT VERIFIED - no external per-DataId reference "
                            "evidence on this machine (only the aggregate "
                            "58/200/0 count above was checked)")
    report("T27", "Haltech definition-driven adapter: v3 generalized "
                  "EnableOn grammar resolves all 258 Maserati tables "
                  "to a definite True/False (R002-C priority 1)",
           ok, f"activeOnThisCar true/false/unknown={counts[True]}/"
               f"{counts[False]}/{counts[None]} (expected 58/200/0); "
               f"per-DataId vs external reference: {per_dataid_text}")


def t28_haltech_definition_v3_grammar_synthetic_fixture():
    """R002-C priority 2 (2026-12-08 instruction: "Evaluate arithmetic
    expressions, comparisons, ternary expressions, indexed parameter
    references and conditional properties using independently constructed
    synthetic fixtures"). Always runs - the fixture
    (fixtures/haltech_definition_synthetic_v3/) is invented and committed,
    no real Haltech DataIds, table names, or data anywhere in it, unlike
    T26/T27 which need real machine-local evidence. Exercises, through
    ADEF's own adapter code, every v3 ValueNode/BoolNode kind: arithmetic
    (+, bitwise &, /, %, <<, >>), a ternary's true AND false branches, an
    indexed (idx>0) element reference, a nested AND-containing-OR
    'conditional properties' tree, the signed-type annotation correctness
    detail found during R002-C's own real-data analysis (a byte read as
    its schema-declared signed type rather than guessed from byte length
    alone), the FixedValue fallback for an element genuinely absent from
    the map, and - critically for the 'never guess' discipline - that an
    element absent from the map with NO known FixedValue propagates
    undetermined rather than a guessed value, and that AND/OR still
    short-circuit correctly around an unparseable sibling while a case
    that cannot short-circuit stays honestly undetermined rather than
    resolving to a default."""
    env = _load_envelope_for("haltech-nsp-definition-shim", HALTECH_NSP_DEFINITION_SYNTHETIC_V3_FILE)
    c = env["content"]
    by_id = {i["id"]: i for i in c["items"]}

    def active(data_id):
        return by_id[f"definition/table/{data_id}"]["value"]["activeOnThisCar"]

    checks = [
        ("arithmetic (+) comparison: 7+5>10", active(9201) is True),
        ("ternary true-branch", active(9202) is True),
        ("ternary else-branch", active(9214) is True),
        ("indexed (idx=1) element reference reads the second array slot", active(9203) is True),
        ("nested AND-containing-OR conditional-properties tree", active(9204) is True),
        ("bitwise AND mask", active(9205) is True),
        ("truncating division (20/4==5)", active(9206) is True),
        ("truncating modulo (20%6==2)", active(9213) is True),
        ("left shift (7<<2==28)", active(9215) is True),
        ("right shift (20>>2==5)", active(9216) is True),
        ("signed-type annotation decodes 0xF9 as -7, not 249", active(9207) is True),
        ("FixedValue fallback used when the element is absent from the map", active(9208) is True),
        ("element absent from the map with NO FixedValue propagates "
         "undetermined, never a guessed value", active(9209) is None),
        ("AND short-circuits to False around an unparseable sibling", active(9210) is False),
        ("OR short-circuits to True around an unparseable sibling", active(9211) is True),
        ("AND with a True child and an unresolvable sibling stays "
         "honestly undetermined, not guessed True", active(9212) is None),
    ]
    ok = all(result for _, result in checks)
    report("T28", "Haltech definition-driven adapter, v3 grammar synthetic "
                  "fixture (always runs, no real evidence or proprietary "
                  "material needed): arithmetic/bitwise/ternary/indexed-"
                  "element/nested-conditional EnableOn evaluation, signed-"
                  "type annotation and never-guess-on-missing-data all "
                  "check out",
            ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}"
                           for label, result in checks))


# --------------------------------------------------------------------- T14
def t14_haltech_nsp_synthetic_fixture():
    """Always-on counterpart to T13 (E2.3 review, finding 6): exercises the
    same adapter against an invented, committed, non-sensitive fixture
    (fixtures/haltech_nsp_synthetic/), so this adapter's own correctness -
    shape checks, map-ids.json CONVERT-name lookup (finding 5), the
    unknown-axis-label fallback (finding 4), and exact-integer cell/axis
    verification (finding 1) - is checked on every machine, never skipped."""
    env = _load_envelope_for("haltech-nsp-axis-copy-shim", HALTECH_NSP_SYNTHETIC_FILE)
    c = env["content"]
    by_id = {i["id"]: i for i in c["items"]}
    v = c["verification"] or {}
    exact = v.get("exactIntegerCompare", {})
    table_b_axis1 = by_id["table/Synthetic Table B/axis1"]
    checks = [
        ("all four tables extracted, 0 unknown",
         c["coverage"]["tables"]["extracted"] == 4 and c["coverage"]["tables"]["unknown"] == 0),
        ("calibration coverage complete (3/3 located tables captured; Table E "
         "is typed-unknown and so is not part of this denominator)",
         c["coverage"]["calibration"]["extracted"] == 3
         and c["coverage"]["calibration"]["unknown"] == 0),
        ("overall extraction status complete", c["extractionStatus"] == "complete"),
        ("not_located count surfaced as a warning, not silently dropped",
         any("1 table(s)" in w for w in c["warnings"])),
        ("Table B's convert name ('kPa gauge to psi') actually applied, not just divide_by",
         round(by_id["table/Synthetic Table B"]["value"]["cellsConverted"][0][0], 3) == 10.008),
        ("Table B axis1's unit (absent from map-ids.json) reported unknown, not guessed",
         table_b_axis1["value"]["sourceUnitLabel"] is None
         and table_b_axis1["provenance"] == "typed-unknown"),
        ("all 8 cells exact-integer verified against the synthetic map, no rounding",
         exact.get("cellsChecked") == 8 and exact.get("cellsExactMatch") == 8),
        ("every present axis breakpoint exact-matched the synthetic map",
         all(r["axis1ExactMatch"] in (None, "ascending")
             and r["axis2ExactMatch"] == "ascending"
             for r in exact.get("axesChecked", []))),
        ("Table C (no AxisChannel1 section at all) extracted with no row axis "
         "item, not a crash or a fabricated one",
         "table/Synthetic Table C/axis1" not in by_id
         and "table/Synthetic Table C/axis2" in by_id
         and by_id["table/Synthetic Table C"]["value"]["axisChannel1"] is None
         and by_id["table/Synthetic Table C"]["value"]["cellsConverted"][0] == [32.1, 64.2]),
        ("Table E (no AxisChannel1 or AxisChannel2 section at all - a true "
         "single-value page copied as a 1x1 table) extracted with no axis "
         "items at all, not a crash or a fabricated axis",
         "table/Synthetic Table E/axis1" not in by_id
         and "table/Synthetic Table E/axis2" not in by_id
         and by_id["table/Synthetic Table E"]["value"]["axisChannel1"] is None
         and by_id["table/Synthetic Table E"]["value"]["axisChannel2"] is None
         and by_id["table/Synthetic Table E"]["value"]["cellsRaw"] == [[987.0]]
         and by_id["table/Synthetic Table E"]["provenance"] == "typed-unknown"),
    ]
    ok = all(result for _, result in checks)
    report("T14", "Haltech NSP adapter, synthetic fixture (always runs, no "
                  "real evidence needed): shapes, CONVERT-name lookup, "
                  "unknown-axis fallback and exact-integer verification all "
                  "check out against a hand-built, committed map",
            ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}"
                           for label, result in checks))


# ------------------------------------------------------- negative tests (N)
# E1.1 item 9: each of these deliberately injects a defect and checks that
# the relevant mechanism actually detects it - proof the checks above are
# not vacuously passing.

def n1_privacy_scan_catches_leaked_token():
    """Mutation test for T10's scanning logic: write a scratch file that
    deliberately contains a forbidden token, confirm the scan flags it, and
    confirm a clean file next to it is NOT flagged."""
    forbidden_tokens = _filename_derived_tokens() or {"injectedtesttoken"}
    tok = sorted(forbidden_tokens)[0]
    with tempfile.TemporaryDirectory() as td:
        bad = pathlib.Path(td) / "bad.json"
        bad.write_text(json.dumps({"note": f"leaked {tok} here"}), encoding="utf-8")
        good = pathlib.Path(td) / "deadbeef00000000.json"
        good.write_text(json.dumps({"note": "nothing sensitive"}), encoding="utf-8")
        offenders = [jf.name for jf in pathlib.Path(td).glob("*.json")
                     if tok in jf.read_text(encoding="utf-8")]
    caught_bad = "bad.json" in offenders
    spared_good = "deadbeef00000000.json" not in offenders
    report("N1", "Negative test: privacy scan catches a deliberately "
                 "injected forbidden token and does not flag a clean file",
            caught_bad and spared_good, f"offenders found: {offenders}")


def n2_round_trip_catches_corrupted_value():
    """Mutation test for T5: corrupt one canonical item's value before the
    envelope is built, confirm the round-trip comparison flags it against
    the real parser value."""
    p = E35_FILES[0]
    data = p.read_bytes()
    tables = _e35.read_tables(data)
    manifest = registry.for_path(str(p))
    items, level_counts, warnings, verification = manifest.extract(str(p))
    target_id = "table/Fuel Main/y0/x0"
    corrupted = [
        CanonicalItem(id=i.id, level=i.level, kind=i.kind, provenance=i.provenance,
                      value=(i.value + 1000.0 if i.id == target_id else i.value),
                      unit=i.unit, warnings=i.warnings, meta=i.meta)
        for i in items
    ]
    env = build_envelope(manifest.adapter_id, manifest.adapter_version,
                          sha256_hex(data), corrupted, level_counts, warnings,
                          verification=verification)
    recovered = json.loads(canonical_bytes(env).decode("utf-8"))
    by_id = {i["id"]: i["value"] for i in recovered["content"]["items"]}
    true_value = tables["Fuel Main"]["rows"][0][0]
    mismatch_detected = by_id[target_id] != true_value
    report("N2", "Negative test: round-trip comparison catches a "
                 "deliberately corrupted canonical value",
            mismatch_detected,
            f"recovered={by_id[target_id]!r} true={true_value!r}")


def n3_completeness_accounting_catches_dropped_count():
    """Mutation test for T8's accounting rule: feed it a case where
    extracted+unknown deliberately does not add up to the independent
    count (a dropped-element defect), confirm _settings_accounted flags it,
    and confirm an honestly-accounted case is NOT flagged."""
    dropped_ok = _settings_accounted(extracted=10, unknown=2, independent=15)
    honest_ok = _settings_accounted(extracted=10, unknown=2, independent=12)
    report("N3", "Negative test: completeness accounting flags "
                 "extracted+unknown != independent, and accepts a case "
                 "where it does add up",
            (not dropped_ok) and honest_ok,
            f"dropped case (10+2 vs 15) accounted={dropped_ok}; "
            f"honest case (10+2 vs 12) accounted={honest_ok}")


def _exit_code_for(results) -> int:
    return 1 if any(status == "FAIL" for _, _, status, _ in results) else 0


def n4_exit_code_reflects_failures():
    """Mutation test for item 9's own exit-code requirement: feed the exact
    helper main() uses a batch containing one deliberately-failing dummy
    result, confirm it returns nonzero, and confirm an all-passing batch
    returns zero. Also covers E2.3 review finding 6's own requirement on
    this same helper: a SKIPPED result must NOT make the exit code nonzero
    (skipped is "not checked", not "failed")."""
    failing_batch = [("X1", "dummy", "PASS", "ok"), ("X2", "dummy", "FAIL", "boom")]
    passing_batch = [("X1", "dummy", "PASS", "ok"), ("X2", "dummy", "PASS", "ok")]
    skipped_batch = [("X1", "dummy", "PASS", "ok"), ("X2", "dummy", "SKIPPED", "no evidence")]
    code_fail = _exit_code_for(failing_batch)
    code_pass = _exit_code_for(passing_batch)
    code_skip = _exit_code_for(skipped_batch)
    report("N4", "Negative test: the exit-code helper main() uses returns "
                 "nonzero when a batch contains a failure, zero when it "
                 "doesn't, and zero when a result is SKIPPED rather than "
                 "failed",
            code_fail != 0 and code_pass == 0 and code_skip == 0,
            f"exit code with 1 failing dummy result: {code_fail}; "
            f"exit code with 0 failing: {code_pass}; "
            f"exit code with 1 skipped, 0 failing: {code_skip}")


def n5_completeness_status_honors_unknown_denominators():
    """Mutation test for E1.1 review follow-up item 1: a level with
    unknown=0 but no independent denominator (expected=None) must not make
    the overall status COMPLETE - that is "we didn't check", not "we got
    everything". Confirms the real _extraction_status() the core uses."""
    all_known = {"a": {"expected": 10, "extracted": 10, "unknown": 0}}
    one_unknown_denominator = {
        "a": {"expected": 10, "extracted": 10, "unknown": 0},
        "b": {"expected": None, "extracted": 3, "unknown": 0},
    }
    still_partial = {"a": {"expected": 10, "extracted": 8, "unknown": 2}}
    status_all_known = _extraction_status(all_known)
    status_unknown_denom = _extraction_status(one_unknown_denominator)
    status_partial = _extraction_status(still_partial)
    ok = (status_all_known == "complete" and status_unknown_denom == "partial"
          and status_partial == "partial")
    report("N5", "Negative test: a level with an unknown independent "
                 "denominator (expected=None) does not produce a COMPLETE "
                 "extraction status even when its own unknown count is 0",
            ok,
            f"all levels with a known denominator, 0 unknown -> "
            f"{status_all_known!r}; one level with no denominator -> "
            f"{status_unknown_denom!r}; a real shortfall -> {status_partial!r}")


def n6_duplicate_scoped_to_adapter_identity():
    """Mutation test for E1.1 review follow-up item 2: two DIFFERENT
    adapters that happen to see byte-identical source content must not
    collide on one output path - keying dedup on sourceSha256 alone would
    make the second adapter's result silently reuse the first's file.
    Exercises the real run_slice._process(), with two throwaway adapters
    registered only for the duration of this test."""
    same_bytes = b"duplicate-detection-fixture: identical content on purpose"
    with tempfile.TemporaryDirectory() as td:
        path_a = pathlib.Path(td) / "fixture.alpha"
        path_b = pathlib.Path(td) / "fixture.beta"
        path_a.write_bytes(same_bytes)
        path_b.write_bytes(same_bytes)

        def make_extract(level_name):
            def extract(path):
                items = [CanonicalItem(id="x", level=level_name, kind="x",
                                        provenance="named", value=1)]
                return items, {level_name: {"expected": 1, "extracted": 1, "unknown": 0}}, [], None
            return extract

        m_alpha = AdapterManifest(
            adapter_id="n6-fixture-alpha", adapter_version="0.1.0",
            formats=(".alpha",), method="native-parser", read_only=True,
            detect=lambda p: p.endswith(".alpha"), extract=make_extract("alpha"))
        m_beta = AdapterManifest(
            adapter_id="n6-fixture-beta", adapter_version="0.1.0",
            formats=(".beta",), method="native-parser", read_only=True,
            detect=lambda p: p.endswith(".beta"), extract=make_extract("beta"))
        registry.register(m_alpha)
        registry.register(m_beta)
        try:
            manifest, seen_outputs = [], {}
            run_slice._process(path_a, manifest, seen_outputs)
            run_slice._process(path_b, manifest, seen_outputs)
        finally:
            registry._REGISTRY.pop("n6-fixture-alpha", None)
            registry._REGISTRY.pop("n6-fixture-beta", None)
            for name in ("n6-fixture-alpha", "n6-fixture-beta"):
                d = ROOT / "out" / name
                if d.is_dir():
                    for f in d.iterdir():
                        f.unlink()
                    d.rmdir()

    both_written = (manifest[0]["status"] == "ok" and manifest[1]["status"] == "ok"
                    and not manifest[0]["duplicateContent"]
                    and not manifest[1]["duplicateContent"])
    different_paths = manifest[0]["outPath"] != manifest[1]["outPath"]
    same_hash = manifest[0]["sourceSha256"] == manifest[1]["sourceSha256"]
    ok = both_written and different_paths and same_hash
    report("N6", "Negative test: two different adapters that see "
                 "byte-identical source content each get their own output "
                 "file, not collapsed as a duplicate of each other",
            ok,
            f"same sourceSha256: {same_hash}; "
            f"alpha duplicateContent={manifest[0]['duplicateContent']} "
            f"outPath={manifest[0]['outPath']}; "
            f"beta duplicateContent={manifest[1]['duplicateContent']} "
            f"outPath={manifest[1]['outPath']}")


def n7_extraction_failure_does_not_leak_source_name():
    """Mutation test for E1.1 review follow-up item 3: a parser exception
    during extract() must not put the source path/filename into the
    manifest entry or onto the console - exactly the shape of leak T10
    already checks for successful runs, but for a FAILING extraction, which
    T10's scan of out/ and a clean rerun's console would not exercise.
    Exercises the real run_slice._process()."""
    secret_marker = "PersonalName_n7_secret_9f3c"
    with tempfile.TemporaryDirectory() as td:
        path = pathlib.Path(td) / f"{secret_marker}.gamma"
        path.write_bytes(b"irrelevant content")

        def failing_extract(p):
            # A realistic failure: the parser's own message interpolates the
            # path it was given, the way several real Garage parsers do.
            raise ValueError(f"{p}: not a recognised gamma file")

        m_gamma = AdapterManifest(
            adapter_id="n7-fixture-gamma", adapter_version="0.1.0",
            formats=(".gamma",), method="native-parser", read_only=True,
            detect=lambda p: p.endswith(".gamma"), extract=failing_extract)
        registry.register(m_gamma)
        buf = io.StringIO()
        try:
            manifest, seen_outputs = [], {}
            with contextlib.redirect_stdout(buf):
                run_slice._process(path, manifest, seen_outputs)
        finally:
            registry._REGISTRY.pop("n7-fixture-gamma", None)

    entry = manifest[0]
    entry_text = json.dumps(entry)
    console_text = buf.getvalue()
    failed_as_expected = entry["status"] == "extraction-failed" and entry["outPath"] is None
    clean_manifest = secret_marker not in entry_text
    clean_console = secret_marker not in console_text
    ok = failed_as_expected and clean_manifest and clean_console
    report("N7", "Negative test: a parser exception during extraction is "
                 "reported by type only - the source path/filename in its "
                 "message never reaches the manifest entry or the console",
            ok,
            f"status={entry.get('status')!r} errorType={entry.get('errorType')!r}; "
            f"secret in manifest entry: {not clean_manifest}; "
            f"secret in console output: {not clean_console}")


def n8_identity_changes_with_companion_file():
    """Mutation test for E2.3 review finding 2: haltech_nsp_adapter.py's
    identity() must change when a companion file it actually reads changes,
    even though the manifest file's own bytes stay byte-identical -
    otherwise run_slice.py's dedup (keyed on this identity, finding 2's
    whole point) would silently keep serving a stale output after a table
    was re-captured."""
    import shutil
    import tempfile
    from adef.adapters import haltech_nsp_adapter as _hnsp
    src = ROOT / "fixtures" / "haltech_nsp_synthetic"
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for f in src.iterdir():
            shutil.copy(f, td / f.name)
        manifest_path = td / "synthetic.nsp-axis-table-copies.json"
        manifest_bytes_before = manifest_path.read_bytes()
        id_before = _hnsp.identity(str(manifest_path))
        companion = td / "synthetic-table.copytable.txt"
        companion.write_text(companion.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        id_after = _hnsp.identity(str(manifest_path))
        manifest_bytes_after = manifest_path.read_bytes()
    manifest_unchanged = manifest_bytes_before == manifest_bytes_after
    identity_changed = id_before != id_after
    ok = manifest_unchanged and identity_changed
    report("N8", "Negative test: the Haltech adapter's extraction identity "
                 "changes when a companion file it reads changes, even "
                 "though the manifest file's own bytes do not",
            ok, f"manifest bytes unchanged: {manifest_unchanged}; "
                f"identity before={id_before[:12]}... "
                f"after={id_after[:12]}... (changed: {identity_changed})")


def n9_single_row_table_without_axis1_section():
    """Mutation test for the E2.3-continuation defect found live against the
    Maserati's 'Fuel Prime Pulse' and 'Cranking' tables: a real single-row
    table's clipboard copy omits the AxisChannel1:/AxisBehaviour1:/
    AxisValues1: lines ENTIRELY, not just with an empty/trivial value -
    before this fix, parse_copy_entire_table() unconditionally required
    'AxisChannel1:' and raised ValueError on every such table. Checks both
    that the now-legitimate case parses (no row axis reported, exactly one
    row of cells) AND that a genuinely malformed copy - more than one row of
    cells with no axis1 section to justify it - is still rejected, not
    silently accepted."""
    from adef.adapters import haltech_nsp_adapter as _hnsp
    good_text = (
        "AxisChannel2: 229\n"
        "AxisBehaviour2: 1\n"
        "AxisValues2:\t2331\t2531\n"
        "\n"
        "TableUnits: 2\n"
        "\n"
        "CellValues:\n"
        "\n"
        "9000\t7500"
    )
    parsed = _hnsp.parse_copy_entire_table(good_text)
    parses_ok = (parsed["has_axis1"] is False
                 and parsed["axis1_channel"] is None
                 and parsed["axis1_values"] == []
                 and parsed["cells"] == [[9000.0, 7500.0]])
    bad_text = good_text.replace("9000\t7500", "9000\t7500\n9000\t7500")
    rejected_ragged = False
    try:
        _hnsp.parse_copy_entire_table(bad_text)
    except ValueError:
        rejected_ragged = True
    ok = parses_ok and rejected_ragged
    report("N9", "Negative test: a single-row table's clipboard copy with no "
                 "AxisChannel1 section at all parses correctly (no row axis "
                 "reported), but a 2-row grid with no axis1 section to "
                 "justify it is still rejected, not silently accepted",
            ok, f"single-row-no-axis1 parses correctly: {parses_ok}; "
                f"2-row-no-axis1 rejected: {rejected_ragged}")


def n10_single_cell_table_without_either_axis_section():
    """Mutation test for the E2.3-continuation defect found live against the
    Maserati's 'Stage 1 - Flow Rate' page: a true single-value page, drawn by
    NSP in the same custom grid control as a real table, copies with NEITHER
    AxisChannel1 NOR AxisChannel2 sections present at all - before this fix,
    parse_copy_entire_table() unconditionally required 'AxisChannel2:' and
    raised ValueError on every such page. Mirrors N9's structure, but for the
    column axis: checks both that the now-legitimate case parses (no row or
    column axis reported, exactly 1x1 cell) AND that a genuinely malformed
    copy - more than one column of cells with no axis2 section to justify it
    - is still rejected, not silently accepted."""
    from adef.adapters import haltech_nsp_adapter as _hnsp
    good_text = "TableUnits: 18\n\nCellValues:\n\n987"
    parsed = _hnsp.parse_copy_entire_table(good_text)
    parses_ok = (parsed["has_axis1"] is False and parsed["has_axis2"] is False
                 and parsed["axis1_channel"] is None and parsed["axis2_channel"] is None
                 and parsed["cells"] == [[987.0]])
    bad_text = "TableUnits: 18\n\nCellValues:\n\n987\t654"
    rejected_ragged = False
    try:
        _hnsp.parse_copy_entire_table(bad_text)
    except ValueError:
        rejected_ragged = True
    ok = parses_ok and rejected_ragged
    report("N10", "Negative test: a single-value page's clipboard copy with "
                  "no AxisChannel1 or AxisChannel2 section at all parses "
                  "correctly (no row or column axis reported), but a 1x2 "
                  "grid with no axis2 section to justify it is still "
                  "rejected, not silently accepted",
            ok, f"single-cell-no-axes parses correctly: {parses_ok}; "
                f"1x2-no-axis2 rejected: {rejected_ragged}")


def n11_scalar_snapshot_rejects_unrecognised_control_type():
    """Mutation test for haltech_nsp_scalar_adapter._parse_snapshot(): a
    field with a controlType this adapter has never been told how to read
    must be a hard error (refuses to guess at its kind/value), not silently
    dropped or mis-kinded. Also checks a field with no label is rejected,
    and that a wholly legitimate snapshot (same shape as the synthetic
    fixture) is NOT rejected."""
    from adef.adapters import haltech_nsp_scalar_adapter as _scalar
    good = json.dumps({
        "format": "haltech_nsp_scalar_page_snapshot",
        "page": "N11 fixture page",
        "fields": [{"label": "Some Field", "controlType": "Edit", "value": "1.0"}],
    })
    bad_control_type = json.dumps({
        "format": "haltech_nsp_scalar_page_snapshot",
        "page": "N11 fixture page",
        "fields": [{"label": "Some Field", "controlType": "RadioButton", "value": "1.0"}],
    })
    bad_label = json.dumps({
        "format": "haltech_nsp_scalar_page_snapshot",
        "page": "N11 fixture page",
        "fields": [{"label": "", "controlType": "Edit", "value": "1.0"}],
    })
    accepted_good = False
    try:
        _scalar._parse_snapshot(good)
        accepted_good = True
    except ValueError:
        pass
    rejected_control_type = False
    try:
        _scalar._parse_snapshot(bad_control_type)
    except ValueError:
        rejected_control_type = True
    rejected_label = False
    try:
        _scalar._parse_snapshot(bad_label)
    except ValueError:
        rejected_label = True
    ok = accepted_good and rejected_control_type and rejected_label
    report("N11", "Negative test: the scalar-page parser rejects an "
                  "unrecognised controlType and a missing/empty label, but "
                  "accepts a legitimately-shaped snapshot",
            ok, f"legitimate snapshot accepted: {accepted_good}; "
                f"unrecognised controlType ('RadioButton') rejected: "
                f"{rejected_control_type}; empty label rejected: {rejected_label}")

def n12_protected_map_entries_refused():
    """R002-B legal/distribution boundary (2026-12-08 instruction: "Preserve
    the research implementation's refusal to process tuner-protected
    maps"): haltech_definition_adapter.py's own 'map_entries' companion
    loader must refuse unconditionally when the externally-supplied file's
    own 'is_protected' is true, independent of whatever the upstream tool
    that produced it may already have done - and that refusal must
    actually stop extract() from reading anything out of the file, not
    merely log a warning and continue."""
    import shutil
    import tempfile
    from adef.adapters import haltech_definition_adapter as _hdef
    src = ROOT / "fixtures" / "haltech_definition_synthetic"
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for f in src.iterdir():
            shutil.copy(f, td / f.name)
        protected_entries = td / "synthetic-protected-map-entries.json"
        protected_entries.write_text(json.dumps({
            "format": "adef_haltech_map_entries", "schema_version": 1,
            "is_protected": True, "entries": {"9100": "01"},
        }), encoding="utf-8")
        manifest_path = td / "synthetic-protected.nsp-definition-extraction.json"
        manifest_path.write_text(json.dumps({
            "format": "haltech_definition_extraction_manifest",
            "car": "synthetic-protected",
            "schema_metadata": "synthetic-schema.json",
            "unit_types": "synthetic-unit-types.json",
            "map_entries": "synthetic-protected-map-entries.json",
        }), encoding="utf-8")
        refused = False
        error_type = None
        try:
            _hdef.extract(str(manifest_path))
        except ValueError as exc:
            refused = True
            error_type = type(exc).__name__
        # A non-protected map_entries file (is_protected omitted/false) must
        # still work normally - this is a refusal of protected maps
        # specifically, not of the map_entries pathway in general.
        unprotected_entries = td / "synthetic-unprotected-map-entries.json"
        unprotected_entries.write_text(json.dumps({
            "format": "adef_haltech_map_entries", "schema_version": 1,
            "is_protected": False, "entries": {"9100": "01", "9101": "00"},
        }), encoding="utf-8")
        manifest_path2 = td / "synthetic-unprotected.nsp-definition-extraction.json"
        manifest_path2.write_text(json.dumps({
            "format": "haltech_definition_extraction_manifest",
            "car": "synthetic-unprotected",
            "schema_metadata": "synthetic-schema.json",
            "unit_types": "synthetic-unit-types.json",
            "map_entries": "synthetic-unprotected-map-entries.json",
        }), encoding="utf-8")
        unprotected_ok = False
        try:
            items, level_counts, warnings, verification = _hdef.extract(str(manifest_path2))
            unprotected_ok = level_counts["functions"]["extracted"] == 2
        except ValueError:
            unprotected_ok = False
    ok = refused and error_type == "ValueError" and unprotected_ok
    report("N12", "Negative test: a 'map_entries' companion whose own "
                  "is_protected is true is unconditionally refused by "
                  "haltech_definition_adapter.py, while an otherwise-"
                  "identical unprotected map_entries file still extracts "
                  "normally",
           ok, f"protected file refused: {refused} (error type: "
               f"{error_type}); unprotected map_entries still extracts "
               f"normally: {unprotected_ok}")



def n13_enable_on_tree_evaluator():
    """R002-B objective 4/6 ('conditional parameters', 'firmware-specific
    definition metadata'): the v2 generic boolean-tree enable_on evaluator
    must correctly short-circuit nested AND/OR/NOT over simple comparisons
    - including when one branch is an unresolvable 'equ_unsupported' leaf
    that a short-circuit makes irrelevant - and must never guess when a
    result genuinely cannot be determined."""
    from adef.adapters import haltech_definition_adapter as _hdef
    entries = {9100: b"\x01", 9101: b"\x00"}
    cases = [
        (None, True, "no condition at all is unconditionally true"),
        ({"kind": "cmp", "sid": 9100, "op": "==", "val": 1, "invert": False},
         True, "simple true comparison"),
        ({"kind": "cmp", "sid": 9100, "op": "==", "val": 1, "invert": True},
         False, "inverted true comparison"),
        ({"kind": "group", "op": "and", "invert": False, "children": [
            {"kind": "cmp", "sid": 9100, "op": "==", "val": 1, "invert": False},
            {"kind": "cmp", "sid": 9101, "op": "==", "val": 0, "invert": False},
        ]}, True, "AND of two true comparisons"),
        ({"kind": "group", "op": "and", "invert": False, "children": [
            {"kind": "cmp", "sid": 9101, "op": "==", "val": 1, "invert": False},
            {"kind": "equ_unsupported", "invert": False},
        ]}, False, "AND short-circuits to False without needing the "
                    "unresolvable sibling"),
        ({"kind": "group", "op": "or", "invert": False, "children": [
            {"kind": "cmp", "sid": 9100, "op": "==", "val": 1, "invert": False},
            {"kind": "equ_unsupported", "invert": False},
        ]}, True, "OR short-circuits to True without needing the "
                   "unresolvable sibling"),
        ({"kind": "group", "op": "and", "invert": False, "children": [
            {"kind": "cmp", "sid": 9100, "op": "==", "val": 1, "invert": False},
            {"kind": "equ_unsupported", "invert": False},
        ]}, None, "AND with a true child and an unresolvable one cannot "
                   "be determined - must not guess True"),
        ({"kind": "cmp", "sid": 9100, "op": "G", "val": 1, "invert": False},
         None, "an unrecognised comparison code (the .hdef's own "
                "undocumented 'G' token) propagates undetermined, not a "
                "guess or a crash"),
    ]
    mismatches = []
    for node, expected, label in cases:
        got = _hdef._eval_enable_on_tree(node, entries)
        if got is not expected:
            mismatches.append(f"{label}: expected {expected!r}, got {got!r}")
    ok = not mismatches
    report("N13", "Negative/behavioral test: the v2 generic enable_on "
                  "boolean-tree evaluator short-circuits AND/OR correctly "
                  "around unresolvable children, and never guesses when a "
                  "result is genuinely undetermined",
           ok, "all 8 cases matched" if ok else "; ".join(mismatches))


def n14_mismatched_firmware_definition_refused():
    """R002-C priorities 7+8 (2026-12-08 instruction: "strengthen negative
    tests for mismatched firmware definitions" / "review whether the
    external provider interface contains sufficient provenance ...
    information"). Before this round, neither schema_metadata nor
    map_entries carried any identifier of which `.hdef` they came from, so
    nothing stopped pairing a schema generated from one car/firmware with
    another car's map_entries - every byte would still parse, silently
    producing wrong results. This checks the new optional
    'source_hdef_md5' field on both files: when both are present and
    DISAGREE, extract() refuses outright (ValueError), the same
    unconditional-refusal discipline as the tuner-lock case (N12); when
    they AGREE, extraction proceeds normally; when one or both are absent
    (the pre-this-round case), extraction still proceeds, but with a
    disclosed warning that the cross-check could not be made - never a
    silent assumption that they match."""
    import shutil
    import tempfile
    from adef.adapters import haltech_definition_adapter as _hdef
    src = ROOT / "fixtures" / "haltech_definition_synthetic"
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for f in src.iterdir():
            shutil.copy(f, td / f.name)
        schema = json.loads((td / "synthetic-schema.json").read_text(encoding="utf-8"))
        schema["source_hdef_md5"] = "AAAA0000AAAA0000AAAA0000AAAA0000"
        (td / "synthetic-schema-with-md5.json").write_text(json.dumps(schema), encoding="utf-8")

        def write_manifest(name, me_name, me_md5):
            (td / f"{me_name}.json").write_text(json.dumps({
                "format": "adef_haltech_map_entries", "schema_version": 1,
                "is_protected": False, "source_hdef_md5": me_md5,
                "entries": {"9100": "01", "9101": "00"},
            }), encoding="utf-8")
            manifest_path = td / f"{name}.nsp-definition-extraction.json"
            manifest_path.write_text(json.dumps({
                "format": "haltech_definition_extraction_manifest",
                "car": name,
                "schema_metadata": "synthetic-schema-with-md5.json",
                "unit_types": "synthetic-unit-types.json",
                "map_entries": f"{me_name}.json",
            }), encoding="utf-8")
            return manifest_path

        mismatched = write_manifest("mismatched", "mismatched-map-entries", "BBBB1111BBBB1111BBBB1111BBBB1111")
        refused = False
        error_type = None
        try:
            _hdef.extract(str(mismatched))
        except ValueError as exc:
            refused = True
            error_type = type(exc).__name__

        matched = write_manifest("matched", "matched-map-entries", "AAAA0000AAAA0000AAAA0000AAAA0000")
        matched_ok = False
        try:
            items, level_counts, warnings, verification = _hdef.extract(str(matched))
            matched_ok = level_counts["functions"]["extracted"] == 2 and not any(
                "provenance" in w for w in warnings)
        except ValueError:
            matched_ok = False

        # Absent on one side (the pre-this-round case): still extracts,
        # but discloses that the cross-check was skipped.
        (td / "no-md5-map-entries.json").write_text(json.dumps({
            "format": "adef_haltech_map_entries", "schema_version": 1,
            "is_protected": False, "entries": {"9100": "01", "9101": "00"},
        }), encoding="utf-8")
        manifest_no_md5 = td / "no-md5.nsp-definition-extraction.json"
        manifest_no_md5.write_text(json.dumps({
            "format": "haltech_definition_extraction_manifest",
            "car": "no-md5",
            "schema_metadata": "synthetic-schema-with-md5.json",
            "unit_types": "synthetic-unit-types.json",
            "map_entries": "no-md5-map-entries.json",
        }), encoding="utf-8")
        no_md5_ok = False
        try:
            items, level_counts, warnings, verification = _hdef.extract(str(manifest_no_md5))
            no_md5_ok = level_counts["functions"]["extracted"] == 2 and any(
                "provenance" in w for w in warnings)
        except ValueError:
            no_md5_ok = False

    ok = refused and error_type == "ValueError" and matched_ok and no_md5_ok
    report("N14", "Negative test: a schema_metadata/map_entries pair whose "
                  "optional source_hdef_md5 fields disagree (mismatched "
                  "firmware/car definition) is unconditionally refused; a "
                  "matching pair extracts cleanly with no provenance "
                  "warning; a pair with the field absent on one side still "
                  "extracts, but discloses the cross-check was skipped",
           ok, f"mismatched refused: {refused} ({error_type}); matched "
               f"pair clean: {matched_ok}; one-sided-absent discloses "
               f"skip: {no_md5_ok}")


def n15_malformed_provider_data_rejected():
    """R002-C priority 7 ('malformed provider data', 'missing
    parameters', 'corrupted inputs'). haltech_definition_adapter.py's own
    companion loaders must reject malformed externally-supplied JSON
    cleanly (a ValueError, not a crash deep inside extract() or - worse -
    a silently wrong result), for every distinct kind of malformation
    this project's contract actually distinguishes: the wrong top-level
    'format' string, a map_entries file whose 'entries' value is not valid
    hex (corrupted), and a schema file missing its required 'tables' list
    (missing parameters) entirely."""
    import tempfile
    from adef.adapters import haltech_definition_adapter as _hdef
    cases = []
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)

        bad_format = td / "bad-format-map-entries.json"
        bad_format.write_text(json.dumps({"format": "not-the-right-format",
                                           "entries": {"1": "01"}}), encoding="utf-8")
        try:
            _hdef._load_map_entries_json(bad_format)
            cases.append(("wrong format string rejected", False))
        except ValueError:
            cases.append(("wrong format string rejected", True))

        corrupted = td / "corrupted-map-entries.json"
        corrupted.write_text(json.dumps({
            "format": "adef_haltech_map_entries", "schema_version": 1,
            "is_protected": False, "entries": {"9100": "not-hex-at-all"},
        }), encoding="utf-8")
        try:
            _hdef._load_map_entries_json(corrupted)
            cases.append(("corrupted (non-hex) entry value rejected", False))
        except ValueError:
            cases.append(("corrupted (non-hex) entry value rejected", True))

        missing_tables = td / "missing-tables-schema.json"
        missing_tables.write_text(json.dumps({
            "format": "adef_haltech_definition_schema", "schema_version": 1,
        }), encoding="utf-8")
        try:
            _hdef._load_schema(missing_tables)
            cases.append(("schema missing required 'tables' list rejected", False))
        except ValueError:
            cases.append(("schema missing required 'tables' list rejected", True))

    ok = all(result for _, result in cases)
    report("N15", "Negative test: malformed, corrupted or incomplete "
                  "externally-supplied provider JSON is rejected with a "
                  "clean ValueError at load time, never a crash or a "
                  "silently-wrong extraction",
           ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}" for label, result in cases))


def n16_completeness_rejects_truncated_and_unsupported_values():
    """E2.6 F01 ('validate actual scalar and table byte lengths, supported
    data types... before classifying an item as extracted - a present
    DataId alone must not establish complete value extraction') / F08
    ('validate... scalar widths and malformed data'). Before this round, a
    table or function whose DataId WAS present in the map but had FEWER
    bytes than its declared size needed (truncated) was still silently
    counted as extracted, with a truncated/misaligned grid - because
    `_read_int_array` returned a SHORTER list on insufficient bytes instead
    of `None`, and `_read_scalar` sliced past the end of a too-short
    `bytes` object without error. This builds three deliberately-broken
    tables/functions on top of the committed synthetic fixture and checks
    each is now reported incomplete (not extracted), with the reason
    named, rather than crashing or silently mis-reading."""
    import shutil
    import tempfile
    from adef.adapters import haltech_definition_adapter as _hdef
    src = ROOT / "fixtures" / "haltech_definition_synthetic"
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for f in src.iterdir():
            shutil.copy(f, td / f.name)
        schema = json.loads((td / "synthetic-schema.json").read_text(encoding="utf-8"))
        schema["tables"].append({
            "data_id": 9201, "long_name": "Truncated Table", "path": "Synthetic/TRUNC",
            "data_type": "16", "dimensions": "{1,1,4}", "unit_type": None,
            "enable_on": [], "axes": {"ColumnAxis": None, "RowAxis": None},
        })
        schema["tables"].append({
            "data_id": 9202, "long_name": "Unsupported Type Table", "path": "Synthetic/BADTYPE",
            "data_type": "24", "dimensions": "{1,1,2}", "unit_type": None,
            "enable_on": [], "axes": {"ColumnAxis": None, "RowAxis": None},
        })
        schema["function_enablers"].append(
            {"name": "Truncated Function", "data_id": 9202, "data_type": "16"})
        (td / "synthetic-schema-e26.json").write_text(json.dumps(schema), encoding="utf-8")
        map_xml = (td / "synthetic-map.xml").read_text(encoding="utf-8")
        map_xml = map_xml.replace(
            "</Data>",
            '<G id="9201" attrId="0">01</G>'       # 1 byte, needs 8 for a 1x4 16-bit table
            '<G id="9202" attrId="0">01</G>'        # 1 byte, needs 2 for a 16-bit scalar
            '</Data>')
        (td / "synthetic-map-e26.xml").write_text(map_xml, encoding="utf-8")
        manifest_path = td / "synthetic-e26.nsp-definition-extraction.json"
        manifest_path.write_text(json.dumps({
            "format": "haltech_definition_extraction_manifest",
            "car": "synthetic-e26",
            "schema_metadata": "synthetic-schema-e26.json",
            "unit_types": "synthetic-unit-types.json",
            "map_xml": "synthetic-map-e26.xml",
        }), encoding="utf-8")
        items, level_counts, warnings, verification = _hdef.extract(str(manifest_path))
        by_id = {i.id: i for i in items}
        trunc_table = by_id["definition/table/9201"].value
        badtype_table = by_id["definition/table/9202"].value
        trunc_fn = by_id["definition/function/9202"].value
    checks = [
        ("truncated table (1 byte, needs 8) reported incomplete, not extracted",
         trunc_table["valueComplete"] is False and trunc_table["grid"] is None
         and "insufficient bytes" in (trunc_table["incompleteReason"] or "")),
        ("unsupported data_type ('24') table reported incomplete, not a crash "
         "and not a misread",
         badtype_table["valueComplete"] is False and badtype_table["grid"] is None),
        ("truncated function scalar (1 byte, needs 2) reported incomplete, "
         "not a misread raw value",
         trunc_fn["valueComplete"] is False and trunc_fn["rawValue"] is None),
        ("neither truncated table counted toward level_counts['tables']['extracted']",
         level_counts["tables"]["extracted"] == 4  # the 4 originally-complete synthetic tables
         and level_counts["tables"]["unknown"] == 3),  # 1 original unmapped + 2 new broken
    ]
    ok = all(result for _, result in checks)
    report("N16", "Negative test: a table or function whose DataId is present "
                  "but whose stored bytes are too short for its declared size "
                  "or type is reported incomplete (valueComplete=False, not "
                  "extracted), never silently truncated/misread or crashed",
           ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}" for label, result in checks))


def n17_axis_enablement_tristate_and_out_of_range_count_rejected():
    """E2.6 F02 ('distinguish disabled axes from axes whose enablement or
    configured count cannot be determined... do not substitute maximum
    dimensions for unknown active dimensions without explicitly identifying
    that substitution... reject or report out-of-range axis counts').
    Before this round, an axis whose Enabled scalar was genuinely
    UNREADABLE (absent, no FixedValue) silently reported "enabled": false -
    indistinguishable from a CONFIRMED-disabled axis. This builds three
    axis scenarios directly against _axis_summary/_active_count: confirmed
    disabled (enabled scalar reads 0), undetermined (enabled scalar
    entirely absent, no fixed value), and enabled with an out-of-range
    count (reads a count larger than the table's own declared maximum)."""
    from adef.adapters import haltech_definition_adapter as _hdef
    entries = {9301: b"\x00", 9302: b"\x01", 9303: b"\x09", 9304: b"\x00\x0a"}
    disabled_ax = {"enabled_id": 9301, "data_id": 9304, "data_type": "-32", "count_id": 9303}
    undetermined_ax = {"enabled_id": 9999, "data_id": 9304, "data_type": "-32", "count_id": 9303}
    out_of_range_ax = {"enabled_id": 9302, "data_id": 9304, "data_type": "-32", "count_id": 9303}
    disabled_summary = _hdef._axis_summary(disabled_ax, 4, entries, True)
    undetermined_summary = _hdef._axis_summary(undetermined_ax, 4, entries, True)
    out_of_range_summary = _hdef._axis_summary(out_of_range_ax, 4, entries, True)
    disabled_count, disabled_sub = _hdef._active_count(disabled_ax, disabled_summary, 4)
    undetermined_count, undetermined_sub = _hdef._active_count(undetermined_ax, undetermined_summary, 4)
    out_of_range_count, out_of_range_sub = _hdef._active_count(out_of_range_ax, out_of_range_summary, 4)
    checks = [
        ("confirmed-disabled axis: enabled is False (not None), collapses "
         "to count 1, not flagged as a substitution",
         disabled_summary["enabled"] is False and disabled_count == 1 and not disabled_sub),
        ("undetermined axis (no stored scalar, no FixedValue): enabled is "
         "None, not conflated with confirmed-disabled",
         undetermined_summary["enabled"] is None
         and undetermined_summary.get("note") is not None),
        ("undetermined axis falls back to the table's declared maximum, "
         "but explicitly flagged as a substitution, not a real count",
         undetermined_count == 4 and undetermined_sub is True),
        ("an enabled axis whose Count scalar reads 9 (outside the declared "
         "maximum of 4) is rejected as out-of-range, not used as-is",
         out_of_range_summary["enabled"] is True
         and out_of_range_summary["activeCount"] is None
         and "out-of-range" in (out_of_range_summary.get("note") or "")),
        ("the rejected out-of-range count still falls back to the maximum, "
         "flagged as a substitution, never to the invalid value 9",
         out_of_range_count == 4 and out_of_range_sub is True),
    ]
    ok = all(result for _, result in checks)
    report("N17", "Negative test: axis enablement is tri-state (confirmed "
                  "disabled / confirmed enabled / undetermined), an "
                  "out-of-range Count scalar is rejected rather than used, "
                  "and every substitution of the declared maximum for a "
                  "genuinely unknown active count is explicitly flagged",
           ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}" for label, result in checks))


def n18_unknown_group_operator_and_missing_ternary_cond_undetermined():
    """E2.6 F04 ('unknown group operators, malformed expressions, missing
    operands, missing type annotations and missing ternary conditions must
    not silently produce definite results'). Two specific latent gaps this
    round found and closed, neither exercised by either real schema (so
    neither affected T26/T27's proven 31/303/0 and 58/200/0 results):
    a 'group' node whose own 'op' is anything other than exactly 'and'/'or'
    previously fell through silently to the 'and' branch's logic; a
    'ternary' node whose own 'cond' key is missing previously reused the
    UNRELATED top-level "no enable_on means unconditionally true"
    convention, silently choosing its 'then' branch."""
    from adef.adapters import haltech_definition_adapter as _hdef
    entries = {9100: b"\x01"}
    unknown_group_op = {"kind": "group", "op": "xor", "invert": False, "children": [
        {"kind": "cmp", "sid": 9100, "op": "==", "val": 1, "invert": False},
    ]}
    missing_group_op = {"kind": "group", "invert": False, "children": [
        {"kind": "cmp", "sid": 9100, "op": "==", "val": 1, "invert": False},
    ]}
    missing_cond_ternary = {"kind": "ternary",
                             "then": {"kind": "lit", "val": 1},
                             "else": {"kind": "lit", "val": 0}}
    checks = [
        ("group op 'xor' (not 'and'/'or') propagates undetermined, never "
         "silently treated as 'and'",
         _hdef._eval_enable_on_tree(unknown_group_op, entries) is None),
        ("group with no 'op' key at all propagates undetermined, same as "
         "an unrecognized one",
         _hdef._eval_enable_on_tree(missing_group_op, entries) is None),
        ("a ternary with no 'cond' key propagates undetermined, never "
         "reuses the top-level 'no enable_on' convention to pick 'then'",
         _hdef._eval_value_node(missing_cond_ternary, entries) is None),
    ]
    ok = all(result for _, result in checks)
    report("N18", "Negative test: an unrecognized/missing 'group' operator "
                  "and a 'ternary' missing its own 'cond' both propagate "
                  "undetermined, never a silent guess",
           ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}" for label, result in checks))


def n19_schema_version_and_protection_status_validated():
    """E2.6 F08 ('validate supported schema versions, required fields,
    protection-status types... missing protection evidence must not be
    represented as confirmed unprotected status') and F01 ('a malformed
    table entry must not crash extraction of every other table')."""
    import tempfile
    from adef.adapters import haltech_definition_adapter as _hdef
    cases = []
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)

        bad_version = td / "bad-version-schema.json"
        bad_version.write_text(json.dumps({
            "format": "adef_haltech_definition_schema", "schema_version": 99,
            "tables": [],
        }), encoding="utf-8")
        try:
            _hdef._load_schema(bad_version)
            cases.append(("unsupported schema_version (99) rejected", False))
        except ValueError:
            cases.append(("unsupported schema_version (99) rejected", True))

        missing_protection = td / "missing-protection-map-entries.json"
        missing_protection.write_text(json.dumps({
            "format": "adef_haltech_map_entries", "schema_version": 1,
            "entries": {"9100": "01"},
        }), encoding="utf-8")
        try:
            _hdef._load_map_entries_json(missing_protection)
            cases.append(("map_entries with NO 'is_protected' field at all "
                          "is refused, not treated as confirmed-unprotected", False))
        except ValueError:
            cases.append(("map_entries with NO 'is_protected' field at all "
                          "is refused, not treated as confirmed-unprotected", True))

        non_bool_protection = td / "non-bool-protection-map-entries.json"
        non_bool_protection.write_text(json.dumps({
            "format": "adef_haltech_map_entries", "schema_version": 1,
            "is_protected": "false", "entries": {"9100": "01"},
        }), encoding="utf-8")
        try:
            _hdef._load_map_entries_json(non_bool_protection)
            cases.append(("map_entries with is_protected as a STRING "
                          "('false', not JSON false) is refused", False))
        except ValueError:
            cases.append(("map_entries with is_protected as a STRING "
                          "('false', not JSON false) is refused", True))

    import shutil
    src = ROOT / "fixtures" / "haltech_definition_synthetic"
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for f in src.iterdir():
            shutil.copy(f, td / f.name)
        schema = json.loads((td / "synthetic-schema.json").read_text(encoding="utf-8"))
        schema["tables"].append({"long_name": "Malformed (no data_id)",
                                  "path": "Synthetic/MALFORMED"})
        (td / "synthetic-schema-malformed.json").write_text(json.dumps(schema), encoding="utf-8")
        manifest_path = td / "synthetic-malformed.nsp-definition-extraction.json"
        manifest_path.write_text(json.dumps({
            "format": "haltech_definition_extraction_manifest",
            "car": "synthetic-malformed",
            "schema_metadata": "synthetic-schema-malformed.json",
            "unit_types": "synthetic-unit-types.json",
            "map_xml": "synthetic-map.xml",
        }), encoding="utf-8")
        try:
            items, level_counts, warnings, verification = _hdef.extract(str(manifest_path))
            cases.append(("a schema with one malformed table entry (no "
                          "data_id) still extracts the other 5 tables, not "
                          "a crash", level_counts["tables"]["expected"] == 6
                          and level_counts["tables"]["unknown"] >= 1
                          and any("malformed table entry" in w for w in warnings)))
        except Exception as exc:
            cases.append((f"a schema with one malformed table entry (no "
                          f"data_id) still extracts the other 5 tables, not "
                          f"a crash (raised {type(exc).__name__} instead)", False))

    ok = all(result for _, result in cases)
    report("N19", "Negative test: an unsupported schema_version is refused; "
                  "a map_entries file missing 'is_protected' entirely, or "
                  "carrying it as a non-boolean, is refused exactly like a "
                  "confirmed-protected one; a single malformed table entry "
                  "is skipped with a warning, not a crash of the whole run",
           ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}" for label, result in cases))


def n20_direct_run_matches_orchestrated_identity():
    """E2.6 F07 ('ensure direct adapter execution and orchestrated
    execution use consistent companion-aware source identities'). Before
    this round, run() computed its own envelope's sourceSha256 from the
    manifest FILE's bytes alone, while run_slice.py's orchestration (and
    this test suite's own _load_envelope_for) always used identity() - the
    companion-aware hash covering the schema/unit-type/map files too - for
    any adapter that supplies one. The two paths silently disagreed on the
    SAME input; calling this adapter directly (never exercised by this
    project's own test suite before this test) produced an envelope whose
    sourceSha256 did NOT change when the externally-supplied schema or map
    changed, while the orchestrated path's did."""
    from adef.adapters import haltech_definition_adapter as _hdef
    path = str(HALTECH_NSP_DEFINITION_SYNTHETIC_FILE)
    direct_sha = _hdef.run(path)["content"]["sourceSha256"]
    identity_sha = _hdef.identity(path)
    ok = direct_sha == identity_sha
    report("N20", "Negative test: calling haltech_definition_adapter.run() "
                  "directly produces the SAME companion-aware sourceSha256 "
                  "as its own identity() - what run_slice.py's orchestration "
                  "actually uses for this adapter - not a plain hash of the "
                  "manifest file's bytes alone",
           ok, f"direct run() sourceSha256={direct_sha[:16]}..., "
               f"identity()={identity_sha[:16]}... (match: {ok})")


def n21_substituted_active_dimensions_not_complete():
    """E2 final closure, finding 1 ('ensure incomplete axis information or
    substituted active dimensions cannot be represented as complete table
    extraction. Preserve partial raw values') and finding 2 ('ensure
    canonical complete status requires extracted counts to satisfy the
    declared denominators'). Before this fix, a table whose active row/
    column count was genuinely UNDETERMINED (axis enablement unreadable,
    no FixedValue fallback) still had its `valueComplete` set to True as
    long as the byte read at the table's full MAXIMUM declared size
    succeeded - `activeDimensionsSubstituted: true` was surfaced as a side
    flag but never downgraded completeness, so a table whose real active
    shape this module does not actually know could still count toward
    `level_counts["tables"]["extracted"]`. This builds one synthetic table
    (a single row, 4 columns, no RowAxis) whose ColumnAxis's own
    `enabled_id` points at a DataId absent from the map with no
    `enabled_fixed`, on top of the committed synthetic fixture, with the
    table's own DataId fully present and byte-complete in the map."""
    import shutil
    import tempfile
    from adef.adapters import haltech_definition_adapter as _hdef
    src = ROOT / "fixtures" / "haltech_definition_synthetic"
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for f in src.iterdir():
            shutil.copy(f, td / f.name)
        schema = json.loads((td / "synthetic-schema.json").read_text(encoding="utf-8"))
        schema["tables"].append({
            "data_id": 9203, "long_name": "Undetermined Axis Table",
            "path": "Synthetic/UNDET_AXIS", "data_type": "16",
            "dimensions": "{1,1,4}", "unit_type": None, "enable_on": [],
            "axes": {"ColumnAxis": {"enabled_id": 9211, "data_id": 9212,
                                     "data_type": "-32", "count_id": 9213,
                                     "channel_id": 9214},
                     "RowAxis": None},
        })
        (td / "synthetic-schema-e2final.json").write_text(json.dumps(schema), encoding="utf-8")
        map_xml = (td / "synthetic-map.xml").read_text(encoding="utf-8")
        map_xml = map_xml.replace(
            "</Data>",
            # 9203: 4 x 16-bit cells (big-endian, unsigned: 1, 2, 3, 4),
            # the table's own full declared max size - byte-complete on
            # its own. 9211 (ColumnAxis Enabled) is deliberately NOT
            # given an entry here at all.
            '<G id="9203" attrId="0">0001000200030004</G>'
            '</Data>')
        (td / "synthetic-map-e2final.xml").write_text(map_xml, encoding="utf-8")
        manifest_path = td / "synthetic-e2final.nsp-definition-extraction.json"
        manifest_path.write_text(json.dumps({
            "format": "haltech_definition_extraction_manifest",
            "car": "synthetic-e2final",
            "schema_metadata": "synthetic-schema-e2final.json",
            "unit_types": "synthetic-unit-types.json",
            "map_xml": "synthetic-map-e2final.xml",
        }), encoding="utf-8")
        items, level_counts, warnings, verification = _hdef.extract(str(manifest_path))
        by_id = {i.id: i for i in items}
        table = by_id["definition/table/9203"].value
    checks = [
        ("table's active ColumnAxis count is undetermined (no Enabled "
         "scalar, no FixedValue) so the maximum was substituted",
         table["activeDimensionsSubstituted"] is True),
        ("a substituted active dimension is NOT reported as a complete "
         "value extraction (finding 1)",
         table["valueComplete"] is False
         and "active row/column count could not be determined" in
             (table["incompleteReason"] or "")),
        ("raw values at the table's maximum declared size are still "
         "preserved, not dropped, alongside the incomplete status "
         "(finding 1, 'preserve partial raw values')",
         table["grid"] is not None and len(table["grid"]) == 1
         and len(table["grid"][0]) == 4
         and table["grid"][0] == [1, 2, 3, 4]),
        ("this table does NOT count toward level_counts['tables']"
         "['extracted'] - the declared denominator is not satisfied by a "
         "substituted-dimension read (finding 2)",
         level_counts["tables"]["extracted"] == 4),  # unchanged from N16/base: this table is NOT among them
    ]
    ok = all(result for _, result in checks)
    report("N21", "Negative test: a table whose active dimensions were "
                  "SUBSTITUTED (genuinely unknown, not confirmed) is never "
                  "reported as a complete value extraction, even though its "
                  "raw bytes at maximum size were fully read and preserved",
           ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}" for label, result in checks))


def n22_validation_manifest_filename_absent_and_pii_redacted():
    """E2 final closure, finding 3 ('remove potentially identifying
    validation manifest filenames and prevent detected private information
    from entering canonical output'). Two sub-checks, both against the
    committed synthetic fixture (which already supplies a
    validation_manifest, exercising _run_validation unconditionally):
    (a) `verification` no longer carries a `validationManifest` field
    naming the on-disk `*.nsp-axis-table-copies.json` manifest's own
    filename - E2.6 F07 only removed a CAPTURE's filename from
    `ambiguousDetails`, leaving this second, separate filename in place.
    (b) a table's `long_name` containing an email-shaped or VIN-shaped
    pattern is REDACTED (a fixed placeholder, not the original text) in
    the canonical item this adapter actually emits - E2.6 F07's own
    `_scan_text_for_pii` only warned while still echoing the matched text
    unchanged; this checks the emitted value itself, not just that a
    warning fired."""
    import shutil
    import tempfile
    from adef.adapters import haltech_definition_adapter as _hdef
    src = ROOT / "fixtures" / "haltech_definition_synthetic"
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for f in src.iterdir():
            shutil.copy(f, td / f.name)
        schema = json.loads((td / "synthetic-schema.json").read_text(encoding="utf-8"))
        for t in schema["tables"]:
            if t.get("data_id") == 9001:
                t["long_name"] = "Synthetic Base Fuel (contact tuner@example.com)"
        (td / "synthetic-schema-e2final3.json").write_text(json.dumps(schema), encoding="utf-8")
        manifest_path = td / "synthetic-e2final3.nsp-definition-extraction.json"
        manifest_path.write_text(json.dumps({
            "format": "haltech_definition_extraction_manifest",
            "car": "synthetic-e2final3",
            "schema_metadata": "synthetic-schema-e2final3.json",
            "unit_types": "synthetic-unit-types.json",
            "map_xml": "synthetic-map.xml",
            "validation_manifest": "synthetic-validation.nsp-axis-table-copies.json",
        }), encoding="utf-8")
        items, level_counts, warnings, verification = _hdef.extract(str(manifest_path))
        by_id = {i.id: i for i in items}
        table = by_id["definition/table/9001"].value
    checks = [
        ("verification no longer names the validation_manifest's own "
         "on-disk filename",
         "validationManifest" not in verification),
        ("a table long_name containing an email-shaped pattern is "
         "redacted in the canonical value actually emitted, not merely "
         "flagged by a warning while left unchanged",
         "tuner@example.com" not in (table["longName"] or "")
         and "[REDACTED-EMAIL-LIKE]" in (table["longName"] or "")),
        ("the redaction is disclosed via a warning, not silent",
         any("email-address-shaped" in w for w in warnings)),
    ]
    ok = all(result for _, result in checks)
    report("N22", "Negative test: a validation manifest's own filename does "
                  "not appear in canonical verification output, and a "
                  "detected email/VIN-shaped pattern in schema text is "
                  "redacted in the emitted canonical value, not merely "
                  "warned about while left unchanged",
           ok, "; ".join(f"{label}: {'ok' if result else 'FAIL'}" for label, result in checks))


def n23_complete_status_requires_extracted_equals_expected():
    """E3 Phase 5 (generic framework carry-forward from the independent E2
    review): zero unknown against a KNOWN denominator is not, by itself,
    proof that extracted == expected - a level's discovered count can fall
    short of its own declared expected without that shortfall ever being
    counted as unknown, which is an adapter bookkeeping gap, not evidence of
    completeness. Confirms the real, core-only _extraction_status() the
    envelope uses, manufacturer-neutral: no level name, format or adapter
    identity appears anywhere in the fixtures below.

    short_of_expected is the case N5 did not cover: unknown IS 0 and expected
    IS known (both already required), but extracted (7) does not equal
    expected (10) - the gap is real and simply never got flagged as unknown.
    The old core accepted this as COMPLETE; the fix must refuse it.

    equal_and_opposite is the independent-review follow-up case (E3.1
    disposition, Part A): one level surplus (extracted 12 of expected 10,
    +2) and another level's shortfall (extracted 8 of expected 10, -2)
    cancel exactly in the TOTALS - aggregate extracted (20) equals
    aggregate expected (20) - while neither individual level actually
    matches its own denominator. Summing before comparing (what the pre-E3
    core literally did via total_unknown, and what a naive two-total
    rewrite of the fix could still do) would read this as COMPLETE; the
    per-level comparison the real fix uses must not."""
    exactly_matched = {"a": {"expected": 10, "extracted": 10, "unknown": 0}}
    short_of_expected = {"a": {"expected": 10, "extracted": 7, "unknown": 0}}
    over_expected = {"a": {"expected": 10, "extracted": 11, "unknown": 0}}
    two_levels_one_short = {
        "a": {"expected": 10, "extracted": 10, "unknown": 0},
        "b": {"expected": 5, "extracted": 4, "unknown": 0},
    }
    equal_and_opposite = {
        "a": {"expected": 10, "extracted": 12, "unknown": 0},
        "b": {"expected": 10, "extracted": 8, "unknown": 0},
    }
    status_matched = _extraction_status(exactly_matched)
    status_short = _extraction_status(short_of_expected)
    status_over = _extraction_status(over_expected)
    status_two = _extraction_status(two_levels_one_short)
    status_equal_and_opposite = _extraction_status(equal_and_opposite)
    ok = (status_matched == "complete" and status_short == "partial"
          and status_over == "partial" and status_two == "partial"
          and status_equal_and_opposite == "partial")
    report("N23", "Negative test: a level whose extracted count falls short "
                  "of (or exceeds) its own known expected denominator, with "
                  "its own unknown count left at 0, does not produce a "
                  "COMPLETE overall extraction status - zero unknown against "
                  "a known denominator is not by itself proof that extracted "
                  "equals expected. Covers the case where one level's "
                  "surplus and another level's shortfall cancel exactly in "
                  "the AGGREGATE totals (equal and opposite), which must "
                  "still read as PARTIAL because the comparison is per "
                  "level, never on totals summed across levels first",
            ok,
            f"extracted==expected, 0 unknown -> {status_matched!r}; "
            f"extracted (7) short of expected (10), 0 unknown -> {status_short!r}; "
            f"extracted (11) over expected (10), 0 unknown -> {status_over!r}; "
            f"one of two levels short -> {status_two!r}; "
            f"equal and opposite across two levels (aggregate extracted "
            f"20 == aggregate expected 20, neither level matches its own "
            f"denominator) -> {status_equal_and_opposite!r}")


def n24_limitations_cover_no_denominator_and_surplus_cases():
    """Independent-review follow-up (GROK-E3.2-F08, narrowly-scoped core
    correction): N23 already proves these two cases read as PARTIAL, not
    COMPLETE; this proves _default_limitations() now actually SAYS why,
    where previously (unknown == 0 for both) it produced no line at all -
    a PARTIAL status with zero explanatory text. no_denominator reuses
    N23's own `short_of_expected`-style shape but with expected unset
    entirely; surplus reuses N23's literal `over_expected` fixture
    (extracted 11 of expected 10, unknown 0), which N23 already confirms
    reads PARTIAL - this test is what confirms it now also reads
    EXPLAINED. An ordinary, exactly-matched level (N23's own
    `exactly_matched`) is included alongside to confirm this extension
    adds no line where none is warranted - COMPLETE stays silent."""
    exactly_matched = {"a": {"expected": 10, "extracted": 10, "unknown": 0}}
    no_denominator = {"a": {"expected": None, "extracted": 9, "unknown": 0,
                             "discovered": 9}}
    surplus = {"a": {"expected": 10, "extracted": 11, "unknown": 0}}
    from adef.core.envelope import compute_coverage
    lims_matched = _default_limitations(compute_coverage(exactly_matched))
    lims_no_denom = _default_limitations(compute_coverage(no_denominator))
    lims_surplus = _default_limitations(compute_coverage(surplus))
    ok = (lims_matched == []
          and len(lims_no_denom) == 1 and "cannot be confirmed" in lims_no_denom[0]
          and len(lims_surplus) == 1 and "surplus" in lims_surplus[0]
          and "9" in lims_no_denom[0] and "11" in lims_surplus[0]
          and "1" in lims_surplus[0])
    report("N24", "Previously silent PARTIAL cases (unknown == 0 in both, "
                  "so the pre-fix code produced no explanatory line at "
                  "all) now each get one: no independent expected count "
                  "available, and a pure count surplus. An exactly-"
                  "matched, COMPLETE level still produces no line - this "
                  "extension explains more PARTIAL cases, it does not "
                  "invent limitations for complete ones", ok,
           f"exactly_matched -> {lims_matched!r}; "
           f"no_denominator (9 extracted, no expected) -> {lims_no_denom!r}; "
           f"surplus (11 extracted of 10 expected) -> {lims_surplus!r}")


def main():
    pre_hashes = {str(p): sha256_file(p) for p in ALL_SOURCE_FILES}

    print("--- running the orchestrator (generic registry dispatch) to "
          "produce out/ for every test below to read ---")
    run_slice.main()
    print()

    t1_parsers_untouched()
    t3_core_manufacturer_free()
    t4_repeatability()
    t5_lossless_round_trip()
    t6_e35_accuracy()
    t7_e35_partial_delivery()
    t8_maxxecu_completeness()
    t9_htt_completeness()
    t10_output_privacy()
    t11_revision_diff()
    t12_consumer_usefulness()
    t13_haltech_nsp_axis_copy()
    t14_haltech_nsp_synthetic_fixture()
    t15_haltech_nsp_scalar_page()
    t16_haltech_nsp_scalar_synthetic_fixture()
    t17_garage_evidence_reconciliation()
    t18_haltech_nsp_cross_model_generalization()
    t19_haltech_nsp_scalar_cross_model_generalization()
    t20_fp_miata_garage_evidence_reconciliation()
    t21_haltech_nsp_listbox_fp_miata()
    t22_haltech_nsp_listbox_synthetic_fixture()
    t23_haltech_definition_synthetic_fixture()
    t24_haltech_definition_maserati_reproduction()
    t25_haltech_definition_fp_miata_reproduction()
    t26_haltech_definition_enableon_resolution_fp_miata()
    t27_haltech_definition_enableon_resolution_maserati()
    t28_haltech_definition_v3_grammar_synthetic_fixture()
    n1_privacy_scan_catches_leaked_token()
    n2_round_trip_catches_corrupted_value()
    n3_completeness_accounting_catches_dropped_count()
    n4_exit_code_reflects_failures()
    n5_completeness_status_honors_unknown_denominators()
    n6_duplicate_scoped_to_adapter_identity()
    n7_extraction_failure_does_not_leak_source_name()
    n8_identity_changes_with_companion_file()
    n9_single_row_table_without_axis1_section()
    n10_single_cell_table_without_either_axis_section()
    n11_scalar_snapshot_rejects_unrecognised_control_type()
    n12_protected_map_entries_refused()
    n13_enable_on_tree_evaluator()
    n14_mismatched_firmware_definition_refused()
    n15_malformed_provider_data_rejected()
    n16_completeness_rejects_truncated_and_unsupported_values()
    n17_axis_enablement_tristate_and_out_of_range_count_rejected()
    n18_unknown_group_operator_and_missing_ternary_cond_undetermined()
    n19_schema_version_and_protection_status_validated()
    n20_direct_run_matches_orchestrated_identity()
    n21_substituted_active_dimensions_not_complete()
    n22_validation_manifest_filename_absent_and_pii_redacted()
    n23_complete_status_requires_extracted_equals_expected()
    n24_limitations_cover_no_denominator_and_surplus_cases()
    t2_originals_untouched(pre_hashes)  # last: hashes every source file again

    print("\n----- summary -----")
    for tid, label, status, _ in RESULTS:
        print(f"{tid}: {status}")
    failed = [tid for tid, _, status, _ in RESULTS if status == "FAIL"]
    skipped = [tid for tid, _, status, _ in RESULTS if status == "SKIPPED"]
    passed_count = len(RESULTS) - len(failed) - len(skipped)
    print(f"\n{passed_count}/{len(RESULTS)} tests passed, {len(skipped)} "
          f"skipped. Failed: {failed or 'none'}")
    sys.exit(_exit_code_for(RESULTS))


if __name__ == "__main__":
    main()
