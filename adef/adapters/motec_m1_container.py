"""Bounded reader for the M1 package record container (motec-m1-pkg, M1-B).

Mandatory layer, standard library only. Owner decision D-1: this is ADEF's own
reader; Garage's motec_m1pkg is not imported (it stays a test-time
cross-check only).

Container format (evidence: M1-A report r2.3 section 2; Garage
formats/m1pkg_map.json):

  .m1pkg-archive  20-byte header, then one zlib stream
      +0x00 ff ff 00 00   magic       +0x04 "Mo"      +0x06 u16 format version
      +0x08 u8            +0x09 u24 header length (offset of the zlib stream)
      +0x0C u32 bytes from +0x10 to EOF   +0x10 u32 uncompressed size
  .m1pkg          the record tree itself

  record   "Mo" u16 magic2, u8 type, u8 subtype, u16 x, u32 length, payload,
           then padding to a 4-byte boundary.

Container classification is deterministic and strict (R-05):
  * A record whose magic2 low byte is 0x1F carries an XZ-compressed payload
    (observed on every XZ stream in the corpus) and is always a leaf.
  * type 1 or 2 with subtype 0 is otherwise a container. Its payload must tile exactly
    into records, or the package is refused as ``container_malformed``.
  * Any other record whose payload begins with "Mo" and tiles exactly is
    treated as an embedded tree (the embedded package and store blobs, which
    are x=0x07 leaves). String records (type 0, subtype 1, x 0) are never
    parsed, so private text cannot be pulled into structures (R-13).
  * Everything else is a leaf. A leaf's bytes are only returned through
    ``Tree.leaf_bytes()``, the single accessor every consumer uses, so tests
    can instrument exactly which leaves were read (N45).

Every limit is checked before the corresponding allocation or decompression
(R-05, N35, N40). ``LIMITS_VERSION`` names the constant set in provenance.

0.2.0 (M1-B corrective phase C1):
  * WI-01: one record budget per tree, taken as each record header is parsed
    in ``_top`` and ``_scan`` (including embedded trees), so no ``Node`` is
    constructed past ``records``; ``container_record_limit_exceeded``.
  * WI-04: every entry taking ``limits`` validates it first
    (``validate_limits``): exactly the m1-limits-2 key set, every value a
    positive ``int`` (``bool`` excluded). Otherwise ``ValueError("limits_invalid")``
    before any input is read. No module-level ``LIMITS`` is read except as a
    parameter default.
  * WI-14: after the last top-level record at most 3 trailing bytes, all zero;
    alignment padding between records must be zero (``container_malformed``).

0.2.0, C1-r2 (C1 amendment, final-plan amendment r3; owner-approved decision
register r3 and the unchanged rows of registers r1/r2):
  * OD-B1 r3 / OD-B2: ``validate_limits`` accepts only a plain ``dict`` with
    exactly the 21 m1-limits-2 keys, each an ``int`` in [1, native ceiling]
    (tier N), and returns a new plain dict that every entry rebinds to.
    ``admit_limits`` adds the tier-S configuration-admission estimate (model
    v2, all phases summed, <= ``SUPPORTED_PEAK_BYTES``); it is applied only at
    the public adapter entries ``extract``, ``extract_bytes`` and ``run``. The
    figure is an ESTIMATE, not a runtime memory guarantee.
  * OD-B3 r3: ``read_bounded`` / ``read_file``: one reader for the package
    input and every reference file (fstat pre-check, one preallocated buffer,
    short reads continued, change detection).
  * OD-B3 r3 / R2-F06: the archive is inflated from a memoryview of the input
    in 64 KiB pieces into one buffer preallocated at the declared size; no
    slice copy of the input is made.
  * OD-A6: ``Tree.leaf_view`` returns a read-only view of a leaf (recorded in
    ``reads`` exactly like ``leaf_bytes``, N45).
  * OD-X1 r3 / OD-X2: ``parse_xml_bounded`` is the single ElementTree entry
    for all three XML sites: DOCTYPE/ENTITY refusal, start-tag guard
    (``MAX_TAG_BYTES``), expat pre-scan (``xml_depth``, ``XML_NODES``), then
    ``ET.fromstring``.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat as _stat
import struct
import xml.etree.ElementTree as ET
import xml.parsers.expat as _expat
import zlib

MAGIC_ARCHIVE = b"\xff\xff\x00\x00"
M2_COMPRESSED = 0x1F
XZ_MAGIC = b"\xfd7zXZ\x00"
HDR = 12

LIMITS_VERSION = "m1-limits-2"
# Largest corpus figure in brackets; each limit has a margin over it.
LIMITS = {
    "input_bytes": 64 << 20,          # [~3.0 MB V06 import]
    "tree_bytes": 64 << 20,           # [~3.0 MB V06 archive tree]
    "tuneconfig_bytes": 64 << 20,     # [~15.7 MB]
    "depth": 32,                      # [about 14]
    "records": 200_000,               # [tens of thousands, incl. x=26 lists]
    "stores": 2,                      # [2] more is a refusal, not a limit
    "chunks_per_store": 64,           # [20]; equals the SecurityGroup count
    "image_bytes": 4 << 20,           # [309,276 B V06]
    "table_cells": 1 << 20,           # per table, all planes at MaxSites
    "reference_bytes": 16 << 20,      # [hardware.xml 1.66 MB, units.xml 55 KB]
    "m1sys_bytes": 32 << 20,          # [2.8 MB]
    "security_groups": 64,            # [64]
    "objs_prop_bytes": 4 << 20,       # [about 6.5 KB]
    # m1-limits-2 (plan r2 section 1, r3 section 2)
    "xz_dictionary_bytes": 32 << 20,  # [16 MiB LZMA2 dictionary]
    "xz_decoder_bytes": 48 << 20,     # liblzma memlimit for every decoder
    "reference_number_chars": 32,     # [15]
    "reference_exponent_abs": 30,     # [-7..10]
    "rational_digits": 40,            # [composed k 19 digits]
    "free_text_chars": 64,            # [32]
    # C1-r2 (OD-X1, OD-B5 r3); the key set stays m1-limits-2 (OD-V1 r2)
    "xml_depth": 64,                  # [25] document element = depth 1
    "table_cells_total": 2_097_152,   # [144,040 charged units, 2 images]
}
LIMIT_KEYS = frozenset(LIMITS)

# Tier N (OD-B1 r3): per-key native ceilings, checked at every entry. They
# guarantee representability at each native consumer, not resource safety.
CEILINGS = {
    "input_bytes": 1 << 30, "tree_bytes": 1 << 30, "tuneconfig_bytes": 1 << 30,
    "depth": 256, "records": 10 ** 9, "stores": 16, "chunks_per_store": 4096,
    "image_bytes": 256 << 20, "table_cells": 1 << 24, "reference_bytes": 256 << 20,
    "m1sys_bytes": 256 << 20, "security_groups": 4096, "objs_prop_bytes": 256 << 20,
    "xz_dictionary_bytes": 1 << 30, "xz_decoder_bytes": 1 << 30,
    "reference_number_chars": 1024, "reference_exponent_abs": 4000,
    "rational_digits": 4000, "free_text_chars": 4096,
    "xml_depth": 256, "table_cells_total": 1 << 26,
}
assert set(CEILINGS) == LIMIT_KEYS

# Fixed constants, not limits keys (OD-A3 r3, OD-A4, OD-X2, OD-X3, OD-K1)
XZ_STRUCTURE_STEPS = 65_536           # XZ framing steps per package [47]
XZ_STREAMS = 16                       # XZ leaves per firmware bundle [2]
XML_NODES = 1 << 20                   # elements + attributes per XML document [266,963]
MAX_TAG_BYTES = 1 << 16               # longest start / empty tag [214 B]
DICTIONARY_ITEMS = 1 << 16            # TuneConfig dictionary items [8,150]
SUPPORTED_PEAK_BYTES = 2 << 30        # tier-S admission figure (estimate, not a guarantee)

# Admission model v2 coefficients (r3 package 05 section 1; implementation-
# author measurements, E-7). Bytes per named unit.
MODEL_COEFFICIENTS = {
    "record": 168,        # package container record
    "m1sys_record": 181,  # m1sys container record
    "xml_node": 291,      # XML element or attribute (pre-scan node)
    "charged_unit": 151,  # decoded store x (body cell or addressed-axis site)
    "item": 5456,         # dictionary value item, through run()
}


def validate_limits(limits):
    """Tier N (OD-B1 r3, OD-B2). A programming error, not a refusal: raised
    before any input is read. Returns a NEW plain dict; callers rebind to it
    and use only that copy, so later caller mutation has no effect."""
    if type(limits) is not dict:
        raise ValueError("limits_invalid")
    keys = dict.keys(limits)
    if len(keys) != len(LIMIT_KEYS) or set(keys) != LIMIT_KEYS:
        raise ValueError("limits_invalid")
    out = {}
    for k in sorted(LIMIT_KEYS):
        v = dict.__getitem__(limits, k)
        if type(v) is not int or not 1 <= v <= CEILINGS[k]:
            raise ValueError("limits_invalid")
        out[k] = v
    return out


def admission_estimate(limits):
    """Model v2 configuration-admission ESTIMATE in bytes: phase 1 (parse)
    plus the non-shared terms of phase 3 (decode, items, enrichment), i.e.
    all phases summed. Not a runtime peak and not a guarantee (r3 package
    05 section 5 lists what it does not cover)."""
    limits = validate_limits(limits)
    k = MODEL_COEFFICIENTS
    et = k["xml_node"] * XML_NODES
    base = (limits["input_bytes"] + limits["tree_bytes"]
            + min(limits["records"], limits["tree_bytes"] // 12) * k["record"]
            + 2 * limits["stores"] * limits["image_bytes"])
    parse = (limits["tuneconfig_bytes"] + et
             + min(limits["xz_decoder_bytes"], limits["xz_dictionary_bytes"] + (1 << 20)))
    later = (limits["table_cells_total"] * k["charged_unit"] + DICTIONARY_ITEMS * k["item"]
             + limits["reference_bytes"] + et
             + limits["m1sys_bytes"]
             + min(limits["records"], limits["m1sys_bytes"] // 12) * k["m1sys_record"]
             + limits["objs_prop_bytes"] + et)
    return base + parse + later


def admit_limits(limits):
    """Tier S (OD-B1 r3): validate, then refuse a configuration whose
    estimate exceeds ``SUPPORTED_PEAK_BYTES`` (read at call time, so only the
    test-only tier-T context can raise it). Applied at the public adapter
    entries ``extract``, ``extract_bytes`` and ``run`` only."""
    limits = validate_limits(limits)
    if admission_estimate(limits) > SUPPORTED_PEAK_BYTES:
        raise ValueError("limits_invalid")
    return limits


def effective_configuration(limits):
    """OD-P2 provenance for test transcripts and exit evidence only (never in
    the canonical output): the effective limits and the fixed constants as
    canonical JSON, and its SHA-256."""
    limits = validate_limits(limits)
    doc = {"limits": limits,
           "constants": {"XZ_STRUCTURE_STEPS": XZ_STRUCTURE_STEPS, "XZ_STREAMS": XZ_STREAMS,
                         "XML_NODES": XML_NODES, "DICTIONARY_ITEMS": DICTIONARY_ITEMS,
                         "MAX_TAG_BYTES": MAX_TAG_BYTES,
                         "SUPPORTED_PEAK_BYTES": SUPPORTED_PEAK_BYTES},
           "limitsVersion": LIMITS_VERSION}
    text = json.dumps(doc, sort_keys=True, separators=(",", ":"))
    return text, hashlib.sha256(text.encode("ascii")).hexdigest()


# ------------------------------------------------------------ bounded reader

_READ_CHUNK = 1 << 16


class ReadRefusal(Exception):
    """``kind`` is "LIMIT" (larger than the limit) or "CHANGED" (the file
    changed while it was read). Callers map it to their own code."""

    def __init__(self, kind):
        super().__init__(kind)
        self.kind = kind


def _fill(f, buf, start, end):
    n = start
    with memoryview(buf) as mv:
        while n < end:
            with mv[n:min(end, n + _READ_CHUNK)] as part:
                k = f.readinto(part)
            if k is None:
                raise BlockingIOError("non-blocking read")
            if k == 0:
                break
            n += k
    return n


def read_bounded(f, limit, fstat=os.fstat):
    """OD-B3 r3 reader (r3 package 02 section D.1). ``f`` is an unbuffered
    binary file. Returns a ``bytearray`` of the file's bytes or raises
    ``ReadRefusal``. A regular file larger than ``limit`` is refused before
    any allocation; otherwise exactly one ``bytearray(size + 1)`` is filled
    by ``readinto`` (short reads continued, 0 is EOF) and shrunk in place.
    A truncation, growth or (size, mtime_ns) change during the read is
    "CHANGED" (growth past the limit is "LIMIT"). A non-regular file is read
    into ``bytearray(limit + 1)``; limit + 1 bytes is "LIMIT". Every view is
    released before the buffer is resized or returned. Residual: a content
    change that keeps both size and mtime cannot be detected."""
    s0 = fstat(f.fileno())
    if not _stat.S_ISREG(s0.st_mode):
        buf = bytearray(limit + 1)
        n = _fill(f, buf, 0, limit + 1)
        if n > limit:
            raise ReadRefusal("LIMIT")
        del buf[n:]
        return buf
    size = s0.st_size
    if size > limit:
        raise ReadRefusal("LIMIT")
    buf = bytearray(size + 1)
    n = _fill(f, buf, 0, size)
    if n < size:
        raise ReadRefusal("CHANGED")                 # truncated during the read
    grew = _fill(f, buf, size, size + 1) > size       # 1-byte probe
    s1 = fstat(f.fileno())
    if grew or s1.st_size != size or s1.st_mtime_ns != s0.st_mtime_ns:
        raise ReadRefusal("LIMIT" if s1.st_size > limit else "CHANGED")
    del buf[size:]
    return buf


def read_file(path, limit):
    with open(path, "rb", buffering=0) as f:
        return read_bounded(f, limit)


# ------------------------------------------------------------- bounded XML

_TAG = re.compile(rb'<(?:[^>"\']++|"[^"]*+"|\'[^\']*+\')*+>')
_SKIP = ((b"<!--", b"-->"), (b"<![CDATA[", b"]]>"), (b"<?", b"?>"))


def _tag_guard(xml, cap):
    """True if no start or empty tag is longer than ``cap`` bytes. One
    linear pass: comments, CDATA sections and processing instructions are
    skipped; quoted attribute values may contain '>'. An unterminated
    construct ends the scan: expat refuses such a document afterwards (the
    guard can only cause a refusal, never an admission)."""
    pos, n = 0, len(xml)
    while True:
        lt = xml.find(b"<", pos)
        if lt < 0:
            return True
        for opener, closer in _SKIP:
            if xml.startswith(opener, lt):
                e = xml.find(closer, lt + len(opener))
                if e < 0:
                    return True
                pos = e + len(closer)
                break
        else:
            m = _TAG.match(xml, lt)
            if m is None:
                return True
            if xml[lt + 1:lt + 2] != b"/" and m.end() - lt > cap:
                return False
            pos = m.end()
        if pos >= n:
            return True


class _Over(Exception):
    pass


def _prescan(xml, xml_depth):
    """Expat pre-scan with counter-only handlers: False at the first element
    (document order) deeper than ``xml_depth`` or whose running node count
    (elements + attributes) exceeds ``XML_NODES``; raises ``ExpatError`` for
    a malformed document at expat's error position."""
    st = [0, 0]

    def start(name, attrs):
        st[0] += 1
        st[1] += 1 + len(attrs) // 2
        if st[0] > xml_depth or st[1] > XML_NODES:
            raise _Over()

    def end(name):
        st[0] -= 1

    p = _expat.ParserCreate()
    p.ordered_attributes = True
    p.StartElementHandler, p.EndElementHandler = start, end
    try:
        p.Parse(xml, True)
    except _Over:
        return False
    return True


def parse_xml_bounded(xml, xml_depth, limit_error, bad_error):
    """The single ElementTree entry for every XML site (OD-X1 r3, OD-X2).
    ``limit_error`` / ``bad_error`` build the site's limit and unparseable
    exceptions. In order, before ``ET.fromstring``: DOCTYPE/ENTITY (bad),
    start tag longer than ``MAX_TAG_BYTES`` (limit), expat pre-scan (limit
    for depth or nodes, bad for a malformation; the first defect in document
    order decides)."""
    if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
        raise bad_error()
    if not _tag_guard(xml, MAX_TAG_BYTES):
        raise limit_error()
    try:
        ok = _prescan(xml, xml_depth)
    except _expat.ExpatError:
        raise bad_error() from None
    if not ok:
        raise limit_error()
    try:
        return ET.fromstring(xml)
    except ET.ParseError:
        raise bad_error() from None


class M1Refusal(Exception):
    """The whole snapshot is refused. ``code`` is the exact refusal code from
    the M1-B test specification; ``layer`` names the pipeline stage that
    raised it; ``copies`` carries per-copy codes for REFUSE-COPY outcomes.
    The message never contains a path, a name or package text."""

    def __init__(self, code, layer, copies=None):
        super().__init__(f"{layer}:{code}")
        self.code = code
        self.layer = layer
        self.copies = list(copies or [])


# ------------------------------------------------------------- holdout lock

_LOCK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "motec_m1_holdout_lock.json")


def load_holdout_lock(path=_LOCK_PATH):
    with open(path, "r", encoding="utf-8") as f:
        doc = json.load(f)
    return frozenset(h.lower() for h in doc["sha256"])


def check_holdout(sha256_hex, lock):
    """R-09 / N33: called on the whole-file SHA-256 before any unwrap,
    decompression or parse."""
    if sha256_hex.lower() in lock:
        raise M1Refusal("holdout_locked", "lock")


# ------------------------------------------------------------------- unwrap

def unwrap(data, limits=LIMITS):
    """Return (tree_bytes, container_kind). Bounded zlib for the archive form
    (N04, N40). The archive header's declared sizes must agree with the
    stream.

    C1-r2 (R2-F06): the compressed tail is read through a memoryview in
    64 KiB pieces (no slice copy of the input); the tree is written into one
    ``bytearray(want)`` (``want`` already checked <= ``tree_bytes``). Output
    beyond ``want`` is counted, never stored, so the codes are C1's:
    zlib error -> archive_unreadable; more than ``tree_bytes`` ->
    archive_limit_exceeded; stream not ended -> archive_truncated; bytes
    after the stream -> archive_trailing_data; length != want ->
    archive_truncated."""
    limits = validate_limits(limits)
    if len(data) > limits["input_bytes"]:
        raise M1Refusal("input_limit_exceeded", "container")
    if data[:4] == MAGIC_ARCHIVE:
        if len(data) < 20 or data[4:6] != b"Mo":
            raise M1Refusal("archive_unreadable", "container")
        start = int.from_bytes(data[9:12], "big")
        declared_tail = struct.unpack_from(">I", data, 12)[0]
        want = struct.unpack_from(">I", data, 16)[0]
        if start < 20 or start > len(data):
            raise M1Refusal("archive_unreadable", "container")
        if declared_tail != len(data) - 16:
            raise M1Refusal("archive_truncated", "container")
        if want > limits["tree_bytes"]:
            raise M1Refusal("archive_limit_exceeded", "container")
        return _inflate(data, start, want, limits["tree_bytes"]), "m1pkg-archive"
    if data[:2] == b"Mo":
        return data, "m1pkg"
    raise M1Refusal("container_not_m1", "container")


def _inflate(data, start, want, cap):
    out = bytearray(want)
    got = 0                                   # bytes produced (stored or counted)
    d = zlib.decompressobj()
    with memoryview(data) as mv:
        pos, end = start, len(mv)
        try:
            while not d.eof:
                if d.unconsumed_tail:
                    src = d.unconsumed_tail
                elif pos < end:
                    src = mv[pos:min(end, pos + _READ_CHUNK)]
                    pos += len(src)
                else:
                    src = b""
                room = cap + 1 - got
                piece = d.decompress(src, min(room, 1 << 20))
                if isinstance(src, memoryview):
                    src.release()
                if piece:
                    keep = min(len(piece), max(0, want - got))
                    if keep:
                        out[got:got + keep] = piece[:keep]
                    got += len(piece)
                    if got > cap:
                        raise M1Refusal("archive_limit_exceeded", "container")
                elif not src and not d.unconsumed_tail:
                    break                     # input exhausted, nothing pending
        except zlib.error:
            raise M1Refusal("archive_unreadable", "container") from None
        if not d.eof:
            raise M1Refusal("archive_truncated", "container")
        if d.unused_data or pos < end:
            raise M1Refusal("archive_trailing_data", "container")
    if got != want:
        raise M1Refusal("archive_truncated", "container")
    return out


# --------------------------------------------------------------- record tree

class Node:
    __slots__ = ("off", "m2", "type", "sub", "x", "len", "body", "children")

    def __init__(self, off, m2, typ, sub, x, ln):
        self.off, self.m2, self.type, self.sub, self.x, self.len = off, m2, typ, sub, x, ln
        self.body = off + HDR
        self.children = None          # list for containers, None for leaves

    @property
    def is_container(self):
        return self.children is not None

    @property
    def is_string(self):
        return self.type == 0 and self.sub == 1 and self.x == 0

    def walk(self):
        yield self
        if self.children:
            for c in self.children:
                yield from c.walk()


def _header(buf, off):
    return (struct.unpack_from(">H", buf, off + 2)[0], buf[off + 4], buf[off + 5],
            struct.unpack_from(">H", buf, off + 6)[0], struct.unpack_from(">I", buf, off + 8)[0])


def _scan(buf, off, end, take):
    """Records tiling [off, end) exactly. Returns a list, or None when the
    range is not a record sequence. Trailing alignment is allowed only up to
    the next 4-byte boundary, and every alignment byte must be zero (WI-14).
    ``take()`` is the tree's record budget, called before each ``Node`` is
    constructed (WI-01); it is the only way this function raises."""
    out = []
    while off < end:
        if end - off < HDR:
            # only alignment padding may remain
            return out if (end - off) < 4 and not any(buf[off:end]) else None
        if buf[off:off + 2] != b"Mo":
            return None
        m2, typ, sub, x, ln = _header(buf, off)
        if off + HDR + ln > end:
            return None
        take()
        out.append(Node(off, m2, typ, sub, x, ln))
        rec_end = off + HDR + ln
        off = rec_end + ((-rec_end) & 3)
        if any(buf[rec_end:min(off, end)]):
            return None                      # non-zero alignment padding
        if off > end:
            # alignment past the parent end is tolerated only if the record
            # ended exactly at end (no further record follows)
            return out if rec_end == end else None
    return out


class Tree:
    """The parsed record tree of one package (or of one .m1sys reference).

    ``reads`` records the offset of every leaf whose bytes were returned,
    for instrumentation (N45). ``count`` is the number of record headers
    parsed so far; it never exceeds ``limits["records"]`` (WI-01)."""

    def __init__(self, buf, limits=LIMITS, truncated_code="container_truncated"):
        limits = validate_limits(limits)
        self.buf = buf
        self.limits = limits
        self.reads = []
        self.count = 0
        self._max = limits["records"]
        top = self._top(truncated_code)
        self.roots = top
        for r in top:
            self._expand(r, 1)

    def _take(self):
        """One record header parsed: refuse before its Node would exceed the
        budget."""
        if self.count >= self._max:
            raise M1Refusal("container_record_limit_exceeded", "container")
        self.count += 1

    def _top(self, truncated_code):
        buf = self.buf
        if len(buf) < HDR or buf[:2] != b"Mo":
            raise M1Refusal("container_malformed", "container")
        out, off, end = [], 0, len(buf)
        while off < end:
            if end - off < HDR:
                # WI-14: after the last record at most 3 bytes may remain
                # (alignment), all zero
                if end - off > 3 or any(buf[off:end]):
                    raise M1Refusal("container_malformed", "container")
                break
            if buf[off:off + 2] != b"Mo":
                raise M1Refusal("container_malformed", "container")
            m2, typ, sub, x, ln = _header(buf, off)
            if off + HDR + ln > end:
                raise M1Refusal(truncated_code, "container")
            self._take()
            n = Node(off, m2, typ, sub, x, ln)
            out.append(n)
            rec_end = n.body + ln
            off = rec_end + ((-rec_end) & 3)
            if any(buf[rec_end:min(off, end)]):
                raise M1Refusal("container_malformed", "container")   # WI-14
        return out

    def _expand(self, node, depth):
        must = node.type in (1, 2) and node.sub == 0 and (node.m2 & 0xFF) != M2_COMPRESSED
        if node.m2 & 0xFF == M2_COMPRESSED:
            kids = None
        elif must:
            if depth > self.limits["depth"]:
                raise M1Refusal("container_depth_exceeded", "container")
            kids = _scan(self.buf, node.body, node.body + node.len, self._take)
            if kids is None:
                raise M1Refusal("container_malformed", "container")
        elif (not node.is_string and not (node.type == 0 and node.sub == 3)
              and node.len > HDR and self.buf[node.body:node.body + 2] == b"Mo"):
            kids = _scan(self.buf, node.body, node.body + node.len, self._take)
            if kids is not None and depth > self.limits["depth"]:
                raise M1Refusal("container_depth_exceeded", "container")
        else:
            kids = None
        node.children = kids
        if kids:
            for k in kids:
                self._expand(k, depth + 1)

    def leaf_bytes(self, node):
        """The only accessor for leaf payloads."""
        if node.is_container:
            raise ValueError("not a leaf")
        self.reads.append(node.off)
        with memoryview(self.buf) as mv:
            return bytes(mv[node.body:node.body + node.len])

    def leaf_view(self, node):
        """A read-only view of a leaf's payload, recorded in ``reads`` exactly
        like ``leaf_bytes`` (N45); no copy is made (OD-A6). The caller
        releases it."""
        if node.is_container:
            raise ValueError("not a leaf")
        self.reads.append(node.off)
        return memoryview(self.buf).toreadonly()[node.body:node.body + node.len]

    def walk(self):
        for r in self.roots:
            yield from r.walk()


def property_key(tree, node):
    """If ``node`` is a named property container (x=0x0A, exactly two
    children, the first a string leaf), return its key bytes, else None.
    Only the key leaf is read; the value leaf is read by the caller, and only
    for allowlisted keys (R-13)."""
    if node.x != 0x0A or not node.children or len(node.children) != 2:
        return None
    k = node.children[0]
    if not k.is_string or k.is_container:
        return None
    return tree.leaf_bytes(k).rstrip(b"\x00")


def sha256_hex(b):
    return hashlib.sha256(b).hexdigest()
