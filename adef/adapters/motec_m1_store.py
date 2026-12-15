"""Calibration stores of an M1 package (motec-m1-pkg, M1-B, mandatory layer).

Structure (evidence: run-017 STORE-PROBE-SUMMARY, 13 packages / 22 stores):

  package root x=0x0E
    x=0x0D  DataStores
      x=0x0C  store (one or two)
        x=0x00
          A_wrapped: 07 / 41 / 07 / 41 -> chunk holder
          B_plain:   07 / 07           -> chunk holder
        x=0x09  property block (B_plain only): "committed" = 02 01 00 00 00
    x=0x05  firmware bundle -> 07 -> 05 -> x=0x44 firmware GUID (16 bytes)

  chunk holder children: x=0x09 (4 bytes), x=0x44 store GUID (16 bytes),
  x=0x0A chunk containers. A chunk container holds exactly a header leaf
  (x=0x0A) and a data leaf (x=0x07); its magic2 >> 8 is the TuneConfig
  .ecu_cal SecurityGroupIndex.

  header: u32 BE base offset + check. Kinds are classified by CONTENT, never
  by length alone (R-27, AG-13):
    md5       68 B: offset, MD5(data), 48 zero bytes
    crc32_68  68 B: offset, CRC-32(data), 60 zero bytes
    crc32      8 B: offset, CRC-32(data)

Validation order per copy (each stage assumes the earlier ones passed; the
first failure is the copy's code):
  form -> GUID -> chunk headers (length, check, pad) -> SecurityGroup binding
  -> image size limit -> start at zero -> gap / overlap.
All of it happens BEFORE the image is allocated (R-01, R-05, N35).

Selection (plan r4 section 3.3, owner decision D-5, D-2): any invalid copy
refuses the snapshot (``calibration_copy_invalid``); within the demonstrated
scope the unique committed B_plain store is selected; everything outside the
scope is refused. Nothing here claims signature validity or protection
semantics (R-28); the signed-wrapper structure is recorded only.
"""
from __future__ import annotations

import hashlib
import struct
import zlib

from adef.adapters.motec_m1_container import LIMITS, M1Refusal, property_key, sha256_hex, validate_limits

FORM_PATHS = {(0x00, 0x07, 0x41, 0x07, 0x41): "A_wrapped",
              (0x00, 0x07, 0x07): "B_plain"}
COMMITTED_VALUE = bytes.fromhex("0201000000")
SELECTION_EVIDENCE = "D-5; run-017 STORE-PROBE-SUMMARY (9/9 committed on B), controlled saves run-010/012/013"


def _children(n, x=None):
    return [c for c in (n.children or []) if x is None or c.x == x]


def find_package_root(tree):
    roots = [n for n in tree.walk() if n.x == 0x0E and n.is_container
             and {c.x for c in n.children} >= {0x0D, 0x05}]
    if len(roots) != 1:
        raise M1Refusal("unsupported_store_structure", "store")
    return roots[0]


def firmware_guid(tree, root):
    fw = _children(root, 0x05)
    if len(fw) != 1:
        raise M1Refusal("unsupported_store_structure", "store")
    inner = [n for n in fw[0].walk() if n.x == 0x05 and n.is_container and n is not fw[0]]
    if len(inner) != 1:
        raise M1Refusal("unsupported_store_structure", "store")
    g = [c for c in _children(inner[0], 0x44) if not c.is_container]
    if not g:
        raise M1Refusal("firmware_guid_missing", "store")
    if len(g) > 1:
        raise M1Refusal("firmware_guid_duplicate", "store")
    v = tree.leaf_bytes(g[0])
    if len(v) != 16:
        raise M1Refusal("firmware_guid_malformed", "store")
    return fw[0], v


def _holder(store):
    """Locate the store's chunk holder structurally and name its form.

    The holder is the one container in the store holding a 4-byte x=0x09 leaf
    and an x=0x44 GUID leaf or x=0x0A chunk containers as direct children
    (so a missing or malformed GUID is reported as such, G-02/G-04). Returns
    (form, holder, x_path): form is "A_wrapped" / "B_plain" for a known
    x-chain, None for an x-chain of a known depth with different x values
    (``unknown_copy_form``, N20). Any other shape raises
    ``unsupported_store_structure`` (C-09: no holder, several holders, extra
    or missing wrapper levels)."""
    found = []

    def visit(n, path):
        for c in n.children or []:
            if not c.is_container:
                continue
            p = path + (c.x,)
            kids = c.children or []
            if (any(k.x == 0x09 and not k.is_container and k.len == 4 for k in kids)
                    and (any(k.x == 0x44 and not k.is_container for k in kids)
                         or any(k.x == 0x0A and k.is_container for k in kids))):
                found.append((c, p))
            elif len(p) <= 8:
                visit(c, p)

    visit(store, ())
    if len(found) != 1:
        raise M1Refusal("unsupported_store_structure", "store")
    node, path = found[0]
    if path in FORM_PATHS:
        return FORM_PATHS[path], node, path
    if len(path) in {len(k) for k in FORM_PATHS} and path[0] == 0x00:
        return None, node, path
    raise M1Refusal("unsupported_store_structure", "store")


def _is_chunk(c):
    k = c.children or []
    return (len(k) == 2 and not k[0].is_container and not k[1].is_container
            and k[0].x == 0x0A and k[1].x == 0x07)


class CopyInvalid(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _classify_header(h, data):
    """Content-based header classification. Returns (kind, base)."""
    if len(h) not in (8, 68):
        raise CopyInvalid("unknown_header_length")
    base = struct.unpack_from(">I", h, 0)[0]
    crc = struct.pack(">I", zlib.crc32(data) & 0xFFFFFFFF)
    if len(h) == 8:
        if h[4:8] != crc:
            raise CopyInvalid("chunk_check_failed")
        return "crc32", base
    if hashlib.md5(data).digest() == h[4:20]:
        if any(h[20:]):
            raise CopyInvalid("header_pad_nonzero")
        return "md5", base
    if h[4:8] == crc and not any(h[8:20]):
        if any(h[20:]):
            raise CopyInvalid("header_pad_nonzero")
        return "crc32_68", base
    if not any(h[20:]):
        # an md5- or crc32_68-shaped header whose check does not verify
        raise CopyInvalid("chunk_check_failed")
    raise CopyInvalid("unverified_header")


def _committed_records(tree, store):
    """Every 'committed' property anywhere in the store, with location."""
    out = []
    for n in store.walk():
        if n.x != 0x0A or not n.is_container:
            continue
        key = property_key(tree, n)
        if key == b"committed":
            out.append(n)
    return out


def inspect_store(tree, store, index, fw_guid, groups, limits=LIMITS):
    """Validate one store. Returns a record; raises CopyInvalid or M1Refusal."""
    limits = validate_limits(limits)
    form, holder, xpath = _holder(store)
    rec = {"index": index, "form": form, "xPath": "/".join("%02X" % x for x in (0x0C,) + xpath),
           "storeChildren": ["%02X" % c.x for c in store.children or []]}
    if form is None:
        raise CopyInvalid("unknown_copy_form")
    # firmware GUID binding (R-20)
    g = [c for c in _children(holder, 0x44) if not c.is_container]
    if not g:
        raise M1Refusal("firmware_guid_missing", "store")
    if len(g) > 1:
        raise M1Refusal("firmware_guid_duplicate", "store")
    gv = tree.leaf_bytes(g[0])
    if len(gv) != 16:
        raise M1Refusal("firmware_guid_malformed", "store")
    if gv != fw_guid:
        raise M1Refusal("firmware_guid_mismatch", "store")
    for n in store.walk():         # every other 16-byte GUID leaf in the store agrees
        if n.x == 0x44 and not n.is_container and n.len == 16 and n is not g[0]:
            if tree.leaf_bytes(n) != fw_guid:
                raise M1Refusal("firmware_guid_mismatch", "store")
    rec["guid"] = gv.hex()

    chunk_nodes = [c for c in _children(holder, 0x0A) if c.is_container]
    if any(not _is_chunk(c) for c in chunk_nodes):
        raise M1Refusal("unsupported_store_structure", "store")
    if not chunk_nodes:
        raise M1Refusal("unsupported_store_structure", "store")
    if len(chunk_nodes) > limits["chunks_per_store"]:
        raise CopyInvalid("chunk_count_exceeds_limit")
    chunks = []
    for c in chunk_nodes:
        h = tree.leaf_bytes(c.children[0])
        dnode = c.children[1]
        data = tree.leaf_bytes(dnode)
        kind, base = _classify_header(h, data)
        chunks.append({"sg": c.m2 >> 8, "m2Low": c.m2 & 0xFF, "base": base, "len": len(data),
                       "kind": kind, "node": dnode})
    # SecurityGroup binding (R-01, S-01..S-05)
    seen = set()
    for ch in chunks:
        if ch["sg"] not in groups:
            raise CopyInvalid("security_group_unknown")
        if ch["sg"] in seen:
            raise CopyInvalid("security_group_duplicate")
        seen.add(ch["sg"])
        start, end = groups[ch["sg"]]
        if start == end:
            raise CopyInvalid("security_group_empty_with_chunk")
        if ch["base"] != start or ch["len"] != end - start:
            raise CopyInvalid("security_group_bounds_mismatch")
    for idx, (start, end) in groups.items():
        if end > start and idx not in seen:
            raise CopyInvalid("security_group_missing_chunk")
    # image layout, before allocation (R-01, R-05)
    chunks.sort(key=lambda c: c["base"])
    size = max(c["base"] + c["len"] for c in chunks)
    if size > limits["image_bytes"]:
        raise CopyInvalid("image_size_exceeds_limit")
    if chunks[0]["base"] != 0:
        raise CopyInvalid("image_not_at_zero")
    for a, b in zip(chunks, chunks[1:]):
        if a["base"] + a["len"] < b["base"]:
            raise CopyInvalid("image_gap")
        if a["base"] + a["len"] > b["base"]:
            raise CopyInvalid("image_overlap")
    rec.update({"chunkCount": len(chunks), "checkKinds": sorted({c["kind"] for c in chunks}),
                "securityGroupBinding": "all_chunks_bound", "imageSize": size,
                "m2LowValues": sorted({c["m2Low"] for c in chunks})})
    rec["_chunks"] = chunks
    # committed marker (R-21): only as a property of the store's own x=0x09 block
    comm = _committed_records(tree, store)
    blocks = [c for c in store.children if c.x == 0x09 and c.is_container]
    values = []
    for n in comm:
        placed = any(n in (b.children or []) for b in blocks)
        val = tree.leaf_bytes(n.children[1]) if not n.children[1].is_container else None
        values.append((placed, val))
    rec["_committed"] = values
    rec["committed"] = values[0][1].hex() if len(values) == 1 and values[0][1] is not None else (
        None if not values else "multiple")
    return rec


def assemble(tree, rec):
    img = bytearray(rec["imageSize"])
    for c in rec["_chunks"]:
        img[c["base"]:c["base"] + c["len"]] = tree.leaf_bytes(c["node"])
    return bytes(img)


def discover(tree, groups, limits=LIMITS):
    """Discover, validate and select. Returns (stores, selected_index, basis,
    images, fw_guid, root)."""
    limits = validate_limits(limits)
    root = find_package_root(tree)
    fw, fw_guid = firmware_guid(tree, root)
    ds = _children(root, 0x0D)
    if len(ds) != 1:
        raise M1Refusal("unsupported_store_structure", "store")
    kids = ds[0].children or []
    if any(c.x != 0x0C or not c.is_container for c in kids):
        raise M1Refusal("unsupported_store_structure", "store")
    stores = kids
    if not stores or not any(_is_chunk(c) for s in stores for c in s.walk() if c.is_container):
        raise M1Refusal("no_calibration_copy", "store")
    if len(stores) > limits["stores"]:
        raise M1Refusal("unexpected_copy_count", "store")
    recs, invalid = [], []
    for i, s in enumerate(stores):
        try:
            recs.append(inspect_store(tree, s, i, fw_guid, groups, limits))
        except CopyInvalid as e:
            form = _holder(s)[0]
            invalid.append({"index": i, "form": form, "code": e.code})
            recs.append(None)
    forms = [_holder(s)[0] for s in stores]
    if len(stores) == 2 and forms[0] is not None and forms[0] == forms[1]:
        raise M1Refusal("copy_forms_not_distinct", "store")
    if invalid:
        raise M1Refusal("calibration_copy_invalid", "store", copies=invalid)
    images = [assemble(tree, r) for r in recs]
    for r, img in zip(recs, images):
        r["imageSha256"] = sha256_hex(img)
    sel, basis = select(recs, images)
    for r in recs:
        r["selected"] = r["index"] == sel
    return recs, sel, basis, images, fw_guid, root, fw


def select(recs, images):
    """Plan r4 section 3.3 (D-5). Returns (index, basis) or raises."""
    for r in recs:
        for placed, val in r["_committed"]:
            if not placed:
                raise M1Refusal("store_state_unrecognised", "store")
    if len(recs) == 1:
        r = recs[0]
        if r["_committed"] or r["form"] != "A_wrapped":
            raise M1Refusal("store_state_unrecognised", "store")
        return 0, "single_store"
    a, b = recs
    if a["form"] != "A_wrapped" or b["form"] != "B_plain":
        raise M1Refusal("store_state_unrecognised", "store")
    if a["_committed"] or len(b["_committed"]) != 1 or b["_committed"][0][1] != COMMITTED_VALUE:
        raise M1Refusal("store_state_unrecognised", "store")
    if images[0] == images[1]:
        return 1, "stores_identical"
    return 1, "committed_store"
