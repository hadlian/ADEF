"""M1-A reconciliation probe (read-only): calibration-store structure.

Checks, on development packages and controlled-save snapshots only, the store
claims made in the Antigravity research package (AG-01, AG-02, AG-13 and the
chunk/SecurityGroup partitioning):
  * per store: wrapper record x-code and magic2 (record bytes 2..3), signing
    label, "committed" property value, 16-byte firmware GUID (x=0x44);
  * the firmware bundle's GUID(s);
  * per chunk: magic2 >> 8 versus TuneConfig <SectionGroup SecurityGroupIndex>,
    Start/End versus chunk base offset and length, header length and kind.

Holdout guard: the whole-file SHA-256 is compared with every holdout hash in
CORPUS-MANIFEST.json BEFORE any unwrapping or parsing; a match aborts.

NOT a production adapter. Standard library plus Garage's motec_m1pkg (read-only)
for the TuneConfig locator only. Output contains no paths, comments or names.

Usage: python -I m1_store_probe.py MANIFEST.json OUT.json LABEL=PATH [LABEL=PATH ...]
"""
import hashlib
import json
import os
import struct
import sys
import xml.etree.ElementTree as ET
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "vendor", "garage-snapshot", "parsers")))
import motec_m1pkg as m  # noqa: E402

MAX_TREE = 64 << 20


def recs(buf, off, end):
    while off + 12 <= end:
        if buf[off:off + 2] != b"Mo":
            return
        m2 = struct.unpack_from(">H", buf, off + 2)[0]
        typ, sub = buf[off + 4], buf[off + 5]
        x = struct.unpack_from(">H", buf, off + 6)[0]
        ln = struct.unpack_from(">I", buf, off + 8)[0]
        body = off + 12
        if body + ln > end:
            return
        yield {"off": off, "m2": m2, "type": typ, "sub": sub, "x": x, "len": ln, "body": body}
        off = body + ln
        off += (-off) & 3


def is_cont(buf, r):
    return r["len"] > 12 and buf[r["body"]:r["body"] + 2] == b"Mo"


def kids(buf, r):
    return list(recs(buf, r["body"], r["body"] + r["len"])) if is_cont(buf, r) else []


def walk(buf, r, depth=0):
    yield r, depth
    for k in kids(buf, r):
        yield from walk(buf, k, depth + 1)


def leaf(buf, r):
    return bytes(buf[r["body"]:r["body"] + r["len"]])


def find_root(buf):
    for top in recs(buf, 0, len(buf)):
        for r, _ in walk(buf, top):
            if r["x"] == 0x0E and is_cont(buf, r):
                return r
    return None


def committed_values(buf, store):
    """Every leaf whose payload is b'committed' and the leaf that follows it."""
    out = []
    for r, _ in walk(buf, store):
        ks = kids(buf, r)
        for i, k in enumerate(ks):
            if not is_cont(buf, k) and leaf(buf, k).rstrip(b"\0") == b"committed":
                nxt = ks[i + 1] if i + 1 < len(ks) else None
                out.append({"parent_x": "%02X" % r["x"], "parent_m2": "%04X" % r["m2"],
                            "value_hex": leaf(buf, nxt).hex() if nxt is not None else None})
    return out


def labels(buf, store):
    out = []
    for r, _ in walk(buf, store):
        if not is_cont(buf, r) and r["sub"] == 3 and 0 < r["len"] < 64:
            s = leaf(buf, r).rstrip(b"\0")
            if s.startswith(b"MoTeC."):
                out.append(s.decode("ascii", "replace"))
    return out


def guids(buf, node):
    return sorted({leaf(buf, r).hex() for r, _ in walk(buf, node) if r["x"] == 0x44 and r["len"] == 16
                   and not is_cont(buf, r)})


def chunks(buf, store):
    out = []
    for r, _ in walk(buf, store):
        if r["x"] != 0x0A:
            continue
        ks = kids(buf, r)
        if len(ks) != 2 or is_cont(buf, ks[1]):
            continue
        h, d = leaf(buf, ks[0]), leaf(buf, ks[1])
        if len(h) not in (8, 68):
            continue            # not a calibration chunk (e.g. property pairs, also x=0x0A)
        crc_ok = zlib.crc32(d) == struct.unpack(">I", h[4:8])[0]
        if len(h) == 68 and hashlib.md5(d).digest() == h[4:20]:
            kind = "md5"
        elif len(h) == 68 and crc_ok:
            kind = "crc32_68"
        elif len(h) == 8:
            kind = "crc32" if crc_ok else "crc32_bad"
        else:
            kind = "unverified_68"
        out.append({"sg": r["m2"] >> 8, "m2_low": r["m2"] & 0xFF, "base": struct.unpack(">I", h[:4])[0],
                    "len": len(d), "hdr_len": len(h), "kind": kind})
    return out


def section_groups(buf):
    try:
        root = ET.fromstring(m.xml_from_payload(m.tune_config(buf)))
    except Exception as e:  # report, never guess
        return None, "tuneconfig_unreadable:%s" % type(e).__name__
    for sec in root.iter("Section"):
        if sec.get("Name") == ".ecu_cal" or sec.get("Base") == "0":
            return {int(g.get("SecurityGroupIndex")): (int(g.get("Start"), 0), int(g.get("End"), 0))
                    for g in sec.iter("SectionGroup")}, None
    return None, "no_ecu_cal_section"


def probe(path, holdouts):
    data = open(path, "rb").read()
    sha = hashlib.sha256(data).hexdigest()
    if sha in holdouts:
        raise SystemExit("REFUSED: holdout hash")          # before any unwrap/parse
    if data[:4] == bytes.fromhex("ffff0000"):
        start = int.from_bytes(data[9:12], "big")
        d = zlib.decompressobj()
        buf = d.decompress(data[start:], MAX_TREE)
        if d.unconsumed_tail:
            raise SystemExit("tree exceeds probe limit")
    else:
        buf = data
    root = find_root(buf)
    top = kids(buf, root)
    res = {"source_sha256": sha, "root_children": ["%02X/m2=%04X" % (k["x"], k["m2"]) for k in top]}
    ds = [k for k in top if k["x"] == 0x0D]
    fw = [k for k in top if k["x"] == 0x05]
    res["firmware_bundle_guids"] = guids(buf, fw[0]) if fw else None
    sg, sg_err = section_groups(buf)
    res["tuneconfig_section_groups"] = None if sg is None else len(sg)
    res["tuneconfig_error"] = sg_err
    stores = []
    for st in (kids(buf, ds[0]) if ds else []):
        if st["x"] != 0x0C:
            continue
        sub = kids(buf, st)
        wrap = [("%02X" % k["x"], "%04X" % k["m2"]) for k in sub]
        ch = chunks(buf, st)
        sg_match = None
        if sg is not None and ch and all("sg" in c for c in ch):
            sg_match = {
                "n_chunks": len(ch),
                "n_nonempty_groups": sum(1 for a, b in sg.values() if b > a),
                "index_and_bounds_match": sum(1 for c in ch if c["sg"] in sg and sg[c["sg"]][0] == c["base"]
                                              and sg[c["sg"]][1] - sg[c["sg"]][0] == c["len"]),
                "m2_low_values": sorted({c["m2_low"] for c in ch}),
            }
        stores.append({"children_x_m2": wrap, "signing_labels": labels(buf, st),
                       "committed": committed_values(buf, st), "guids": guids(buf, st),
                       "chunk_kinds": sorted({c["kind"] for c in ch}),
                       "hdr_lens": sorted({c["hdr_len"] for c in ch}), "sg_binding": sg_match})
    res["stores"] = stores
    return res


def main():
    man = json.load(open(sys.argv[1], encoding="utf-8"))
    holdouts = {s["source_sha256"] for s in man["sources"] if s["role"] == "holdout"}
    out = {}
    for arg in sys.argv[3:]:
        label, path = arg.split("=", 1)
        out[label] = probe(path, holdouts)
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
