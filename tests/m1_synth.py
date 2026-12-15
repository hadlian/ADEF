"""Synthetic M1 package and reference generator for the motec-m1-pkg tests.

Everything here is invented: record trees, firmware dictionary, item names,
values, units and hardware definitions. No MoTeC file, excerpt, name or
table is used or required (M1-B test specification r3 section 1, R-11, R-17,
R-25). The structure follows the published M1-A structural findings only:

  .m1pkg          "Mo" record tree: package root x=0x0E with a property
                  block x=0x09, an opaque block x=0x0F, DataStores x=0x0D and
                  a firmware bundle x=0x05.
  .m1pkg-archive  20-byte header + zlib of the tree.

``Spec`` holds every knob a test may change; ``build(spec)`` renders bytes.
Mutations that target a layer re-render every enclosing length and every
check the mutation does not target (C17), because the whole package is
regenerated from the spec rather than patched.
"""
from __future__ import annotations

import copy
import hashlib
import lzma
import struct
import zlib

GUID = bytes(range(0x10, 0x20))
COMMITTED = bytes.fromhex("0201000000")

# --------------------------------------------------------------- records


def rec(x, typ, sub, payload=b"", m2=0, length=None):
    n = len(payload) if length is None else length
    b = b"Mo" + struct.pack(">HBBHI", m2, typ, sub, x, n) + payload
    return b + b"\0" * ((-len(b)) & 3)


def cont(x, kids, typ=1, m2=0):
    return rec(x, typ, 0, b"".join(kids), m2)


def leaf(x, data, typ=2, sub=1, m2=0):
    return rec(x, typ, sub, data, m2)


def string(s):
    return rec(0x00, 0, 1, s.encode("latin-1") if isinstance(s, str) else s)


def blob(inner):
    return rec(0x07, 0, 1, inner)


def prop(key, value):
    return cont(0x0A, [string(key), value])


def u32prop(v):
    return rec(0x08, 1, 1, b"\x00" + struct.pack("<I", v))


# ------------------------------------------------------------- words


def f32(v):
    return struct.pack(">f", v)


def s32(v):
    return struct.pack(">i", v)


def u32(v):
    return struct.pack(">I", v)


def hexw(h):
    return bytes.fromhex(h)


NEG_INF, POS_INF = hexw("FF800000"), hexw("7F800000")
QNAN, SNAN_PAYLOAD = hexw("7FC00000"), hexw("7FA00001")

# --------------------------------------------------------- dictionary

ENUMS = {"1": {"name": "Mode", "items": [(-1, "Off"), (0, "Low"), (1, "High")]},
         "2": {"name": "Gear", "items": [(0, "First"), (1, "Second"), (2, "Third"), (3, "Fourth")]}}


def P(path, typ, off, unit=None, enum=None, vmin=None, vmax=None, display=None, base=0):
    return {"k": "Parameter", "path": path, "type": typ, "off": off, "unit": unit,
            "enum": enum, "vmin": vmin, "vmax": vmax, "display": display, "base": base}


def IO(path, off, base=0):
    return {"k": "IOResourceParameter", "path": path, "off": off, "base": base}


def AX(max_sites, typ="f32", off=None, unit=None, enum=None, inp=None, base=0, vmin=None, vmax=None):
    return {"max": max_sites, "type": typ, "off": off, "unit": unit, "enum": enum,
            "inp": inp, "base": base, "vmin": vmin, "vmax": vmax}


def T(path, body, axes, display=None):
    return {"k": "Table", "path": path, "body": body, "axes": axes, "display": display}


def DEFAULT_ITEMS():
    return [
        P("Eng.Advance", "f32", 0x00, "deg", display=("dADV", "1")),
        P("Eng.Count", "s32", 0x04),
        P("Eng.Mask", "u32", 0x08),
        P("Eng.Mode", "enum", 0x0C, enum="1"),
        P("Eng.Scale", "s32e7", 0x10),
        P("Eng.Floor", "f32", 0x14, vmin="1", vmax="10"),
        P("Eng.Ceiling", "f32", 0x18, vmax="100"),
        P("Eng.Spare", "f32", 0x1C),
        P("Eng.Trim", "f32", 0x20, "deg", display=("dBTDC", "1")),
        P("Eng.Temp", "f32", 0x24, "C", display=("F", "1")),
        P("Eng.Coolant", "f32", 0x28, "C", display=("K", "2")),
        P("Eng.Lambda", "f32", 0x2C, "ratio", display=("%Trim", "1")),
        P("Eng.Speed", "f32", 0x30, "deg/s", display=("rpm", "0")),
        P("Eng.NegZero", "f32", 0x34),
        IO("Io.In.Resource", 0x38),
        IO("Io.Out.Resource", 0x4C),
        T("Tab.One", AX(None, "f32", 0x70, "ratio"),
          {"x": AX(4, "f32", 0x60, "deg", inp="Ch.Angle")}, display=("%Trim", "1")),
        T("Tab.Two", AX(None, "f32", 0x88, "Pa"),
          {"x": AX(3, "enum", None, None, enum="2"), "y": AX(2, "f32", 0x80, "deg/s", inp="Ch.Rpm")},
          display=("kPa", "1")),
        T("Tab.Three", AX(None, "f32", 0xB8, "deg"),
          {"x": AX(2, "f32", 0xA0), "y": AX(2, "f32", 0xA8), "z": AX(2, "f32", 0xB0)}),
        T("Tab.Pad", AX(None, "f32", 0xE8), {"x": AX(4, "f32", 0xD8)}),
        T("Tab.NanPad", AX(None, "f32", 0x104), {"x": AX(3, "f32", 0xF8)}),
        T("Tab.Other", AX(None, "f32", 0x120), {"x": AX(4, "f32", 0x110)}),
        T("Tab.Pos", AX(None, "f32", 0x138), {"x": AX(2, "f32", 0x130)}),
        T("Tab.NanSite", AX(None, "f32", 0x148), {"x": AX(2, "f32", 0x140)}),
        T("Tab.Remote", AX(None, "f32", 0x0, base=2), {"x": AX(2, "f32", 0x8, base=2)}),
        P("Eng.Last", "f32", 0x150),
        {"k": "Constant", "path": "Eng.Const", "type": "enum", "enum": "1"},
        {"k": "CalibrationSchema", "path": "Eng.Schema"},
    ]


CHANNELS = [("Ch.Angle", "deg", ("dBTDC", "1")), ("Ch.Rpm", "deg/s", ("rpm", "0"))]

# expected default counts per level (P07)
DEFAULT_COUNTS = {"parameters": 14, "enums": 1, "io-resources": 2, "tables": 8,
                  "not-in-package": 1, "dictionary": 2}


def DEFAULT_WORDS():
    w = {0x00: f32(-12.8), 0x04: s32(-5), 0x08: u32(0xFFFFFFFE), 0x0C: s32(-1),
         0x10: s32(123456789), 0x14: f32(0.0), 0x18: f32(500.0), 0x1C: SNAN_PAYLOAD,
         0x20: f32(0.0), 0x24: f32(100.0), 0x28: f32(0.0), 0x2C: f32(1.05),
         0x30: f32(6000.0), 0x34: hexw("80000000"), 0x150: f32(42.5)}
    for i, v in enumerate([0x6101, 0, 0x6201, 0, 0]):                 # Io.In
        w[0x38 + 4 * i] = u32(v)
    for i, v in enumerate([1.0, 2.0, 3.0]):                          # Tab.One x
        w[0x60 + 4 * i] = f32(v)
    w[0x6C] = NEG_INF
    for i, v in enumerate([10.0, 20.0, 30.0, 0.0]):                  # Tab.One body
        w[0x70 + 4 * i] = f32(v)
    w[0x80], w[0x84] = f32(100.0), f32(200.0)                         # Tab.Two y
    for i in range(6):                                               # Tab.Two body
        w[0x88 + 4 * i] = f32(float(i + 1))
    w[0xA0], w[0xA4], w[0xA8], w[0xAC] = f32(1.0), f32(2.0), f32(5.0), f32(6.0)
    w[0xB0], w[0xB4] = f32(0.0), f32(0.0)                             # z (disabled)
    for i in range(8):                                               # Tab.Three body
        w[0xB8 + 4 * i] = f32(float(10 + i))
    for i, v in enumerate([1.0, 2.0, 2.0, 2.0]):                     # Tab.Pad x
        w[0xD8 + 4 * i] = f32(v)
    for i, v in enumerate([7.0, 8.0, 8.0, 8.0]):
        w[0xE8 + 4 * i] = f32(v)
    w[0xF8], w[0xFC], w[0x100] = f32(1.0), f32(2.0), QNAN             # Tab.NanPad x
    for i in range(3):
        w[0x104 + 4 * i] = f32(1.0)
    for i, v in enumerate([1.0, 2.0, 0.0, 7.0]):                     # Tab.Other x
        w[0x110 + 4 * i] = f32(v)
    for i in range(4):
        w[0x120 + 4 * i] = f32(3.0)
    w[0x130], w[0x134] = f32(1.0), POS_INF                            # Tab.Pos x
    w[0x138], w[0x13C] = f32(4.0), f32(4.0)
    w[0x140], w[0x144] = QNAN, f32(5.0)                               # Tab.NanSite x
    w[0x148], w[0x14C] = f32(1.0), f32(2.0)
    return w


def _addr(base, off):
    if off is None:
        return ""
    o = ("-0x%X" % -off) if off < 0 else ("0x%08X" % off)
    return '<Address Base="%d" Offset="%s"/>' % (base, o)


def _validator(vmin, vmax):
    if vmin is None and vmax is None:
        return ""
    s = "<Validator>"
    if vmin is not None:
        s += '<Min Enabled="1" Value="%s"/>' % vmin
    if vmax is not None:
        s += '<Max Enabled="1" Value="%s"/>' % vmax
    return s + "</Validator>"


def _value(typ, unit, enum, base, off):
    a = ""
    if typ is not None:
        a += ' Type="%s"' % typ
    if unit:
        a += ' Unit="%s"' % unit
    if enum is not None:
        a += ' EnumID="%s"' % enum
    return "<Value%s>%s</Value>" % (a, _addr(base, off))


def _locale(display):
    return ('<DefaultLocale DisplayUnit="%s" DisplayDPS="%s"/>' % display) if display else ""


def _nest(path, kind, inner):
    parts = path.split(".")
    s = '<BuiltIn.%s Name="%s">%s</BuiltIn.%s>' % (kind, parts[-1], inner, kind)
    for p in reversed(parts[:-1]):
        s = '<BuiltIn.Group Name="%s"><Items>%s</Items></BuiltIn.Group>' % (p, s)
    return s


def item_xml(it):
    k = it["k"]
    if k == "Parameter":
        inner = "<Properties>%s%s%s</Properties>" % (
            _value(it["type"], it["unit"], it["enum"], it["base"], it["off"]),
            _locale(it["display"]), _validator(it["vmin"], it["vmax"]))
    elif k == "IOResourceParameter":
        inner = ('<Properties><Value>%s<IOMethod Name="m"/></Value></Properties>'
                 % _addr(it["base"], it["off"]))
    elif k == "Table":
        b = it["body"]
        inner = '<Properties ItemValue="%s.Value"><Body ItemOutput="%s.Value">%s%s</Body>' % (
            it["path"], it["path"], _value(b["type"], b["unit"], None, b["base"], b["off"]),
            _validator(b["vmin"], b["vmax"]))
        for role, a in it["axes"].items():
            inner += '<%s MaxSites="%s"%s>%s%s</%s>' % (
                role.upper(), a["max"], (' ItemInput="%s"' % a["inp"]) if a["inp"] else "",
                _value(a["type"], a["unit"], a["enum"], a["base"], a["off"]),
                _validator(a["vmin"], a["vmax"]), role.upper())
        inner += "</Properties>"
        inner += ('<Items><BuiltIn.Channel Name="Value"><Properties>%s%s</Properties>'
                  '</BuiltIn.Channel></Items>' % (_value(b["type"], b["unit"], None, 1, 0x10),
                                                  _locale(it["display"])))
    elif k == "Constant":
        inner = '<Properties><Value Type="%s" EnumID="%s" Default="0"/></Properties>' % (
            it["type"], it["enum"])
    elif k == "CalibrationSchema":
        inner = '<Properties><Calibration Name="Transform" Type="Both"/></Properties>'
    else:
        raise ValueError(k)
    return _nest(it["path"], k, inner)


def tuneconfig_xml(spec):
    enums = "".join(
        '<Enum ID="%s" Name="%s">%s</Enum>' % (eid, e["name"], "".join(
            '<EnumItem Name="%s" Value="%d"/>' % (n, v) for v, n in e["items"]))
        for eid, e in spec["enums"])
    groups = "".join('<SectionGroup SecurityGroupIndex="%d" Start="0x%08X" End="0x%08X"/>'
                     % (i, a, b) for i, (a, b) in spec["groups"])
    section = ('<Section Name=".ecu_cal" Base="0" Read="1" Write="1" Size="0x%X">'
               '<SectionGroups>%s</SectionGroups></Section>' % (spec["section_size"], groups))
    if spec.get("no_section"):
        section = ""
    chans = "".join(_nest(p, "Channel", "<Properties>%s%s</Properties>" % (
        _value("f32", u, None, 1, 0x20), _locale(d))) for p, u, d in spec.get("channels", CHANNELS))
    items = "".join(item_xml(i) for i in spec["items"])
    return ('<?xml version="1.0"?>\n<TuneConfig FileVersion="104">'
            '<Project Name="Synthetic Firmware"/>'
            '<System><TargetModel ID="syn" DisplayID="SYN" Board="9"><Sections>%s</Sections>'
            '</TargetModel></System><Enums>%s</Enums><Items>%s%s</Items></TuneConfig>'
            % (section, enums, chans, items)).encode("utf-8")


def xz_leaf(payload, declared=None, x=0x2D, dict_size=None, stream=None):
    """A compressed leaf: 4-byte big-endian size prefix + XZ stream.

    ``dict_size=None`` keeps the r3 encoding (preset default, 8 MiB
    dictionary). ``stream`` replaces the XZ stream bytes (e.g. one made by
    ``xz_multiblock``)."""
    body = struct.pack(">I", len(payload) if declared is None else declared)
    if stream is not None:
        body += stream
    elif dict_size is None:
        body += lzma.compress(payload, format=lzma.FORMAT_XZ)
    else:
        body += lzma.compress(payload, format=lzma.FORMAT_XZ,
                              filters=[{"id": lzma.FILTER_LZMA2, "dict_size": dict_size}])
    return leaf(x, body, typ=2, sub=1, m2=0x001F)


# ------------------------------------------------- hand-built XZ streams
# Python's lzma writes single-block streams only. These helpers write the
# .xz container by hand (stream header, block headers, index, footer, all
# with valid CRCs unless a test asks otherwise) around raw LZMA2 data, so
# tests can declare any dictionary size, filter chain or flag per block
# (spec r5 R-XZ: every stream made here round-trips through lzma.decompress
# unless it is deliberately invalid).

XZ_HEADER_MAGIC = b"\xfd7zXZ\x00"
XZ_FOOTER_MAGIC = b"YZ"
CHECK_CRC32 = 0x01


def _vli(n):
    out = bytearray()
    while n >= 0x80:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    out.append(n)
    return bytes(out)


def _crc(b):
    return struct.pack("<I", zlib.crc32(b) & 0xFFFFFFFF)


def lzma2_props(dict_size):
    return lzma._encode_filter_properties({"id": lzma.FILTER_LZMA2, "dict_size": dict_size})


def xz_block(data, dict_size=1 << 16, declared_dict=None, filters=None, props_override=None,
             flags_extra=0, filter_flags=None, header_crc_ok=True):
    """One block: (block bytes, unpadded size, uncompressed size).

    ``filters`` is the encoder chain (default: LZMA2 at ``dict_size``); the
    header declares the same chain, with the LZMA2 dictionary written as
    ``declared_dict`` when given (the encoder dictionary is never larger, so
    the data stays decodable) and the LZMA2 props byte replaced by
    ``props_override``. ``filter_flags`` replaces the encoded filter flags
    entirely (for malformed-header tests); ``flags_extra`` ORs bits into the
    block flags byte."""
    chain = filters or [{"id": lzma.FILTER_LZMA2, "dict_size": dict_size}]
    comp = lzma.compress(data, format=lzma.FORMAT_RAW, filters=chain)
    if filter_flags is None:
        ff = b""
        for f in chain:
            props = lzma._encode_filter_properties(f)
            if f["id"] == lzma.FILTER_LZMA2:
                if declared_dict is not None:
                    props = lzma2_props(declared_dict)
                if props_override is not None:
                    props = props_override
            ff += _vli(f["id"]) + _vli(len(props)) + props
    else:
        ff = filter_flags
    flags = ((len(chain) - 1) & 3) | flags_extra
    body = bytes([flags]) + ff
    total = 1 + len(body) + 4
    pad = (-total) & 3
    total += pad
    hdr = bytes([total // 4 - 1]) + body + bytes(pad)
    crc = _crc(hdr)
    if not header_crc_ok:
        crc = bytes(b ^ 0xFF for b in crc)
    hdr += crc
    blk = hdr + comp + bytes((-len(comp)) & 3) + _crc(data)
    return blk, len(hdr) + len(comp) + 4, len(data)


def xz_index(records):
    body = b"\x00" + _vli(len(records)) + b"".join(_vli(u) + _vli(n) for u, n in records)
    body += bytes((-len(body)) & 3)
    return body + _crc(body)


def xz_multiblock(blocks, index_records=None, backward_size=None, footer_flags=None):
    """A complete XZ stream from ``blocks`` (each a dict of xz_block
    keyword arguments plus ``data``). ``index_records`` / ``backward_size``
    / ``footer_flags`` override the honest values (inconsistency tests)."""
    flags = bytes([0x00, CHECK_CRC32])
    out = XZ_HEADER_MAGIC + flags + _crc(flags)
    recs = []
    for b in blocks:
        b = dict(b)
        data = b.pop("data")
        blk, unpadded, n = xz_block(data, **b)
        out += blk
        recs.append((unpadded, n))
    idx = xz_index(recs if index_records is None else index_records)
    out += idx
    ff = flags if footer_flags is None else footer_flags
    bsize = struct.pack("<I", len(idx) // 4 - 1 if backward_size is None else backward_size)
    out += _crc(bsize + ff) + bsize + ff + XZ_FOOTER_MAGIC
    return out


# ------------------------------------------- calibration selections (P11)

CAL_KEY = "pkg.calibrations"


def selection(key, value):
    """One x=0x0A record of exactly two x=0x00 string leaves."""
    return cont(0x0A, [string(key), string(value)])


def calibrations(records):
    """The ``pkg.calibrations`` root-block property: key leaf + value x=0x09
    container holding ``records`` (selection() records or raw records)."""
    recs = [selection(*r) if isinstance(r, tuple) else r for r in records]
    return prop(CAL_KEY, cont(0x09, recs))


# ------------------------------------------------------------ stores


def header(kind, base, data):
    crc = struct.pack(">I", zlib.crc32(data) & 0xFFFFFFFF)
    if kind == "md5":
        return struct.pack(">I", base) + hashlib.md5(data).digest() + bytes(48)
    if kind == "crc32":
        return struct.pack(">I", base) + crc
    if kind == "crc32_68":
        return struct.pack(">I", base) + crc + bytes(60)
    raise ValueError(kind)


def make_image(words, size):
    img = bytearray(size)
    for off, w in words.items():
        if 0 <= off and off + 4 <= size:
            img[off:off + 4] = w
    return bytes(img)


def chunks_for(image, groups, kinds, mutate=None):
    """One chunk per non-empty SecurityGroup: [(sg, header, data)]."""
    out = []
    for sg, (a, b) in groups:
        if b <= a:
            continue
        data = image[a:b]
        data += bytes((b - a) - len(data))
        out.append({"sg": sg, "base": a, "data": data, "kind": kinds.get(sg, "md5")})
    if mutate:
        out = mutate(out)
    return out


def chunk_rec(c):
    h = c.get("header")
    if h is None:
        h = header(c["kind"], c["base"], c.get("check_data", c["data"]))
    return cont(0x0A, [leaf(0x0A, h), rec(0x07, 0, 1, c["data"])], typ=2,
                m2=(c["sg"] << 8) | c.get("m2low", 0))


def holder_children(guid, chunks, extra_guid=None):
    kids = [leaf(0x09, bytes(4))]
    if guid is not None:
        kids.append(leaf(0x44, guid))
    if extra_guid is not None:
        kids.append(leaf(0x44, extra_guid))
    return kids + [chunk_rec(c) for c in chunks]


def store_rec(st, groups, default_guid):
    guid = st.get("guid", default_guid)
    chunks = st.get("chunks")
    if chunks is None:
        chunks = chunks_for(st["image"], groups, st.get("kinds", {}), st.get("mutate"))
    hk = holder_children(guid, chunks, st.get("extra_guid"))
    form = st["form"]
    committed = st.get("committed")
    props = st.get("props", [])
    if committed is not None:
        props = props + [prop("committed", committed)]
    side = [cont(0x09, props)] if props else []
    if form == "A_wrapped":
        h = cont(0x41, hk, typ=2)
        # wrapper knobs (S-07); the defaults reproduce the r3 fixture bytes
        labels = st.get("labels", 1)
        sigs = st.get("sigs", [32])
        kids = [rec(0x04, 0, 3, b"sig")] * labels
        if st.get("holder_unwrapped"):
            kids.append(h)                       # x=0x07 blob missing: holder directly in the wrapper
        else:
            kids.append(blob(h))
        kids += [blob(bytes(8))] * st.get("extra_blobs", 0)
        kids += [rec(0x08, 0, 1, bytes(n)) for n in sigs]
        inner = cont(0x07, [cont(0x41, kids, typ=2, m2=st.get("wrapper_m2", 0x14))])
        return cont(0x0C, [cont(0x00, [inner])] + side)
    if form == "B_plain":
        return cont(0x0C, [cont(0x00, [cont(0x07, [cont(0x07, hk, typ=2)])])] + side)
    if form == "chain":                      # explicit x-chain, holder at the end
        node = cont(st["chain"][-1], hk, typ=2)
        for x in reversed(st["chain"][1:-1]):
            node = cont(x, [node])
        return cont(0x0C, [cont(st["chain"][0], [node])] + side)
    raise ValueError(form)


# ------------------------------------------------------------- package

PRIVATE_TOKENS = ("PRIVATE-COMMENT-7f3a", "PRIVATE-AUTHOR-91c2", "SERIAL-0000-5521",
                  "VIN-PRIVATE-44d0", "PRIVATE-PROJECT-e810", "C:/Users/someone/secret")


def default_props(spec):
    o = spec.get("prop_override", {})          # key -> value record (X-09)

    def prop(key, value):
        return globals()["prop"](key, o.get(key, value))
    p = [prop("device.boardtype", u32prop(spec["board"])),
         prop("Summary.Firmware", string("Synthetic Firmware")),
         prop("Summary.Firmware Version", string("00.00.0001")),
         prop("Summary.Product", string("SYN")),
         prop("_objs.prop", string(spec["objs"]))]
    if spec["system_version"] is not None:
        p.append(prop("Summary.System Version", string(spec["system_version"])))
    if spec["private"]:
        p += [prop("comment.text", string(PRIVATE_TOKENS[0])),
              prop("Summary.Author", string(PRIVATE_TOKENS[1])),
              prop("device.serialnum", string(PRIVATE_TOKENS[2])),
              prop("Summary.VehicleId", string(PRIVATE_TOKENS[3])),
              prop("project.name", string(PRIVATE_TOKENS[4])),
              prop("Summary.Notes", string(PRIVATE_TOKENS[5]))]
    return p


OBJS = ('<?xml version="1.0"?>\n<Objs><Table Name="Tab.Three"><Axis Z.Enabled="0"/></Table>'
        '</Objs>')


def default_spec():
    return {
        "items": DEFAULT_ITEMS(),
        "enums": [(k, v) for k, v in ENUMS.items()],
        "groups": [(0, (0x000, 0x080)), (1, (0x080, 0x180)), (2, (0, 0))],
        "section_size": 0x180,
        "words": DEFAULT_WORDS(),
        "image_size": 0x180,
        "stores": [{"form": "A_wrapped"}],
        "guid": GUID,
        "fw_guid": "same",
        "board": 9,
        "system_version": "09.09.09.0009",
        "objs": OBJS,
        "private": False,
        "opaque": b"\x11\x22\x33\x44" * 4,
        "tuneconfig": None,          # bytes to override the rendered XML
        "payload_prefix": b"SYNHDR\x00\x00",
        "no_tuneconfig": False,
        "extra_xz": [],
        "wrap_depth": 0,
        "archive": False,
    }


def two_store_spec(**kw):
    s = default_spec()
    s["stores"] = [{"form": "A_wrapped"}, {"form": "B_plain", "committed": u32prop_raw(COMMITTED)}]
    s.update(kw)
    return s


def u32prop_raw(b):
    return rec(0x08, 1, 1, b)


def tuneconfig_payload(spec):
    xml = spec["tuneconfig"] if spec["tuneconfig"] is not None else tuneconfig_xml(spec)
    return spec["payload_prefix"] + xml + b"\x00SYNTAIL"


def build_tree(spec):
    image = make_image(spec["words"], spec["image_size"])
    stores = []
    for st in spec["stores"]:
        st = dict(st)
        if "image" not in st:
            st["image"] = image
        stores.append(store_rec(st, spec["groups"], spec["guid"]))
    fw_kids = []
    fwg = spec["guid"] if spec["fw_guid"] == "same" else spec["fw_guid"]
    if fwg is not None:
        fw_kids.append(leaf(0x44, fwg))
    if spec.get("fw_guid_extra") is not None:
        fw_kids.append(leaf(0x44, spec["fw_guid_extra"]))
    fw_kids.append(cont(0x30, [leaf(0x30, b"\x00\x00\x00\x01"), string("syn")], typ=2))
    if not spec["no_tuneconfig"]:
        tc = spec.get("tc_leaf")
        fw_kids.append(xz_leaf(tuneconfig_payload(spec)) if tc is None else tc(tuneconfig_payload(spec)))
    for p in spec["extra_xz"]:
        fw_kids.append(xz_leaf(p, x=0x2C))
    fw_kids += spec.get("extra_fw_leaves", [])
    fw = cont(0x05, [rec(0x04, 0, 3, b"fw"), blob(cont(0x05, fw_kids, typ=2))], typ=2, m2=0x14)
    blocks = [cont(0x09, default_props(spec) + spec.get("extra_props", []))]
    blocks += [cont(0x09, b) for b in spec.get("extra_blocks", [])]
    root = cont(0x0E, blocks + [cont(0x0F, [leaf(0x35, spec["opaque"])]),
                                cont(0x0D, stores), fw] + spec.get("extra_root", []))
    for _ in range(spec["wrap_depth"]):
        root = cont(0x01, [root])
    return root


def archive(tree, zdata=None, declared=None, tail=None):
    z = zlib.compress(tree) if zdata is None else zdata
    total = 20 + len(z)
    hdr = (b"\xff\xff\x00\x00" + b"Mo" + struct.pack(">H", 1) + b"\x00" + (20).to_bytes(3, "big")
           + struct.pack(">I", total - 16 if tail is None else tail)
           + struct.pack(">I", len(tree) if declared is None else declared))
    return hdr + z


def build(spec):
    t = build_tree(spec)
    return archive(t) if spec["archive"] else t


def spec(**kw):
    s = default_spec()
    s.update(kw)
    return s


def clone(s):
    return copy.deepcopy(s)


# ---------------------------------------------------------- references

UNITS_XML = b"""<?xml version="1.0"?>
<Quantities version="9.9">
 <Quantity Name="Angle">
  <Unit Symbol="rad"/>
  <Unit Symbol="deg"><SI2Unit Scalar="5.7295779e1"/><Alias Symbol="degree"/></Unit>
  <Unit Symbol="dBTDC"><SI2Unit Scalar="-5.7295779e1"/></Unit>
  <Unit Symbol="dADV"><SI2Unit Scalar="-5.7295779e1"/></Unit>
  <Unit Symbol="dRTD"><SI2Unit Scalar="5.7295779e1"/></Unit>
  <Unit Symbol="dATDC"><SI2Unit Scalar="5.7295779e1"/></Unit>
 </Quantity>
 <Quantity Name="Temperature">
  <Unit Symbol="K"/>
  <Unit Symbol="C"><SI2Unit Scalar="1" Offset="-273.15"/></Unit>
  <Unit Symbol="F"><SI2Unit Scalar="1.8" Offset="-459.67"/></Unit>
 </Quantity>
 <Quantity Name="Ratio">
  <Unit Symbol="ratio"/>
  <Unit Symbol="%"><SI2Unit Scalar="100"/></Unit>
  <Unit Symbol="%Trim"><SI2Unit Scalar="100" Offset="-100"/></Unit>
 </Quantity>
 <Quantity Name="AngularVelocity">
  <Unit Symbol="rad/s"/>
  <Unit Symbol="deg/s"><SI2Unit Scalar="5.7295779e1"/></Unit>
  <Unit Symbol="rpm"><SI2Unit Scalar="9.5492965855"/></Unit>
 </Quantity>
 <Quantity Name="Pressure">
  <Unit Symbol="Pa"/>
  <Unit Symbol="kPa"><SI2Unit Scalar="0.001"/></Unit>
 </Quantity>
</Quantities>
"""


def hardware_xml(board=9, extra_ecu="", ecu_extra="", devices=None):
    devs = devices if devices is not None else (
        '<device device_type="devA"><io_din index="1" io="X1"/><io_dout index="2" io="X2"/>'
        '<io_cfg index="3" io="G1"/><io_din index="4" io="X2"/></device>'
        '<device device_type="devB"><io_ain index="1" io="X1"/><io_ain index="2" io="X2"/></device>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<hardware major="09" minor="09" release="09">'
            '<device_types magic="\'A\'"><device_type id="devA" display="DevA" chan="8" magic="\'a\'"/>'
            '<device_type id="devB" display="DevB" chan="8" magic="\'b\'"/></device_types>'
            '<io_globals><io id="G1" display="Global Line 1"/></io_globals><ecus>'
            '<ecu id="e%d" display="SYN" board="%d">'
            '<io id="X1" display="Synthetic Input 1"><pin connector="A" position="3"/></io>'
            '<io id="X2" display="Synthetic Input 2"><pin connector="B" position="7"/></io>'
            '%s%s</ecu>%s</ecus></hardware>\n' % (board, board, ecu_extra, devs, extra_ecu)).encode("utf-8")


def m1sys(hw_xml, version="09.09.09.0009"):
    inner = cont(0x04, [cont(0x09, [prop("name", string(version))]),
                        cont(0x03, [cont(0x09, [prop("name", string("hardware.xml"))]),
                                    rec(0x07, 0, 1, hw_xml)])])
    return cont(0x04, [rec(0x04, 0, 3, b"sys"), blob(inner)])
