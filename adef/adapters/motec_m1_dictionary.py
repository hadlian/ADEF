"""Firmware dictionary (TuneConfig) for motec-m1-pkg (M1-B, mandatory layer).

The TuneConfig is an XZ-compressed XML document inside the package's firmware
bundle (root child x=0x05). It declares every item, its type, unit, enum and
Base/Offset address. It holds no calibration values (M1-A report section 3).

Located structurally: within the firmware bundle subtree, compressed leaves
(magic2 low byte 0x1F) whose payload is a 4-byte big-endian size followed by
an XZ stream. Exactly one must carry a <TuneConfig> root (R-05). From 0.2.0
(phase C1, WI-02 / WI-03): every XZ leaf is validated from its headers before
any decoder exists (see ``_xz_walk``); each is then peeked (4 KiB) by its own
memlimited decoder; only the single TuneConfig stream is decoded in full,
once, memlimited and bounded by its declared size.

Two identity hashes, as in M1-A (Grok amendment 2): the XML document alone
(``tuneConfigXmlSha256``, from "<?xml" to "</TuneConfig>") and the complete
decompressed payload (``tuneConfigPayloadSha256``).

Validation (refusal codes from the M1-B test specification):
  dictionary_missing, dictionary_ambiguous, dictionary_limit_exceeded,
  dictionary_unparseable (malformed XML, DOCTYPE/entity declarations, XZ
  structure, filter chain, liblzma error or size mismatch),
  xz_dictionary_limit_exceeded (static LZMA2 dictionary cap),
  xz_decoder_limit_exceeded (liblzma memlimit), dictionary_trailing_data
  (bytes after the stream footer), dictionary_duplicate_identity (N37),
  dictionary_sections_invalid (S-06; negative SectionGroups from 0.2.0).

C1-r2 (C1 amendment, final plan r3):
  - Candidates (OD-S2): compressed leaves whose body is at least 10 bytes
    with the XZ magic at [body+4, body+10). More than ``XZ_STREAMS`` is
    refused before any walk or decoder (xz_structure_limit_exceeded).
  - The static walk is a forward framing walk (OD-A1/A2): stream header,
    then each block (header, LZMA2 chunk headers, padding, check), the
    index compared record by record with the walked blocks, then the
    footer. There is no footer search. Trailing data is examined only after
    the stream is fully accepted; the 4-byte size prefix is compared last
    (OD-A5).
  - One structure-step budget per package (OD-A3 r3, ``XZ_STRUCTURE_STEPS``):
    a step per stream, block, LZMA2 chunk and index record, checked before
    it is charged; exhausted -> xz_structure_limit_exceeded.
  - Leaves are read through ``Tree.leaf_view`` (no copy); the TuneConfig is
    decoded into one preallocated buffer with an incremental payload
    SHA-256 (OD-A6).
  - XML goes through ``parse_xml_bounded`` (OD-X1 r3: depth ``xml_depth``,
    ``XML_NODES``, ``MAX_TAG_BYTES`` -> dictionary_limit_exceeded); the item
    walk is iterative in the same order; more than ``DICTIONARY_ITEMS``
    value items -> dictionary_limit_exceeded (OD-X3).
"""
from __future__ import annotations

import hashlib
import lzma
import struct
import zlib

from adef.adapters import motec_m1_container as _C
from adef.adapters.motec_m1_container import (
    LIMITS, M1Refusal, M2_COMPRESSED, XZ_MAGIC, sha256_hex, validate_limits)

SUPPORTED_TYPES = frozenset({"f32", "s32", "u32", "enum", "s32e7"})
TEMPLATE_KINDS = frozenset({"Constant", "CalibrationSchema", "CalibrationTable",
                            "CalibrationParameter", "IOCharacteristic",
                            "IOResourceConstant"})
VALUE_KINDS = frozenset({"Parameter", "IOResourceParameter", "Table"})
RUNTIME_KINDS = frozenset({"Channel", "CalibrationChannel"})


# --------------------------------------------------------------- XZ (C1-r2)
#
# C1-r2 (OD-A1, OD-A2 r2, OD-A3 r3, OD-A4, OD-A5, OD-A6 r2; r1 package 02
# section A, r2 02 section A.r2, r3 02 section A). Candidate leaves: magic2 low
# byte 0x1F, length >= 10, XZ magic at [body+4, body+10) inside the leaf
# (OD-S2). More than ``XZ_STREAMS`` candidates are refused before any walk or
# decoder. Each candidate is then walked ONCE, statically, by a forward
# framing walk that frames the stream the way liblzma's stream decoder does
# but reads framing headers only (no decompression, no dictionary, no
# decoder): stream header -> per block: header, LZMA2 chunk headers, block
# padding, check field -> index (compared record by record with the walked
# blocks) -> footer. Nothing is searched for, so footer-shaped bytes inside
# chunk data are never examined. Steps (streams + blocks + chunks + index
# records) are charged check-before-charge against one per-package budget
# ``XZ_STRUCTURE_STEPS`` (``xz_structure_limit_exceeded``). Precedence is
# stream order; trailing data is examined only after the whole stream is
# accepted; the size prefix is compared last. Static framing does not
# validate LZMA payload or block check values: that stays with liblzma in
# the peek and decode stages. Then one peek per candidate (4 KiB, memlimited,
# one decoder at a time) and the single full decode of the TuneConfig, from
# a view of the tree into one preallocated buffer, hashed incrementally.

_CHECK_SIZES = {0x00: 0, 0x01: 4, 0x04: 8, 0x0A: 32}   # the checks liblzma supports
_LZMA2 = 0x21
_PEEK = 4096
_CHUNK = 1 << 16
_DECODE_STEP = 1 << 20
_MEMLIMIT_MESSAGE = "Memory usage limit exceeded"      # pinned by X-04l


def _bad():
    return M1Refusal("dictionary_unparseable", "dictionary")


class _Work:
    """One package's XZ framing work. ``steps`` never exceeds ``budget``:
    a step is refused before it is charged (``Tree._take`` discipline)."""
    __slots__ = ("steps", "budget", "crc_bytes")

    def __init__(self, budget):
        self.steps, self.budget, self.crc_bytes = 0, budget, 0

    def step(self):
        if self.steps >= self.budget:
            raise M1Refusal("xz_structure_limit_exceeded", "dictionary")
        self.steps += 1


def _crc(view, a, b, work):
    work.crc_bytes += b - a
    return zlib.crc32(view[a:b]) & 0xFFFFFFFF


def _crc_ok(view, a, b, work):
    """CRC32 of view[a:b] equals the little-endian u32 at b."""
    if b + 4 > len(view):
        return False
    return _crc(view, a, b, work) == int.from_bytes(view[b:b + 4], "little")


def _vli(view, pos, end):
    """XZ variable-length integer at pos (at most 9 bytes, minimal encoding).
    Returns (value, next_pos) or None."""
    value = 0
    for i in range(9):
        if pos + i >= end:
            return None
        byte = view[pos + i]
        value |= (byte & 0x7F) << (7 * i)
        if not byte & 0x80:
            if byte == 0 and i > 0:
                return None
            return value, pos + i + 1
    return None


def _lzma2_dict_size(props):
    if props > 40:
        return None
    if props == 40:
        return 0xFFFFFFFF
    return (2 | (props & 1)) << (props // 2 + 11)


def _block_header(view, off, n, dict_cap, work):
    hsize = (view[off] + 1) * 4
    if off + hsize > n or not _crc_ok(view, off, off + hsize - 4, work):
        raise _bad()
    bflags = view[off + 1]
    if bflags & 0x3C:
        raise _bad()                                    # reserved flag bits
    pos, hend = off + 2, off + hsize - 4
    csize = usize = None
    if bflags & 0x40:
        r = _vli(view, pos, hend)
        if r is None or r[0] == 0:
            raise _bad()
        csize, pos = r
    if bflags & 0x80:
        r = _vli(view, pos, hend)
        if r is None:
            raise _bad()
        usize, pos = r
    filters = []
    for _ in range((bflags & 3) + 1):
        fid = _vli(view, pos, hend)
        if fid is None:
            raise _bad()
        psz = _vli(view, fid[1], hend)
        if psz is None or psz[1] + psz[0] > hend:
            raise _bad()                                # entry overruns the header
        filters.append((fid[0], bytes(view[psz[1]:psz[1] + psz[0]])))
        pos = psz[1] + psz[0]
    if any(view[pos:hend]):
        raise _bad()                                    # header padding
    # filter policy (OD-15 a): exactly one LZMA2 filter, props <= 40
    if len(filters) != 1 or filters[0][0] != _LZMA2 or len(filters[0][1]) != 1:
        raise _bad()
    size = _lzma2_dict_size(filters[0][1][0])
    if size is None:
        raise _bad()
    if size > dict_cap:
        raise M1Refusal("xz_dictionary_limit_exceeded", "dictionary")
    return hsize, csize, usize


def _lzma2_chunks(view, p, n, work):
    """Walk LZMA2 chunk headers from p (control byte and size fields only).
    Returns (end of the LZMA2 data, uncompressed total)."""
    need_reset, need_props, total = True, True, 0
    while True:
        work.step()
        if p >= n:
            raise _bad()
        c = view[p]
        if c == 0x00:
            return p + 1, total
        if c >= 0xE0 or c == 0x01:
            need_props, need_reset = True, False
        elif need_reset:
            raise _bad()                                # first chunk must reset the dictionary
        if c >= 0x80:
            if p + 5 > n:
                raise _bad()
            u = ((c & 0x1F) << 16) + (view[p + 1] << 8) + view[p + 2] + 1
            cs = (view[p + 3] << 8) + view[p + 4] + 1
            q = p + 5
            if c >= 0xC0:
                if q >= n:
                    raise _bad()
                pr = view[q]
                if pr > 224 or (pr % 9) + (pr // 9) % 5 > 4:
                    raise _bad()                        # lc + lp <= 4
                need_props = False
                q += 1
            elif need_props:
                raise _bad()
            p = q + cs
        else:
            if c > 0x02:
                raise _bad()
            if p + 3 > n:
                raise _bad()
            u = (view[p + 1] << 8) + view[p + 2] + 1
            p = p + 3 + u
        total += u
        if p > n:
            raise _bad()


def _xz_walk(blob, limits, work=None):
    """Static forward framing walk of one compressed-leaf payload (a 4-byte
    big-endian size prefix, then one XZ stream; any bytes-like object). No
    decoder is created. Returns the declared uncompressed size."""
    limits = validate_limits(limits)
    if work is None:
        work = _Work(_C.XZ_STRUCTURE_STEPS)
    work.step()                                         # the stream itself (OD-A3 r3)
    if len(blob) < 4:
        raise _bad()
    with memoryview(blob) as whole:
        view = whole[4:]
        try:
            return _walk_stream(blob, view, limits, work)
        finally:
            view.release()


def _walk_stream(blob, view, limits, work):
    limits = _C.validate_limits(limits)
    n = len(view)
    if n < 32 or bytes(view[:6]) != XZ_MAGIC or not _crc_ok(view, 6, 8, work):
        raise _bad()
    flags = bytes(view[6:8])
    if flags[0] != 0 or flags[1] not in _CHECK_SIZES:
        raise _bad()
    check = _CHECK_SIZES[flags[1]]
    off, recs, total = 12, [], 0
    while True:                                         # blocks
        if off >= n:
            raise _bad()
        if view[off] == 0x00:
            break                                       # index indicator
        if len(recs) >= limits["records"]:
            raise _bad()                                # C1's index-record limit, block side
        work.step()
        hsize, csize, usize = _block_header(view, off, n, limits["xz_dictionary_bytes"], work)
        data = off + hsize
        lend, utot = _lzma2_chunks(view, data, n, work)
        comp = lend - data
        if csize is not None and csize != comp:
            raise _bad()
        if usize is not None and usize != utot:
            raise _bad()
        pad = (-comp) & 3
        if lend + pad + check > n or any(view[lend:lend + pad]):
            raise _bad()                                # block padding
        recs.append((hsize + comp + check, utot))
        total += utot
        off = lend + pad + check
    # index, compared record by record with the walked blocks
    istart = off
    r = _vli(view, off + 1, n)
    if r is None or r[0] > limits["records"] or r[0] != len(recs):
        raise _bad()
    pos = r[1]
    for unpadded, uncompressed in recs:
        work.step()
        a = _vli(view, pos, n)
        if a is None or a[0] != unpadded:
            raise _bad()
        b = _vli(view, a[1], n)
        if b is None or b[0] != uncompressed:
            raise _bad()
        pos = b[1]
    pad = (-(pos - istart)) & 3
    if pos + pad + 4 > n or any(view[pos:pos + pad]):
        raise _bad()
    if not _crc_ok(view, istart, pos + pad, work):
        raise _bad()
    iend = pos + pad + 4
    # footer
    if iend + 12 > n:
        raise _bad()
    if _crc(view, iend + 4, iend + 10, work) != int.from_bytes(view[iend:iend + 4], "little"):
        raise _bad()
    if bytes(view[iend + 4:iend + 8]) != struct.pack("<I", (iend - istart) // 4 - 1):
        raise _bad()
    if bytes(view[iend + 8:iend + 10]) != flags or bytes(view[iend + 10:iend + 12]) != b"YZ":
        raise _bad()
    if iend + 12 != n:
        raise M1Refusal("dictionary_trailing_data", "dictionary")
    declared = struct.unpack_from(">I", blob, 0)[0]
    if declared != total:
        raise _bad()                                    # size prefix vs index (last)
    return declared


def _lzma_error(e):
    if str(e) == _MEMLIMIT_MESSAGE:
        return M1Refusal("xz_decoder_limit_exceeded", "dictionary")
    return _bad()


def _peek(blob, limits):
    """The first 4 KiB of one stream, from its own memlimited decoder,
    which is dropped on return."""
    limits = validate_limits(limits)
    with memoryview(blob) as whole:
        view = whole[4:]
        d = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=limits["xz_decoder_bytes"])
        out, pos = b"", 0
        try:
            while len(out) < _PEEK and not d.eof:
                if d.needs_input:
                    if pos >= len(view):
                        break
                    chunk, pos = view[pos:pos + _CHUNK], pos + _CHUNK
                else:
                    chunk = b""
                out += d.decompress(chunk, max_length=_PEEK - len(out))
        except lzma.LZMAError as e:
            raise _lzma_error(e) from None
        finally:
            view.release()
    return out


def _decode(blob, declared, limits):
    """The one full decode: memlimited, written into one preallocated buffer
    of declared + 1 bytes (each call <= 1 MiB of output), hashed as it is
    written. The declared size must be reached exactly at end of stream with
    no data left. Returns (payload SHA-256 hex, XML trimmed in place)."""
    limits = validate_limits(limits)
    out = bytearray(declared + 1)
    h = hashlib.sha256()
    got, pos = 0, 0
    with memoryview(blob) as whole:
        view = whole[4:]
        n = len(view)
        d = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=limits["xz_decoder_bytes"])
        try:
            while not d.eof:
                if d.needs_input:
                    if pos >= n:
                        break
                    chunk, pos = view[pos:pos + _CHUNK], pos + _CHUNK
                else:
                    chunk = b""
                part = d.decompress(chunk, max_length=min(declared + 1 - got, _DECODE_STEP))
                out[got:got + len(part)] = part
                h.update(part)
                got += len(part)
                if got > declared:
                    break
        except lzma.LZMAError as e:
            raise _lzma_error(e) from None
        finally:
            view.release()
        if got > limits["tuneconfig_bytes"]:
            raise M1Refusal("dictionary_limit_exceeded", "dictionary")
        if not d.eof or got != declared:
            raise _bad()
        if d.unused_data or pos < n:
            raise M1Refusal("dictionary_trailing_data", "dictionary")
    del out[declared:]
    i = out.find(b"<?xml")
    j = out.find(b"</TuneConfig>", i if i >= 0 else 0)
    if i < 0 or j < 0:
        raise M1Refusal("dictionary_unparseable", "dictionary")
    del out[j + len(b"</TuneConfig>"):]
    del out[:i]
    return h.hexdigest(), out


def xz_candidates(tree, firmware_bundle):
    """Compressed leaves of the firmware bundle, in tree order (OD-S2): only
    bytes inside each leaf are read."""
    out = []
    for n in firmware_bundle.walk():
        if n.is_container or (n.m2 & 0xFF) != M2_COMPRESSED or n.len < 10:
            continue
        if tree.buf[n.body + 4:n.body + 10] != XZ_MAGIC:
            continue
        out.append(n)
    return out


def locate_tuneconfig(tree, firmware_bundle, limits=LIMITS):
    """Returns (tuneConfigPayloadSha256 hex, TuneConfig XML as a bytearray).
    Refusal precedence (OD-A5): stream cap; static walks in tree order (the
    first refusal wins); peeks one decoder at a time (a second candidate is
    ``dictionary_ambiguous``); ``dictionary_missing``; declared size;
    the single full decode."""
    limits = validate_limits(limits)
    leaves = xz_candidates(tree, firmware_bundle)
    if len(leaves) > _C.XZ_STREAMS:
        raise M1Refusal("xz_structure_limit_exceeded", "dictionary")
    work = _Work(_C.XZ_STRUCTURE_STEPS)
    declared = []
    for n in leaves:
        with tree.leaf_view(n) as v:
            declared.append(_xz_walk(v, limits, work))
    found = None
    for n, size in zip(leaves, declared):
        with tree.leaf_view(n) as v:
            head = _peek(v, limits)
        if b"<TuneConfig" in head:
            if found is not None:
                raise M1Refusal("dictionary_ambiguous", "dictionary")
            found = (n, size)
    if found is None:
        raise M1Refusal("dictionary_missing", "dictionary")
    n, size = found
    if size > limits["tuneconfig_bytes"]:
        raise M1Refusal("dictionary_limit_exceeded", "dictionary")
    with tree.leaf_view(n) as v:
        return _decode(v, size, limits)


def _parse_xml(xml, xml_depth):
    """OD-X1 r3: the bounded XML entry with the TuneConfig site's codes."""
    return _C.parse_xml_bounded(
        xml, xml_depth,
        lambda: M1Refusal("dictionary_limit_exceeded", "dictionary"),
        lambda: M1Refusal("dictionary_unparseable", "dictionary"))


def _int(s, base=10):
    try:
        return int(s, base)
    except (TypeError, ValueError):
        return None


def _float(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def _addr(v):
    a = v.find("Address") if v is not None else None
    if a is None:
        return None, None
    base = _int(a.get("Base"))
    off = a.get("Offset")
    # Offsets are hexadecimal in the TuneConfig; a leading '-' is preserved
    # so that a negative offset is rejected downstream, never wrapped (N34).
    return base, (_int(off, 16) if off else None)


def _validator(p):
    vd = p.find("Validator") if p is not None else None
    if vd is None:
        return None
    out = {}
    for k in ("Min", "Max"):
        e = vd.find(k)
        f = _float(e.get("Value")) if e is not None and e.get("Enabled") == "1" else None
        if f is not None and (f != f or f in (float("inf"), float("-inf"))):
            out["nonfiniteBound"] = True       # never emitted as a bare token (R-24)
            f = None
        out[k.lower()] = f
    return out


def _value_meta(v):
    base, off = _addr(v)
    return {"type": v.get("Type"), "unit": v.get("Unit"),
            "enumId": v.get("EnumID"), "base": base, "offset": off}


# The TuneConfig's "Enable" tag group: items whose value switches a feature
# or an I/O resource on or off.
ENABLE_TAGS = ("Feature", "Resource")


def parse(xml, limits=LIMITS):
    """Return the dictionary: enums, items (document order), sections and
    the declared identity (Project/TargetModel attributes only).

    C1-r2: the XML passes the bounded entry first (OD-X1 r3, OD-X2); the
    item walk is iterative, in C1's exact document order (OD-B4 r2); at most
    ``DICTIONARY_ITEMS`` items, refused before the next is added (OD-X3)."""
    limits = validate_limits(limits)
    root = _parse_xml(xml, limits["xml_depth"])
    if root.tag != "TuneConfig":
        raise M1Refusal("dictionary_unparseable", "dictionary")

    enums = {}
    for e in root.iter("Enum"):
        eid = e.get("ID")
        if eid in enums:
            raise M1Refusal("dictionary_duplicate_identity", "dictionary")
        items = {}
        for i in e.findall("EnumItem"):
            v = _int(i.get("Value"), 0)
            if v is None:
                raise M1Refusal("dictionary_unparseable", "dictionary")
            if v in items:
                raise M1Refusal("dictionary_duplicate_identity", "dictionary")
            items[v] = i.get("Name")
        enums[eid] = {"name": e.get("Name"), "items": items}

    items, seen = [], set()

    def add(ent):
        if len(items) >= _C.DICTIONARY_ITEMS:
            raise M1Refusal("dictionary_limit_exceeded", "dictionary")
        if ent["path"] in seen:
            raise M1Refusal("dictionary_duplicate_identity", "dictionary")
        seen.add(ent["path"])
        items.append(ent)

    channel_display = {}
    fixed_io, enable_tags = {}, {}     # path -> fixed I/O id; path -> [Feature|Resource]

    # explicit stack of (child iterator, path tuple): pre-order, document order
    stack = [(iter(root), ())]
    while stack:
        children, path = stack[-1]
        c = next(children, None)
        if c is None:
            stack.pop()
            continue
        if not c.tag.startswith("BuiltIn."):
            if c.tag not in ("Properties", "Enum", "Security", "System", "Strings"):
                stack.append((iter(c), path))
            continue
        name = c.get("Name")
        p = path + (name,) if name else path
        props = c.find("Properties")
        kind = c.tag[len("BuiltIn."):]
        ent = {"kind": kind, "path": ".".join(p),
               "itemValue": props.get("ItemValue") if props is not None else None}
        if props is not None:
            tags = [t for t in (props.findtext("Tags") or "").strip().split(",") if t in ENABLE_TAGS]
            if tags:
                enable_tags[ent["path"]] = tags
            if kind == "IOResourceConstant":
                const = props.find("Value/Constant")
                if const is not None and const.get("Value"):
                    fixed_io[ent["path"]] = const.get("Value")
            loc = props.find("DefaultLocale")
            if loc is not None:
                disp = {k: loc.get(k) for k in ("DisplayUnit", "DisplayDPS") if loc.get(k)}
                if disp:
                    ent["display"] = disp
            if kind in ("Table", "CalibrationTable"):
                axes = {}
                for role in ("Body", "X", "Y", "Z"):
                    ax = props.find(role)
                    if ax is None:
                        continue
                    v = ax.find("Value")
                    meta = _value_meta(v) if v is not None else {
                        "type": None, "unit": None, "enumId": None, "base": None, "offset": None}
                    meta["maxSites"] = _int(ax.get("MaxSites"))
                    meta["input"] = ax.get("ItemInput")
                    meta["validator"] = _validator(ax)
                    axes[role.lower()] = meta
                ent["axes"] = axes
                add(ent)
            elif kind in RUNTIME_KINDS:
                v = props.find("Value")
                if v is not None and ent.get("display"):
                    channel_display[ent["path"]] = (v.get("Unit"), ent["display"])
            else:
                v = props.find("Value")
                if v is not None:
                    ent.update(_value_meta(v))
                    ent["validator"] = _validator(props)
                    add(ent)
                elif kind == "CalibrationSchema":
                    add(ent)
        sub = c.find("Items")
        if sub is not None:
            stack.append((iter(sub), p))

    # Section .ecu_cal and its SecurityGroups (S-06)
    secs = [s for s in root.iter("Section") if s.get("Name") == ".ecu_cal"]
    if len(secs) != 1 or secs[0].get("Base") != "0":
        raise M1Refusal("dictionary_sections_invalid", "dictionary")
    sec = secs[0]
    size = _int(sec.get("Size"), 0)
    groups = {}
    for g in sec.iter("SectionGroup"):
        idx, start, end = (_int(g.get("SecurityGroupIndex")), _int(g.get("Start"), 0),
                           _int(g.get("End"), 0))
        if (idx is None or start is None or end is None or idx < 0 or start < 0
                or end < start or idx in groups):           # WI-14: no negative group
            raise M1Refusal("dictionary_sections_invalid", "dictionary")
        groups[idx] = (start, end)
    if (size is None or not groups or len(groups) > limits["security_groups"]
            or sum(b - a for a, b in groups.values()) != size):
        raise M1Refusal("dictionary_sections_invalid", "dictionary")

    ident = {}
    for e in root.iter("TargetModel"):
        ident.setdefault("targetModel", e.get("DisplayID"))
        ident.setdefault("targetBoard", e.get("Board"))
    ident["fileVersion"] = root.get("FileVersion")

    # tables take their display metadata from their output channel
    for it in items:
        if it["kind"] == "Table":
            ch = channel_display.get(it["path"] + ".Value")
            if ch:
                it["display"] = ch[1]
                it["displayStoredUnit"] = ch[0]
    return {"enums": enums, "items": items, "groups": groups, "sectionSize": size,
            "identity": ident, "channelDisplay": channel_display,
            "fixedIo": fixed_io, "enableTags": enable_tags}


def load(tree, firmware_bundle, limits=LIMITS):
    limits = validate_limits(limits)
    payload_sha, xml = locate_tuneconfig(tree, firmware_bundle, limits)
    d = parse(xml, limits)
    d["tuneConfigXmlSha256"] = sha256_hex(xml)
    d["tuneConfigPayloadSha256"] = payload_sha
    return d
