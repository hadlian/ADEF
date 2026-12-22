"""MoTeC M1 package adapter, ``motec-m1-pkg`` (M1-B production implementation).

REGISTERED since Product Integration 02 (GOVERNANCE.md section B), through
``detect`` and ``extract`` as they are; see the end of this module. The
registry passes a path only, so a registered extraction never has references:
enrichment stays with ``extract``, ``run`` and tools/motec_m1_extract.py.

Two strictly separated layers (plan r4 section 2):
  * mandatory binary extraction from the package alone: stored calibration
    values, with provenance; and
  * optional manufacturer-reference enrichment (I/O names and display
    conversions) from locally supplied MoTeC reference files, passed
    explicitly as ``references={"units": path, "system": path}`` (D-7).
    Mandatory items and coverage are identical with or without references
    (R-26).

Pipeline, each stage gating the next; the first failure refuses the snapshot
with a specific code (``M1Refusal``):
  1 lock (holdout SHA-256, before any unwrap)  2 container  3 dictionary
  4 stores (GUID, chunks, SecurityGroups, committed marker)  5 selection (D-5)
  6 values  7 canonical items, coverage and provenance.

Only adef.core.envelope, and adef.core.registry to register, are used from
the core; the core is unchanged (D-9:
non-finite values are handled here, and the envelope is checked with
``json.dumps(..., allow_nan=False)``).

C1-r2 (owner-approved decision register r3): ``extract`` reads the input
with the bounded reader (``input_limit_exceeded``, ``input_changed_during_read``);
the three public entries apply the tier-S admission estimate
(``limits_invalid``); table eligibility under ``table_cells_total`` is decided
once, in dictionary order, before any image is decoded, and every store
decodes exactly the eligible set (``table_resource_limit_exceeded``, OD-B5 r3,
OD-C2); the objs-prop XML passes the bounded XML entry; the mandatory tree,
images and decoded copies are released before references are loaded (OD-B7).

0.3.0 (extraction engineering, owner 2026-12-15) adds, without changing any
existing value: ``calibration-selections`` (the stored sensor/injector/fuel
library choice of each ``*.Calibration.Proxy``), ``io-fixed`` (I/O pins the
firmware fixes, which are not stored in the calibration) and
``meta.enableTags`` on the items whose value switches a feature or resource.

0.3.1 (M1-C defect M1C-01): connector pins of linked devices (differential
knock inputs, bridge outputs, digital input pairs, serial ports), which the
hardware reference lists on the member I/Os. Nothing else changes.
"""
from __future__ import annotations

import json

from adef.core.envelope import CanonicalItem, build_envelope, canonical_bytes
from adef.core.registry import AdapterManifest, register
from adef.adapters import motec_m1_container as C
from adef.adapters import motec_m1_dictionary as D
from adef.adapters import motec_m1_store as S
from adef.adapters import motec_m1_values as V

ADAPTER_ID = "motec-m1-pkg"
ADAPTER_VERSION = "0.3.1"
FORMATS = (".m1pkg", ".m1pkg-archive")

M1Refusal = C.M1Refusal

# Package properties that may be read (R-13 leaf allowlist). Every other
# property's value leaf is never read: names, comments, notes, authors,
# licences, serials, vehicle ids, addresses, e-mail, project names.
PROPERTY_ALLOWLIST = {
    b"device.boardtype": "boardType",
    b"Summary.Firmware": "firmwareName",
    b"Summary.Firmware Version": "firmwareVersion",
    b"Summary.Product": "product",
    b"Summary.System Version": "systemVersion",
    b"_objs.prop": "_objsProp",
}

STANDING_WARNINGS = (
    "used_sites_inferred: addressed-axis used-site counts follow the strictly-increasing-prefix rule (L-2); all MaxSites values are emitted",
    "s32_signedness: s32 values are decoded as signed per the dictionary type; numeric signedness is corroborated only by enum -1 values (L-5)",
    "io_words_raw: I/O records are five raw words; slot 3 and unexplained words are not interpreted (L-3)",
    "opaque_fields_not_read: opaque 0E/0F/35 fields are not read or used (L-6)",
)


def detect(path):
    if not str(path).lower().endswith(FORMATS):
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(6)
    except OSError:
        return False
    return head[:2] == b"Mo" or (head[:4] == C.MAGIC_ARCHIVE and head[4:6] == b"Mo")


# ------------------------------------------------------------ package props

def _package_properties(tree, root, limits):
    """Allowlisted properties from the package root's property block."""
    limits = C.validate_limits(limits)
    blocks = [c for c in root.children if c.x == 0x09 and c.is_container]
    if not blocks:
        return {}
    out = {}
    for n in blocks[0].children:
        key = C.property_key(tree, n)
        field = PROPERTY_ALLOWLIST.get(key)
        if field is None:
            continue
        if field in out:
            raise M1Refusal("package_properties_ambiguous", "properties")
        v = n.children[1]
        if v.is_container:
            raise M1Refusal("package_properties_ambiguous", "properties")
        if field == "_objsProp" and v.len > limits["objs_prop_bytes"]:
            raise M1Refusal("package_properties_limit_exceeded", "properties")
        raw = tree.leaf_bytes(v)
        if field == "boardType":
            out[field] = (int.from_bytes(raw[1:5], "little")
                          if len(raw) == 5 and v.x == 0x08 else None)
        elif field == "_objsProp":
            out[field] = raw.rstrip(b"\x00")
        else:
            out[field] = raw.rstrip(b"\x00").decode("latin-1") if v.is_string else None
    return out


CAL_KEY = b"pkg.calibrations"
CAL_SUFFIX = ".Calibration.Proxy"


def _calibration_selections(tree, root, dic, limits):
    """Stored library selections, {proxy path: text, or None if withheld}.

    ``pkg.calibrations`` is a direct child record of a root property block;
    its value container holds (proxy path, selection) string pairs. A proxy
    without a record is not emitted: M1 Tune shows those as "Manual", but the
    package does not store that."""
    limits = C.validate_limits(limits)

    def bad():
        return M1Refusal("package_properties_unparseable", "properties")

    found = [n for b in root.children if b.x == 0x09 and b.is_container
             for n in b.children if C.property_key(tree, n) == CAL_KEY]
    if len(found) > 1:
        raise M1Refusal("package_properties_ambiguous", "properties")
    if not found:
        return {}
    value = found[0].children[1]
    if value.x != 0x09 or not value.is_container:
        raise bad()
    groups = {it["path"].rpartition(".")[0] for it in dic["items"] if it["kind"] == "CalibrationSchema"}
    out = {}
    for r in value.children:
        if C.property_key(tree, r) is None or r.children[1].is_container or not r.children[1].is_string:
            raise bad()
        key = tree.leaf_bytes(r.children[0]).rstrip(b"\x00").decode("latin-1")
        if not key.endswith(CAL_SUFFIX) or key[:-len(".Proxy")] not in groups:
            raise bad()
        if key in out:
            raise M1Refusal("package_properties_ambiguous", "properties")
        raw = tree.leaf_bytes(r.children[1]).rstrip(b"\x00")
        ok = 1 <= len(raw) <= limits["free_text_chars"] and all(0x20 <= c <= 0x7E for c in raw)
        out[key] = raw.decode("ascii") if ok else None
    return out


def _disabled_axes(props, xml_depth):
    raw = props.get("_objsProp")
    if raw is None:
        return {}
    root = C.parse_xml_bounded(
        raw, xml_depth,
        lambda: M1Refusal("package_properties_limit_exceeded", "properties"),
        lambda: M1Refusal("package_properties_unparseable", "properties"))
    out = {}
    for t in root.iter("Table"):
        for a in t.findall("Axis"):
            for k, val in a.attrib.items():
                if k.endswith(".Enabled") and val == "0":
                    out.setdefault(t.get("Name"), set()).add(k.split(".")[0].lower())
    return out


# ----------------------------------------------------------------- decoding

def _table_name(it):
    t = it.get("itemValue") or it["path"]
    return t[:-6] if t.endswith(".Value") else t


def table_eligibility(dic, n_images, table_cells, table_cells_total):
    """OD-B5 r3, decided from the dictionary alone before any image is
    decoded. Base-0 tables in dictionary order; charge = n_images x
    ``V.table_charge``. Tables are eligible while used + charge <= total;
    the first that does not fit and every later charged table are not
    (prefix rule). Zero-charge tables stay with ``V.table``, which refuses
    their dimensions. Returns (eligible paths, ineligible paths in
    dictionary order, charged units used)."""
    used, eligible, ineligible, open_ = 0, set(), [], True
    for it in dic["items"]:
        if it["kind"] != "Table" or (it.get("axes", {}).get("body") or {}).get("base") != 0:
            continue
        c = n_images * V.table_charge(it, table_cells)
        if c == 0:
            eligible.add(it["path"])
        elif open_ and used + c <= table_cells_total:
            used += c
            eligible.add(it["path"])
        else:
            open_ = False
            ineligible.append(it["path"])
    return eligible, ineligible, used


def _decode_items(image, dic, disabled, limits, eligible=None):
    """Decode every value item from one image. Returns {path: record}.
    A table outside ``eligible`` is never read from the image (OD-B5 r3)."""
    limits = C.validate_limits(limits)
    out = {}
    enums = dic["enums"]
    for it in dic["items"]:
        k = it["kind"]
        if k in D.TEMPLATE_KINDS:
            continue
        if k in ("Parameter", "IOResourceParameter"):
            if it.get("base") != 0:
                continue
            if k == "IOResourceParameter":
                level = "io-resources"
                val, meta, status, ok = V.io_resource(image, it)
            else:
                level = "enums" if it.get("type") == "enum" else "parameters"
                val, meta, status, ok = V.scalar(image, it, enums)
        elif k == "Table":
            if (it.get("axes", {}).get("body") or {}).get("base") != 0:
                continue
            level = "tables"
            if eligible is not None and it["path"] not in eligible:
                val, meta, status, ok = V.resource_limited(it)
            else:
                val, meta, status, ok = V.table(image, it, enums, disabled.get(_table_name(it), set()), limits)
        else:
            continue
        out[it["path"]] = {"level": level, "value": val, "meta": meta, "status": status, "ok": ok}
    return out


def _fingerprint(rec):
    return canonical_bytes({"v": rec["value"], "m": rec["meta"], "s": rec["status"]})


KIND_OF_LEVEL = {"parameters": "parameter", "enums": "enum", "io-resources": "io-resource",
                 "tables": "table"}


# ------------------------------------------------------------------ extract

def _mandatory(data, limits):
    limits = C.validate_limits(limits)
    sha = C.sha256_hex(data)
    C.check_holdout(sha, C.load_holdout_lock())                 # 1 lock
    buf, container = C.unwrap(data, limits)                      # 2 container
    tree = C.Tree(buf, limits)
    root = S.find_package_root(tree)
    fw_node = [c for c in root.children if c.x == 0x05]
    if len(fw_node) != 1:
        raise M1Refusal("unsupported_store_structure", "store")
    dic = D.load(tree, fw_node[0], limits)                       # 3 dictionary
    recs, sel, basis, images, fw_guid, _, _ = S.discover(tree, dic["groups"], limits)   # 4, 5
    props = _package_properties(tree, root, limits)
    selections = _calibration_selections(tree, root, dic, limits)
    disabled = _disabled_axes(props, limits["xml_depth"])
    eligible, ineligible, used = table_eligibility(dic, len(images), limits["table_cells"],
                                                   limits["table_cells_total"])
    decoded = [_decode_items(img, dic, disabled, limits, eligible) for img in images]   # 6
    return {"sha": sha, "container": container, "treeSha256": C.sha256_hex(buf), "dic": dic,
            "stores": recs, "selected": sel, "basis": basis, "images": images,
            "fwGuid": fw_guid.hex(), "props": props, "decoded": decoded, "tree": tree,
            "selections": selections,
            "tableBudget": {"ineligible": ineligible, "used": used,
                            "total": limits["table_cells_total"]}}


def _build_items(x):
    dic, sel, decoded = x["dic"], x["selected"], x["decoded"]
    chosen = decoded[sel]
    other = decoded[1 - sel] if len(decoded) == 2 and x["basis"] == "committed_store" else None
    items, counts, warnings = [], {}, list(STANDING_WARNINGS)

    def bump(level, extracted):
        c = counts.setdefault(level, {"expected": 0, "discovered": 0, "extracted": 0, "unknown": 0})
        c["expected"] += 1
        c["discovered"] += 1
        c["extracted" if extracted else "unknown"] += 1

    differing = []
    for it in dic["items"]:
        k, p = it["kind"], it["path"]
        if k in D.TEMPLATE_KINDS:
            items.append(CanonicalItem(id=p, level="dictionary", kind="dictionary-entry",
                                       provenance="named", value=None,
                                       meta={"category": k}))
            bump("dictionary", True)
            continue
        if p not in chosen:
            base = (it.get("axes", {}).get("body") or {}).get("base") if k == "Table" else it.get("base")
            items.append(CanonicalItem(id=p, level="not-in-package", kind="not-in-package",
                                       provenance="named", value=None,
                                       meta={"category": k, "base": base,
                                             "reason": "declared outside Base 0 (not stored in the package)"}))
            bump("not-in-package", True)
            continue
        r = chosen[p]
        meta = dict(r["meta"])
        meta["status"] = r["status"]
        if p in dic["enableTags"]:
            meta["enableTags"] = dic["enableTags"][p]
        if other is not None and _fingerprint(other[p]) != _fingerprint(r):
            o = other[p]
            meta["otherCopy"] = {"form": x["stores"][1 - sel]["form"], "value": o["value"],
                                 "meta": o["meta"], "status": o["status"]}
            differing.append(p)
        unit = it.get("unit") if k != "Table" else None
        items.append(CanonicalItem(id=p, level=r["level"], kind=KIND_OF_LEVEL[r["level"]],
                                   provenance="named" if r["ok"] else "unknown",
                                   value=r["value"] if r["ok"] else None, unit=unit, meta=meta))
        bump(r["level"], r["ok"])

    for p, io in dic["fixedIo"].items():
        items.append(CanonicalItem(id="fixed-io:" + p, level="io-fixed", kind="io-fixed-resource",
                                   provenance="named", value={"io": io},
                                   meta={"itemRef": p, "basis": "firmware_constant"}))
        bump("io-fixed", True)

    for p, sel_value in x["selections"].items():
        m = {"basis": "stored_selection"}
        if sel_value is None:
            m["withheld"] = "format"
        items.append(CanonicalItem(id=p, level="calibration-selections", kind="calibration-selection",
                                   provenance="named" if sel_value is not None else "unknown",
                                   value=sel_value, meta=m))
        bump("calibration-selections", sel_value is not None)
    if None in x["selections"].values():
        warnings.append("metadata_withheld: calibration-selection")

    for st in x["stores"]:
        m = {k: v for k, v in st.items() if not k.startswith("_")}
        items.append(CanonicalItem(id="store:%d" % st["index"], level="stores", kind="calibration-store",
                                   provenance="named", value=None, meta=m))
        bump("stores", True)

    props = x["props"]
    snap = {
        "adapter": ADAPTER_ID, "adapterVersion": ADAPTER_VERSION,
        "sourceSha256": x["sha"], "container": x["container"], "treeSha256": x["treeSha256"],
        "firmwareName": props.get("firmwareName"), "firmwareVersion": props.get("firmwareVersion"),
        "product": props.get("product"), "boardType": props.get("boardType"),
        "systemVersionReferenced": props.get("systemVersion"),
        "firmwareGuid": x["fwGuid"],
        "tuneConfigXmlSha256": dic["tuneConfigXmlSha256"],
        "tuneConfigPayloadSha256": dic["tuneConfigPayloadSha256"],
        "dictionaryIdentity": dic["identity"],
        "selectedStore": x["selected"], "selectionBasis": x["basis"],
        "selectionEvidence": S.SELECTION_EVIDENCE,
        "limitsVersion": C.LIMITS_VERSION,
        "axisEnableFlagsPresent": props.get("_objsProp") is not None,
        "valuesStored": "device units as stored; no display conversion in mandatory items",
    }
    items.append(CanonicalItem(id="snapshot", level="snapshot", kind="m1-snapshot",
                               provenance="named", value=None, meta=snap))
    bump("snapshot", True)

    if x["basis"] == "committed_store":
        warnings.append("copies_differ_committed_selected: %d item(s) differ between stores; "
                        "committed store selected (D-5); other copy disclosed in meta.otherCopy: %s"
                        % (len(differing), ",".join(sorted(differing))))
        a, b = x["images"]
        n = min(len(a), len(b))
        diff_words = sum(1 for o in range(0, n - 3, 4) if a[o:o + 4] != b[o:o + 4])
        warnings.append("copies_differ_words: %d differing 32-bit word(s) between the store images"
                        % diff_words + ("" if len(a) == len(b) else "; image sizes differ"))
    tb = x.get("tableBudget")
    if tb and tb["ineligible"]:
        warnings.append("table_resource_limit_exceeded: %d table(s) not decoded (dictionary order from %s); "
                        "charged %d of %d units" % (len(tb["ineligible"]), tb["ineligible"][0],
                                                    tb["used"], tb["total"]))
    return items, counts, warnings


def extract(path, references=None, limits=C.LIMITS):
    """Registry-style contract: path -> (items, level_counts, warnings,
    verification). ``references`` (D-7) is the only way enrichment is
    enabled; None gives mandatory output only. ``limits`` is validated and
    admitted (tier S) before the path is opened (WI-04, OD-B1 r3); the file
    is read by the bounded reader (OD-B3 r3)."""
    limits = C.admit_limits(limits)
    try:
        data = C.read_file(path, limits["input_bytes"])
    except C.ReadRefusal as e:
        raise M1Refusal("input_limit_exceeded" if e.kind == "LIMIT" else "input_changed_during_read",
                        "container") from None
    return extract_bytes(data, references=references, limits=limits)


def extract_bytes(data, references=None, limits=C.LIMITS):
    limits = C.admit_limits(limits)
    if len(data) > limits["input_bytes"]:
        raise M1Refusal("input_limit_exceeded", "container")
    x = _mandatory(data, limits)
    items, counts, warnings = _build_items(x)
    for k in ("tree", "images", "decoded"):           # OD-B7: released before enrichment
        x.pop(k, None)
    if references is not None:
        from adef.adapters import motec_m1_reference as R
        e_items, e_counts, e_warn = R.enrich(x, items, references, limits=limits)
        items = items + e_items
        counts.update(e_counts)
        warnings += e_warn
    return items, counts, warnings, None


def run(path, references=None, limits=C.LIMITS):
    limits = C.admit_limits(limits)
    items, counts, warnings, verification = extract(path, references, limits)
    sha = next(i.meta["sourceSha256"] for i in items if i.id == "snapshot")
    env = build_envelope(ADAPTER_ID, ADAPTER_VERSION, sha, items, counts, warnings, verification)
    json.dumps(env["content"], allow_nan=False)        # R-24: strict JSON or fail closed
    return env


# ------------------------------------------------------------- registration

def _registered_extract(path):
    """``extract`` without references, with the two things a caller of the
    registry would otherwise lose: the refusal code (a refusal's text never
    holds a path, a name or package text) and the strict JSON check of
    ``run`` (R-24)."""
    try:
        result = extract(path)
    except M1Refusal as e:
        e.public_message = str(e)
        raise
    json.dumps([vars(i) for i in result[0]], allow_nan=False)
    return result


register(AdapterManifest(
    adapter_id=ADAPTER_ID, adapter_version=ADAPTER_VERSION, formats=FORMATS,
    method="native-parser; no manufacturer reference files supplied: values in stored units, I/O pins not named",
    read_only=True, detect=detect, extract=_registered_extract))
