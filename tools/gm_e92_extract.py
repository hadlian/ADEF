#!/usr/bin/env python3
"""Extract GM E92 calibrations from a full flash .bin into readable files.

    python tools/gm_e92_extract.py FLASH.bin --out FOLDER

Writes report.html, calibrations.csv, tables.csv, axes.csv and extraction.json, plus
trouble-codes.csv and coverage.csv when the supplied files support them.

The table addresses and scaling come from a definitions file made by reverse
engineering one operating system (--definitions). An optional reference file
(--reference) holds tables copied out of HP Tuners VCM Editor for one or
more calibrations, with the corrections they support. Three things are reported
separately: "firmware" is how sure address, type and scaling are, "identifiedBy" is
what the name rests on, "hpTuners" is the result of comparing every value and axis
site of this very file. An axis, value or unit that cannot be compared is never
counted as agreement, except for the settings in APPROVED. A setting with a part that
has no independent check is "confirmed with limitations"; QUALIFIES says which findings
do that. Where the firmware's scale differs from the one HP Tuners shows, the settings
in RESCALED are compared with HP Tuners' scale and the difference is named. "comparison" names every part that was compared, copied from HP Tuners or not
verified, and whether the evidence is direct or inherited from another file with the
same data. Where HP Tuners shows other axis
sites than the firmware uses, the output holds those of the firmware and names the
others. The settings in DISPLAY_AFFINE are single values that HP Tuners displays with the conversion of another quantity:
they are compared through that conversion, and the field displayConversion says so in every output. Both files are private and stay under local/.

VINs are removed from everything written. The output files are replaced together or
not at all. Nothing here writes a calibration or talks to an ECU.
"""
import argparse
import collections
import csv
import hashlib
import html
import itertools
import json
import math
import os
import pathlib
import re
import shutil
import struct
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCAL = ROOT / "local" / "gm-e92"
VERSION = "0.9.1"
GAP, FULL = 0x3FFFF0, 0x400000           # a raw readout leaves out the 16 empty bytes at 0x00FFF0
IDENTITY = (0x010000, 0x040000)          # can hold the identity of the ECU: never read
SEGMENTS = ((2, "System", 0x040000, 0x043000), (3, "Diagnostics", 0x043000, 0x048000), (4, "Fuel system", 0x048000, 0x04A000),
            (5, "Engine operation", 0x04A000, 0x060000), (6, "Engine calibration", 0x060000, 0x0C0000))
TYPES = {"uint8": "B", "int8": "b", "uint16": "H", "int16": "h", "uint32": "I", "int32": "i", "float32": "f"}
HEADERS = {"none": "", "u16_len": "H", "u16_nx_ny": "HH", "u8_nx_ny_shift": "BBB", "stacked_u16_len_per_row": "H"}
# 17 characters of a VIN, but not the digits of a decimal. Capitals are found next to small letters (tune<VIN>.bin) and the other way
# round; there it needs a letter, or the digits inside a hash would count. The last pattern ignores the case.
VIN = [re.compile(r"(?<![%s0-9])(?!(?<=\d\.)(?:\d{17}|\d{16}[eE][+-]?\d))(?=[%s]*\d)(?=\d*[%s])[%s0-9]{17}(?![%s0-9])" % (a, a, a, b, a))
       for a, b in (("A-Z", "A-HJ-NPR-Z"), ("a-z", "a-hj-npr-z"))]
VIN.append(re.compile(r"(?<![A-Z0-9])(?!(?<=\d\.)(?:\d{17}|\d{16}E[+-]?\d))(?=[A-Z]*\d)[A-HJ-NPR-Z0-9]{17}(?![A-Z0-9])", re.IGNORECASE))
UNITS = {"degC": "°C", "deg": "°", "deg BTDC": "° BTDC", "RPM": "rpm", "Nm": "N·m", "EQ Ratio": "EQ ratio",
         "bool": "", "multiplier": "", "enum_bitfield": "", "choice": "", "label": ""}
# unit -> (quantity, factor, offset) to the first unit of that quantity; only units of the same quantity are converted
QUANTITY = {"°C": ("temperature", 1, 0), "°F": ("temperature", 1 / 1.8, -32 / 1.8), "N·m": ("torque", 1, 0), "N·m at the axle": ("torque", 1, 0),
            "lb·ft": ("torque", 1.3558179483, 0), "N·m/s": ("torque rate", 1, 0), "lb·ft/s": ("torque rate", 1.3558179483, 0),
            "g/s": ("mass flow", 1, 0), "lb/h": ("mass flow", 453.59237 / 3600, 0), "mg": ("mass", 1, 0), "mg/cyl": ("mass", 1, 0), "g": ("mass", 1000, 0),
            "km/h": ("speed", 1, 0), "mph": ("speed", 1.609344, 0), "L": ("volume", 1, 0), "gal": ("volume", 3.785411784, 0),
            "rev/km": ("turns per distance", 1, 0), "mi⁻¹": ("turns per distance", 1 / 1.609344, 0), "°": ("angle", 1, 0), "° BTDC": ("angle", 1, 0),
            "°C difference": ("temperature difference", 1, 0), "°F difference": ("temperature difference", 1 / 1.8, 0)}       # a step, not a temperature (D-C4)
# ratios, enumerations and numbers of cylinders, for which HP Tuners shows no unit. Not "threshold", "EQ/step" or "counts" (owner, 2026-12-17)
PLAIN = {"", "AFR", "EQ", "EQ ratio", "MAP/Baro ratio", "cylinders", "enum"}
CONFIRMED, CORRECTED, LIMITED = "confirmed", "confirmed after correction", "confirmed with limitations"
AGREES, DIFFERS, ABSENT = "agrees, not proven", "different from HP Tuners", "firmware only, not found in HP Tuners"
INCOMPLETE, NOT_COMPARED, GAPPED = "comparison incomplete, not confirmed", "not compared with HP Tuners", "not compared: "
SHARED = "confirmed, same data as another setting"
IDENTICAL, IDENTICAL_LIMITED = "identical to confirmed stock data", "identical to stock data confirmed with limitations"
UNPROVEN = "not proven, not compared here"
BY_CODE, BY_CODE_UNREAD = "agrees, identified by firmware code", "identified by firmware code, not compared here"
ELSEWHERE = {"weak": "this data agrees with HP Tuners on another file, but is not proven", "firmware": "this data agrees with HP Tuners on another file, but the values alone do not identify it"}
IDENTITIES = {None: CONFIRMED, "shared": SHARED, "weak": AGREES, "firmware": BY_CODE}
CONFIDENCE = ("high", "medium-high", "medium", "low", "not examined")
# The owner's exceptions of 2026-12-17, and no others: setting -> part that HP Tuners may leave out -> units it may have.
# The reference file cannot add to this list. The driver demand tables: kW instead of N·m since 2026-12-21 (group C3, RF-1).
DEMAND = {"values unit": ("kW", "N·m at the axle"), "x unit": ("km/h", "rpm")}
APPROVED = {"airflow_vve_coeff0_primary": {"z sites": ()}, "knock_percyl_sensitivity_thresh": {"z sites": (), "y sites": (), "x sites": (), "values unit": ("threshold",)},
            "fuel_pe_ramp_out_rate": {"values unit": ("EQ/step",)}, "hpt_14100_iat_sensor_curve": {"x unit": ("counts",)},
            "sensor_iat_thermistor": {"x unit": ("Ohm",)}, "driver_demand_torque_mode_a": DEMAND, "driver_demand_torque_mode_b": DEMAND,
            "driver_demand_torque_mode_c": DEMAND, "driver_demand_torque_mode_d": DEMAND}
# what can be said of one part of a comparison
SAME, OTHER, MISSING, UNSHOWN = "agrees", "differs", "not compared", "not shown by HP Tuners"
COPIED, UNSTATED = "copied from HP Tuners, no independent check", "sites of unstated origin, no independent check"
DISPLAY, UNNAMED = "HP Tuners shows another axis than the firmware uses", "not all sites are named by HP Tuners"
CAPTION, PLAIN_UNIT = "HP Tuners shows a caption where the setting has no axis", "no dimension, and HP Tuners shows no unit"
LOCATED, TOLERANCE = "agrees, but the place was found through HP Tuners and its use by the firmware is not traced", "compared with a tolerance"
UNTRACED = "agrees, read from the file, but the definitions mark its use by the firmware code as untraced"
SCALED = "agrees with HP Tuners' scale, which is not the one the firmware uses"
DISPLAY_CONVERSION = "HP Tuners displays it with another quantity's conversion"
# The owner's decisions of 2026-12-18 (D-B1, D-B3, register row B-SC-12580), and no others: these settings are read with the scale of the firmware, and
# HP Tuners shows them on another one. Setting -> (factor, unit): HP Tuners shows the value extracted here, which is already on the firmware's scale,
# times the factor, in that unit; scale_words says this with all four quantities (AG-GB-01).
# The reference file cannot add to this list.
RESCALED = {"hpt_33471_supercharger_knock_max_airmass": (1 / 1024, "g"), "hpt_33482_turbocharger_knock_max_airmass": (1 / 1024, "g"),
            "hpt_17567_minimum_desired_fuel_pressure": (64, "kPa"), "hpt_19532_pedal_progression_neutral_state": (0.25, ""),
            "hpt_12580_multi_pulse_spark_extra_pulses": (2 ** -18, "°")}
# The owner's decision of 2026-12-18 (D-B5), and no other: HP Tuners shows these three rates as 0 kPa; the file holds at most 0.0625 kPa.
OWNER_TOLERANCE = {"hpt_7022_low_flow_pressure_transition_rate": (0.07, "kPa"), "hpt_7023_cold_pressure_transition_rate": (0.07, "kPa"),
                   "hpt_7026_hot_fuel_pressure_transition_rate": (0.07, "kPa")}
# The owner's decision of 2026-12-18 (D-C4), and no other: a single value that HP Tuners displays with the conversion of another quantity.
# Setting -> (unit here, unit HP Tuners shows, factor, offset, what the displayed number is). HP Tuners shows the value extracted here times the factor
# plus the offset. The reference file cannot add to this list, and the definitions of AFFINE_OS must hold every setting in it.
DISPLAY_AFFINE = {"hpt_2437_dod_enable_ect_hyst": ("°C difference", "°F", 1.8, 32.0, "the conversion of an absolute temperature applied to a temperature difference")}
AFFINE_OS = "12678648"
AFFINE_KEYS = {"display_affine", "display_conversion", "displayConversion"}                        # a reference that names one is refused
# What a name identified by the firmware code rests on (R6-GR-04), and how HP Tuners shows an axis it shows differently (AG-R6-27)
EVIDENCE_KINDS = ("instruction read in this project", "cited from an earlier round")
MARKS = ("swapped in HP Tuners", "other sites in HP Tuners")
# The owner's policy of 2026-12-17, with the decision of the same day on axes whose use is marked as untraced. A confirmed setting with a part that QUALIFIES is confirmed with limitations; what only DESCRIBES a part changes
# nothing. Any other finding leaves the setting unconfirmed, so a kind of finding no one has classified can not count as a confirmation.
# DISPLAY_CONVERSION (D-C4) qualifies: it can add a limitation to a confirmation, never take one away.
QUALIFIES, DESCRIBES = (UNSHOWN, COPIED, UNSTATED, LOCATED, UNTRACED, DISPLAY, UNNAMED, SCALED, DISPLAY_CONVERSION), (SAME, TOLERANCE, CAPTION, PLAIN_UNIT)
FIX_KEYS = {"name", "category", "units", "dimensions", "scaling_formula", "cpu_address", "scale", "offset", "data_type", "by_flag", "axes", "xname", "yname",
            "hpt", "hpt_name", "hpt_value", "hpt_unit", "hpt_text", "tolerance", "axis_tolerance", "value_tolerance", "rows", "display", "identity",
            "support", "limit", "correction", "history", "axis_mark"}
AXIS_KEYS = {"name", "units", "kind", "length", "cpu_address", "header_bytes", "data_type", "scale", "offset", "file_offset", "ghidra_axis_verified", "basis",
             "source", "min", "max", "labels", "by_flag"}
SETTING_KEYS = {"id", "name", "category", "cpu_address", "header_format", "data_type", "dimensions", "scaling_formula", "scale", "offset", "units", "axes",
                "evidence", "confidence", "limitations", "defined_in", "header_shift", "row_stride_bytes", "by_flag", "evidence_kind"} | {       # used here; the others are notes
                "data_cpu_address", "byte_order", "verification_tier", "file_offset", "storage_order", "hpt_ids", "hpt_id", "source_round", "data_file_offset",
                "verified_7_binaries", "code_references", "parent_3d_base_cpu", "parent_3d_layer_index", "is_reciprocal", "choices", "derived_display", "legacy_r2_id",
                "dtc_code_table_cpu_address", "dtc_code_table_file_offset", "dtc_slot0_sentinel_cpu_address", "dtc_code_slot0_cpu_address", "dtc_ftb_table_cpu_address"}
SOURCES = (None, "firmware", "HP Tuners", "found by its values", "not stated")
TRACE = {True: "traced in the firmware code", False: "not traced in the firmware code", None: "no trace recorded"}
COVERED = ("id", "name", "category", "kind", "size", "unit", "extractedAs", "identifiedBy", "varies", "tuned")
FILES = ("calibrations.csv", "tables.csv", "axes.csv", "trouble-codes.csv", "coverage.csv", "extraction.json", "report.html")
# where the sites of an axis come from; the definitions file may name another basis
READ, MADE, SHOWN, EVEN, FIXED = "read from the file", "generated by firmware code", "as shown in HP Tuners", "even grid, inferred", "fixed labels"
MODES = ("No Error Reported", "MIL on First Error", "MIL on Second Error", "No MIL Light")


class Refusal(Exception):
    pass


class Flash:
    def __init__(self, data):
        if len(data) not in (GAP, FULL):
            raise Refusal("this is not a full E92 flash file (%d bytes; expected %d or %d)" % (len(data), GAP, FULL))
        self.data, self.sha = data, hashlib.sha256(data).hexdigest()
        self.os = str(self.read(0x0C0105, "I")[0])
        self.segments = []
        for ident, name, start, end in SEGMENTS:
            words = self.read(start, "%dH" % ((end - start) // 2))
            self.segments.append({"segment": str(ident), "name": name, "start": "0x%06X" % start, "end": "0x%06X" % (end - 1),
                                  "partNumber": str(self.read(start + 5, "I")[0]),
                                  "checksum": "valid" if sum(words) & 0xFFFF == 0 else "not valid"})

    def offset(self, address):
        return address - 0x10 if len(self.data) == GAP and address >= 0x10000 else address

    def read(self, address, fmt):
        at, size = self.offset(address), struct.calcsize(">" + fmt)
        if address < 0 or at + size > len(self.data):
            raise Refusal("0x%06X is outside the file" % address)
        if len(self.data) == GAP and address < 0x10000 < address + size + 0x10:
            raise Refusal("0x%06X: the 16 bytes before 0x010000 are not in this file" % address)
        if address < IDENTITY[1] and address + size > IDENTITY[0]:
            raise Refusal("0x%06X lies in the area that can hold the identity of the ECU" % address)
        return struct.unpack(">" + fmt, self.data[at:at + size])


def finite(v, what):
    """NaN and infinity are no data on either side."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise Refusal("%s: %s is not a finite number" % (what, v))
    return v


def finite_item(item):
    """R-12, N-1: every value and every site of every axis of a setting, before anything is compared, so that no other finding can hide a number that is
    none. A label stays a label; only the text of such a number, "nan", is refused, as in axis()."""
    for v in (v for layer in item["values"] for r in layer for v in r):
        finite(v, item["id"])
    for role, a in item["axes"].items():
        for v in a["values"]:
            try:
                v = float(v) if isinstance(v, str) else v
            except ValueError:
                continue
            finite(v, "%s, %s axis" % (item["id"], role))


def known(d, keys, what):
    """A misspelled entry would be passed over without a word."""
    if not isinstance(d, dict) or d.keys() - keys:
        raise Refusal("%s: unknown entries: %s" % (what, ", ".join(sorted(map(str, d.keys() - keys))) if isinstance(d, dict) else "not a group of entries"))


def field(d, key, kinds, what):
    if isinstance(d.get(key), bool) or not isinstance(d.get(key), kinds):
        raise Refusal("%s: %s is missing or of the wrong kind" % (what, key))
    return d[key]


def address(d, what):
    at = field(d, "cpu_address", str, what)
    if not re.fullmatch(r"0x[0-9A-Fa-f]{1,8}", at):
        raise Refusal("%s: %s is not an address" % (what, at))
    return int(at, 16)


def stored_as(d, what):
    if field(d, "data_type", str, what) not in TYPES:
        raise Refusal("%s: %s is not a known type" % (what, d["data_type"]))
    return TYPES[d["data_type"]]


def number(v):
    return "%.7g" % v if isinstance(v, float) else str(v)


def exact(v):
    """A factor written in full, so that it can be checked: 0.0009765625, 6.103515625e-05, 64."""
    return str(int(v)) if float(v).is_integer() else repr(float(v))


def scale_words(scale, offset, unit, factor, hpt_unit):
    """AG-GB-01: how a setting in RESCALED is shown, naming apart the stored numbers in the file, the values extracted here on the firmware's scale,
    HP Tuners' comparison factor and the numbers HP Tuners displays. HP Tuners' factor applies to the extracted values, not to the stored numbers."""
    unit_of = lambda u: ", in " + u if u else ", without a unit"
    stored = "the stored numbers times %s%s" % (exact(scale), " plus %s" % exact(offset) if offset else "")
    shown = ("the stored numbers times %s" % exact(scale * factor)) if not offset else "(%s) times %s" % (stored, exact(factor))
    return ("the values extracted here are %s%s (the firmware's scale); HP Tuners displays the values extracted here times %s (its comparison factor)%s, "
            "which is %s" % (stored, unit_of(unit), exact(factor), unit_of(hpt_unit), shown))


def affine_words(scale, entry):
    """D-C4: what the five quantities of a setting in DISPLAY_AFFINE are: the stored number, the value extracted here (a temperature difference),
    the number HP Tuners displays, and the difference HP Tuners does not show."""
    here, shown, factor, plus, what = entry
    return ("the value extracted here is the stored number times %s, a temperature difference in %s; HP Tuners displays the value extracted here times %s "
            "plus %s, in %s, which is %s; as a difference in %s it would be the value extracted here times %s"
            % (exact(scale), here.replace(" difference", ""), exact(factor), exact(plus), shown, what, shown, exact(factor)))


def number_of(v):
    """A site HP Tuners shows, as a number where it is one."""
    try:
        v = float(v)
    except ValueError:
        return v
    return finite(v, "HP Tuners")


def tidy(v):
    """Drops float noise without losing small values such as coefficients."""
    return round(v, 6) if not v or abs(v) >= 0.01 else float("%.7g" % v)


def trouble_code(word):
    """SAE J2012: two bits for the letter, two for the first digit, then three hexadecimal digits."""
    return "%s%d%03X" % ("PCBU"[word >> 14], word >> 12 & 3, word & 0xFFF)


def by_flag(flash, d):
    """Some names and units depend on a flag stored in the same file."""
    if "by_flag" in d:
        rule, what = d["by_flag"], "%s, by_flag" % d.get("name", "a definition")
        known(rule, {"cpu_address", "when"}, what)
        when, flag = field(rule, "when", dict, what), str(flash.read(address(rule, what), "B")[0])
        if flag not in when:
            raise Refusal("%s: the definition does not know flag value %s" % (what, flag))
        known(when[flag], {"name", "units"}, what)
        d = {**d, **when[flag]}
    return d


def axis(flash, d):
    d = by_flag(flash, d)
    name, kind = field(d, "name", str, "an axis"), field(d, "kind", str, "an axis")
    known(d, AXIS_KEYS, name + " axis")
    if kind not in ("memory", "dtc_code_table_u16", "uniform", "explicit_labels"):
        raise Refusal("%s axis: %s is not a known kind" % (name, kind))
    if d.get("source") not in SOURCES:
        raise Refusal("%s axis: %s is not a known source" % (name, d["source"]))
    read = kind in ("memory", "dtc_code_table_u16")
    if d.get("basis", "") is None or d.get("basis") and read != (d["basis"] == READ):
        raise Refusal("%s axis: %s cannot rest on \"%s\"" % (name, kind, d["basis"]))
    basis = d.get("basis") or (READ if read else SHOWN if d.get("source") == "HP Tuners" else EVEN if kind == "uniform" else FIXED)
    out = {"name": name, "unit": UNITS.get(field(d, "units", str, name + " axis"), d["units"]),                  # labels and inferred grids are not in the firmware
           "source": d.get("source") or ("not stated" if kind == "explicit_labels" or basis == EVEN else "firmware"), "basis": basis}
    if kind == "explicit_labels":
        out["values"] = field(d, "labels", list, name + " axis")
        n = len(d["labels"])
    else:
        n = field(d, "length", int, name + " axis")
    if n < 1:
        raise Refusal("%s axis without sites" % name)
    if kind == "uniform":
        low, high = (finite(field(d, k, (int, float), name + " axis"), name + " axis") for k in ("min", "max"))
        out["values"] = [round(low + i * (high - low) / max(n - 1, 1), 6) for i in range(n)]             # one site: the first
    elif kind == "dtc_code_table_u16":
        out.update(address=d["cpu_address"], values=[trouble_code(w) for w in flash.read(address(d, name + " axis"), "%dH" % n)])
        if len(set(out["values"])) != n:
            raise Refusal("%s axis: a trouble code is there twice" % name)
    elif kind == "memory":
        if type(d.get("header_bytes", 0)) is not int or d.get("header_bytes", 0) not in (0, 2):
            raise Refusal("%s axis: a header of %s bytes" % (name, d["header_bytes"]))
        at, fmt = address(d, name + " axis"), stored_as(d, name + " axis")
        if d.get("header_bytes") and flash.read(at, "H")[0] != n:
            raise Refusal("axis at %s does not have %d sites" % (d["cpu_address"], n))
        raw, scale, offset = flash.read(at + d.get("header_bytes", 0), "%d%s" % (n, fmt)), *(finite(d.get(k, v), name + " axis") for k, v in (("scale", 1), ("offset", 0)))
        out.update(address=d["cpu_address"], scale=scale, offset=offset, values=[tidy(v * scale + offset) for v in raw])
    if kind == "memory":
        if d.get("ghidra_axis_verified") not in (True, False, None) or type(d.get("ghidra_axis_verified")) is int:
            raise Refusal("%s axis: ghidra_axis_verified is neither true nor false" % name)
        out["trace"] = TRACE[d.get("ghidra_axis_verified")]
    for v in out["values"]:
        number_of(v) if isinstance(v, str) else finite(v, name + " axis")                         # the text "nan" is no site either
    return out


def merged(d, fix):
    """The definition with the reference file's corrections put in."""
    d = dict(d, axes=dict(d.get("axes") or {}))
    d.update({k: fix[k] for k in ("name", "category", "units", "dimensions", "scaling_formula", "cpu_address", "scale", "offset", "data_type",
                                     "by_flag") if k in fix})
    for role, new in (fix.get("axes") or {}).items():
        if new:
            d["axes"][role] = new
    for role in "xy":
        if role + "name" in fix:
            d["axes"][role] = dict(d["axes"][role], name=fix[role + "name"])
    return d


def extract(flash, d):
    known(d, SETTING_KEYS, d["id"])
    d = by_flag(flash, d)
    for k in ("name", "category", "units", "scaling_formula", "confidence", "evidence"):
        field(d, k, str, d["id"])
    if d.get("evidence_kind", EVIDENCE_KINDS[0]) not in EVIDENCE_KINDS:
        raise Refusal("%s: %s is not a known kind of evidence" % (d["id"], d["evidence_kind"]))
    dims, at, fmt = field(d, "dimensions", list, d["id"]), address(d, d["id"]), stored_as(d, d["id"])
    scale, plus = finite(field(d, "scale", (int, float), d["id"]), d["id"]), finite(d.get("offset", 0), d["id"])
    if len(dims) > 3 or not all(type(n) is int and n > 0 for n in dims):                          # true is no size
        raise Refusal("%s: size %s" % (d["id"], dims))
    nz, ny, nx = ([1, 1, 1] + dims)[-3:]
    form = d.get("header_format") or "none"
    if form not in HEADERS:
        raise Refusal("%s: %s is not a known header" % (d["id"], form))
    if form != "none" and len(dims) != (1 if form == "u16_len" else 2) or (form == "stacked_u16_len_per_row") != bool(d.get("row_stride_bytes")):
        raise Refusal("%s: header %s does not fit size %s" % (d["id"], form, dims))
    head, row = HEADERS[form], "%d%s" % (nx, fmt)
    if d.get("row_stride_bytes"):                                  # every row has its own length in front of it
        if field(d, "row_stride_bytes", int, d["id"]) < struct.calcsize(">" + head + row):
            raise Refusal("%s: rows of %d bytes overlap" % (d["id"], d["row_stride_bytes"]))
        raw = []
        for y in range(ny):
            n, *values = flash.read(at + y * d["row_stride_bytes"], head + row)
            if n != nx:
                raise Refusal("%s: row %d holds %d values, the definition says %d" % (d["id"], y, n, nx))
            raw += values
        at += struct.calcsize(">" + head)
    elif head:
        got = flash.read(at, head)
        if list(got[:len(dims)]) != dims[::-1]:
            raise Refusal("%s: the file says size %s, the definition %s" % (d["id"], got, dims))
        if form == "u8_nx_ny_shift" and (isinstance(d.get("header_shift"), bool) or got[2] != d.get("header_shift")):       # the firmware shifts every value by it
            raise Refusal("%s: the file says shift %d, the definition %s" % (d["id"], got[2], d.get("header_shift", "none")))
        at += struct.calcsize(">" + head)
    if not d.get("row_stride_bytes"):
        raw = flash.read(at, "%d%s" % (nz * ny * nx, fmt))
    values = [tidy(finite(v * scale + plus, d["id"])) for v in raw]
    axes = {r: axis(flash, a) for r, a in d["axes"].items()}
    size = dict(x=nx, y=ny, z=nz)
    for r, a in axes.items():
        if len(a["values"]) != size.get(r):
            raise Refusal("%s: %s axis with %d sites, size %s" % (d["id"], r, len(a["values"]), dims))
    fold = lambda v: [[list(v[(z * ny + y) * nx:(z * ny + y + 1) * nx]) for y in range(ny)] for z in range(nz)]
    return {"id": d["id"], "name": d["name"], "category": d["category"].replace("_", " "),
            "unit": UNITS.get(d["units"], d["units"]), "address": d["cpu_address"], "dataAddress": "0x%06X" % at,
            "fileOffset": "0x%06X" % flash.offset(at), "definedIn": d.get("defined_in", ""), "storedType": d["data_type"], "scaling": d["scaling_formula"], "scale": scale, "offset": plus,
            "size": " x ".join(map(str, dims)) or "1", "axes": axes,
            "stored": fold(raw), "values": fold(values), "firmware": d["confidence"],
            "firmwareEvidence": d["evidence"], "firmwareLimits": d.get("limitations", ""), "evidenceKind": d.get("evidence_kind", "")}


def as_supplied(flash, d):
    """An early definition before its corrections. It may not fit the file; that is a finding about it, not about this file."""
    try:
        return extract(flash, d)
    except Refusal as e:
        return {"name": d["name"], "refused": str(e)}


def parse(text):
    """One table as VCM Editor copies it: unit, x sites, x unit / y site, values / y unit."""
    if isinstance(text, str):
        rows = [r.split("\t") for r in text.replace("\r\n", "\n").strip("\n").split("\n")]
        unit, top = rows[0][0], rows[0][1:]
        x_unit = top.pop() if len(rows) > 1 and len(top) > len(rows[1]) - 1 else ""
        y_unit = rows.pop()[0] if len(rows) > 1 and len(rows[-1]) == 1 else ""
        text = {"unit": unit, "x": top, "xUnit": x_unit, "yUnit": y_unit, "y": [r[0] for r in rows[1:]],
                "cells": [[number_of(v) if v else None for v in r[1:]] for r in rows[1:]]}      # empty: not shown by HP Tuners
    for v in [v for r in text["cells"] for v in r if v is not None] + [v for v in (*text["x"], *text["y"]) if not isinstance(v, str)]:
        finite(v, "an HP Tuners table")
    return text


def convert(v, unit, target, unstated=()):
    """From one unit into another of the same quantity. "unstated": units an approved exception lets stand where HP Tuners shows none."""
    if unit == target or "" in (unit, target) and {unit, target} <= PLAIN or not unit and target in unstated:
        return v
    (a, factor, plus), (b, divisor, minus) = QUANTITY.get(unit, (unit, 1, 0)), QUANTITY.get(target, (target, 1, 0))
    if a != b:
        raise Refusal("no conversion from %s to %s" % (unit or "no unit", target or "no unit"))
    return (v * factor + plus - minus) / divisor


def same(ours, theirs, unit, mine, slack=0, unstated=()):
    """Our value in our unit ("mine") against one of HP Tuners in its unit. "slack" is in our unit."""
    theirs = number_of(theirs)
    if isinstance(theirs, str):                                      # a label where the firmware has a number
        return False
    theirs = convert(theirs, unit, mine, unstated)
    return abs(ours - theirs) <= max(2e-6 * abs(theirs), 2e-5 if {unit, mine} == {"°F", "°C"} or abs(theirs) >= 0.01 else 0, slack and slack + 1e-9)


def allowed(rule, unit, what):
    """The tolerance for one axis or for the values. It counts only for the unit it is given in."""
    if not rule:
        return 0
    if not isinstance(rule, dict) or rule.keys() != {"tolerance", "unit"} or rule["unit"] != unit or finite(rule["tolerance"], what) < 0:
        raise Refusal("%s: the tolerance is not one for %s" % (what, unit or "no unit"))
    return rule["tolerance"]


def is_shown(sites):
    return any(str(s) for s in sites)


def as_row(table, ours):
    """HP Tuners shows some curves as one column; here every curve is one row."""
    cells = table["cells"]
    if len(ours) == 1 and len(cells) == len(ours[0]) and all(len(r) == 1 for r in cells) and not (len(cells) == 1 and is_shown(table["x"])):
        return dict(table, cells=[[r[0] for r in cells]], x=table["y"], xUnit=table["yUnit"], y=table["x"], yUnit=table["xUnit"])
    return table


def as_shown(item, fix):
    """The item laid out as in HP Tuners, where that is not how the firmware reads it. The stored order of the values is the same."""
    show = fix.get("display")
    if not show:
        return item
    values = item["values"]
    if "size" in show:
        (ny, nx), flat = show["size"], [[v for r in layer for v in r] for layer in values]
        if type(ny) is not int or type(nx) is not int or ny < 1 or nx < 1 or any(len(f) != ny * nx for f in flat):
            raise Refusal("%s: HP Tuners size %s x %s does not hold the %d values" % (item["id"], ny, nx, len(flat[0])))
        values = [[f[n:n + nx] for n in range(0, len(f), nx)] for f in flat]
    if show["axes"].keys() - item["axes"].keys():
        raise Refusal("%s: HP Tuners axes for roles the item does not have" % item["id"])
    return dict(item, values=values, axes={**item["axes"], **show["axes"]})


def shape(rows):
    wide = sorted({len(r) for r in rows})
    return "%d x %s" % (len(rows), " or ".join(map(str, wide)))


def note(parts, part, result, detail=""):
    """One line about one part of the comparison. "agrees" gives way to anything else that is said of the same part, but for a tolerance."""
    if parts is None:
        return
    new = {"part": part, "result": result, "detail": detail}
    if result not in (SAME, TOLERANCE):
        parts[:] = [p for p in parts if (p["part"], p["result"]) != (part, SAME)]
    if new not in parts and not (result == SAME and any(p["part"] == part and p["result"] != TOLERANCE for p in parts)):
        parts.append(new)


def note_unit(parts, part, theirs, mine, unstated=()):
    if not theirs and mine in unstated:
        note(parts, part, UNSHOWN, "here in " + mine)
    elif not (theirs or mine):
        note(parts, part, SAME, "no unit on either side")
    elif not theirs:
        note(parts, part, PLAIN_UNIT, "here " + mine)
    else:
        note(parts, part, SAME, "" if theirs == mine else "HP Tuners shows %s, here %s" % (theirs, mine or "no unit"))


def note_agreement(parts, part, close, unit):
    note(parts, part, SAME)
    if close:
        note(parts, part, TOLERANCE, " ".join(filter(None, [number(close), unit])))


def compare(item, table, z=0, slack=None, value_slack=None, parts=None):
    """What differs between one extracted layer and one HP Tuners table, and what could not be compared. "parts" collects what is said of each part."""
    finite_item(item)                                                  # before the size and every other finding (N-1)
    ours, axes, found, slack = item["values"][z], item["axes"], [], slack or {}
    may, table = APPROVED.get(item["id"], {}), as_row(table, ours)
    cells = table["cells"]

    def problem(part, text, gap=False):
        found.append(GAPPED + text if gap else text)
        note(parts, part, MISSING if gap else OTHER, text)

    if [len(r) for r in ours] != [len(r) for r in cells]:
        problem("values", "size %s, HP Tuners %s" % (shape(ours), shape(cells)))
        return found
    total, shown, close = len(ours) * len(ours[0]), sum(b is not None for r in cells for b in r), allowed(value_slack, item["unit"], item["id"])
    rescaled = RESCALED.get(item["id"])
    try:
        if rescaled and table["unit"] != rescaled[1]:
            raise Refusal("HP Tuners shows %s, its scale is known in %s" % (table["unit"] or "no unit", rescaled[1] or "no unit"))
        if rescaled:                                                   # HP Tuners' numbers in HP Tuners' unit, on both sides
            bad = sum(b is not None and not same(a * rescaled[0], b, rescaled[1], rescaled[1]) for r, s in zip(ours, cells) for a, b in zip(r, s))
        else:
            bad = sum(b is not None and not same(a, b, table["unit"], item["unit"], close, may.get("values unit", ())) for r, s in zip(ours, cells) for a, b in zip(r, s))
        if bad:
            problem("values", "%d of %d values differ" % (bad, total))
        if rescaled:
            note(parts, "values", SCALED, scale_words(item["scale"], item["offset"], item["unit"], *rescaled))
        else:
            note_unit(parts, "values unit", table["unit"], item["unit"], may.get("values unit", ()))
    except Refusal as e:
        problem("values", "values, %s" % e, True)
    if shown < total:
        problem("values", "%d of %d values HP Tuners does not show" % (total - shown, total), True)
    note_agreement(parts, "values", close, item["unit"])
    for role, n, sites, unit in (("x", len(ours[0]), table["x"], table["xUnit"]), ("y", len(ours), table["y"], table["yUnit"])):
        part = role + " sites"
        if role not in axes:
            if n > 1:
                problem(part, "%s axis, not known here" % role, True)
            elif unit or any(not isinstance(number_of(s), str) for s in sites):
                problem(part, "%s axis, HP Tuners shows %s and the setting has none" % (role, " ".join([*map(str, sites), unit]).strip()), True)
            elif texts := [str(s).strip() for s in sites if str(s).strip()]:
                if len(sites) > 1:                                       # a caption is one text; more are sites of an axis that is not known here
                    problem(part, "%s axis, HP Tuners shows %d sites and the setting has one" % (role, len(sites)), True)
                else:
                    note(parts, part, CAPTION, texts[0])
            continue
        mine = axes[role]["values"]
        close = allowed(slack.get(role), axes[role]["unit"], "%s, %s axis" % (item["id"], role))
        try:
            if not is_shown(sites) and (n == 1 or sites):
                problem(part, "%s axis, not shown by HP Tuners" % role, True)
                continue
            unnamed = [b == "??" and isinstance(a, str) for a, b in zip(mine, sites)]
            if len(mine) != len(sites) or not all(skip or (a == (b if isinstance(b, str) else number(b)) if isinstance(a, str) else
                                                           same(a, b, unit, axes[role]["unit"], close, may.get(role + " unit", ())))
                                                  for a, b, skip in zip(mine, sites, unnamed)):
                problem(part, "%s axis differs" % role)
            if any(skip and a != "??" and not a.startswith("unnamed slot") for a, skip in zip(mine, unnamed)):
                problem(part, "%s axis, a site named here and not by HP Tuners" % role, True)
            elif any(unnamed):
                note(parts, part, UNNAMED, "%d of %d" % (sum(unnamed), len(mine)))
            note_agreement(parts, part, close, axes[role]["unit"])
            if not isinstance(mine[0], str) or unit or axes[role]["unit"]:
                note_unit(parts, role + " unit", unit, axes[role]["unit"], may.get(role + " unit", ()))
        except Refusal as e:
            problem(part, "%s axis, %s" % (role, e), True)
    if len(item["values"]) > 1 or "z" in axes:                                   # HP Tuners shows one table per layer and no axis for them
        if "z" in axes and "z sites" in may:
            note(parts, "z sites", UNSHOWN, " ".join(filter(None, ["%d sites, %s" % (len(axes["z"]["values"]), axes["z"]["name"]), axes["z"]["unit"]])))
        else:
            problem("z sites", "z axis", True)
    return found


def verdict(problems, good):
    """Agreement needs every value and axis compared; a gap alone is not a difference either."""
    return good if not problems else INCOMPLETE if all(p.startswith(GAPPED) for p in problems) else DIFFERS


def sha(thing):
    return hashlib.sha256(json.dumps(thing, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def digest(item, system):
    """Binds the stored data to how it is read: name, address, type, scale, unit, size and every axis with its role, origin and sites."""
    return sha([system, *(item[k] for k in ("id", "name", "address", "storedType", "scaling", "scale", "offset", "unit", "size", "stored")),
                {r: {k: a.get(k) for k in ("name", "unit", "source", "basis", "address", "scale", "offset", "values")} for r, a in item["axes"].items()}])


def rules(captured, fix):
    """Binds what HP Tuners showed to how it is compared."""
    return sha([captured, {k: fix.get(k) for k in ("hpt", "hpt_value", "hpt_unit", "tolerance", "axis_tolerance", "value_tolerance", "rows", "display", "identity")}])


def support(item, fix, seen, file, system):
    """The record by which another file with the same data can inherit a confirmation. Written by whoever makes the reference file."""
    return {"data": digest(item, system), "evidence": rules(capture(item, fix, seen), fix), "file": file, "calibration": seen["calibration"]}


def chosen(table, fix):
    """The rows of an HP Tuners table that this item holds; by default all of them."""
    if "rows" not in fix:
        return table
    rows = [n for n in fix["rows"] if n < len(table["cells"])]                                # a missing row shows up as another size
    return dict(table, y=[table["y"][n] for n in rows], cells=[table["cells"][n] for n in rows])


def hpt_ids(fix):
    return fix["hpt"] if isinstance(fix.get("hpt"), list) else [fix["hpt"]] if fix.get("hpt") else []


def capture(item, fix, seen):
    """What HP Tuners showed for this setting in one file, or None. A table without a single value is no evidence."""
    if "hpt_value" in fix:
        return seen["values"].get(item["id"])
    if "codes" in item:
        return seen.get("codes") or None
    ids = hpt_ids(fix)
    tables = [parse(seen["tables"][i]["text"]) for i in ids if i in seen["tables"]]
    used = [chosen(t, fix) for t in tables]
    if not ids or len(tables) != len(ids) or not all(any(v is not None for r in t["cells"] for v in r) for t in used):
        return None
    return used


def axis_origin(item, fix, parts):
    """Only sites the firmware itself gives, at a place known from it, are an independent check. Everything else is named, and so is an axis
    HP Tuners shows in place of that of the firmware. Where the sites come from (source) and whether their use by the code was traced (trace) are
    two things: sites read from the file whose use the definitions mark as not traced are named too."""
    for r, a in item["axes"].items():
        if all(p["part"] != r + " sites" or p["result"] == UNSHOWN for p in parts):
            continue
        if r in fix.get("display", {}).get("axes", {}):
            note(parts, r + " sites", DISPLAY, a["hpTunersAxis"])
        elif a["source"] == "firmware" and a["basis"] in (READ, MADE, FIXED):               # not a grid that is only inferred
            if a.get("trace") == TRACE[False]:
                note(parts, r + " sites", UNTRACED, "%s, %s" % (a["source"], a["address"]))
            continue
        elif a["source"] in ("HP Tuners", "found by its values") and a["basis"] == READ:
            note(parts, r + " sites", LOCATED, "%s, %s" % (a["source"], a["address"]))
            continue
        else:
            note(parts, r + " sites", COPIED if a["source"] in ("HP Tuners", "found by its values") else UNSTATED, a["basis"] + (", with its unit" if a["unit"] else ""))
        parts[:] = [p for p in parts if p["part"] != r + " unit" or p["result"] != SAME]         # the unit came with the sites


def settle(item, fix, captured):
    """The comparison of one setting with what HP Tuners showed: result, text and what is said of each part."""
    finite_item(item)                                                  # here too: compare() sees neither single values nor the axes HP Tuners shows others for
    parts, n, conversion = [], sum(len(r) for layer in item["values"] for r in layer), ""
    good = IDENTITIES[fix.get("identity")]
    good = CORRECTED if good == CONFIRMED and fix.get("correction") else good
    if "hpt_value" in fix:
        shown, unit, close = finite(captured, item["id"]), fix.get("hpt_unit", ""), finite(fix["tolerance"], item["id"])
        extracted = item["values"][0][0][0]
        text, problems = "HP Tuners shows %s%s" % (fix.get("hpt_text", {}).get(str(shown)) or number(shown), " " + unit if unit else ""), []
        affine = DISPLAY_AFFINE.get(item["id"])
        try:
            if affine and (item["unit"], unit) == affine[:2]:                # D-C4: only the listed setting, in the listed units on both sides
                expected = extracted * affine[2] + affine[3]
                problems = [] if abs(expected - shown) <= close else ["the value differs"]
                if problems:
                    note(parts, "values", OTHER)
                else:
                    note_agreement(parts, "values", close if abs(expected - shown) > max(2e-6 * abs(shown), 2e-5) else 0, unit)
                conversion = affine_words(item["scale"], affine)
                note(parts, "values unit", DISPLAY_CONVERSION, conversion)  # in place of "HP Tuners shows °F, here °C difference"
            else:
                may = APPROVED.get(item["id"], {}).get("values unit", ())
                problems = [] if abs(extracted - shown if not unit and item["unit"] in may else convert(extracted, item["unit"], unit) - shown) <= close else ["the value differs"]
                if problems:
                    note(parts, "values", OTHER)
                else:                                                        # the tolerance is named only where it was needed
                    note_agreement(parts, "values", close if not same(extracted, shown, unit, item["unit"], 0, may) else 0, unit)
                note_unit(parts, "values unit", unit, item["unit"], may)
        except Refusal as e:
            problems = [GAPPED + str(e)]
        if item["size"] != "1" or item["axes"]:
            problems.append(GAPPED + "one value for a table or an axis")
        text += "".join("; " + p for p in problems if p.startswith(GAPPED))
        for p in problems:
            if p.startswith(GAPPED):
                note(parts, "values", MISSING, p[len(GAPPED):])
    elif "codes" in item:
        ours = {c["code"]: [c["serviceEngineSoon"], c["mode"]] for c in item["codes"]}
        bad = sum(ours.get(k) != v for k, v in captured.items()) + len(ours.keys() - captured.keys())
        problems = ["%d of %d codes differ" % (bad, len(ours))] if bad else []
        text = "".join(problems) or "all %d codes, error modes and lamp settings agree" % n
        for part in ("values", "x sites"):
            note(parts, part, OTHER if bad else SAME, text)
        axis_origin(item, fix, parts)
    else:
        laid = as_shown(item, fix)
        problems = {p for z, t in enumerate(captured[:len(laid["values"])])
                    for p in compare(laid, t, z, fix.get("axis_tolerance"), fix.get("value_tolerance"), parts)}
        if len(laid["values"]) != len(captured):
            problems.add("%s%d layers, HP Tuners %d tables" % ("" if len(laid["values"]) < len(captured) else GAPPED, len(laid["values"]), len(captured)))
            note(parts, "z sites", OTHER if len(laid["values"]) < len(captured) else MISSING, "%d layers, HP Tuners %d tables" % (len(laid["values"]), len(captured)))
        problems = sorted(problems)
        axis_origin(item, fix, parts)
        agreeing = [r for r in item["axes"] if any(p["part"] == r + " sites" and p["result"] in (SAME, LOCATED, UNTRACED) for p in parts)]
        axes = "" if not agreeing else " and the axes" if len(agreeing) == len(item["axes"]) else " and the %s axis" % " and ".join(sorted(agreeing))
        text = "; ".join(problems) or ("all %d values%s agree" % (n, axes) if n > 1 else "the value agrees")
    result = verdict(problems, good)
    sure = result in (CONFIRMED, CORRECTED, SHARED)
    limits = [said(p) for p in parts if sure and p["result"] in QUALIFIES and (p["result"] != UNSHOWN or p["part"] in APPROVED.get(item["id"], {}))]
    left = [said(p) for p in parts if p["result"] not in (*DESCRIBES, OTHER) and said(p) not in limits
            and not (p["result"] == DISPLAY_CONVERSION and not sure)]           # compared through the listed conversion, so not unverified
    if sure and left:                                                    # a finding the policy does not know
        result, limits, left = INCOMPLETE, [], limits + left
    more = remarks(parts, limits + left, good if sure and limits else "") if not problems else ""
    return {"result": LIMITED if limits else result, "as": good if sure and result != INCOMPLETE else "", "text": text + more, "more": more, "parts": parts, "limits": limits,
            "open": left, "conversion": conversion}


def remarks(parts, unverified, good):
    """What has to be read together with "all values agree", in a file that was compared and in one that inherits the result."""
    told = ["%s within %s" % (p["part"], p["detail"]) for p in parts if p["result"] == TOLERANCE]
    told += [good] if good in (CORRECTED, SHARED) else []
    told += ["not verified: " + "; ".join(unverified)] if unverified else []
    shown = [said(p) for p in parts if p["result"] in (CAPTION, PLAIN_UNIT) or p["result"] == DISPLAY_CONVERSION and said(p) not in unverified]
    told += ["for information: " + "; ".join(shown)] if shown else []
    return "".join("; " + t for t in told)


def said(p):
    return "%s: %s%s" % (p["part"], p["result"], " (%s)" % p["detail"] if p["detail"] else "")


def against_hpt(item, supplied, fix, ref, seen, system):
    """Compare with what HP Tuners showed for this very file ("seen"); without that, look for a compared file with the same data."""
    finite_item(item)                                                  # also where there is nothing to compare it with
    ids = hpt_ids(fix)
    names = [fix.get("hpt_name") or ref["tables"][i]["name"] for i in ids]
    item.update(hptId=", ".join(ids), hptName="; ".join(names), correction=fix.get("correction", ""), limit=fix.get("limit", ""),
                history=fix.get("history", ""), suppliedResult="", suppliedName=supplied["name"] if supplied else "", hpTunersAxisMark=fix.get("axis_mark", ""))
    for r, a in fix.get("display", {}).get("axes", {}).items():
        if r in item["axes"]:
            item["axes"][r]["hpTunersAxis"] = "%s, %s to %s %s" % (a["name"], a["values"][0], a["values"][-1], a["unit"])
    if not ids:
        item["hpTuners"] = ABSENT
        return
    captured, kind = capture(item, fix, seen), fix.get("identity")
    if captured is not None:
        judged = settle(item, fix, captured)
        item["comparison"].update(evidence="direct", calibration=seen["calibration"])
        if isinstance(captured, list):
            keep_shown_sites(item, fix, captured)
            if supplied and "refused" in supplied:
                item["suppliedResult"] = "does not fit the file: " + supplied["refused"].replace(item["id"] + ": ", "")
            elif supplied:
                close = {r: t for r, t in fix.get("axis_tolerance", {}).items() if r in supplied["axes"] and supplied["axes"][r]["unit"] == t["unit"]}
                found = sorted({p for z, t in enumerate(captured[:len(supplied["values"])]) for p in compare(supplied, t, z, close)})
                item["suppliedResult"] = "; ".join(found) or "agreed"
    elif kind in ("weak", "firmware"):                                 # the values prove it in no file, so not here either
        others = [settle(item, fix, c)["result"] for c in (capture(item, fix, f) for f in ref["files"].values()) if c is not None]
        item["hpTuners"] = UNPROVEN if kind == "weak" else BY_CODE_UNREAD
        item["compared"] = "the reference holds no HP Tuners data for it" if not others else ELSEWHERE[kind] if AGREES in others or BY_CODE in others else \
            "HP Tuners data of other files holds it, but not this data"
        return
    else:
        records, judged = ref.get("digests", {}).get(item["id"], []), None
        for r in records:                                              # a record only says where to look; the comparison is made again
            other = ref["files"].get(r["file"])
            if other and r["calibration"] == other["calibration"] and r["data"] == digest(item, system):
                there = capture(item, fix, other)
                again = settle(item, fix, there) if there is not None and r["evidence"] == rules(there, fix) else None
                if again and again["result"] in (CONFIRMED, CORRECTED, SHARED, LIMITED):
                    judged = dict(again, result=IDENTICAL_LIMITED if again["result"] == LIMITED else IDENTICAL,
                                  text="stored data is identical to the %s, where it was compared" % r["calibration"] + again["more"])
                    item["comparison"].update(evidence="inherited", calibration=r["calibration"])
                    break
        if not judged:
            item["hpTuners"] = NOT_COMPARED
            item["compared"] = "no compared file holds this data, read in this way and with its evidence unchanged" if records else "the reference holds no HP Tuners data for it"
            return
    item.update(hpTuners=judged["result"], compared=judged["text"], limitations=judged["limits"], notVerified=judged["open"], displayConversion=judged["conversion"])
    item["comparison"].update(parts=judged["parts"], confirmedAs=judged["as"])
    for r, a in item["axes"].items():
        a["verification"] = "; ".join("within " + p["detail"] if p["result"] == TOLERANCE else p["result"] for p in judged["parts"] if p["part"] == r + " sites") or NOT_COMPARED


def keep_shown_sites(item, fix, tables):
    """Keeps the sites HP Tuners shows wherever they are not exactly those of the firmware."""
    first = as_row(tables[0], as_shown(item, fix)["values"][0])
    for r, a in item["axes"].items():
        sites, unit = first.get(r) or [], first.get(r + "Unit", "")
        if not sites or isinstance(a["values"][0], str) or "rows" in fix:
            continue
        try:
            equal = len(sites) == len(a["values"]) and all(same(v, t, unit, a["unit"], 0, APPROVED.get(item["id"], {}).get(r + " unit", ())) for v, t in zip(a["values"], sites))
        except Refusal:                                              # another quantity, as "hpTunersAxis" says
            equal = False
        if not equal and not any(isinstance(t, str) for t in map(number_of, sites)):
            _, factor, plus = QUANTITY.get(unit, (unit, 1, 0))
            a["hpTunersSites"] = [round(tidy(number_of(t) * factor + plus), 9) + 0.0 for t in sites]


def check_inputs(defs, ref):
    """What would otherwise give a wrong result without a word."""
    every = defs["parameters"] + (ref["extra"] if ref else [])
    for d in every:
        field(d, "id", str, "a definition")
        if d.get("confidence") not in CONFIDENCE:
            raise Refusal("%s: %s is not a known confidence" % (d["id"], d.get("confidence")))
    twice = [k for k, n in collections.Counter(d["id"] for d in every).items() if n > 1]
    if twice:
        raise Refusal("defined twice: " + ", ".join(twice))
    if ref and str(ref.get("target_os", defs["target_os"])) != str(defs["target_os"]):
        raise Refusal("the reference is for operating system %s, the definitions are for %s" % (ref["target_os"], defs["target_os"]))
    ours = {d["id"]: d for d in every}
    named = AFFINE_KEYS & set(ref or {}) or {k for k, fix in (ref or {}).get("parameters", {}).items() if isinstance(fix, dict) and AFFINE_KEYS & set(fix)}
    if named:
        raise Refusal("the reference names a display conversion (%s); the list is the tool's" % ", ".join(sorted(named)))
    for k, (here, shown, factor, plus, what) in DISPLAY_AFFINE.items():                   # D-C4, R8
        fix = (ref or {}).get("parameters", {}).get(k)
        if k not in ours:
            if str(defs["target_os"]) == AFFINE_OS or fix is not None:
                raise Refusal("%s: a display conversion for a setting that is not defined" % k)
            continue
        d = merged(ours[k], fix or {})
        if not isinstance(d.get("dimensions"), list) or math.prod(d["dimensions"]) != 1 or d.get("axes"):
            raise Refusal("%s: a display conversion is for a single value, not for a table or an axis" % k)
        if d.get("units") != here:
            raise Refusal("%s: a display conversion from %s, the definition says %s" % (k, here, d.get("units")))
        if k in RESCALED or k in OWNER_TOLERANCE:
            raise Refusal("%s: a display conversion and another rule for one setting" % k)
        if ref and (fix is None or "hpt_value" not in fix or fix.get("hpt_unit") != shown):
            raise Refusal("%s: a display conversion into %s needs one value of HP Tuners in %s" % (k, shown, shown))
        if ref and fix.get("identity") != "firmware":
            raise Refusal("%s: a display conversion only for a setting identified by firmware code" % k)
        if ref and k in ref.get("digests", {}):
            raise Refusal("%s: no inheritance record for a setting with a display conversion" % k)
    for c in (ref or {}).get("coverage", []):
        known(c, {*COVERED, "state"}, "the coverage")
    for k, fix in (ref or {}).get("parameters", {}).items():
        known(fix, FIX_KEYS, "%s in the reference" % k)
        known(fix.get("display", {}), {"axes", "size"}, "%s, display" % k)
        known(fix.get("axis_tolerance", {}), set((ours.get(k, {}).get("axes") or {}) | (fix.get("axes") or {})) & {"x", "y"}, "%s, tolerance" % k)
        for rule in (*fix.get("axis_tolerance", {}).values(), *filter(None, [fix.get("value_tolerance")])):
            allowed(rule, rule.get("unit") if isinstance(rule, dict) else "", k)
        if k not in ours:
            raise Refusal("%s: in the reference, but not defined" % k)
        if fix.get("identity") not in IDENTITIES:
            raise Refusal("%s: %s is not a known identity" % (k, fix["identity"]))
        if len(set(hpt_ids(fix))) != len(hpt_ids(fix)):
            raise Refusal("%s: an HP Tuners ID is there twice" % k)
        if "rows" in fix and not all(type(n) is int and n >= 0 for n in field(fix, "rows", list, k)):
            raise Refusal("%s: rows %s" % (k, fix["rows"]))
        if "hpt_value" in fix and finite(fix.get("tolerance"), k) < 0:
            raise Refusal("%s: negative tolerance" % k)
        if k in OWNER_TOLERANCE and ("hpt_value" not in fix or (fix["tolerance"], fix.get("hpt_unit", "")) != OWNER_TOLERANCE[k]):
            raise Refusal("%s: the tolerance is not the one the owner set" % k)
        if k in RESCALED and ("hpt_value" in fix or fix.get("value_tolerance")):
            raise Refusal("%s: a setting HP Tuners shows with another scale is compared as a table, without a tolerance" % k)
        if "axis_mark" in fix and (fix["axis_mark"] not in MARKS or not fix.get("display", {}).get("axes")):
            raise Refusal("%s: %s is no mark of an axis HP Tuners shows differently" % (k, fix["axis_mark"]))


def prepared(flash, fix):
    """The axes HP Tuners shows in place of those the firmware uses, with their sites."""
    if "display" not in fix:
        return fix
    return dict(fix, display=dict(fix["display"], axes={r: axis(flash, {**a, "source": "HP Tuners"}) for r, a in fix["display"]["axes"].items()}))


def run(flash, defs, ref):
    if flash.os != str(defs["target_os"]):
        raise Refusal("this file holds operating system %s; the definitions are for %s" % (flash.os, defs["target_os"]))
    check_inputs(defs, ref)
    items, extra = [], {d["id"] for d in ref["extra"]} if ref else ()
    seen = (ref["files"].get(flash.sha) or {"tables": {}, "values": {}, "calibration": ""}) if ref else {}
    for d in defs["parameters"] + (ref["extra"] if ref else []):
        fix = ref["parameters"].get(d["id"]) or {"hpt": None, "unknown": True} if ref else {}
        item = extract(flash, merged(d, fix))
        fix = prepared(flash, fix)
        if "dtc_code_table_u16" in (a.get("kind") for a in (d.get("axes") or {}).values()):
            about = (ref or {}).get("code_names", {})
            if item["axes"].keys() != {"x"} or [len(r) for layer in item["stored"] for r in layer] != [len(item["axes"]["x"]["values"])]:
                raise Refusal("%s: trouble codes are one row with one axis" % d["id"])
            if any(b > 7 for b in item["stored"][0][0]):
                raise Refusal("%s: a trouble code has bits that are not known" % d["id"])
            item["codes"] = [{"code": c, "description": about.get(c, ""), "mode": MODES[b & 3], "serviceEngineSoon": bool(b >> 2 & 1), "stored": b}
                             for c, b in zip(item["axes"]["x"]["values"], item["stored"][0][0])]
        item.update(identifiedBy=fix.get("support", ""), compared="", limitations=[], notVerified=[],
                    comparison={"evidence": "none", "calibration": "", "confirmedAs": "", "parts": []}, displayConversion="")
        for a in item["axes"].values():
            a["verification"] = NOT_COMPARED
        if ref:
            new = d["id"] in extra or d.get("defined_in") not in (None, "", "Round 1", "Round 2")
            against_hpt(item, None if new else as_supplied(flash, d), fix, ref, seen, flash.os)
            if "unknown" in fix:                                   # not in the reference at all, which says nothing about HP Tuners
                item["hpTuners"] = NOT_COMPARED
            item["firstName"] = ref["round1"].get(d["id"], "")
            item["definedIn"] = item["definedIn"] or ("Round 1" if d["id"] in ref["round1"] else "Round 2")
        else:
            item.update(dict.fromkeys(("hptId", "hptName", "correction", "limit", "history", "suppliedResult", "suppliedName",
                                       "firstName", "hpTunersAxisMark"), ""), hpTuners="not compared")
        if d["id"] in DISPLAY_AFFINE and not item["displayConversion"] and item["comparison"]["evidence"] != "direct":   # also where not compared (R7)
            item["displayConversion"] = "where compared: " + affine_words(item["scale"], DISPLAY_AFFINE[d["id"]])
        flat = [v for p in item["values"] for r in p for v in r]
        item["shown"] = number(flat[0]) if len(flat) == 1 else number(min(flat)) if min(flat) == max(flat) else \
            "%s to %s" % (number(min(flat)), number(max(flat)))
        item["inferredFeatureStatus"] = "on" if any(flat) else "off"     # the report template's "hide" filter
        items.append(item)
    return items


def private(v):
    if isinstance(v, str):
        for pattern in VIN:
            v = pattern.sub("[VIN removed]", v)
        return v
    if isinstance(v, int) and abs(v) >= 10 ** 16:                    # no value of the file is that long
        return private(str(v))
    if isinstance(v, dict):
        return {private(k): private(x) for k, x in v.items()}
    return [private(x) for x in v] if isinstance(v, (list, tuple)) else v


def write_csv(path, head, rows):
    """Text is checked here once more; numbers are written as they are."""
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(private(list(head)))
        w.writerows(private(list(row)) for row in rows)


def cells(items):
    for t in items:
        for z, layer in enumerate(t["values"]):
            for y, x in itertools.product(range(len(layer)), range(len(layer[0]))):
                site = [v for role, n in (("x", x), ("y", y), ("z", z))
                        for v in ((t["axes"][role]["values"][n], t["axes"][role]["unit"]) if role in t["axes"] else ("", ""))]
                yield [t["id"], t["name"], x, y, z, *site, t["stored"][z][y][x], layer[y][x], t["unit"]]


def summary(items, seen_here):
    """Confirmed settings and HP Tuners IDs, with and without limitations. An ID of two settings counts as limited if one of them is."""
    out, sure = {"fileComparedWithHpTuners": seen_here}, [i for i in items if i["hpTuners"] in (CONFIRMED, CORRECTED, SHARED, IDENTICAL, LIMITED, IDENTICAL_LIMITED)]
    for what, count in (("settings", lambda i: [i["id"]]), ("hpTunersIds", lambda i: i["hptId"].split(", "))):
        every, limited = ({k for i in sure if not only or i["hpTuners"] in (LIMITED, IDENTICAL_LIMITED) for k in count(i)} for only in (False, True))
        out[what] = {"unconditional": len(every - limited), "withLimitations": len(limited), "confirmedInAll": len(every)}
    return out


def write_outputs(out, flash, items, defs, ref):
    """Everything is written beside the target, read back and then put in place together. A failure leaves the folder as it was."""
    made, stage, done = [f for f in (out, *out.parents) if not f.exists()], None, False
    try:
        out.mkdir(parents=True, exist_ok=True)
        left = [f.name for f in out.glob(".unfinished-*")]
        new = out / (".unfinished-" + uuid.uuid4().hex[:8])            # not tempfile: its folders, and so the files, are closed to other users
        new.mkdir()
        stage = new
        (stage / "before").mkdir()
        count, warnings = render(stage, flash, items, defs, ref)
        check_written(stage, items)
        put_in_place(stage, out)
        done = True
        return count, warnings + ["an earlier run was stopped while writing and left " + ", ".join(left)] * bool(left)
    finally:
        if stage and (done or not any((stage / "before").glob("*"))):
            shutil.rmtree(stage, ignore_errors=True)
        for f in made:
            if f.is_dir() and not any(f.iterdir()):
                f.rmdir()


def check_written(stage, items):
    """The files as they are on disk hold every setting and every cell."""
    doc = json.loads((stage / "extraction.json").read_text(encoding="utf-8"))
    rows = {}
    csv.field_size_limit(2 ** 31 - 1)
    for path in stage.glob("*.csv"):
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows[path.name] = sum(1 for _ in csv.reader(f)) - 1
    size = sum(len(r) for i in items for layer in i["values"] for r in layer)
    expected = {"calibrations.csv": len(items), "tables.csv": size, "axes.csv": sum(len(i["axes"]) for i in items),
                "trouble-codes.csv": sum(len(i.get("codes", [])) for i in items), "coverage.csv": len(doc["coverage"])}
    page = (stage / "report.html").read_text(encoding="utf-8")
    with open(stage / "calibrations.csv", newline="", encoding="utf-8-sig") as f:
        listed = list(csv.DictReader(f))
    affine = {i["id"] for i in items if i["id"] in DISPLAY_AFFINE}
    if any("displayConversion" not in r for r in listed) or {r["id"] for r in listed if r["displayConversion"]} != affine or \
            {c["id"] for c in doc["calibrations"] if c.get("displayConversion")} != affine:
        raise Refusal("the display conversions written are not those of the settings in DISPLAY_AFFINE")
    if len(doc["calibrations"]) != len(items) or {k: n for k, n in expected.items() if n or k in FILES[:3]} != rows or not page.rstrip().endswith("</html>"):
        raise Refusal("the files written do not hold everything that was extracted")


def put_in_place(stage, out):
    """Swaps the files of this tool in the folder, old ones that this run does not write included. Other files stay. Any failure is undone."""
    if any((out / name).is_dir() for name in FILES):
        raise Refusal("a folder has the name of an output file")
    moved, placed = [], []
    try:
        for name in FILES:
            if (out / name).exists():
                os.replace(out / name, stage / "before" / name)
                moved.append(name)
        for name in FILES:
            if (stage / name).exists():
                os.replace(stage / name, out / name)
                placed.append(name)
    except BaseException:
        try:
            for name in placed:
                os.replace(out / name, stage / name)
            for name in moved:
                os.replace(stage / "before" / name, out / name)
        except OSError:
            raise Refusal("writing failed, and the earlier files could not all be put back; they are in %s" % (stage / "before"))
        raise


def render(out, flash, items, defs, ref):
    items = private(items)
    cols = ["id", "name", "category", "shown", "unit", "size", "address", "dataAddress", "fileOffset", "storedType", "scaling", "firmware",
            "hpTuners", "evidence", "limitations", "notVerified", "identifiedBy", "hptId", "hptName", "compared", "correction", "limit", "definedIn", "firstName", "suppliedName", "suppliedResult", "history", "firmwareEvidence",
            "firmwareLimits", "evidenceKind", "hpTunersAxisMark", "displayConversion"]
    flat = lambda i: {**i, "evidence": " ".join(filter(None, [i["comparison"]["evidence"], i["comparison"]["calibration"]])),
                      **{k: "; ".join(i[k]) for k in ("limitations", "notVerified")}}
    write_csv(out / "calibrations.csv", cols, ([f[c] for c in cols] for f in map(flat, items)))
    write_csv(out / "tables.csv", ["id", "name", "xIndex", "yIndex", "zIndex", "x", "xUnit", "y", "yUnit", "z", "zUnit",
                                   "stored", "value", "unit"], cells(items))
    write_csv(out / "axes.csv", ["id", "name", "axis", "axisName", "unit", "sites", "basis", "source", "trace", "verification", "address", "first", "last", "values",
                                 "hpTunersAxis", "hpTunersSitesWhereDifferent"],
              ([i["id"], i["name"], r, a["name"], a["unit"], len(a["values"]), a["basis"], a["source"], a.get("trace", ""), a["verification"], a.get("address", ""), a["values"][0], a["values"][-1],
                " ".join(map(str, a["values"])), a.get("hpTunersAxis", ""), " ".join(map(str, a.get("hpTunersSites", [])))]
               for i in items for r, a in i["axes"].items()))
    codes = [c for i in items for c in i.get("codes", [])]
    here = {}
    for i in items:
        for h in filter(None, i["hptId"].split(", ")):
            here.setdefault(h, set()).add(i["hpTuners"])
    coverage = [{**{k: c.get(k, "") for k in COVERED}, "extractedAs": c["extractedAs"] or "not extracted", "stateInComparedFiles": c["state"],
                 "resultInThisFile": "; ".join(sorted(here.get(str(c["id"]), ()))) or "not extracted"} for c in (ref or {}).get("coverage", [])]
    if codes:
        write_csv(out / "trouble-codes.csv", list(codes[0]), (c.values() for c in codes))
    if coverage:
        write_csv(out / "coverage.csv", list(coverage[0]), (c.values() for c in coverage))
    bad = [s["name"] for s in flash.segments if s["checksum"] != "valid"]
    warnings = ["checksum not valid: " + ", ".join(bad)] if bad else []
    seen_here = any(i["comparison"]["evidence"] == "direct" for i in items)
    sums = summary(items, seen_here)
    facts = {"sourceSha256": flash.sha, "operatingSystem": flash.os, "ecu": defs["ecm_family"], "toolVersion": VERSION,
             "calibration": ref["files"].get(flash.sha, {}).get("calibration", "") if ref else "",
             "hpTunersSource": ref["source"] if ref else "none", "confirmations": sums}
    doc = {"snapshot": facts, "warnings": warnings, "segments": flash.segments, "calibrations": items, "coverage": coverage}
    (out / "extraction.json").write_text(json.dumps(private(doc), indent=1, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    tables = []
    for i in items:
        if i["size"] == "1" or "codes" in i:
            continue
        axes = {r: {"sites": [number(v) for v in a["values"]], "unit": " ".join(filter(None, [a["name"], a["unit"]])),
                    "channel": a["name"]} for r, a in i["axes"].items()}
        note = ["stored at " + i["address"], "firmware confidence: " + i["firmware"]]
        note += ["HP Tuners %s %s" % (i["hptId"], i["hptName"])] if i["hptId"] else []
        note += ["not verified: " + n for n in i["notVerified"] if n not in i["compared"]]
        note += ["%s axis: %s%s" % (r, a["basis"], " (HP Tuners shows %s)" % a["hpTunersAxis"].strip() if "hpTunersAxis" in a else "")
                 for r, a in i["axes"].items()]
        note += ["axes " + i["hpTunersAxisMark"]] if i.get("hpTunersAxisMark") else []
        note += [s for s in (i["compared"], i["correction"], i["limit"]) if s]
        tables.append({"name": i["name"], "unit": i["unit"], "axes": axes, "status": i["hpTuners"], "note": " · ".join(note),
                       "cells": [[[number(v) for v in r] for r in p] for p in i["values"]], "setting": i["id"],
                       "shape": ([int(n) for n in i["size"].split(" x ")][::-1] + [1, 1])[:3],
                       "inferredFeatureStatus": i["inferredFeatureStatus"]})
    count = collections.Counter(i["hpTuners"] for i in items)
    brief = [{k: v for k, v in i.items() if k not in ("values", "stored", "axes", "codes", "comparison")} for i in map(flat, items)]
    page = {"snapshot": facts, "calibrations": brief, "tables": tables, "codes": [dict(c, lamp="yes" if c["serviceEngineSoon"] else "no") for c in codes],
            "coverage": coverage, "corrections": [i for i in brief if i["correction"] or i["history"]], "segments": flash.segments}
    page["ui"] = {
        "facts": " · ".join(filter(None, ["GM E92", facts["calibration"], "operating system " + flash.os, "file " + flash.sha[:16],
                                               "calibration checksums valid" if not bad else warnings[0]])),
        "note": ("Firmware confidence says how well address, type and scaling are supported, not what the setting is. \"Identified by\" says what "
                 "the name rests on. " + ("The HP Tuners result is a separate, cell by cell comparison of this file with VCM Editor: " if seen_here else
                                          "This file was not compared with HP Tuners. Results that say \"identical\" rest on another file that holds the same data: ") +
                 ", ".join("%d %s" % (n, k) for k, n in count.most_common()) +
                 ". Of %d confirmed settings, %d have no limitation and %d are confirmed with limitations: a part of them has no independent check. "
                 % tuple(sums["settings"][k] for k in ("confirmedInAll", "unconditional", "withLimitations")) +
                 "The column \"Limitations\" names it. \"Not verified\" does the same for settings that are not confirmed. The firmware evidence for each item is in calibrations.csv.")
                if ref else "Not compared with HP Tuners.",
        "hide": "Hide items that hold only zeros",
        "tabs": {"calibrations": ["Calibrations", ["name", "shown", "unit", "displayConversion", "size", "hpTuners", "limitations", "notVerified", "evidence", "hptId", "hptName", "identifiedBy",
                                                   "firmware", "address",
                                                   "storedType", "scaling", "limit"],
                                  ["Calibration", "Value or range", "Unit", "HP Tuners display", "Size", "HP Tuners result", "Limitations", "Not verified", "Evidence", "HP Tuners ID", "HP Tuners name",
                                   "Identified by", "Firmware confidence", "Address", "Stored as", "Scaling", "What is open"]],
                 "tables": ["Tables"],
                 "codes": ["Trouble codes", ["code", "description", "mode", "lamp"], ["Code", "HP Tuners description", "Error mode", "Service engine soon"]],
                 "coverage": ["HP Tuners coverage", ["id", "name", "category", "size", "unit", "extractedAs", "resultInThisFile", "stateInComparedFiles", "tuned"],
                              ["HP Tuners ID", "HP Tuners name", "Category", "Size", "Unit", "Extracted as", "Result in this file", "State in the compared files", "Changed in tuned files"]],
                 "corrections": ["Corrections", ["name", "definedIn", "firstName", "suppliedName", "correction", "history", "suppliedResult",
                                                 "compared"],
                                 ["Calibration", "First defined in", "Round 1 name", "Round 2 name", "Corrected here",
                                  "Already corrected in Round 2", "Round 2 as supplied against HP Tuners", "Result now"]],
                 "segments": ["File segments", ["segment", "name", "start", "end", "partNumber", "checksum"],
                              ["Segment", "Contents", "Start", "End", "Part number", "Checksum"]]}}
    page["ui"]["tabs"] = {k: v for k, v in page["ui"]["tabs"].items() if page[k]}
    data = json.dumps(private(page), ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    tpl = (ROOT / "tools" / "motec_m1_report.html").read_text(encoding="utf-8")
    title = "GM E92 calibration" + (", " + facts["calibration"] if facts["calibration"] else "")
    (out / "report.html").write_text(tpl.replace("@@TITLE@@", html.escape(private(title))).replace("@@DATA@@", data), encoding="utf-8")
    return count, warnings


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        super().error(private(message))


def load(path):
    """JSON without numbers that are none and without entries that are there twice, both of which Python would accept."""
    def no(text):
        raise Refusal("%s in %s is not a finite number" % (text, pathlib.Path(path).name))

    def once(pairs):
        twice = [k for k, n in collections.Counter(k for k, _ in pairs).items() if n > 1]
        if twice:
            raise Refusal("%s is there twice in %s" % (", ".join(twice), pathlib.Path(path).name))
        return dict(pairs)
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"), object_pairs_hook=once, parse_constant=no,
                      parse_float=lambda t: v if math.isfinite(v := float(t)) else no(t))


def say(text, to=None):
    """Every message goes through the privacy filter, and no letter a console cannot show stops the tool."""
    to = to or sys.stdout
    text = private(str(text))
    print(text.encode(getattr(to, "encoding", None) or "utf-8", "backslashreplace").decode(getattr(to, "encoding", None) or "utf-8"), file=to)


def main(argv=None):
    ap = Arguments(description="Extract GM E92 calibrations into readable files.")
    ap.add_argument("flash")
    ap.add_argument("--out", required=True)
    ap.add_argument("--definitions", default=str(LOCAL / "definitions-r9b.json"))
    ap.add_argument("--reference", default=str(LOCAL / "hpt-reference-r9.json"), help="HP Tuners tables and corrections (optional)")
    a = ap.parse_args(argv)
    try:
        flash = Flash(pathlib.Path(a.flash).read_bytes())
        defs = load(a.definitions)
        ref = load(a.reference) if pathlib.Path(a.reference).is_file() else None
        items = run(flash, defs, ref)
        count, warnings = write_outputs(pathlib.Path(a.out), flash, items, defs, ref)
    except Refusal as e:
        say("Not extracted: %s" % e, sys.stderr)
        return 2
    except OSError as e:
        say("Cannot read or write %s: %s" % (e.filename, e.strerror), sys.stderr)
        return 2
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        say("Not extracted: the definitions or the reference file is not valid JSON (%s)" % type(e).__name__, sys.stderr)
        return 2
    except Exception as e:                                             # the text of an unknown error can hold anything, so only its kind is told
        say("Not extracted: unexpected %s. The definitions or the reference file may be damaged." % type(e).__name__, sys.stderr)
        return 2
    say("%d calibrations from operating system %s" % (len(items), flash.os))
    for k, n in count.most_common():
        say("  %3d %s" % (n, k))
    if ref:
        say("Confirmed: %(unconditional)d without limitation, %(withLimitations)d with limitations"
            % summary(items, False)["settings"])
    for w in warnings:
        say("Warning: " + w)
    say("Report: %s" % (pathlib.Path(a.out) / "report.html"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
