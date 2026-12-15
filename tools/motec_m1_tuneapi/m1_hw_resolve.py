"""M1-A reconciliation probe (read-only): independent check of the hardware.xml
I/O interpretation proposed by the Antigravity research package (AG-03, AG-04).

Reads a locally installed MoTeC system package (.m1sys, never redistributed),
extracts its hardware.xml in memory, parses it with a real XML parser, and
resolves each assigned five-word I/O record of a decoded package (probe output
of m1_decode.py) STRICTLY by slot:
    slot 0 -> io_din, slot 1 -> io_dout, slot 2 -> io_ain, slot 4 -> io_cfg,
    handle = (device high byte << 8) | index, device high bytes
    eqadc 0x61, ad7490 0x62, emios 0x63, tpu 0x64, comms 0x65 (Antigravity).
No cross-slot fallback. Slot 3 non-zero is reported, never interpreted.
Board: device.boardtype from the package properties.

The resolved display name is then compared with the package's native M1 Tune
Export Configuration (.m1cfg) value for the same parameter. Output: counts and
per-mismatch rows (parameter paths and hardware ids only; no values, no paths).

Usage: python -I m1_hw_resolve.py M1SYS PACKAGE DECODE.json EXPORT.m1cfg
"""
import json
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zlib

DEV_HI = {"eqadc": 0x61, "ad7490": 0x62, "emios": 0x63, "tpu": 0x64, "comms": 0x65}
SLOT = {0: "io_din", 1: "io_dout", 2: "io_ain", 4: "io_cfg"}


def hardware_xml(path):
    b = open(path, "rb").read()
    i, j = b.find(b"<hardware"), b.find(b"</hardware>")
    k = b.rfind(b"<?xml", 0, i)
    return ET.fromstring(b[k if 0 <= k < i else i:j + len(b"</hardware>")])


def boardtype(pkg_path):
    raw = open(pkg_path, "rb").read()
    if raw[:4] == bytes.fromhex("ffff0000"):
        raw = zlib.decompress(raw[int.from_bytes(raw[9:12], "big"):])
    i = raw.find(b"device.boardtype")
    if i < 0:
        return None
    # property = [name leaf, value leaf]; value leaf follows the padded name leaf
    off = i + len(b"device.boardtype")
    off += (-off) & 3
    while raw[off:off + 2] != b"Mo":
        off += 1
    ln = struct.unpack(">I", raw[off + 8:off + 12])[0]
    val = raw[off + 12:off + 12 + ln]
    return val


def board_tables(hw, board):
    ecu = next(e for e in hw.iter("ecu") if e.get("board") == str(board))
    disp = {}
    for io in hw.iter("io"):                     # global first, then the ECU's own
        if io.get("id") and io.get("display"):
            disp.setdefault(io.get("id"), (io.get("display"), []))
    for io in ecu.iter("io"):
        if io.get("id") and io.get("display"):
            pins = ["%s%s" % (p.get("connector"), p.get("position")) for p in io.iter("pin")]
            disp[io.get("id")] = (io.get("display"), pins)
    handles = {k: {} for k in SLOT.values()}
    dup = 0
    for dev in ecu.iter("device"):
        hi = DEV_HI.get(dev.get("device_type"))
        if hi is None:
            continue
        for kind in SLOT.values():
            for e in dev.iter(kind):
                h = (hi << 8) | int(e.get("index"))
                if h in handles[kind] and handles[kind][h] != e.get("io"):
                    dup += 1
                handles[kind].setdefault(h, e.get("io"))
    return ecu.get("display"), disp, handles, dup


def main():
    m1sys, pkg, dec_path, cfg = sys.argv[1:5]
    hw = hardware_xml(m1sys)
    bt_raw = boardtype(pkg)
    bt = None
    if bt_raw is not None:
        for cand in (bt_raw.rstrip(b"\0").decode("ascii", "ignore"),):
            m = re.search(r"\d+", cand)
            bt = int(m.group()) if m else None
        if bt is None and len(bt_raw) >= 5:
            bt = int.from_bytes(bt_raw[1:5], "little")
    ecu_name, disp, handles, dup = board_tables(hw, bt)
    d = json.load(open(dec_path, encoding="utf-8"))
    items = d["items"] if isinstance(d["items"], list) else list(d["items"].values())
    export = {}
    for p in ET.parse(cfg).getroot().iter("Parameter"):
        c = p.find("Cell")
        if c is not None:
            export[p.get("Name")] = (c.text or "").strip()
    res = {"board": bt, "ecu": ecu_name, "duplicate_conflicting_handles": dup, "assigned": 0,
           "all_slots_resolved": 0, "slots_agree_one_io": 0, "slot3_nonzero": 0,
           "exported": 0, "export_name_match": 0, "export_name_mismatch": 0,
           "unassigned_exported_not_in_use": 0, "mismatches": [], "unresolved": []}
    for it in items:
        if it.get("kind") != "IOResourceParameter" or "stored" not in it:
            continue
        w = it["stored"]
        name = it["path"]
        exp = export.get(name)
        if not any(w):
            if exp is not None and exp == "Not in Use":
                res["unassigned_exported_not_in_use"] += 1
            continue
        res["assigned"] += 1
        if w[3]:
            res["slot3_nonzero"] += 1
        ios = set()
        ok = True
        for s, kind in SLOT.items():
            if w[s]:
                io = handles[kind].get(w[s])
                if io is None:
                    ok = False
                else:
                    ios.add(io)
        res["all_slots_resolved"] += ok
        res["slots_agree_one_io"] += (ok and len(ios) == 1)
        if not (ok and len(ios) == 1):
            res["unresolved"].append({"param": name, "words": ["0x%x" % x for x in w]})
            continue
        io = ios.pop()
        shown = disp.get(io, (None, []))[0]
        if exp is not None:
            res["exported"] += 1
            if exp == shown:
                res["export_name_match"] += 1
            else:
                res["export_name_mismatch"] += 1
                res["mismatches"].append({"param": name, "io": io, "hardware_display": shown, "export": exp})
    print(json.dumps(res, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
