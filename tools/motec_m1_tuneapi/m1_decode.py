"""M1-A investigation tool: independent decode of an M1 package's calibration.

NOT a production adapter. Standard library only; reads its inputs, writes one
JSON report. Imports Garage's motec_m1pkg read-only for container unwrapping
and the TuneConfig payload locator.

Structure decoded (evidence: local/motec-m1/work/run-007/FINDINGS.md):
  * Base 0 (calibration) is stored as one or more "chunk sets": sibling
    containers (x=0x0a) each holding a header leaf and a data leaf.
    Header = u32 BE base offset + MD5(data) + 48 zero bytes (68 bytes), or in
    an older schema u32 BE base offset + CRC-32(data) (8 bytes). Chunks are
    contiguous; concatenated they form the Base 0 address space.
  * Values are big-endian. f32 = IEEE754 single; s32/u32/enum = 32-bit;
    s32e7 = s32 scaled 1e-7 (degrees).
  * Tables: body is row-major, X fastest, stride = X MaxSites, then Y MaxSites
    per Z plane. Axes are stored at MaxSites length; the used-site count is
    inferred (strictly increasing prefix) — see "used_sites_basis".
  * Base 1 = runtime channels (ECU RAM) and Base 2 = persistent ECU data
    (adaption): not stored in the package.

Stored values are always reported in device units. No display conversion is
applied here.

Usage: python -I m1_decode.py PACKAGE OUT.json
"""
import hashlib
import json
import math
import os
import struct
import sys
import xml.etree.ElementTree as ET
import zlib

TOOL = "adef-m1-filedecode-probe"
TOOL_VERSION = "0.2.4"
HERE = os.path.dirname(os.path.abspath(__file__))
GARAGE = os.path.normpath(os.path.join(HERE, "..", "..", "vendor", "garage-snapshot", "parsers"))
sys.path.insert(0, GARAGE)
import motec_m1pkg as m  # noqa: E402  (read-only use)


def chunk_sets(buf):
    sets = []

    def walk(off, end, path=()):
        cur = None
        for r in m.records(buf, off, end):
            if not m.is_container(buf, r):
                cur = None
                continue
            kids = list(m.records(buf, r["body"], r["body"] + r["len"]))
            if r["x"] == 0x0A and len(kids) == 2 and kids[0]["len"] in (8, 68) and not m.is_container(buf, kids[1]):
                hl = kids[0]["len"]
                h = buf[kids[0]["body"]:kids[0]["body"] + hl]
                d = buf[kids[1]["body"]:kids[1]["body"] + kids[1]["len"]]
                if cur is None:
                    cur = {"container_off": off, "chunks": [], "path": path}
                    sets.append(cur)
                # Header kind is classified by content, not by length alone:
                #   md5:      68 bytes = offset + MD5(data) + 48 zero bytes (V01, V03-V06)
                #   crc32:     8 bytes = offset + CRC-32(data) (V02 as distributed)
                #   crc32_68: 68 bytes = offset + CRC-32(data) + 60 zero bytes; written
                #             by M1 Tune 1.5 Save As into the V02 B_plain copy (run-012)
                crc_ok = zlib.crc32(d) == struct.unpack(">I", h[4:8])[0]
                if hl == 68 and hashlib.md5(d).digest() == h[4:20]:
                    chk = {"kind": "md5", "hdr": h[4:20].hex(), "ok": True, "pad_zero": h[20:] == bytes(48)}
                elif hl == 68 and crc_ok:
                    chk = {"kind": "crc32_68", "hdr": h[4:8].hex(), "ok": True, "pad_zero": h[8:] == bytes(60)}
                elif hl == 8:
                    chk = {"kind": "crc32", "hdr": h[4:8].hex(), "ok": crc_ok, "pad_zero": True}
                else:          # 68-byte header matching neither check: report, never guess
                    chk = {"kind": "unverified_68", "hdr": h[4:20].hex(), "ok": False,
                           "pad_zero": h[20:] == bytes(48)}
                cur["chunks"].append({"base_off": struct.unpack(">I", h[:4])[0], "check": chk,
                                      "file_off": kids[1]["body"], "len": len(d), "data": d})
                continue
            cur = None
            walk(r["body"], r["body"] + r["len"], path + ((r["x"], r["body"] - 12),))
    walk(0, len(buf))
    out = []
    for s in sets:
        ch = sorted(s["chunks"], key=lambda c: c["base_off"])
        contiguous = all(ch[i]["base_off"] + ch[i]["len"] == ch[i + 1]["base_off"] for i in range(len(ch) - 1))
        img = bytearray(max(c["base_off"] + c["len"] for c in ch))
        for c in ch:
            img[c["base_off"]:c["base_off"] + c["len"]] = c["data"]
        # Copy form, from the x-codes below the copy's x=0x0C container:
        #   A "wrapped": 0C/00/07/41/07/41 (carries a 19-byte name leaf and two
        #     opaque 192-byte leaves); present in every package examined.
        #   B "plain":   0C/00/07/07; present in V02 and V06 as distributed, and created
        #     by M1 Tune 1.5 Save As on single-copy V04 (run-013).
        xs = [x for x, _ in s["path"]]
        tail = xs[xs.index(0x0C):] if 0x0C in xs else xs
        form = ("A_wrapped" if tail[:6] == [0x0C, 0x00, 0x07, 0x41, 0x07, 0x41]
                else "B_plain" if tail[:4] == [0x0C, 0x00, 0x07, 0x07] else "unknown")
        copy_off = next((o for x, o in reversed(s["path"]) if x == 0x0C), None)
        out.append({"container_off": s["container_off"], "copy_container_off": copy_off,
                    "x_path": "/".join("%02X" % x for x in tail), "form": form, "n_chunks": len(ch),
                    "starts_at_zero": ch[0]["base_off"] == 0, "contiguous": contiguous,
                    "check_kinds": sorted({c["check"]["kind"] for c in ch}),
                    "all_checks_ok": all(c["check"]["ok"] for c in ch),
                    "all_pad_zero": all(c["check"]["pad_zero"] for c in ch),
                    "size": len(img), "sha256": hashlib.sha256(img).hexdigest(),
                    "chunks": [{k: v for k, v in c.items() if k != "data"} for c in ch],
                    "image": bytes(img)})
    return out


def parse_dictionary(xml):
    root = ET.fromstring(xml)
    enums = {}
    for e in root.iter("Enum"):
        enums[e.get("ID")] = {"name": e.get("Name"),
                              "items": {int(i.get("Value"), 0): i.get("Name") for i in e.findall("EnumItem")}}
    items = []

    def val_meta(v):
        a = v.find("Address")
        return {"type": v.get("Type"), "unit": v.get("Unit"), "enum_id": v.get("EnumID"),
                "base": int(a.get("Base")) if a is not None else None,
                "offset": int(a.get("Offset"), 16) if a is not None and a.get("Offset") else None}

    def validator(p):
        vd = p.find("Validator") if p is not None else None
        if vd is None:
            return None
        mn, mx = vd.find("Min"), vd.find("Max")
        f = lambda x: float(x.get("Value")) if x is not None and x.get("Enabled") == "1" else None
        return {"min": f(mn), "max": f(mx)}

    def walk(e, path):
        for c in e:
            if not c.tag.startswith("BuiltIn."):
                if c.tag not in ("Properties", "Enum", "Security", "System", "Strings"):
                    walk(c, path)
                continue
            name = c.get("Name")
            p = path + [name] if name else path
            props = c.find("Properties")
            kind = c.tag[len("BuiltIn."):]
            ent = {"kind": kind, "path": ".".join(p),
                   "item_value": props.get("ItemValue") if props is not None else None}
            if props is not None:
                loc = props.find("DefaultLocale")
                if loc is not None:
                    ent["display"] = {k: loc.get(k) for k in ("DisplayUnit", "DisplayDPS", "DisplayFormat") if loc.get(k)}
                if kind in ("Table", "CalibrationTable"):
                    ent["axes"] = {}
                    for role in ("Body", "X", "Y", "Z"):
                        ax = props.find(role)
                        if ax is None:
                            continue
                        v = ax.find("Value")
                        meta = val_meta(v) if v is not None else {}
                        meta.update({"max_sites": int(ax.get("MaxSites")) if ax.get("MaxSites") else None,
                                     "input": ax.get("ItemInput"), "validator": validator(ax)})
                        ent["axes"][role.lower()] = meta
                    items.append(ent)
                else:
                    v = props.find("Value")
                    if v is not None:
                        ent.update(val_meta(v))
                        ent["validator"] = validator(props)
                        if kind == "Constant":
                            ent["default"] = v.get("Default")
                        if kind == "IOResourceConstant":
                            c0 = v.find("Constant")
                            ent["firmware_fixed_resource"] = c0.get("Value") if c0 is not None else None
                            ent["io_methods"] = [x.get("Name") for x in v.findall("IOMethod")]
                        if kind == "IOResourceParameter":
                            ent["io_methods"] = [x.get("Name") for x in v.findall("IOMethod")]
                        items.append(ent)
                    elif kind == "CalibrationSchema":
                        items.append(ent)
            if c.find("Items") is not None:
                walk(c.find("Items"), p)
    walk(root, [])
    return enums, items


def rd(img, off, typ):
    if off is None or off + 4 > len(img):
        return None
    raw = img[off:off + 4]
    if typ == "f32":
        return struct.unpack(">f", raw)[0]
    if typ in ("s32", "s32e7", "enum"):  # enums are signed: -1 is a declared item
        return struct.unpack(">i", raw)[0]
    return struct.unpack(">I", raw)[0]  # u32


# Resource-ID -> M150 pin-name families. OBSERVED, not decoded: fitted to M1
# Tune's own I/O Resources display for V06 (42/42 assignments agree). Hardware-
# specific; unknown IDs are reported raw.
PIN_FAMILIES = [(0x6200, 17, "AV", 1), (0x6211, 8, "AT", 1), (0x6463, 16, "UDIG", 1),
                (0x6228, 8, "INJ_LS", 1), (0x621E, 10, "OUT_HB", 1), (0x6110, 8, "INJ_PH", 1),
                (0x611C, 8, "IGN_LS", 1), (0x6500, 8, "CANBLOCK", 0)]
PIN_SINGLES = {0x6129: "DIFF_KNOCK2", 0x629E: "BRIDGE_1", 0x649F: "RS232"}


# Resource ids are firmware-specific even on the same hardware (e.g. "Low Side
# Ignition 1" is 0x611C in V06 but 0x6430 in V02), so the fitted families are
# applied ONLY to the firmware they were fitted on, identified by TuneConfig XML
# SHA-256. Every other firmware gets the raw resource id and an unverified basis.
PIN_FAMILIES_TUNECONFIG_XML_SHA256 = "077044cc49b73070"  # prefix; V06 GPRP Pro (M150) 01.06.0552


def pin_name(i):
    for base, n, p, first in PIN_FAMILIES:
        if base <= i < base + n:
            return "%s%d" % (p, i - base + first)
    return PIN_SINGLES.get(i)


def package_meta(buf):
    """Package-level properties stored outside Base 0 (strings in the first
    property container): sensor-calibration schema selections, notes, objs.prop
    (axis-enable flags and view orientation), parent reference."""
    out = {"calibrations": {}, "axis_disabled": {}, "props": {}}

    def strings(off, end):
        res = []
        for r in m.records(buf, off, end):
            if m.is_string(r):
                res.append(m.text(buf, r))
            elif m.is_container(buf, r):
                res.extend(strings(r["body"], r["body"] + r["len"]))
        return res

    def walk(off, end, depth):
        for r in m.records(buf, off, end):
            if not m.is_container(buf, r) or depth > 12:
                continue
            kids = list(m.records(buf, r["body"], r["body"] + r["len"]))
            if r["x"] == 0x0A and kids and m.is_string(kids[0]):
                key = m.text(buf, kids[0])
                vals = strings(r["body"], r["body"] + r["len"])[1:]
                if key in ("comment.notes", "pkg.parent.ref", "pkg.state"):
                    out["props"][key] = vals
                elif key == "pkg.calibrations":
                    for i in range(0, len(vals) - 1, 2):
                        out["calibrations"][vals[i]] = vals[i + 1]
                elif key == "_objs.prop" and vals:
                    root = ET.fromstring(vals[0].encode("utf-8"))
                    for t in root.iter("Table"):
                        for a in t.findall("Axis"):
                            for k, v in a.attrib.items():
                                if k.endswith(".Enabled") and v == "0":
                                    out["axis_disabled"].setdefault(t.get("Name"), []).append(k.split(".")[0].lower())
                continue
            walk(r["body"], r["body"] + r["len"], depth + 1)
    walk(0, len(buf), 0)
    return out


def finite(x):
    return isinstance(x, (int, float)) and not (isinstance(x, float) and (math.isnan(x) or math.isinf(x)))


def used_sites(vals):
    """Strictly increasing prefix length (M1 axes must increase)."""
    n = 1 if vals else 0
    while n < len(vals) and finite(vals[n]) and vals[n] > vals[n - 1]:
        n += 1
    return n


def in_range(x, vd):
    if vd is None or not finite(x):
        return None
    if vd["min"] is not None and x < vd["min"] - 1e-6 * max(1, abs(vd["min"])):
        return False
    if vd["max"] is not None and x > vd["max"] + 1e-6 * max(1, abs(vd["max"])):
        return False
    return True


def classify(checks, violations=()):
    """Plausibility only, never an explanation. Values outside the firmware's
    declared Min/Max are reported, split by whether every violating value is 0;
    neither class is assumed to be an unused feature (M1-F08)."""
    if any(v is False for k, v in checks.items() if k.endswith("finite")):
        return "decoded_nonfinite"
    if any(v is False for v in checks.values()):
        if violations and all(x == 0 for x in violations):
            return "decoded_outside_validator_zero_unexplained"
        return "decoded_outside_validator_nonzero"
    return "decoded_plausible"


def out_of_range(vals, vd):
    return [v for v in vals if in_range(v, vd) is False]


def decode(path):
    raw = open(path, "rb").read()
    buf = m.unwrap(raw)
    xml = m.xml_from_payload(m.tune_config(buf))
    enums, items = parse_dictionary(xml)
    sets = chunk_sets(buf)
    meta = package_meta(buf)
    sel = select_working_copy(sets)
    names_ok = hashlib.sha256(xml).hexdigest().startswith(PIN_FAMILIES_TUNECONFIG_XML_SHA256)
    items_by_copy = ([decode_items(s["image"], items, enums, meta, names_ok) for s in sets]
                     or [decode_items(b"", items, enums, meta, names_ok)])
    if sel["definitive"]:
        out_items = items_by_copy[sel["index"]]
    else:
        # Copies differ and no validated rule selects one: values equal in all
        # copies are still definitive; differing items carry every copy's value.
        out_items = []
        for recs in zip(*items_by_copy):
            keyed = [json.dumps({k: v for k, v in r.items()}, sort_keys=True, default=str) for r in recs]
            if len(set(keyed)) == 1:
                out_items.append(recs[0])
            else:
                r = dict(recs[0])
                # every field that differs between copies moves into by_copy
                varying = sorted({k for rr in recs for k in rr
                                  if len({json.dumps(x.get(k), sort_keys=True, default=str) for x in recs}) > 1})
                r["by_copy"] = [dict({k: rr.get(k) for k in varying}, copy_index=i, form=sets[i]["form"])
                                for i, rr in enumerate(recs)]
                r["varying_fields"] = varying
                for k in varying:
                    r.pop(k, None)
                r["status"] = "ambiguous_copies_differ"
                out_items.append(r)
    stats = {}
    for r in out_items:
        d = stats.setdefault(r["kind"], {})
        d["declared"] = d.get("declared", 0) + 1
        d[r["status"]] = d.get(r["status"], 0) + 1
    set_diff = []
    if len(sets) > 1 and len({s["sha256"] for s in sets}) > 1:
        a, b = sets[0]["image"], sets[-1]["image"]
        set_diff = [o for o in range(0, min(len(a), len(b)) - 3, 4) if a[o:o + 4] != b[o:o + 4]]
    tc = m.tune_config(buf)
    return {
        "tool": TOOL, "tool_version": TOOL_VERSION,
        "source": {"corpus_id": corpus_id(hashlib.sha256(raw).hexdigest()),
                   "sha256": hashlib.sha256(raw).hexdigest(), "size": len(raw),
                   "tree_sha256": hashlib.sha256(buf).hexdigest(), "tree_size": len(buf)},
        # Two distinct dictionary hashes (Grok amendment 2): the TuneConfig XML
        # document alone (as in CORPUS-MANIFEST tune_config_sha256), and the
        # complete payload record that contains it.
        "tuneconfig_xml_sha256": hashlib.sha256(xml).hexdigest(), "tuneconfig_xml_size": len(xml),
        "tuneconfig_payload_sha256": hashlib.sha256(tc).hexdigest(), "tuneconfig_payload_size": len(tc),
        "base0_sets": [{k: v for k, v in s.items() if k not in ("image", "path")} for s in sets],
        "base0_sets_identical": len({s["sha256"] for s in sets}) <= 1,
        "working_copy": sel,
        "base0_set_diff_word_offsets": set_diff,
        "package_meta": meta,
        "stats": stats,
        "dictionary_categories": category_counts(out_items, items),
        "enums": {k: {"name": v["name"], "items": {str(a): b for a, b in v["items"].items()}} for k, v in enums.items()},
        "items": out_items,
    }


# Working-copy rule (M1-F01 / Grok amendment 6). Evidence that a save writes the
# B_plain copy and leaves A_wrapped unchanged; the rule is applied as definitive
# only once validated on more than one firmware family.
WORKING_COPY_RULE = "B_plain_is_working"
WORKING_COPY_RULE_EVIDENCE = [
    "run-010: V06 GPRP Pro (M150) 01.06.0552, two copies as distributed, MD5 headers; edits E1-E5 in B_plain only",
    "run-012: V02 Toyota 86 FA20D (M150) 01.06.0013, two copies as distributed, CRC-32 headers; hashed predictions; edits in B_plain only",
    "run-013: V04 Toyota Yaris GR G16E (M142) 01.11.0170, ONE copy as distributed; Save As added B_plain; hashed predictions; edits in B_plain only",
]
# Not set True by the investigation: the rule is observed for M1 Tune 1.5.0.439 saves only and is
# submitted for independent review. Until accepted, differing copies stay "ambiguous_copies_differ".
WORKING_COPY_RULE_VALIDATED = False


def select_working_copy(sets):
    if not sets:
        return {"definitive": False, "index": None, "basis": "no_base0_copy"}
    if len(sets) == 1:
        return {"definitive": True, "index": 0, "basis": "single_copy", "forms": [sets[0]["form"]]}
    forms = [s["form"] for s in sets]
    if len({s["sha256"] for s in sets}) == 1:
        return {"definitive": True, "index": len(sets) - 1, "basis": "copies_identical", "forms": forms}
    plain = [i for i, f in enumerate(forms) if f == "B_plain"]
    cand = plain[0] if len(plain) == 1 else None
    return {"definitive": bool(WORKING_COPY_RULE_VALIDATED and cand is not None),
            "index": cand if WORKING_COPY_RULE_VALIDATED else None,
            "basis": "copies_differ", "rule": WORKING_COPY_RULE, "rule_candidate_index": cand,
            "rule_validated": WORKING_COPY_RULE_VALIDATED, "rule_evidence": WORKING_COPY_RULE_EVIDENCE,
            "forms": forms}


def corpus_id(sha):
    p = os.path.normpath(os.path.join(HERE, "..", "..", "local", "motec-m1", "CORPUS-MANIFEST.json"))
    try:
        for e in json.load(open(p, encoding="utf-8"))["sources"]:
            if sha in (e.get("source_sha256"), e.get("tree_sha256")):
                return e["id"]
    except OSError:
        pass
    return None


def category_counts(out_items, items):
    """Every dictionary entry by kind and status, plus the Channel kinds the
    item list omits, so the totals reconcile to the dictionary (amendment 13)."""
    c = {}
    for r in out_items:
        k = r["kind"]
        if k == "Table":
            k = "Table(Base0)" if not r["status"].startswith("not_in_package_base") else "Table(%s)" % r["status"][15:]
        d = c.setdefault(k, {})
        d[r["status"]] = d.get(r["status"], 0) + 1
    tot = {k: sum(v.values()) for k, v in c.items()}
    return {"by_kind": c, "totals": tot, "dictionary_entries": sum(tot.values()),
            "calibration_bearing_base0": sum(v for k, v in tot.items() if k in ("Parameter", "IOResourceParameter", "Table(Base0)"))
            - c.get("Parameter", {}).get("not_in_package_base2", 0) - c.get("IOResourceParameter", {}).get("not_in_package_base2", 0)}


def decode_items(img, items, enums, meta, names_ok=False):
    out_items = []

    def bump(k, *keys):
        pass

    chan_display = {i["path"]: i.get("display") for i in items if i["kind"] == "Channel" and i.get("display")}
    for it in items:
        k = it["kind"]
        rec = {kk: vv for kk, vv in it.items()}
        if k == "Table":
            # display metadata only (never applied to stored values): the table's
            # output channel carries DefaultLocale (e.g. Ignition.Timing.Main -> dBTDC)
            rec["display_metadata_unapplied"] = chan_display.get(it["path"] + ".Value")
        if k in ("Parameter", "IOResourceParameter"):
            if it["base"] != 0:
                rec["status"] = "not_in_package_base%s" % it["base"]
                bump(k, "declared", rec["status"]); out_items.append(rec); continue
            if k == "IOResourceParameter":
                slots = [rd(img, it["offset"] + 4 * i, "u32") for i in range(5)]
                rec["stored"] = slots
                rec["assigned"] = any(slots)
                # All five words are kept in "stored". The resource id is taken from
                # word 2, else word 1, else word 0 (HEURISTIC: corroborated by the
                # one-to-one id<->name relation in native exports, not by a spec).
                # Words 0, 1 and 4 are often non-zero alongside word 2; their meaning
                # is NOT established and they are not assumed unused.
                rid_word = 2 if slots[2] else 1 if slots[1] else 0 if slots[0] else None
                pin = slots[rid_word] if rid_word is not None else 0
                rec["resource_id"] = pin if rec["assigned"] else None
                rec["resource_id_word"] = rid_word
                rec["unexplained_nonzero_words"] = [i for i in range(5) if slots[i] and i != rid_word]
                nm = pin_name(pin) if rec["assigned"] and names_ok else None
                rec["pin_observed_name"] = nm
                rec["pin_name_basis"] = (None if not rec["assigned"] else
                                         "screen_fitted_same_firmware" if nm else
                                         "unverified_raw_resource_id_only")
                rec["status"] = "decoded_assigned" if rec["assigned"] else "decoded_unassigned"
                bump(k, "declared", rec["status"]); out_items.append(rec); continue
            typ = it["type"]
            v = rd(img, it["offset"], typ)
            rec["stored"] = v
            checks = {}
            if v is None:
                rec["status"] = "unlocated"
            else:
                if typ == "enum":
                    e = enums.get(it["enum_id"])
                    checks["enum_member"] = e is not None and v in e["items"]
                    rec["enum_name"] = e["items"].get(v) if e else None
                elif typ == "f32":
                    checks["finite"] = finite(v)
                elif typ == "s32e7":
                    rec["scaled"] = v * 1e-7
                viol = []
                if typ != "enum" and it.get("validator"):
                    checks["validator"] = in_range(v, it["validator"])
                    viol = out_of_range([v], it["validator"])
                rec["checks"] = checks
                rec["status"] = classify(checks, viol)
            bump(k, "declared", rec["status"])
        elif k == "Table":
            ax = it["axes"]
            body = ax.get("body", {})
            if body.get("base") != 0:
                rec["status"] = "not_in_package_base%s" % body.get("base")
                bump(k, "declared", rec["status"]); out_items.append(rec); continue
            dims, checks, axes_out, tviol = [], {}, {}, []
            tname = (it.get("item_value") or it["path"])
            tname = tname[:-6] if tname.endswith(".Value") else tname
            disabled = meta["axis_disabled"].get(tname, [])
            for role in ("x", "y", "z"):
                a = ax.get(role)
                if not a:
                    continue
                n = a["max_sites"]
                if role in disabled:
                    vals = [rd(img, a["offset"] + 4 * i, a["type"]) for i in range(n)] if a.get("offset") is not None else None
                    axes_out[role] = {"disabled": True, "stored": vals, "used_sites": 1,
                                      "used_sites_basis": "axis_disabled_in_objs_prop", "unit": a.get("unit")}
                    dims.append((role, n, 1))
                    continue
                if a.get("offset") is not None and a.get("base") == 0:
                    vals = [rd(img, a["offset"] + 4 * i, a["type"]) for i in range(n)]
                    u = used_sites(vals)
                    checks[role + "_finite"] = all(finite(v) for v in vals[:u])
                    tail = vals[u:]
                    pad = ("none" if not tail else "nan" if all(not finite(v) for v in tail)
                           else "zero" if all(v == 0 for v in tail)
                           else "repeat_last" if all(v == vals[u - 1] for v in tail) else "other")
                    if a.get("validator"):
                        checks[role + "_validator"] = all(in_range(v, a["validator"]) is not False for v in vals[:u])
                        tviol.extend(out_of_range(vals[:u], a["validator"]))
                    axes_out[role] = {"stored": vals, "used_sites": u, "padding": pad, "used_sites_basis": "strictly_increasing_prefix",
                                      "unit": a["unit"], "type": a["type"]}
                else:
                    e = enums.get(a.get("enum_id"))
                    axes_out[role] = {"fixed": True, "enum": e["name"] if e else None,
                                      "sites": [e["items"].get(i) for i in sorted(e["items"])][:n] if e else None}
                    u = n
                dims.append((role, n, u))
            sizes = [n for _, n, _ in dims] or [1]
            total = 1
            for s in sizes:
                total *= s
            cells = [rd(img, body["offset"] + 4 * i, body["type"]) for i in range(total)]
            # used cells only, for checks
            used = []
            ns = {r: (n, u) for r, n, u in dims}
            nx, ux = ns.get("x", (1, 1))
            ny, uy = ns.get("y", (1, 1))
            nz, uz = ns.get("z", (1, 1))
            for z in range(uz):
                for y in range(uy):
                    for x in range(ux):
                        used.append(cells[(z * ny + y) * nx + x])
            checks["body_finite"] = all(finite(v) for v in used)
            if body.get("validator"):
                checks["body_validator"] = all(in_range(v, body["validator"]) is not False for v in used)
                tviol.extend(out_of_range(used, body["validator"]))
            rec["axes_decoded"] = axes_out
            rec["body_stored"] = cells
            rec["used_cells"] = len(used)
            rec["checks"] = checks
            rec["status"] = classify(checks, tviol)
            bump(k, "declared", rec["status"])
        elif k in ("Channel", "CalibrationChannel"):
            continue  # runtime / template outputs, not calibration
        else:
            rec["status"] = "not_package_calibration"  # schema templates, constants, template tables
            bump(k, "declared", rec["status"])
        out_items.append(rec)
    return out_items


if __name__ == "__main__":
    res = decode(sys.argv[1])
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(res, f, indent=0, default=lambda o: None)
    print(json.dumps({"source": res["source"], "base0_sets": [{k: v for k, v in s.items() if k != "chunks"} for s in res["base0_sets"]],
                      "working_copy": res["working_copy"], "categories": res["dictionary_categories"]["totals"],
                      "calibration_bearing_base0": res["dictionary_categories"]["calibration_bearing_base0"]}, indent=1))
