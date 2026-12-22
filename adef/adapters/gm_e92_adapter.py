"""Shim over ADEF's accepted GM E92 extractor (tools/gm_e92_extract.py), unmodified.

The extractor does all the work: reading, scaling, checking, comparing with
HP Tuners and removing VINs. This module runs it, reads back the
extraction.json it wrote and checked, and maps that document to canonical
items. Nothing is calculated, renamed or judged a second time here.

Levels:
  calibrations          one item per setting. `value` is a number, a row, a
                        table (rows of y) or layers of tables, as `size` says;
                        `meta` holds every other field of the extractor's record
                        under the extractor's own names.
  hp-tuners-parameters  one item per parameter HP Tuners shows, including those
                        that are not extracted (provenance "unknown"). This is
                        the only independent denominator there is.
  source-structure      the identity of the calibration and its file segments.

Two things are told apart: what a name rests on, and whether the values of
this very file were checked. Every calibration and every HP Tuners parameter
carries both.

`meta.identityClass`, the identity of the parameter, read from the extractor's
own results, never judged here:
  hp-tuners-confirmed         HP Tuners identity, confirmed (with or without
                              limitations) in this file, in a file with the same
                              data, or, where this file's data was not compared,
                              in a compared file read with the same setting of
                              every flag that chooses its name or unit, whose
                              record in the reference holds valid evidence; those
                              files are in `meta.identityConfirmedIn`
  hp-tuners-by-firmware-code  HP Tuners identity, identified by firmware code
  firmware-only               name established by the firmware; HP Tuners has no
                              such parameter, so nothing there confirms it
  not-proven                  proposed HP Tuners identity that is not proven
  not-established             any other result, such as "not compared"
  not-extracted               HP Tuners parameter without a setting here
Provenance is "named" for the first three, "typed-unknown" for the next two and
"unknown" for the last.

`meta.valueVerification`, what was checked of this file's values, from the
extractor's result `meta.hpTuners` alone:
  compared-confirmed          compared with HP Tuners and confirmed, with the
                              limitations the warnings name
  identical-to-compared-data  the same stored data as a file where it was
  compared-agrees             compared and agrees, but the values do not prove
                              the name
  compared-differs, comparison-incomplete
  not-compared                not compared with HP Tuners
  no-hp-tuners-parameter      HP Tuners has no such parameter
  unknown-result              a result this adapter does not know
  not-extracted               HP Tuners parameter without a setting here
An established identity never makes a value confirmed, and a value that was
not compared never makes an established identity unknown. A parameter that
several settings hold is no better known, nor better checked, than the least of
them. The extractor's result, confidence, `identifiedBy`, evidence and
limitations stay as they are in `meta`.

The definitions and the reference file are private and not in the repository.
They are looked for in local/gm-e92, or in the folder that the environment
variable ADEF_GM_E92_DATA names. Without the definitions nothing can be
extracted. Without the reference nothing is compared, and extraction succeeds
only if no definition depends on it: it also holds corrections, to axes among
others. The accepted definitions-r9b.json does depend on it, so the extractor
refuses that file without the reference, and so does this adapter.
"""
from __future__ import annotations

import collections
import functools
import importlib.util
import json
import os
import pathlib
import sys
import tempfile

from adef.core.envelope import CanonicalItem, build_envelope, sha256_hex
from adef.core.registry import AdapterManifest, register

ADAPTER_ID = "gm-e92-bin"
ADAPTER_VERSION = "0.1.3"
DATA_VARIABLE = "ADEF_GM_E92_DATA"
# The defaults of the accepted extractor 0.9.1; a test keeps the two in step.
DEFINITIONS, REFERENCE = "definitions-r9b.json", "hpt-reference-r9.json"

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_NAMED = ("hp-tuners-confirmed", "hp-tuners-by-firmware-code", "firmware-only")
_IDENTITIES = ("not-established", "not-proven", "firmware-only", "hp-tuners-by-firmware-code", "hp-tuners-confirmed")
_CHECKS = ("unknown-result", "compared-differs", "comparison-incomplete", "not-compared", "no-hp-tuners-parameter", "compared-agrees",
           "identical-to-compared-data", "compared-confirmed")
_KINDS = {1: "curve", 2: "table", 3: "layered-table"}


class Refused(ValueError):
    """`public_message` went through the extractor's privacy filter and names no path."""

    def __init__(self, message):
        super().__init__(message)
        self.public_message = message


@functools.lru_cache(maxsize=None)
def _tool():
    """The extractor, loaded from its own file: `tools` is not a package, and
    Garage, which other shims put on sys.path, has folders of its own."""
    name = "_adef_gm_e92_extract"
    spec = importlib.util.spec_from_file_location(name, _ROOT / "tools" / "gm_e92_extract.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _identity(result, record=None, confirmed_in=()):
    """The class of identity that a result of the extractor stands for. A firmware-only name counts only where the extractor
    itself says that the name rests on the firmware, with a confidence of at least medium. Data that was not compared keeps an
    HP Tuners identity only where compared files confirm it (`_confirmations`)."""
    g = _tool()
    if result in (g.CONFIRMED, g.CORRECTED, g.SHARED, g.LIMITED, g.IDENTICAL, g.IDENTICAL_LIMITED):
        return "hp-tuners-confirmed"
    if result in (g.BY_CODE, g.BY_CODE_UNREAD):
        return "hp-tuners-by-firmware-code"
    if result == g.NOT_COMPARED and confirmed_in and record and record["hptId"]:
        return "hp-tuners-confirmed"
    if result == g.ABSENT and record and record["identifiedBy"] == "firmware only" and record["firmware"] in ("high", "medium-high", "medium"):
        return "firmware-only"
    return "not-proven" if result in (g.AGREES, g.UNPROVEN) else "not-established"


def _value_check(result):
    """What the extractor's result says of this file's values, and nothing of the name."""
    g = _tool()
    return next((check for results, check in (((g.CONFIRMED, g.CORRECTED, g.SHARED, g.LIMITED), "compared-confirmed"),
                                              ((g.IDENTICAL, g.IDENTICAL_LIMITED), "identical-to-compared-data"),
                                              ((g.AGREES, g.BY_CODE), "compared-agrees"), ((g.DIFFERS,), "compared-differs"),
                                              ((g.INCOMPLETE,), "comparison-incomplete"), ((g.ABSENT,), "no-hp-tuners-parameter"),
                                              ((g.NOT_COMPARED, g.UNPROVEN, g.BY_CODE_UNREAD, "not compared"), "not-compared"))
                 if result in results), "unknown-result")


def _evidence_holds(record, r, other, fix):
    """P-2: whether a record's evidence is that of what HP Tuners showed in its file and how it is compared, recomputed with the
    extractor's own capture() and rules() as it does before it inherits a confirmation. The data digest is not asked for: the data
    of this file may differ, and its values are not confirmed by this. A match shows only that the record agrees with the
    reference that holds it, not that the reference itself is genuine."""
    g = _tool()
    try:
        there = g.capture(record, fix, other)
        return there is not None and isinstance(r.get("evidence"), str) and r["evidence"] == g.rules(there, fix)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return False


def _confirmations(record, evidence):
    """The compared files whose confirmation of this setting the reference records, as the extractor checks such a record before
    it inherits one: a file the reference holds, by its own calibration, and evidence that is valid (`_evidence_holds`); and read
    as here: with the same setting of every flag that chooses its name or unit. Returns those calibrations, the flags, whether
    any record was usable at all, and how many records of a held file were refused for their evidence."""
    ref, definitions, flags_here, fix_of = evidence
    if not ref or not record["hptId"]:
        return [], [], False, 0
    rules = [part["by_flag"] for whole in (definitions.get(record["id"], {}), ref["parameters"].get(record["id"], {}))
             for part in (whole, *(whole.get("axes") or {}).values()) if isinstance(part, dict) and "by_flag" in part]
    flags = [flags_here.get(int(rule["cpu_address"], 16)) for rule in rules]
    found, usable, refused, fix = [], False, 0, fix_of(record["id"])
    for r in ref.get("digests", {}).get(record["id"], []):
        other = ref["files"].get(r["file"])
        if not other or other["calibration"] != r["calibration"]:
            continue
        if not _evidence_holds(record, r, other, fix):
            refused += 1
            continue
        usable = True
        if None not in flags and all(flag in other["values"] and float(other["values"][flag]) == value for flag, value in flags) \
                and r["calibration"] not in found:
            found.append(r["calibration"])
    return found, sorted({f[0] for f in flags if f} | {"%s (no setting read)" % rule["cpu_address"] for rule, f in zip(rules, flags) if not f}), \
        usable, refused


def _flags(calibrations):
    """Every single value of this file by its address, for the flags that choose a name or unit."""
    out = {}
    for c in calibrations:
        try:
            if c["size"] == "1":
                out[int(c["address"], 16)] = (c["id"], float(c["values"][0][0][0]))
        except (TypeError, ValueError):
            pass
    return out


def _coverage(c, held):
    """A parameter that several settings hold is no better known, nor better checked, than the least of them. The settings are
    those whose HP Tuners ids name it, as the extractor finds them for `resultInThisFile`."""
    if c["resultInThisFile"] == "not extracted":
        return "not-extracted", "not-extracted"
    settings = held.get(str(c["id"]))
    if not settings:
        return "not-established", "unknown-result"
    return (min((s.meta["identityClass"] for s in settings), key=_IDENTITIES.index),
            min((s.meta["valueVerification"] for s in settings), key=_CHECKS.index))


def detect(path: str) -> bool:
    """By content: the size of a full flash file, and an eight-digit GM part
    number for the operating system and for every calibration segment."""
    p = pathlib.Path(path)
    if p.suffix.lower() != ".bin":
        return False
    g = _tool()
    try:
        if p.stat().st_size not in (g.GAP, g.FULL):
            return False
        flash = g.Flash(p.read_bytes())
    except (OSError, g.Refusal):
        return False
    return all(len(n) == 8 for n in (flash.os, *(s["partNumber"] for s in flash.segments)))


def _document(path):
    """The extractor's own output document, and which files it was made with."""
    g = _tool()
    folder = pathlib.Path(os.environ.get(DATA_VARIABLE) or g.LOCAL)
    definitions, reference = folder / DEFINITIONS, folder / REFERENCE
    if not definitions.is_file():
        raise Refused("the definitions file %s was not found; it is private and not part of the repository. "
                      "Set %s to the folder that holds it" % (DEFINITIONS, DATA_VARIABLE))
    try:
        flash = g.Flash(pathlib.Path(path).read_bytes())
        defs = g.load(definitions)
        ref = g.load(reference) if reference.is_file() else None
        items = g.run(flash, defs, ref)
        with tempfile.TemporaryDirectory(prefix="adef-") as made:
            out = pathlib.Path(made) / "out"
            g.write_outputs(out, flash, items, defs, ref)      # reads its files back and checks them
            doc = json.loads((out / "extraction.json").read_text(encoding="utf-8"))
    except g.Refusal as e:
        raise Refused(g.private(str(e))) from None
    used = lambda p: {"name": p.name, "sha256": sha256_hex(p.read_bytes())}
    return doc, (ref, {d["id"]: d for d in defs["parameters"]}, flash), {"extractor": "tools/gm_e92_extract.py", "extractorVersion": doc["snapshot"]["toolVersion"],
                 "definitions": used(definitions), "reference": used(reference) if ref else None}


def _laid_out(layers, dimensions):
    """The extractor always writes layers of rows; here a single value is a
    number and a curve is one row."""
    return layers if dimensions == 3 else layers[0] if dimensions == 2 else layers[0][0] if dimensions == 1 else layers[0][0][0]


def _calibration(record, index, evidence):
    dimensions = 0 if record["size"] == "1" else len(record["size"].split(" x "))
    kind = "trouble-code-list" if "codes" in record else _KINDS.get(dimensions, "scalar")
    if kind == "curve" and not record["axes"]:
        kind = "array"
    meta = {k: v for k, v in record.items() if k not in ("id", "values", "unit")}
    confirmed_in, flags, usable, refused = _confirmations(record, evidence) if record["hpTuners"] == _tool().NOT_COMPARED else ([], [], False, 0)
    meta.update(stored=_laid_out(record["stored"], dimensions), dimensionOrder=["z", "y", "x"][3 - dimensions:], recordIndex=index,
                identityClass=_identity(record["hpTuners"], record, confirmed_in), valueVerification=_value_check(record["hpTuners"]))
    sure = meta["identityClass"] in _NAMED
    if sure and confirmed_in:
        meta["identityConfirmedIn"] = confirmed_in
        first = ["value not compared with HP Tuners in this file; identity confirmed in " + ", ".join(confirmed_in)]
    elif meta["identityClass"] == "firmware-only":
        first = ["firmware identity, no corresponding HP Tuners parameter; firmware confidence: " + record["firmware"]]
    elif sure:
        first = []
    else:
        first = ["identity not established: " + record["hpTuners"] +
                 ("; no compared file was read with this setting of " + ", ".join(flags) if usable and flags else
                  "; the evidence of %d record(s) of its confirmation in a compared file is missing or does not match" % refused if refused else "")]
    warnings = first + \
        ["limitation: " + v for v in record["limitations"]] + ["not verified: " + v for v in record["notVerified"]]
    return CanonicalItem(id="calibration/" + record["id"], level="calibrations", kind=kind, provenance="named" if sure else "typed-unknown",
                         value=_laid_out(record["values"], dimensions), unit=record["unit"], warnings=tuple(warnings), meta=meta)


def _verification(doc, results, provenance):
    sums = doc["snapshot"]["confirmations"]
    if provenance["reference"] is None:
        scope, note = "none-supplied", "The reference file is absent, so nothing was compared with HP Tuners."
    elif sums["fileComparedWithHpTuners"]:
        scope, note = "compared-with-reference-application", "This very file was compared with what HP Tuners shows for it."
    elif sums["settings"]["confirmedInAll"]:
        scope, note = "inherited-from-compared-files", "This file was not compared with HP Tuners itself. Its confirmed settings hold " \
            "the same data as a file that was."
    else:
        scope, note = "none-supplied", "No data of this file was compared with HP Tuners."
    return {"scope": scope, "note": note + " It covers only the settings whose result says so; see the result of each item.",
            "results": dict(results), "confirmations": sums, "provenance": provenance}


def extract(path: str):
    doc, (ref, definitions, flash), provenance = _document(path)
    calibrations, coverage = doc["calibrations"], doc["coverage"]
    fix_of = lambda k: _tool().prepared(flash, ref["parameters"].get(k, {}))           # the rules as the extractor applies them to this file
    items = [_calibration(r, n, (ref, definitions, _flags(calibrations), fix_of)) for n, r in enumerate(calibrations)]
    levels = {"calibrations": {"expected": None, "extracted": len(items), "unknown": 0}}       # the definitions are ADEF's own: no denominator

    held = {}
    for r, i in zip(calibrations, items):
        for h in filter(None, r["hptId"].split(", ")):
            held.setdefault(h, []).append(i)
    classes = [_coverage(c, held) for c in coverage]
    known = [k for k, _ in classes]
    items += [CanonicalItem(id="hp-tuners-parameter/%s" % c["id"], level="hp-tuners-parameters", kind="coverage-record",
                            provenance="unknown" if k == "not-extracted" else "named" if k in _NAMED else "typed-unknown",
                            meta=dict(c, recordIndex=n, identityClass=k, valueVerification=v)) for n, (c, (k, v)) in enumerate(zip(coverage, classes))]
    if coverage:
        levels["hp-tuners-parameters"] = {"expected": len(coverage), "extracted": len(known) - known.count("not-extracted"),
                                          "unknown": known.count("not-extracted")}

    items.append(CanonicalItem(id="source/identity", level="source-structure", kind="source-identity", provenance="named",
                               value=doc["snapshot"]["operatingSystem"], warnings=tuple(doc["warnings"]), meta=doc["snapshot"]))
    items += [CanonicalItem(id="source/segment/" + s["segment"], level="source-structure", kind="file-segment", provenance="named",
                            value=s["partNumber"], meta=dict(s, recordIndex=n)) for n, s in enumerate(doc["segments"])]
    levels["source-structure"] = {"expected": None, "extracted": 1 + len(doc["segments"]), "unknown": 0}

    results = collections.Counter(r["hpTuners"] for r in calibrations)
    g = _tool()
    plain = {g.CONFIRMED, g.CORRECTED, g.SHARED, g.IDENTICAL}
    warnings = doc["warnings"] + ["calibrations: %d item(s) with the result \"%s\"" % (n, k) for k, n in results.items() if k not in plain]
    return items, levels, warnings, _verification(doc, results, provenance)


def run(path: str) -> dict:
    items, level_counts, warnings, verification = extract(path)
    return build_envelope(ADAPTER_ID, ADAPTER_VERSION, sha256_hex(pathlib.Path(path).read_bytes()), items, level_counts, warnings,
                          verification=verification)


register(AdapterManifest(
    adapter_id=ADAPTER_ID, adapter_version=ADAPTER_VERSION,
    formats=(".bin",), method="native-parser", read_only=True,
    detect=detect, extract=extract))
