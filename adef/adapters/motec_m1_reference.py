"""Optional manufacturer-reference enrichment for motec-m1-pkg (M1-B).

Enabled only by an explicit ``references`` argument (D-7):
    {"units": <path to units.xml>, "system": <path to .m1sys or hardware.xml>}
No environment variable, installation path or fallback is consulted. Either
key may be omitted. References are read from the caller's paths, recorded by
SHA-256 (and version where the file states one), and never redistributed
(D-8, R-25). This module embeds no manufacturer content: device-type codes,
handles, I/O names and unit factors all come from the supplied files.

Enrichment never alters a mandatory item (R-26). It adds two levels:

  enrichment-io       one item per ASSIGNED mandatory I/O record. A name and
                      pins are emitted only with basis
                      ``hardware_reference_demonstrated``: strict per-slot
                      resolution (slot 0 io_din, 1 io_dout, 2 io_ain,
                      4 io_cfg; handle = device magic << 8 | index; no
                      cross-slot fallback, R-22) AND a matching
                      demonstrated-compatibility record (D-6: board, reference
                      SHA-256 and system version, firmware TuneConfig XML
                      SHA-256 and firmware GUID). Otherwise the basis says why
                      and the value is None.
  enrichment-display  one item per f32 parameter or table whose dictionary
                      declares a display unit. Conversions follow
                      NUMERIC-PRECISION-POLICY.md section 2: k and c composed
                      exactly with fractions.Fraction from the reference's
                      decimal strings; display = float(k) * stored + float(c);
                      -0.0 normalised to +0.0 in display values only;
                      non-finite stored values carried as structured form.

A malformed, oversized or unparseable reference makes that reference
unusable (an enrichment warning with a code); mandatory output is unaffected.

C1-r2: reference files are read by the bounded reader (OD-B3 r3:
``reference_limit_exceeded``, ``reference_changed_during_read``); reference
XML passes the bounded XML entry (OD-X1 r3: ``reference_limit_exceeded`` for
depth, nodes or tag length; ``reference_unparseable`` for malformed XML). The
m1sys ``Tree`` stays local to ``load_system``; only the hardware root is kept.
"""
from __future__ import annotations

import json
import os
from fractions import Fraction

from adef.core.envelope import CanonicalItem
from adef.adapters import motec_m1_container as C

SLOTS = {0: "io_din", 1: "io_dout", 2: "io_ain", 4: "io_cfg"}
_COMPAT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "motec_m1_compatibility.json")


class ReferenceError_(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def load_compatibility(path=_COMPAT_PATH):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _read_limited(path, limit):
    try:
        return C.read_file(path, limit)
    except C.ReadRefusal as e:
        raise ReferenceError_("reference_limit_exceeded" if e.kind == "LIMIT"
                              else "reference_changed_during_read") from None


def _xml(b, xml_depth):
    return C.parse_xml_bounded(b, xml_depth,
                               lambda: ReferenceError_("reference_limit_exceeded"),
                               lambda: ReferenceError_("reference_unparseable"))


# --------------------------------------------------------------- hardware

def load_system(path, limits=C.LIMITS):
    """Returns {sha256, hardwareXmlSha256, systemVersion, root}."""
    limits = C.validate_limits(limits)
    raw = _read_limited(path, limits["m1sys_bytes"])
    out = {"sha256": C.sha256_hex(raw)}
    if raw[:2] == b"Mo":
        try:
            tree = C.Tree(raw, limits, truncated_code="container_malformed")
        except C.M1Refusal:
            raise ReferenceError_("reference_container_invalid") from None
        hw, version = [], []
        # the system package: the x=0x04 container holding x=0x03 file entries;
        # its own x=0x09 property block names the system version
        pkgs = [n for n in tree.walk() if n.x == 0x04 and n.is_container
                and any(c.x == 0x03 and c.is_container for c in n.children)]
        if len(pkgs) != 1:
            raise ReferenceError_("reference_container_invalid")
        for c in pkgs[0].children:
            if c.x == 0x09 and c.is_container:
                for p in c.children or []:
                    if C.property_key(tree, p) == b"name" and not p.children[1].is_container:
                        version.append(tree.leaf_bytes(p.children[1]).rstrip(b"\x00").decode("latin-1"))
            elif c.x == 0x03 and c.is_container:
                name, blob = None, None
                for d in c.children:
                    if d.x == 0x09 and d.is_container:
                        for p in d.children or []:
                            if C.property_key(tree, p) == b"name" and not p.children[1].is_container:
                                name = tree.leaf_bytes(p.children[1]).rstrip(b"\x00")
                    elif d.x == 0x07 and not d.is_container:
                        blob = d
                if name == b"hardware.xml" and blob is not None:
                    hw.append(blob)
        if len(hw) != 1:
            raise ReferenceError_("reference_container_invalid")
        xml = tree.leaf_bytes(hw[0])
        out["systemVersion"] = version[0] if len(version) == 1 else None
        if out["systemVersion"] is None:
            raise ReferenceError_("reference_container_invalid")
    else:
        xml = raw
        out["systemVersion"] = None
    if len(xml) > limits["reference_bytes"]:
        raise ReferenceError_("reference_limit_exceeded")
    root = _xml(xml, limits["xml_depth"])
    if root.tag != "hardware":
        raise ReferenceError_("reference_unparseable")
    out["hardwareXmlSha256"] = C.sha256_hex(xml)
    if out["systemVersion"] is None:
        a = root.attrib
        if a.get("major") is not None:
            out["hardwareVersion"] = ".".join(a.get(k, "") for k in ("major", "minor", "release"))
    out["root"] = root
    return out


def board_tables(root, board):
    """(ecu display, io displays/pins, slot handle tables, conflict flag) or
    None if the board is absent."""
    ecus = [e for e in root.iter("ecu") if e.get("board") == str(board)]
    if len(ecus) != 1:
        return None
    ecu = ecus[0]
    magic = {}
    for dt in root.iter("device_type"):
        m = (dt.get("magic") or "").strip("'")
        if len(m) == 1:
            magic[dt.get("id")] = ord(m)
    disp = {}
    for io in root.iter("io"):
        if io.get("id") and io.get("display"):
            disp.setdefault(io.get("id"), (io.get("display"), []))
    for io in ecu.iter("io"):
        if io.get("id") and io.get("display"):
            pins = ["%s%s" % (p.get("connector"), p.get("position")) for p in io.iter("pin")]
            disp[io.get("id")] = (io.get("display"), pins)
    handles = {k: {} for k in SLOTS.values()}
    conflict = False
    for dev in ecu.iter("device"):
        hi = magic.get(dev.get("device_type"))
        if hi is None:
            continue
        for kind in SLOTS.values():
            for e in dev.iter(kind):
                try:
                    h = (hi << 8) | int(e.get("index"))
                except (TypeError, ValueError):
                    conflict = True
                    continue
                if h in handles[kind] and handles[kind][h] != e.get("io"):
                    conflict = True
                handles[kind].setdefault(h, e.get("io"))
    return ecu.get("display"), disp, handles, conflict


def _compat_match(records, board, sysref, snap):
    for r in records:
        if (r.get("board") == board and r.get("referenceSha256") == sysref["sha256"]
                and r.get("hardwareXmlSha256") == sysref["hardwareXmlSha256"]
                and r.get("systemVersion") == sysref.get("systemVersion")
                and r.get("tuneConfigXmlSha256") == snap["tuneConfigXmlSha256"]
                and r.get("firmwareGuid") == snap["firmwareGuid"]):
            return r
    return None


def enrich_io(items, snap, sysref, records):
    io_items = [i for i in items if i.level == "io-resources" and i.value and i.value.get("assigned")]
    out = []
    board = snap.get("boardType")
    tables = board_tables(sysref["root"], board) if board is not None else None
    rec = _compat_match(records, board, sysref, snap)
    for it in io_items:
        w = it.value["words"]
        basis, value = None, None
        if snap.get("systemVersionReferenced") is None:
            basis = "system_version_unlocatable"
        elif tables is None:
            basis = "board_absent"
        elif tables[3]:
            basis = "reference_conflict"
        elif rec is None:
            basis = "compatibility_not_established"
        elif w[3]:
            basis = "slot3_nonzero_unexplained"
        else:
            _, disp, handles, _ = tables
            ios, ok = set(), True
            for s, kind in SLOTS.items():
                if w[s]:
                    io = handles[kind].get(w[s])
                    if io is None:
                        ok = False
                    else:
                        ios.add(io)
            if not ok or not ios:
                basis = "unresolved_handle"
            elif len(ios) > 1:
                basis = "slots_disagree"
            else:
                io = ios.pop()
                d = disp.get(io)
                if d is None:
                    basis = "unresolved_handle"
                else:
                    basis = "hardware_reference_demonstrated"
                    value = {"io": io, "display": d[0], "pins": d[1]}
        meta = {"itemRef": it.id, "basis": basis, "referenceSha256": sysref["sha256"],
                "hardwareXmlSha256": sysref["hardwareXmlSha256"],
                "systemVersion": sysref.get("systemVersion"),
                "compatibilityRecord": rec.get("id") if rec else None}
        out.append(CanonicalItem(id="enrichment-io:" + it.id, level="enrichment-io", kind="io-name",
                                 provenance="named" if value else "unknown", value=value, meta=meta))
    return out


# ------------------------------------------------------------------ units

def load_units(path, limits=C.LIMITS):
    limits = C.validate_limits(limits)
    raw = _read_limited(path, limits["reference_bytes"])
    root = _xml(raw, limits["xml_depth"])
    if root.tag != "Quantities":
        raise ReferenceError_("reference_unparseable")
    by_symbol = {}
    for q in root.iter("Quantity"):
        qn = q.get("Name")
        for u in q.findall("Unit"):
            si = u.find("SI2Unit")
            sc = si.get("Scalar", "1") if si is not None else "1"
            of = si.get("Offset", "0") if si is not None else "0"
            try:
                rec = {"quantity": qn, "scalar": Fraction(sc), "offset": Fraction(of),
                       "scalarText": sc, "offsetText": of, "symbol": u.get("Symbol")}
            except (ValueError, ZeroDivisionError):
                raise ReferenceError_("reference_unparseable") from None
            if rec["scalar"] == 0:
                raise ReferenceError_("reference_unparseable")
            syms = {u.get("Symbol")} | {a.get("Symbol") for a in u.findall("Alias")}
            for s in syms:
                if s is not None:
                    by_symbol.setdefault(s, []).append(rec)
    return {"sha256": C.sha256_hex(raw), "version": root.get("version"), "bySymbol": by_symbol}


def compose(frm, to):
    """Exact composition (NUMERIC-PRECISION-POLICY section 2)."""
    k = to["scalar"] / frm["scalar"]
    c = to["offset"] - k * frm["offset"]
    return k, c


def resolve_pair(units, stored, display):
    a = units["bySymbol"].get(stored)
    b = units["bySymbol"].get(display)
    if not a or not b:
        return None, "unit_unknown"
    pairs = [(x, y) for x in a for y in b if x["quantity"] == y["quantity"]]
    if not pairs:
        return None, "quantity_mismatch"
    if len(pairs) > 1:
        return None, "unit_ambiguous"
    return pairs[0], None


def convert(v, k, c):
    if isinstance(v, dict):                      # structured non-finite: no number
        return v
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return None
    out = float(k) * v + float(c)
    if out != out or out in (float("inf"), float("-inf")):
        return None                              # overflow: no display value (R-24)
    if out == 0.0:
        out = 0.0                                # -0.0 normalised (display only)
    return out


def _formula(pair, k, c, units):
    return {"k": str(k), "c": str(c), "from": pair[0]["symbol"], "to": pair[1]["symbol"],
            "quantity": pair[0]["quantity"], "unitsSha256": units["sha256"]}


def _status(records, units, stored, display):
    for r in records:
        if r.get("unitsSha256") == units["sha256"]:
            for p in r.get("nativelyObserved", []):
                if p.get("from") == stored and p.get("to") == display:
                    return "natively_observed"
    return "manufacturer_documented"


def enrich_display(items, dic, units, records):
    by_path = {it["path"]: it for it in dic["items"]}
    chan = dic.get("channelDisplay", {})
    out = []
    for i in items:
        if i.level not in ("parameters", "tables"):
            continue
        d = by_path.get(i.id)
        if d is None or not d.get("display", {}).get("DisplayUnit"):
            continue
        disp = d["display"]["DisplayUnit"]
        if i.level == "parameters":
            if d.get("type") != "f32":
                continue
            stored = d.get("unit")
        else:
            if (d["axes"].get("body") or {}).get("type") != "f32":
                continue
            stored = d["axes"]["body"].get("unit")
        meta = {"itemRef": i.id, "storedUnit": stored, "displayUnit": disp,
                "displayDps": d["display"].get("DisplayDPS"), "referenceSha256": units["sha256"]}
        value = None
        pair, err = resolve_pair(units, stored, disp)
        if err or i.value is None:
            meta["status"] = err or "no_stored_value"
        else:
            k, c = compose(*pair)
            meta["formula"] = _formula(pair, k, c, units)
            meta["status"] = _status(records, units, stored, disp)
            if i.level == "parameters":
                value = convert(i.value, k, c)
            else:
                value = {"body": [convert(v, k, c) for v in i.value["body"]], "axes": {}}
                axm = {}
                for role, ax in i.value["axes"].items():
                    da = d["axes"].get(role) or {}
                    ch = chan.get(da.get("input") or "")
                    if ax.get("kind") != "addressed" or da.get("type") != "f32" or not ch:
                        continue
                    adisp = ch[1].get("DisplayUnit")
                    p2, e2 = resolve_pair(units, da.get("unit"), adisp) if adisp else (None, "no_display_unit")
                    if e2:
                        axm[role] = {"status": e2, "storedUnit": da.get("unit"), "displayUnit": adisp}
                        continue
                    k2, c2 = compose(*p2)
                    value["axes"][role] = [convert(v, k2, c2) for v in ax["stored"]]
                    axm[role] = {"storedUnit": da.get("unit"), "displayUnit": adisp,
                                 "formula": _formula(p2, k2, c2, units),
                                 "status": _status(records, units, da.get("unit"), adisp)}
                meta["axes"] = axm
        out.append(CanonicalItem(id="enrichment-display:" + i.id, level="enrichment-display",
                                 kind="display-conversion",
                                 provenance="named" if value is not None else "unknown",
                                 value=value, meta=meta))
    return out


# ------------------------------------------------------------------ entry

def _counts(level, its):
    if not its:
        return {}
    n = len(its)
    ok = sum(1 for i in its if i.value is not None)
    return {level: {"expected": n, "discovered": n, "extracted": ok, "unknown": n - ok}}


def enrich(x, items, references, records=None, limits=C.LIMITS):
    """Returns (items, level_counts, warnings). Never raises for reference
    problems: an unusable reference is reported as a warning. ``limits``
    (WI-04) bounds the reference reads (``reference_bytes``, ``m1sys_bytes``)."""
    limits = C.validate_limits(limits)
    if not isinstance(references, dict) or set(references) - {"units", "system"}:
        raise ValueError("references must be a dict with optional keys 'units' and 'system'")
    records = load_compatibility() if records is None else records
    snap = next(i.meta for i in items if i.id == "snapshot")
    out, counts, warns = [], {}, []
    if references.get("system"):
        try:
            sysref = load_system(references["system"], limits)
            its = enrich_io(items, snap, sysref, records.get("hardware", []))
            out += its
            counts.update(_counts("enrichment-io", its))
            warns.append("reference_system: sha256=%s hardwareXmlSha256=%s systemVersion=%s"
                         % (sysref["sha256"], sysref["hardwareXmlSha256"], sysref.get("systemVersion")))
        except (ReferenceError_, OSError) as e:
            warns.append("reference_system_unusable: %s" % getattr(e, "code", "reference_unreadable"))
    if references.get("units"):
        try:
            units = load_units(references["units"], limits)
            its = enrich_display(items, x["dic"], units, records.get("units", []))
            out += its
            counts.update(_counts("enrichment-display", its))
            warns.append("reference_units: sha256=%s version=%s" % (units["sha256"], units["version"]))
        except (ReferenceError_, OSError) as e:
            warns.append("reference_units_unusable: %s" % getattr(e, "code", "reference_unreadable"))
    return out, counts, warns
