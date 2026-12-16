#!/usr/bin/env python3
"""M1-B C1-r2 (C1 amendment) Y-series: tests and runner (OD-T1 r2).

Implements the Y rows of the C1 amendment test specification: r1
(03_TEST-SPEC-C1-r2.md), r3 (05_TEST-SPEC-Y-SERIES-r3.md) and r4
(04_Y-SERIES-r4-AND-ACCEPTANCE-r3.md). The accepted M1 test files are not
modified; this module has its own runner and its own frozen required-result
manifest (tests/m1_amendment_required.json). The combined gate
(tests/m1_c1r2_gate.py) checks the result set against that manifest.

Every fixture is synthetic (tests/m1_synth.py, tests/m1_amendment_fixtures.py);
corpus rows (Y-31, Y-40e) read the local corpus by SHA-256 through the
accepted runner's loader, which refuses the holdout lock and H1/H2.

Result statuses: PASS, FAIL, HARNESS (a premise could not be established),
SKIP (never expected). Wall time is never asserted. Each transcript records
the effective configuration (limits + fixed constants, canonical JSON) and
its SHA-256 (Y-93, OD-P2); a test that runs a non-default configuration
records that configuration's digest in its own line.

Usage:
    python tests/m1_amendment_tests.py [--json OUT] [--only Y-07a,Y-22b]
"""
from __future__ import annotations

import ast
import collections
import contextlib
import gc
import hashlib
import inspect
import io
import json
import lzma
import os
import pathlib
import stat as ST
import struct
import sys
import tempfile
import time
import tracemalloc
import types
import weakref
import xml.parsers.expat as _expat
import zlib
from types import MappingProxyType

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

import run_motec_m1_tests as H                      # noqa: E402  (registers the accepted helpers)
import m1_corrective_tests as T                     # noqa: E402
import m1_synth as M                                # noqa: E402
import m1_amendment_fixtures as F                   # noqa: E402
from adef.core.envelope import canonical_bytes  # noqa: E402

A, C, D, S, V, R = T.A, T.C, T.D, T.S, T.A.V, H.R
MiB, GiB = 1 << 20, 1 << 30
TMP = pathlib.Path(tempfile.mkdtemp(prefix="adef-m1-y-"))
Y = []
RESULTS = []


class Harness(Exception):
    """The test could not establish its premise (never a PASS)."""


def y(tid, label):
    def deco(f):
        Y.append((tid, label, f))
        return f
    return deco


def LIM(**over):
    return T.LIM(**over)


def cfg(lim):
    """Short provenance of a non-default configuration (OD-P2)."""
    return "cfg " + C.effective_configuration(lim)[1][:16]


def write(name, data):
    p = TMP / name
    p.write_bytes(data)
    return str(p)


@contextlib.contextmanager
def patched(obj, name, value):
    old = getattr(obj, name)
    setattr(obj, name, value)
    try:
        yield
    finally:
        setattr(obj, name, old)


@contextlib.contextmanager
def tier_t(budget):
    """Tier T (OD-B1 r3): a trusted in-process diagnostic override of the
    tier-S admission figure. Only this test module uses it."""
    with patched(C, "SUPPORTED_PEAK_BYTES", budget):
        yield


def outcome(b, limits=None, refs=None):
    """("items", items, counts, warnings) / ("refused", code) / ("raised", repr)."""
    try:
        items, counts, warns, _ = A.extract_bytes(b, references=refs, limits=limits or LIM())
        return ("items", items, counts, warns)
    except C.M1Refusal as e:
        return ("refused", e.code)
    except Exception as e:                                   # noqa: BLE001
        return ("raised", f"{type(e).__name__}: {e}")


def code_of(o):
    return "extracted" if o[0] == "items" else o[1]


def canon(items, mandatory_only=False):
    """SHA-256 of the canonical encoding of an item list (every field)."""
    rows = [dict(id=i.id, level=i.level, kind=i.kind, value=i.value, meta=i.meta,
                 provenance=i.provenance, unit=i.unit, warnings=list(i.warnings))
            for i in items if not (mandatory_only and i.level.startswith("enrichment"))]
    return hashlib.sha256(canonical_bytes({"items": rows})).hexdigest()


def mand_digest(o):
    """Digest of the mandatory part of an outcome (items not from enrichment)."""
    return canon(o[1], mandatory_only=True)


def peak(fn):
    gc.collect()
    tracemalloc.start()
    try:
        r = fn()
    except Exception as e:                                   # noqa: BLE001
        r = e
    pk = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return r, pk


def xz_leaf_rec(blob, x=0x2C):
    return M.leaf(x, blob, typ=2, sub=1, m2=0x1F)


def pkg_extra(*blobs, **kw):
    return M.build(M.spec(extra_fw_leaves=[xz_leaf_rec(b) for b in blobs], **kw))


def pkg_tc(blob, **kw):
    """The fixture as the TuneConfig leaf itself."""
    s = M.spec(**kw)
    s["tc_leaf"] = lambda p: M.leaf(0x2D, blob, typ=2, sub=1, m2=0x1F)
    return M.build(s)


def fw_of(b, lim=None):
    lim = lim or LIM()
    buf = C.unwrap(b, lim)[0]
    t = C.Tree(buf, lim)
    root = S.find_package_root(t)
    return t, [c for c in root.children if c.x == 0x05][0]


class WorkRec(D._Work):
    """Records every package work counter created (max_seen instrumentation)."""
    made = []

    def __init__(self, budget):
        super().__init__(budget)
        WorkRec.made.append(self)


class Counters:
    """W_crc (bytes given to the dictionary module's crc32), W_py (line
    events in motec_m1_dictionary.py, stopped past ``cap``), decoders."""

    def __init__(self, cap=200_000):
        self.cap = cap

    def __enter__(self):
        self.crc = 0
        self.lines = 0
        self.stopped = False
        real = zlib.crc32

        def crc32(b, *a):
            self.crc += len(b)
            return real(b, *a)
        self._old_zlib = D.zlib
        D.zlib = types.SimpleNamespace(crc32=crc32)
        target = D.__file__

        def tracer(frame, event, arg):
            if frame.f_code.co_filename != target:
                return None

            def local(frame, event, arg):
                if event == "line":
                    self.lines += 1
                    if self.lines > self.cap:
                        self.stopped = True
                        raise RuntimeError("W_py cap exceeded")
                return local
            return local
        self._xz = T.XZCount().__enter__()
        WorkRec.made = []
        self._work = patched(D, "_Work", WorkRec)
        self._work.__enter__()
        sys.settrace(tracer)
        return self

    def __exit__(self, *exc):
        sys.settrace(None)
        self._work.__exit__(None, None, None)
        self._xz.__exit__(None, None, None)
        D.zlib = self._old_zlib
        self.decoders = self._xz.made
        self.full = self._xz.full
        self.steps = max((w.steps for w in WorkRec.made), default=0)
        return False


def locate_counted(b, lim=None, cap=200_000):
    lim = lim or LIM()
    t, fw = fw_of(b, lim)
    with Counters(cap) as c:
        try:
            D.locate_tuneconfig(t, fw, lim)
            r = "returned"
        except C.M1Refusal as e:
            r = e.code
        except RuntimeError as e:
            r = "stopped" if c.stopped else f"RuntimeError: {e}"
    return r, c


def walk(blob, lim=None, budget=None):
    """The static walk of one leaf blob with its own work counter."""
    lim = lim or LIM()
    w = D._Work(C.XZ_STRUCTURE_STEPS if budget is None else budget)
    try:
        return ("accepted", D._xz_walk(blob, lim, w)), w
    except C.M1Refusal as e:
        return ("refused", e.code), w


def need_valid(stream_bytes, expect_len=None):
    o = F.oracle(stream_bytes)
    if o[0] != "ok" or (expect_len is not None and o[1] != expect_len):
        raise Harness(f"fixture not a valid single stream for liblzma: {o}")
    return o[1]


# ================================================================== XZ (A)

@y("Y-01a", "AG embedded 4-aligned CRC-valid footer inside an uncompressed chunk -> accepted, declared 45")
def y01a():
    blob, payload = F.ag_embedded_footer()
    need_valid(blob[4:], len(payload))
    (st, w) = walk(blob)
    o = outcome(pkg_extra(blob))
    return st == ("accepted", 45) and code_of(o) == "extracted", f"walk {st}; pipeline {code_of(o)}"


@y("Y-01b", "AUTHOR-NEW-01 consistent embedded index+footer -> accepted")
def y01b():
    blob, payload = F.consistent_embedded_stream_end()
    need_valid(blob[4:], len(payload))
    st, _ = walk(blob)
    o = outcome(pkg_extra(blob))
    return st == ("accepted", len(payload)) and code_of(o) == "extracted", f"walk {st}; pipeline {code_of(o)}"


@y("Y-01c", "20,000 aligned embedded footers -> accepted; W_crc <= n; W_py <= 20,000")
def y01c():
    blob = F.many_embedded_footers(20000)
    need_valid(blob[4:])
    alone = pkg_extra()
    r0, c0 = locate_counted(alone)
    r, c = locate_counted(pkg_extra(blob))
    crc_leaf, lines_leaf = c.crc - c0.crc, c.lines - c0.lines
    ok = r == "returned" and crc_leaf <= len(blob) and lines_leaf <= 20000
    return ok, (f"locate {r}; fixture n={len(blob):,}; W_crc(fixture)={crc_leaf:,}; W_py(fixture)={lines_leaf:,} "
                f"(package total W_py {c.lines:,}, steps {c.steps})")


@y("Y-01d", "Grok's build_decodable(0) (hashes and 13-byte liblzma output asserted first) -> accepted, declared 13; permanent positive regression")
def y01d():
    blob, _ = F.build_decodable(0)
    s = blob[4:]
    if hashlib.sha256(s).hexdigest() != F.GROK_STREAM_SHA or hashlib.sha256(blob).hexdigest() != F.GROK_PREFIXED_SHA:
        raise Harness("Grok fixture hashes differ")
    d = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
    out = d.decompress(s)
    if not (len(out) == 13 and d.eof and not d.unused_data):
        raise Harness("liblzma premise failed")
    st, w = walk(blob)
    o = outcome(pkg_extra(blob))
    ok = st == ("accepted", 13) and w.crc_bytes <= len(blob) and code_of(o) == "extracted"
    return ok, f"walk {st}; steps {w.steps}; crc bytes {w.crc_bytes} (n={len(blob)}); pipeline {code_of(o)}"


def _attack(blob, want="dictionary_unparseable"):
    alone = pkg_extra()
    _, c0 = locate_counted(alone)
    r, c = locate_counted(pkg_extra(blob))
    crc_leaf, lines_leaf = c.crc - c0.crc, c.lines
    ok = r == want and crc_leaf <= len(blob) and lines_leaf <= 20000 and c.decoders == 0
    return ok, (f"locate {r}; n={len(blob):,}; W_crc(fixture)={crc_leaf:,}; W_py={lines_leaf:,}; "
                f"decoders {c.decoders}")


@y("Y-02a", "F-01: 4 MiB zero region + 400 crafted footers -> dictionary_unparseable; W_crc <= n; W_py <= 20,000")
def y02a():
    return _attack(F.crafted(4, 400))


@y("Y-02b", "VLI-bypass index x 200 footers -> dictionary_unparseable; W_crc <= n; W_py <= 20,000")
def y02b():
    return _attack(F.vli_bypass(200))


@y("Y-02c", "valid stream with K = 16 far-pointing embedded footers -> accepted; W_crc <= n")
def y02c():
    blob = F.far_footers(16)
    need_valid(blob[4:])
    _, c0 = locate_counted(pkg_extra())
    r, c = locate_counted(pkg_extra(blob, ), lim=LIM())
    crc_leaf = c.crc - c0.crc
    return r == "returned" and crc_leaf <= len(blob), f"locate {r}; n={len(blob):,}; W_crc(fixture)={crc_leaf:,}"


@y("Y-03a", "F-02: 'YZ' x 2 Mi (4 MiB) -> dictionary_unparseable; W_py <= 20,000")
def y03a():
    return _attack(struct.pack(">I", 0) + F.stream_header(1) + b"YZ" * (2 << 20))


@y("Y-03b", "aligned flags + 'YZ' x 1 Mi (4 MiB) -> dictionary_unparseable; W_py <= 20,000")
def y03b():
    return _attack(struct.pack(">I", 0) + F.stream_header(1) + b"\x00\x01YZ" * (1 << 20))


@y("Y-04a", "AUTHOR-NEW-02 EOF-masking construct -> dictionary_trailing_data as the TuneConfig leaf and as an extra leaf")
def y04a():
    blob, s1 = F.eof_masking_construct()
    if F.oracle(blob[4:])[0] != "trailing":
        raise Harness("liblzma does not see trailing data")
    a = code_of(outcome(pkg_tc(blob)))
    b = code_of(outcome(pkg_extra(blob)))
    return a == b == "dictionary_trailing_data", f"as TuneConfig leaf {a}; as extra leaf {b}"


def _trailing(blob):
    o = code_of(outcome(pkg_extra(blob)))
    return o == "dictionary_trailing_data", o


@y("Y-04b", "Y-01b fixture + 1 trailing byte -> dictionary_trailing_data")
def y04b():
    return _trailing(F.consistent_embedded_stream_end()[0] + b"!")


_GOOD = lzma.compress(b"not a dictionary payload", format=lzma.FORMAT_XZ)
_GOODN = len(b"not a dictionary payload")


@y("Y-04c", "X-05a retained: garbage after the stream -> dictionary_trailing_data")
def y04c():
    return _trailing(struct.pack(">I", _GOODN) + _GOOD + b"GARBAGE!")


@y("Y-04d", "X-05b retained: a second stream -> dictionary_trailing_data")
def y04d():
    return _trailing(struct.pack(">I", _GOODN) + _GOOD + lzma.compress(b"second", format=lzma.FORMAT_XZ))


@y("Y-04e", "X-05c retained: 4 NUL bytes of stream padding -> dictionary_trailing_data")
def y04e():
    return _trailing(struct.pack(">I", _GOODN) + _GOOD + bytes(4))


@y("Y-04f", "Y-01c fixture + 1 trailing byte -> dictionary_trailing_data")
def y04f():
    return _trailing(F.many_embedded_footers(20000) + b"!")


@y("Y-05a", "F-05: header + 16 x 0xFF + valid index/footer + 1 byte -> dictionary_unparseable")
def y05a():
    idx = F.index([(16, 4)])
    blob = struct.pack(">I", 4) + F.stream_header(1) + b"\xff" * 16 + idx + F.footer(len(idx), 1) + b"!"
    o = code_of(outcome(pkg_extra(blob)))
    return o == "dictionary_unparseable", o


@y("Y-05b", "F-05: 64 MiB dictionary + 1 trailing byte -> xz_dictionary_limit_exceeded; 0 decoders")
def y05b():
    blob = struct.pack(">I", 13) + M.xz_multiblock([dict(data=b"<TuneConfig/>", declared_dict=64 << 20)]) + b"!"
    r, c = locate_counted(pkg_extra(blob))
    return r == "xz_dictionary_limit_exceeded" and c.decoders == 0, f"locate {r}; decoders {c.decoders}"


@y("Y-05c", "OD-A5: block 1 chunk framing invalid, block 2 dictionary over the cap -> dictionary_unparseable (stream order)")
def y05c():
    d1, d2 = b"first block", b"second block"
    b1 = {"raw": b"\x03\x00\x00X\x00", "data": d1}
    b2 = {"raw": F.lzma2_raw_uncompressed(d2), "data": d2,
          "header": F.block_header(filters=((0x21, bytes([28])),))}   # 64 MiB dictionary
    s, n = F.build([b1, b2])
    o = code_of(outcome(pkg_extra(struct.pack(">I", n) + s)))
    return o == "dictionary_unparseable", o


@y("Y-06a", "every check type (0/1/4/10) x every size-field combination x 2 blocks -> 16/16 accepted, exact declared size")
def y06a():
    res = []
    for check in (0, 1, 4, 10):
        for sizes in ((False, False), (True, False), (False, True), (True, True)):
            s, n = F.stream([(b"block one " * 50, {"sizes": sizes}), (b"block two " * 70, {"sizes": sizes})], check=check)
            need_valid(s, n)
            st, _ = walk(struct.pack(">I", n) + s)
            res.append(st == ("accepted", n))
    o = code_of(outcome(pkg_extra(struct.pack(">I", n) + s)))
    return all(res) and o == "extracted", f"{sum(res)}/16 accepted with exact size; pipeline {o}"


@y("Y-06b", "AUTHOR-NEW-05: Compressed Size consistent with the index, not with the chunk framing -> dictionary_unparseable, 0 decoders")
def y06b():
    data = b"payload for a size-field test"
    raw = F.lzma2_raw_uncompressed(data)
    h = F.block_header(csize=len(raw) + 4)
    s, n = F.build([{"raw": raw + bytes(4), "data": data, "header": h}])
    if F.oracle(s)[0] != "error":
        raise Harness("liblzma accepts the fixture")
    r, c = locate_counted(pkg_extra(struct.pack(">I", n) + s))
    return r == "dictionary_unparseable" and c.decoders == 0, f"locate {r}; decoders {c.decoders}"


def _c0_stream():
    """Valid: an uncompressed dictionary-reset chunk (0x01), then an LZMA
    chunk with state reset + new properties (0xC0)."""
    # d1: a multiple of 4 bytes (LZMA position state) ending in a byte whose
    # top lc=3 bits are 0 (literal context), so the LZMA chunk encoded from an
    # empty dictionary decodes identically after it.
    d1, d2 = b"uncompressed first chunk;..\n", b"then an LZMA chunk " * 20
    assert len(d1) % 4 == 0 and d1[-1] < 0x20
    raw2 = lzma.compress(d2, format=lzma.FORMAT_RAW, filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 1 << 16}])
    if raw2[0] < 0xE0:
        raise Harness(f"unexpected first LZMA2 control 0x{raw2[0]:02x}")
    raw = b"\x01" + struct.pack(">H", len(d1) - 1) + d1 + bytes([0xC0 | (raw2[0] & 0x1F)]) + raw2[1:]
    return F.build([{"raw": raw, "data": d1 + d2}])


@y("Y-06c", "hand-built valid 0x01 + 0xC0 stream accepted; first chunk 0x02 and 0x80 straight after 0x01 refused")
def y06c():
    s, n = _c0_stream()
    need_valid(s, n)
    a, _ = walk(struct.pack(">I", n) + s)
    bad1, n1 = F.build([{"raw": b"\x02\x00\x00X\x00", "data": b"X"}])
    bad2, n2 = F.build([{"raw": b"\x01\x00\x00X\x80\x00\x00\x00\x00\x00\x00", "data": b"XX"}])
    o1, o2 = F.oracle(bad1)[0], F.oracle(bad2)[0]
    b1, _ = walk(struct.pack(">I", n1) + bad1)
    b2, _ = walk(struct.pack(">I", n2) + bad2)
    ok = (a == ("accepted", n) and b1 == ("refused", "dictionary_unparseable")
          and b2 == ("refused", "dictionary_unparseable") and o1 == o2 == "error")
    return ok, f"0x01+0xC0 {a}; first 0x02 {b1} (liblzma {o1}); 0x80 after 0x01 {b2} (liblzma {o2})"


@y("Y-06d", "differential against liblzma, seeds 1-3 (3,000 mutants each) -> 0 FALSE-REJECT, 0 MASKED-TRAILING, 0 MISCODED-TRAILING")
def y06d():
    lim = LIM()
    tally = collections.Counter()
    bad = []
    total = 0
    for seed in (1, 2, 3):
        for origin, s, blen in F.differential_cases(seed, 3000):
            total += 1
            o, length = F.oracle(s)
            blob = struct.pack(">I", length if length is not None else blen) + s
            st, _ = walk(blob, lim)
            r = "accepted" if st[0] == "accepted" else st[1]
            if r == "xz_dictionary_limit_exceeded":
                cls = "cap"
            elif o == "ok":
                cls = "agree" if r == "accepted" else "FALSE-REJECT"
            elif o == "trailing":
                cls = ("agree" if r == "dictionary_trailing_data"
                       else "MASKED-TRAILING" if r == "accepted" else "MISCODED-TRAILING")
            else:
                cls = "static-pass/decoder-fail" if r == "accepted" else "agree"
            tally[cls] += 1
            if cls.isupper() or cls in ("FALSE-REJECT", "MASKED-TRAILING", "MISCODED-TRAILING"):
                bad.append((seed, origin, len(s), r))
    ok = not bad
    return ok, (f"{total:,} cases: " + ", ".join(f"{k}={v:,}" for k, v in sorted(tally.items()))
                + f"; failures {bad[:3]}. Evidence over the generated classes only, not proof of universal compatibility.")


def _rule_fixtures():
    """One fixture per static rule of 03_XZ-RULE-TRACEABILITY (r2 package),
    each violating that rule only (CRCs re-computed unless the rule is the
    CRC). Returns [(rule, stream bytes, declared, adapter code, liblzma
    expected to refuse?)]."""
    P = b"hello, a valid payload for rule fixtures"
    raw = F.lzma2_raw_uncompressed(P)
    ok_blk = {"raw": raw, "data": P}
    out = []

    def add(rule, blocks=None, code="dictionary_unparseable", lib_refuses=True, declared=None, **kw):
        s, n = F.build(blocks if blocks is not None else [ok_blk], **kw)
        out.append((rule, s, n if declared is None else declared, code, lib_refuses))

    def mut(rule, s, n, code="dictionary_unparseable", lib_refuses=True):
        out.append((rule, s, n, code, lib_refuses))
    base, n0 = F.build([ok_blk])
    # stream header
    mut("H1 magic", b"\xfd7zXY\x00" + base[6:], n0)
    hb = bytearray(base)
    hb[8] ^= 1
    mut("H2 header CRC", bytes(hb), n0)
    add("H3 flags byte 0", flags=b"\x01\x01", check=1)
    add("H4 reserved check ID 0x02 (stricter)", check=2, lib_refuses=False)
    # block header
    add("B1 header size past the leaf", [dict(ok_blk, header=F.block_header(size_byte=0xFF))])
    add("B2 block header CRC", [dict(ok_blk, header=F.block_header(bad_crc=True))])
    add("B3 reserved flag bit", [dict(ok_blk, header=F.block_header(reserved=0x04))])
    add("B4 filter count", [dict(ok_blk, header=F.block_header(nfilters=2))])
    add("B5 Compressed Size zero", [dict(ok_blk, header=F.block_header(csize=0))])
    add("B6 Uncompressed Size VLI unterminated", [dict(ok_blk, header=F.block_header(usize=b"\x80" * 9))])
    add("B7 non-minimal VLI", [dict(ok_blk, header=F.block_header(csize=bytes([0x80 | (len(raw) & 0x7F), 0x00])
                                                                       if len(raw) < 128 else b"\x80\x00"))])
    add("B8 props overrun the header", [dict(ok_blk, header=F.block_header(raw_filters=F.vli(0x21) + F.vli(40)))])
    add("B9 header padding", [dict(ok_blk, header=F.block_header(pad_byte=1))])
    # filters
    delta_raw = lzma.compress(P, format=lzma.FORMAT_RAW, filters=[{"id": lzma.FILTER_DELTA, "dist": 1},
                                                                  {"id": lzma.FILTER_LZMA2, "dict_size": 1 << 16}])
    add("F1 Delta + LZMA2 chain (stricter)", [{"raw": delta_raw, "data": P,
                                               "header": F.block_header(filters=((0x03, b"\x00"), (0x21, b"\x10")))}],
        lib_refuses=False)
    add("F2 LZMA2 props size 2", [dict(ok_blk, header=F.block_header(filters=((0x21, b"\x10\x00"),)))])
    add("F3 dictionary byte 41", [dict(ok_blk, header=F.block_header(filters=((0x21, bytes([41])),)))])
    add("F4 dictionary byte 40 (UINT32_MAX) over the cap", [dict(ok_blk, header=F.block_header(filters=((0x21, bytes([40])),)))],
        code="xz_dictionary_limit_exceeded", lib_refuses=False)
    add("F5 dictionary 64 MiB over the cap", [dict(ok_blk, header=F.block_header(filters=((0x21, bytes([28])),)))],
        code="xz_dictionary_limit_exceeded", lib_refuses=False)
    # LZMA2 chunks
    add("C1 end marker missing", [{"raw": raw[:-1], "data": P}])
    add("C2/C3 first chunk without dictionary reset (0x80)", [{"raw": b"\x80\x00\x00\x00\x00\x00\x00", "data": b"X"}])
    add("C4 0x02 after 0x01 (valid)", [{"raw": b"\x01\x00\x00A\x02\x00\x00B\x00", "data": b"AB"}],
        code=None, lib_refuses=False)
    add("C5 control 0x03", [{"raw": b"\x01\x00\x00A\x03\x00\x00B\x00", "data": b"AB"}])
    add("C6 uncompressed size past the leaf", [{"raw": b"\x01\xff\xffA\x00", "data": b"A"}])
    lz = lzma.compress(P * 4, format=lzma.FORMAT_RAW, filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 1 << 16}])
    cs = (lz[3] << 8) + lz[4] + 1
    lz7 = lz[:3] + struct.pack(">H", cs) + lz[5:]          # packed size + 1
    add("C7 LZMA chunk packed size wrong", [{"raw": lz7, "data": P * 4}])
    add("C8 props byte missing (truncated after 0xE0 header)", [{"raw": lz[:5], "data": P * 4}])
    add("C9 0x80 straight after 0x01", [{"raw": b"\x01\x00\x00A\x80\x00\x00\x00\x00\x00\x00", "data": b"AA"}])
    add("C10 props byte 225", [{"raw": lz[:5] + bytes([225]) + lz[6:], "data": P * 4}])
    add("C10 lc + lp > 4", [{"raw": lz[:5] + bytes([13]) + lz[6:], "data": P * 4}])
    add("C12 chunk payload truncated", [{"raw": b"\x01\x00\x10ABC", "data": b"ABC"}])
    # block body
    add("K1 Compressed Size != actual", [dict(ok_blk, header=F.block_header(csize=len(raw) + 1))])
    add("K2 Uncompressed Size != actual", [dict(ok_blk, header=F.block_header(usize=len(P) + 1))])
    odd = F.lzma2_raw_uncompressed(P + b"!")
    add("K3 block padding non-zero", [{"raw": odd, "data": P + b"!", "padding": b"\x01" * ((-len(odd)) & 3)}])
    add("K4 check field truncated", [dict(ok_blk, check_bytes=b"\x00\x00")])
    # index
    blk_rec = [(len(F.block_header()) + len(raw) + 4, len(P))]
    i1 = bytearray(F.index(blk_rec))
    i1[0] = 0x01
    i1[-4:] = F.crc(bytes(i1[:-4]))
    add("I1 index indicator", index_bytes=bytes(i1))
    add("I2 record count != blocks", records=blk_rec * 2)
    add("I4 record Unpadded Size != walked", records=[(blk_rec[0][0] + 4, len(P))])
    for extra in range(1, 400):          # a payload whose index needs 1-3 padding bytes
        P5 = P + b"." * extra
        raw5 = F.lzma2_raw_uncompressed(P5)
        rec5 = (len(F.block_header()) + len(raw5) + 4, len(P5))
        ib = b"\x00" + F.vli(1) + F.vli(rec5[0]) + F.vli(rec5[1])
        if (-len(ib)) & 3:
            break
    ib += b"\x01" * ((-len(ib)) & 3)
    add("I5 index padding non-zero", [{"raw": raw5, "data": P5}], index_bytes=ib + F.crc(ib))
    i6 = bytearray(F.index(blk_rec))
    i6[-1] ^= 1
    add("I6 index CRC", index_bytes=bytes(i6))
    # footer
    idx = F.index(blk_rec)
    ft = bytearray(F.footer(len(idx)))
    ft[0] ^= 1
    add("T1 footer CRC", footer_bytes=bytes(ft))
    bs = struct.pack("<I", len(idx) // 4)
    add("T2 backward size", footer_bytes=F.crc(bs + b"\x00\x01") + bs + b"\x00\x01YZ")
    bs = struct.pack("<I", len(idx) // 4 - 1)
    add("T3 footer flags != header flags", footer_bytes=F.crc(bs + b"\x00\x04") + bs + b"\x00\x04YZ")
    add("T4 footer magic", footer_bytes=F.footer(len(idx))[:-2] + b"YY")
    # after the stream
    mut("P1 stream padding (stricter)", base + bytes(4), n0, "dictionary_trailing_data", lib_refuses=False)
    mut("P2 concatenated stream (stricter)", base + base, n0, "dictionary_trailing_data", lib_refuses=False)
    mut("P3 size prefix != index total", base, n0 + 1, lib_refuses=False)
    return out


@y("Y-06e", "one fixture per static rule (03 rule table) not otherwise covered -> the rule's adapter code; liblzma also refuses except H4/F1/P1/P2 and the adapter-policy rows")
def y06e():
    lim = LIM()
    res, bad = [], []
    for rule, s, n, code, lib_refuses in _rule_fixtures():
        st, _ = walk(struct.pack(">I", n) + s, lim)
        got = None if st[0] == "accepted" else st[1]
        o = F.oracle(s)[0]
        lib_ok = (o != "ok") if lib_refuses else True
        if code is None:
            lib_ok = o == "ok"
        good = got == code and lib_ok
        res.append(good)
        if not good:
            bad.append((rule, got, o))
    return all(res), f"{sum(res)}/{len(res)} rule fixtures as specified; mismatches {bad}"


@y("Y-06f", "static-pass / decode-fail: corrupted LZMA payload, wrong CRC32 check value -> walk accepts; decode stage refuses with dictionary_unparseable")
def y06f():
    data = b"small payload decoded in full by the peek " * 20
    s = lzma.compress(data, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32)
    blob = struct.pack(">I", len(data)) + s
    # wrong check value: the 4 bytes before the index
    st_ok, _ = walk(blob)
    v = memoryview(s)
    idx_len = (int.from_bytes(s[-8:-4], "little") + 1) * 4
    chk_at = len(s) - 12 - idx_len - 4
    wrong = bytearray(s)
    wrong[chk_at] ^= 0xFF
    corrupt = bytearray(s)
    hsize = (s[12] + 1) * 4
    corrupt[12 + hsize + 10] ^= 0x55                        # inside the LZMA data
    res = []
    for label, st in (("wrong check", bytes(wrong)), ("corrupt payload", bytes(corrupt))):
        if F.oracle(st)[0] != "error":
            raise Harness(f"{label}: liblzma does not refuse")
        b = struct.pack(">I", len(data)) + st
        w, _ = walk(b)
        o = code_of(outcome(pkg_extra(b)))
        res.append((label, w, o))
    ok = st_ok[0] == "accepted" and all(w[0] == "accepted" and o == "dictionary_unparseable" for _, w, o in res)
    return ok, f"valid {st_ok}; " + "; ".join(f"{l}: walk {w}, pipeline {o}" for l, w, o in res)


@y("Y-06g", "valid stream with each check type: the walk's CRC bytes cover headers, index and footer only, never check-covered data")
def y06g():
    res = []
    for check in (0, 1, 4, 10):
        s, n = F.stream([(b"x" * 3000, {}), (b"y" * 5000, {"sizes": (True, True)})], check=check)
        need_valid(s, n)
        st, w = walk(struct.pack(">I", n) + s)
        # expected: header flags (2) + each block header minus CRC + index minus CRC + footer fields (6)
        off, exp = 12, 2
        v = memoryview(s)
        while v[off] != 0:
            hs = (v[off] + 1) * 4
            exp += hs - 4
            # skip to the next block via the index is complex; walk chunks
            p = off + hs
            while v[p] != 0:
                c = v[p]
                p += (5 + (1 if c >= 0xC0 else 0) + (v[p + 3] << 8) + v[p + 4] + 1) if c >= 0x80 else 3 + (v[p + 1] << 8) + v[p + 2] + 1
            p += 1
            comp = p - (off + hs)
            off = p + ((-comp) & 3) + F.CHECK_SIZE[check]
        idx_len = (int.from_bytes(s[-8:-4], "little") + 1) * 4
        exp += idx_len - 4 + 6
        res.append((check, st[0], w.crc_bytes, exp))
    ok = all(a == "accepted" and c == e for _, a, c, e in res)
    return ok, "check id / result / crc bytes / expected: " + str(res)


def _steps_of(blob):
    w = D._Work(1 << 62)
    D._xz_walk(blob, LIM(), w)
    return w.steps


@y("Y-07a", "OD-A3 r3: 16 MiB leaf of 1-byte chunks; budget = need (4,194,308) accepted, need - 1 refused; counter <= budget")
def y07a():
    blob = F.tiny_chunks(4 << 20)
    need = 1 + 1 + (4 << 20) + 1 + 1
    res = []
    for budget, want in ((need, "accepted"), (need - 1, "refused")):
        with patched(C, "XZ_STRUCTURE_STEPS", budget), patched(D, "_Work", WorkRec):
            WorkRec.made = []
            try:
                D._xz_walk(blob, LIM())
                r = "accepted"
            except C.M1Refusal as e:
                r = "refused" if e.code == "xz_structure_limit_exceeded" else e.code
            mx = max(w.steps for w in WorkRec.made)
        res.append((budget, r, mx, r == want and mx <= budget))
    return all(x[3] for x in res), f"leaf {len(blob):,} B; need {need:,}; (budget, result, max counter): {[x[:3] for x in res]}"


@y("Y-07b", "same fixture at the default budget 65,536 -> refused; counter exactly 65,536")
def y07b():
    blob = F.tiny_chunks(4 << 20)
    with patched(D, "_Work", WorkRec):
        WorkRec.made = []
        try:
            D._xz_walk(blob, LIM())
            r = "accepted"
        except C.M1Refusal as e:
            r = e.code
        mx = max(w.steps for w in WorkRec.made)
    return r == "xz_structure_limit_exceeded" and mx == C.XZ_STRUCTURE_STEPS == 65536, f"{r}; counter {mx:,}"


@y("Y-07c", "two leaves sharing one budget of 1.2 x need -> second leaf refused; counter = budget")
def y07c():
    blob = F.tiny_chunks(60_000 - 60_000 % 256)
    need = _steps_of(blob)
    base = pkg_extra()
    r0, c0 = locate_counted(base)
    tc_steps = c0.steps
    budget = tc_steps + int(1.2 * need)
    t, fw = fw_of(pkg_extra(blob, blob))
    walked = []
    real = D._xz_walk

    def counting(*a, **k):
        walked.append(1)
        return real(*a, **k)
    xz = T.XZCount()
    with patched(C, "XZ_STRUCTURE_STEPS", budget), patched(D, "_Work", WorkRec), patched(D, "_xz_walk", counting), xz:
        WorkRec.made = []
        try:
            D.locate_tuneconfig(t, fw, LIM())
            r = "returned"
        except C.M1Refusal as e:
            r = e.code
        steps = max(w.steps for w in WorkRec.made)
    ok = r == "xz_structure_limit_exceeded" and steps == budget and xz.made == 0 and len(walked) == 3
    return ok, (f"need {need:,} per leaf; TuneConfig leaf {tc_steps}; budget {budget:,}; {r}; counter {steps:,}; "
                f"leaves walked {len(walked)} (TuneConfig + 2); decoders {xz.made}")


@y("Y-07d", "budget 0 -> refused before any step (counter 0); budget 1 -> refused after exactly 1 (the stream step)")
def y07d():
    blob = struct.pack(">I", _GOODN) + _GOOD
    res = []
    for budget in (0, 1):
        st, w = walk(blob, budget=budget)
        res.append((budget, st, w.steps))
    ok = (res[0][1] == ("refused", "xz_structure_limit_exceeded") and res[0][2] == 0
          and res[1][1] == ("refused", "xz_structure_limit_exceeded") and res[1][2] == 1)
    return ok, str(res)


@y("Y-07e", "valid zero-block stream (liblzma, 32 B): budget 1 accepted with 1 step; budget 0 refused with 0 steps")
def y07e():
    s = lzma.compress(b"", format=lzma.FORMAT_XZ)
    need_valid(s, 0)
    if len(s) != 32:
        raise Harness(f"liblzma empty stream is {len(s)} B")
    blob = struct.pack(">I", 0) + s
    a, wa = walk(blob, budget=1)
    b, wb = walk(blob, budget=0)
    ok = a == ("accepted", 0) and wa.steps == 1 and b == ("refused", "xz_structure_limit_exceeded") and wb.steps == 0
    return ok, f"budget 1: {a}, steps {wa.steps}; budget 0: {b}, steps {wb.steps}"


def _cap_leaf(i):
    data = b"extra leaf %d" % i
    return struct.pack(">I", len(data)) + M.xz_multiblock([dict(data=data, declared_dict=32 << 20)])


@y("Y-08a", "OD-A4: 17 XZ leaves (XZ_STREAMS + 1), each declaring the 32 MiB cap -> xz_structure_limit_exceeded; 0 decoders; 0 static walks")
def y08a():
    b = pkg_extra(*[_cap_leaf(i) for i in range(16)])
    walks = [0]
    real = D._xz_walk

    def counting(*a, **k):
        walks[0] += 1
        return real(*a, **k)
    with patched(D, "_xz_walk", counting):
        r, c = locate_counted(b)
    return r == "xz_structure_limit_exceeded" and c.decoders == 0 and walks[0] == 0, \
        f"{r}; decoders {c.decoders}; static walks {walks[0]}"


@y("Y-08b", "exactly XZ_STREAMS (16) leaves -> extracts")
def y08b():
    o = code_of(outcome(pkg_extra(*[_cap_leaf(i) for i in range(15)])))
    return o == "extracted", o


@y("Y-09a", "OD-S2: 9-byte m2=0x1F leaf whose bytes 4-8 are FD 37 7A 58 5A (+ zero alignment) -> extracts (not a candidate)")
def y09a():
    o = code_of(outcome(M.build(M.spec(extra_fw_leaves=[xz_leaf_rec(b"\x00" * 4 + b"\xfd7zXZ")]))))
    return o == "extracted", o


@y("Y-09b", "leaves of length 0, 1, 4, 9 are not candidates (extract); length 10 is (truncated stream -> dictionary_unparseable)")
def y09b():
    res = {}
    for n in (0, 1, 4, 9, 10):
        data = (b"\x00" * 4 + b"\xfd7zXZ\x00")[:n] if n >= 4 else b"\x00" * n
        res[n] = code_of(outcome(M.build(M.spec(extra_fw_leaves=[xz_leaf_rec(data)]))))
    ok = all(res[n] == "extracted" for n in (0, 1, 4, 9)) and res[10] == "dictionary_unparseable"
    return ok, str(res)


class _BufSpy:
    def __init__(self, b):
        self.b = b
        self.reads = []

    def __getitem__(self, k):
        if isinstance(k, slice):
            self.reads.append((k.start, k.stop))
        else:
            self.reads.append((k, k + 1))
        return self.b[k]

    def __len__(self):
        return len(self.b)


@y("Y-09c", "candidate identification reads no byte outside [body, body+len) of any compressed leaf")
def y09c():
    leaves = [xz_leaf_rec(b"\x00" * 4 + b"\xfd7zXZ"), xz_leaf_rec(b"\x01\x02"), xz_leaf_rec(b"")]
    t, fw = fw_of(M.build(M.spec(extra_fw_leaves=leaves)))
    spy = _BufSpy(t.buf)
    t.buf = spy
    cands = D.xz_candidates(t, fw)
    comp = [(n.body, n.body + n.len) for n in fw.walk() if not n.is_container and (n.m2 & 0xFF) == 0x1F]
    outside = [r for r in spy.reads if not any(a <= r[0] and r[1] <= b for a, b in comp)]
    return not outside and len(cands) == 1, f"{len(spy.reads)} reads; outside a leaf {outside}; candidates {len(cands)}"


@y("Y-10a", "(trailing leaf, over-cap leaf) in both orders -> the first leaf in tree order decides")
def y10a():
    trailing = struct.pack(">I", _GOODN) + _GOOD + b"!"
    overcap = struct.pack(">I", 13) + M.xz_multiblock([dict(data=b"<TuneConfig/>", declared_dict=64 << 20)])
    a = code_of(outcome(pkg_extra(trailing, overcap)))
    b = code_of(outcome(pkg_extra(overcap, trailing)))
    return a == "dictionary_trailing_data" and b == "xz_dictionary_limit_exceeded", f"(trailing, overcap) {a}; (overcap, trailing) {b}"


def _three_blocks():
    s, n = F.stream([(b"one", {}), (b"two", {}), (b"three", {})], check=1)
    need_valid(s, n)
    return struct.pack(">I", n) + s, n


@y("Y-11a", "3-block stream, records = 3 -> accepted")
def y11a():
    blob, n = _three_blocks()
    st, _ = walk(blob, LIM(records=3))
    return st == ("accepted", n), str(st) + " " + cfg(LIM(records=3))


@y("Y-11b", "the same stream, records = 2 -> dictionary_unparseable; at most 2 blocks walked")
def y11b():
    blob, _ = _three_blocks()
    calls = [0]
    real = D._block_header

    def counting(*a, **k):
        calls[0] += 1
        return real(*a, **k)
    with patched(D, "_block_header", counting):
        st, _ = walk(blob, LIM(records=2))
    return st == ("refused", "dictionary_unparseable") and calls[0] <= 2, f"{st}; blocks walked {calls[0]}"


@y("Y-11c", "1 block, index count VLI 10**6 -> dictionary_unparseable; steps <= 4; no per-record allocation")
def y11c():
    P = b"one block"
    raw = F.lzma2_raw_uncompressed(P)
    ib = b"\x00" + F.vli(10 ** 6) + b"\x08\x01" * 4
    ib += bytes((-len(ib)) & 3)
    s, n = F.build([{"raw": raw, "data": P}], index_bytes=ib + F.crc(ib))
    blob = struct.pack(">I", n) + s
    (st, w), pk = peak(lambda: walk(blob))
    return st == ("refused", "dictionary_unparseable") and w.steps <= 4 and pk < 64 << 10, \
        f"{st}; steps {w.steps}; peak {pk:,} B"


# ============================================================ limits (B)

def _all_entries():
    return T.limit_entries()


@y("Y-20", "each of the 21 keys at native ceiling + 1, at every entry found by signature -> limits_invalid before any input is read")
def y20():
    entries = _all_entries()
    bad = []
    for k in sorted(C.LIMIT_KEYS):
        lim = LIM(**{k: C.CEILINGS[k] + 1})
        for name, obj, sig in entries:
            ok, r, touched = T._entry_rejects(obj, sig, lim)
            if not ok:
                bad.append((k, name, r, touched))
    n = len(C.LIMIT_KEYS) * len(entries)
    return not bad and len(C.LIMIT_KEYS) == 21, f"{n - len(bad)}/{n} (21 keys x {len(entries)} entries) rejected; failures {bad[:3]}"


@y("Y-20b", "each key at exactly its native ceiling, others default, under the tier-T test context -> validates and is admitted")
def y20b():
    bad = []
    with tier_t(1 << 62):
        for k in sorted(C.LIMIT_KEYS):
            lim = LIM(**{k: C.CEILINGS[k]})
            try:
                C.validate_limits(lim)
                C.admit_limits(lim)
            except ValueError as e:
                bad.append((k, str(e)))
    return not bad, f"21 keys at their ceilings; failures {bad}"


def _raises_invalid(fn):
    try:
        fn()
        return "returned"
    except ValueError as e:
        return f"ValueError({e})"
    except Exception as e:                                   # noqa: BLE001
        return type(e).__name__


@y("Y-21", "huge values on real inputs (2**63-1, 2**40, 2**70) at extract/extract_bytes/load_units/load_system -> limits_invalid; no OverflowError/MemoryError")
def y21():
    pkg = write("y21.m1pkg", M.build(M.spec()))
    arch = M.build(M.spec(archive=True))
    units = write("y21-units.xml", M.UNITS_XML)
    sysf = write("y21.m1sys", H.SYS)
    cases = {
        "extract input_bytes 2**63-1": lambda: A.extract(pkg, limits=LIM(input_bytes=2 ** 63 - 1)),
        "extract input_bytes 2**40": lambda: A.extract(pkg, limits=LIM(input_bytes=2 ** 40)),
        "archive tree_bytes 2**63-1": lambda: A.extract_bytes(arch, limits=LIM(tree_bytes=2 ** 63 - 1)),
        "xz_decoder_bytes 2**70": lambda: A.extract_bytes(arch, limits=LIM(xz_decoder_bytes=2 ** 70)),
        "load_units reference_bytes 2**63-1": lambda: R.load_units(units, LIM(reference_bytes=2 ** 63 - 1)),
        "load_units reference_bytes 2**40": lambda: R.load_units(units, LIM(reference_bytes=2 ** 40)),
        "load_system m1sys_bytes 2**63-1": lambda: R.load_system(sysf, LIM(m1sys_bytes=2 ** 63 - 1)),
        "load_system m1sys_bytes 2**40": lambda: R.load_system(sysf, LIM(m1sys_bytes=2 ** 40)),
    }
    res = {k: _raises_invalid(f) for k, f in cases.items()}
    return all(v == "ValueError(limits_invalid)" for v in res.values()), str(res)


class _SubGet(dict):
    def __getitem__(self, k):
        return 1


class _SubValues(dict):
    def values(self):
        return [1] * len(self)


class _SubKeys(dict):
    def keys(self):
        return C.LIMIT_KEYS


@y("Y-23", "dict subclasses (__getitem__ / values / keys), MappingProxyType, OrderedDict -> limits_invalid at every entry")
def y23():
    base = LIM()
    variants = {"sub __getitem__": _SubGet(base), "sub values": _SubValues(base), "sub keys": _SubKeys(base),
                "MappingProxyType": MappingProxyType(dict(base)), "OrderedDict": collections.OrderedDict(base)}
    entries = _all_entries()
    bad = []
    for vname, lim in variants.items():
        for name, obj, sig in entries:
            ok, r, touched = T._entry_rejects(obj, sig, lim)
            if not ok:
                bad.append((vname, name, r))
    n = len(variants) * len(entries)
    return not bad, f"{n - len(bad)}/{n} rejected; failures {bad[:3]}"


@y("Y-24", "caller's dict mutated mid-call (tuneconfig_bytes=1 inside find_package_root) -> identical to the unmutated run")
def y24():
    b = M.build(M.spec())
    ref = outcome(b, LIM())
    lim = LIM()
    real = S.find_package_root

    def mutating(tree):
        lim["tuneconfig_bytes"] = 1
        return real(tree)
    with patched(S, "find_package_root", mutating):
        o = outcome(b, lim)
    ok = o[0] == "items" and canon(o[1]) == canon(ref[1]) and lim["tuneconfig_bytes"] == 1
    return ok, f"mutated run {code_of(o)}; identical {o[0] == 'items' and canon(o[1]) == canon(ref[1])}"


def _recurse(n, fn):
    if n <= 0:
        return fn()
    return _recurse(n - 1, fn)


def _nest_outcome(wrap, depth_limit, caller=500):
    b = M.build(M.spec(wrap_depth=wrap))
    try:
        return _recurse(caller, lambda: code_of(outcome(b, LIM(depth=depth_limit))))
    except RecursionError:
        return "RecursionError"


@y("Y-25a", "nesting 1,000 with depth = 10**6 -> limits_invalid")
def y25a():
    r = _raises_invalid(lambda: A.extract_bytes(M.build(M.spec(wrap_depth=1000)), limits=LIM(depth=10 ** 6)))
    return r == "ValueError(limits_invalid)", r


def _boundary_wrap():
    """The largest wrap depth that extracts at depth = 256 (normal stack)."""
    w = 256 - 40
    while code_of(outcome(M.build(M.spec(wrap_depth=w + 1)), LIM(depth=256))) == "extracted":
        w += 1
    return w


_BW = {}


@y("Y-25b", "container nesting one past depth = 256 (ceiling), from a caller ~500 frames deep -> container_depth_exceeded; no RecursionError")
def y25b():
    w = _BW.setdefault("w", _boundary_wrap())
    r = _nest_outcome(w + 1, 256)
    return r == "container_depth_exceeded", f"wrap {w + 1}: {r}"


@y("Y-25c", "container nesting exactly at depth = 256, from a caller ~500 frames deep -> extracts")
def y25c():
    w = _BW.setdefault("w", _boundary_wrap())
    r = _nest_outcome(w, 256)
    return r == "extracted", f"wrap {w}: {r}"


_MODS = ("motec_m1_adapter", "motec_m1_container", "motec_m1_dictionary", "motec_m1_store",
         "motec_m1_values", "motec_m1_reference")


def _src(mod):
    return (ROOT / "adef" / "adapters" / f"{mod}.py").read_text(encoding="utf-8")


@y("Y-26", "AST: every function with a `limits` parameter starts with limits = ...validate_limits/admit_limits(limits); module LIMITS only as a parameter default")
def y26():
    bad, n = [], 0
    for mod in _MODS:
        tree = ast.parse(_src(mod))
        defaults = set()
        for f in ast.walk(tree):
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in f.args.defaults + f.args.kw_defaults:
                    if d is not None:
                        defaults.update(id(x) for x in ast.walk(d))
                if "limits" in [a.arg for a in f.args.args + f.args.kwonlyargs] and \
                        not (mod == "motec_m1_container" and f.name == "validate_limits"):   # the validator itself
                    n += 1
                    body = f.body[1:] if (f.body and isinstance(f.body[0], ast.Expr)
                                          and isinstance(f.body[0].value, ast.Constant)) else f.body
                    st = body[0] if body else None
                    good = (isinstance(st, ast.Assign) and len(st.targets) == 1
                            and isinstance(st.targets[0], ast.Name) and st.targets[0].id == "limits"
                            and isinstance(st.value, ast.Call)
                            and ast.unparse(st.value.func).split(".")[-1] in ("validate_limits", "admit_limits")
                            and ast.unparse(st.value.args[0]) == "limits")
                    if not good:
                        bad.append(f"{mod}.{f.name}")
        for node in ast.walk(tree):
            name = node.id if isinstance(node, ast.Name) else (node.attr if isinstance(node, ast.Attribute) else None)
            if name == "LIMITS" and isinstance(getattr(node, "ctx", None), ast.Load) and id(node) not in defaults:
                line = _src(mod).splitlines()[node.lineno - 1].strip()
                if not line.startswith("LIMIT_KEYS = frozenset(LIMITS)"):
                    bad.append(f"{mod}:{node.lineno} LIMITS read: {line[:60]}")
    return not bad and n >= 20, f"{n} functions with a limits parameter; violations {bad}"


_OVERRIDES = [{"xz_dictionary_bytes": GiB, "xz_decoder_bytes": 8 * MiB},
              {"xz_dictionary_bytes": 8 * MiB, "xz_decoder_bytes": GiB},
              {"tuneconfig_bytes": MiB}, {"tuneconfig_bytes": 100},
              {"reference_exponent_abs": 400, "rational_digits": 1000}, {"tree_bytes": MiB},
              {"m1sys_bytes": 100}, {"table_cells": 1}, {"security_groups": 1}, {"chunks_per_store": 1},
              {"objs_prop_bytes": 10}, {"input_bytes": 100}, {"rational_digits": 11}, {"records": 10}]


@y("Y-27", "every authorized accepted-test override validates (records=10**9 through C.Tree; the others admitted at extract_bytes)")
def y27():
    bad = []
    try:
        C.Tree(M.build_tree(M.spec()), LIM(records=10 ** 9))
    except Exception as e:                                   # noqa: BLE001
        bad.append(("records=10**9 Tree", repr(e)))
    for over in _OVERRIDES:
        try:
            C.admit_limits(LIM(**over))
        except ValueError as e:
            bad.append((over, str(e)))
    return not bad, f"{1 + len(_OVERRIDES)} overrides; failures {bad}"


# =========================================================== reader (D)

class Raw:
    """Scripted raw file double (preallocated, so its own growth is not
    counted as reader allocation)."""

    def __init__(self, data, chunk_cap=None, after=None, room=0):
        self.store = bytearray(data) + bytearray(room)
        self.vis = len(data)
        self.pos, self.cap, self.after, self.calls = 0, chunk_cap, after, 0

    def grow(self, k):
        self.vis += k

    def trunc(self, n):
        self.vis = n

    def fileno(self):
        return 0

    def readinto(self, mv):
        self.calls += 1
        if self.after and self.calls == self.after[0]:
            self.after[1](self)
        k = max(0, min(len(mv), self.vis - self.pos, self.cap or 1 << 62))
        mv[:k] = memoryview(self.store)[self.pos:self.pos + k]     # no copy by the double
        self.pos += k
        return k


def stat_of(raw, mode=ST.S_IFREG, mtime=lambda r: 1):
    return lambda fd: types.SimpleNamespace(st_mode=mode | 0o644, st_size=raw.vis, st_mtime_ns=mtime(raw))


def read_kind(fn):
    try:
        b = fn()
        return f"ok {len(b)}", b
    except C.ReadRefusal as e:
        return e.kind, None


def _file(name, size, byte=b"\x5a"):
    p = TMP / name
    with open(p, "wb") as f:
        f.truncate(0)
        chunk = byte * (1 << 20)
        left = size
        while left:
            k = min(left, len(chunk))
            f.write(chunk[:k])
            left -= k
    return str(p)


def _reader(path, limit):
    return C.read_file(path, limit)


@y("Y-22", "5-byte file through extract(path) and the reference reader, at the default limit and at the tier-S maximum -> peak <= 1 MiB; codes unchanged")
def y22():
    p = write("five.bin", b"hello")
    res = []
    for ib in (LIM()["input_bytes"], 247_918_528):
        r, pk = peak(lambda: code_of(_try_extract(p, LIM(input_bytes=ib))))
        res.append(("extract", ib, r, pk, r == "container_not_m1" and pk <= MiB))
    for rb in (LIM()["reference_bytes"], 197_586_880):
        r, pk = peak(lambda: len(R._read_limited(p, rb)))
        res.append(("_read_limited", rb, r, pk, r == 5 and pk <= MiB))
    return all(x[4] for x in res), str([x[:4] for x in res])


def _try_extract(path, lim=None):
    try:
        items, counts, warns, _ = A.extract(path, limits=lim or LIM())
        return ("items", items, counts, warns)
    except C.M1Refusal as e:
        return ("refused", e.code)


@y("Y-22a", "reader: 5-byte regular file -> success, 5 bytes; reader allocation <= 64 KiB")
def y22a():
    p = write("five-a.bin", b"hello")
    (r, b), pk = peak(lambda: read_kind(lambda: _reader(p, 64 * MiB)))
    return r == "ok 5" and bytes(b) == b"hello" and pk <= 64 << 10, f"{r}; peak {pk:,} B"


@y("Y-22b", "extract(path) on the 5-byte file -> container_not_m1; peak <= 1 MiB")
def y22b():
    p = write("five-b.bin", b"hello")
    r, pk = peak(lambda: code_of(_try_extract(p)))
    return r == "container_not_m1" and pk <= MiB, f"{r}; peak {pk:,} B"


_BIG = {}


def _limit_file(delta):
    L = LIM()["input_bytes"]
    key = f"lim{delta:+d}"
    if key not in _BIG:
        _BIG[key] = _file(f"limit{delta:+d}.bin", L + delta)
    return _BIG[key], L


@y("Y-22c", "reader: file of exactly input_bytes -> success; allocation <= limit + 64 KiB")
def y22c():
    p, L = _limit_file(0)
    (r, b), pk = peak(lambda: read_kind(lambda: _reader(p, L)))
    ok = r == f"ok {L}" and pk <= L + (64 << 10)
    del b
    return ok, f"{r}; peak {pk:,} B (limit {L:,})"


@y("Y-22d", "extract(path) on the input_bytes file (non-M1 content) -> container_not_m1; peak <= 1.05 x limit")
def y22d():
    p, L = _limit_file(0)
    r, pk = peak(lambda: code_of(_try_extract(p)))
    return r == "container_not_m1" and pk <= 1.05 * L, f"{r}; peak {pk:,} B"


@y("Y-22e", "reader: limit - 1 bytes -> success; allocation <= limit + 64 KiB")
def y22e():
    p, L = _limit_file(-1)
    (r, b), pk = peak(lambda: read_kind(lambda: _reader(p, L)))
    ok = r == f"ok {L - 1}" and pk <= L + (64 << 10)
    del b
    return ok, f"{r}; peak {pk:,} B"


@y("Y-22f", "limit + 1 bytes -> input_limit_exceeded before allocation (reader allocation <= 64 KiB)")
def y22f():
    p, L = _limit_file(1)
    (r, _), pk = peak(lambda: read_kind(lambda: _reader(p, L)))
    o, pk2 = peak(lambda: code_of(_try_extract(p)))
    return r == "LIMIT" and pk <= 64 << 10 and o == "input_limit_exceeded" and pk2 <= MiB, \
        f"reader {r} peak {pk:,} B; extract {o} peak {pk2:,} B"


def _double_extract(raw, mtime=lambda r: 1, mode=ST.S_IFREG, limit=MiB):
    """extract(path) with the input read from a scripted double."""
    p = write("double.m1pkg", b"Mo")
    lim = LIM(input_bytes=limit)

    def fake(path, lim_):
        return C.read_bounded(raw, lim_, stat_of(raw, mode, mtime))
    with patched(C, "read_file", fake):
        return code_of(_try_extract(p, lim))


_BASE512 = b"\x11" * (512 << 10)


@y("Y-22g", "growth within the limit during the read (test double) -> input_changed_during_read, not input_limit_exceeded")
def y22g():
    r = _double_extract(Raw(_BASE512, after=(2, lambda q: q.grow(100)), room=100))
    return r == "input_changed_during_read", r


@y("Y-22h", "growth beyond the limit during the read -> input_limit_exceeded")
def y22h():
    r = _double_extract(Raw(_BASE512, after=(2, lambda q: q.grow(MiB)), room=MiB))
    return r == "input_limit_exceeded", r


@y("Y-22i", "truncation during the read -> input_changed_during_read")
def y22i():
    r = _double_extract(Raw(_BASE512, after=(2, lambda q: q.trunc(100 << 10))))
    return r == "input_changed_during_read", r


@y("Y-22j", "same size, st_mtime_ns changed -> input_changed_during_read")
def y22j():
    r = _double_extract(Raw(_BASE512), mtime=lambda q: q.calls)
    return r == "input_changed_during_read", r


@y("Y-22k", "7-byte short reads, 512 KiB -> success; bytes identical")
def y22k():
    data = bytes(range(256)) * 2048
    raw = Raw(data, chunk_cap=7)
    r, b = read_kind(lambda: C.read_bounded(raw, MiB, stat_of(raw)))
    return r == f"ok {len(data)}" and bytes(b) == data, f"{r}; {raw.calls:,} readinto calls"


@y("Y-22l", "non-regular stream under the limit / endless -> success / input_limit_exceeded at limit + 1; allocation <= limit + 1 (+ slack)")
def y22l():
    raw = Raw(_BASE512)
    (r1, _), pk1 = peak(lambda: read_kind(lambda: C.read_bounded(raw, MiB, stat_of(raw, ST.S_IFIFO))))
    raw2 = Raw(b"\x00" * (3 * MiB))
    (r2, _), pk2 = peak(lambda: read_kind(lambda: C.read_bounded(raw2, MiB, stat_of(raw2, ST.S_IFIFO))))
    code = _double_extract(Raw(b"\x00" * (3 * MiB)), mode=ST.S_IFIFO)
    ok = (r1 == f"ok {len(_BASE512)}" and r2 == "LIMIT" and raw2.pos == MiB + 1
          and pk1 <= MiB + 1 + (64 << 10) and pk2 <= MiB + 1 + (64 << 10) and code == "input_limit_exceeded")
    return ok, f"under: {r1} peak {pk1:,}; endless: {r2} after {raw2.pos:,} B, peak {pk2:,}; extract {code}"


@y("Y-22m", "Y-22f-j for reference files (units, system) -> reference_limit_exceeded / reference_changed_during_read warnings; mandatory output byte-identical")
def y22m():
    b = M.build(M.spec())
    plain = outcome(b)
    want = mand_digest(plain)
    big_units = write("big-units.xml", M.UNITS_XML + b" " * 200)
    res = []
    lim = LIM(reference_bytes=len(M.UNITS_XML) + 100, m1sys_bytes=len(H.SYS) + 100)
    o = outcome(b, lim, {"units": big_units})
    res.append(("units limit", [w for w in o[3] if w.startswith("reference_units")], mand_digest(o) == want))
    big_sys = write("big.m1sys", H.SYS + bytes(200))
    o = outcome(b, lim, {"system": big_sys})
    res.append(("system limit", [w for w in o[3] if w.startswith("reference_system")], mand_digest(o) == want))
    units = write("u-ok.xml", M.UNITS_XML)
    sysf = write("s-ok.m1sys", H.SYS)
    for label, mk in (("growth", lambda d: Raw(d, after=(2, lambda q: q.grow(10)), room=10)),
                      ("truncation", lambda d: Raw(d, chunk_cap=1024, after=(2, lambda q: q.trunc(100)))),
                      ("mtime", lambda d: Raw(d))):
        for key, data, path in (("units", M.UNITS_XML, units), ("system", H.SYS, sysf)):
            raw = mk(data)
            mt = (lambda q: q.calls) if label == "mtime" else (lambda q: 1)

            def fake(p, limit, raw=raw, mt=mt):
                return C.read_bounded(raw, limit, stat_of(raw, mtime=mt))
            with patched(C, "read_file", fake):
                o = outcome(b, LIM(), {key: path})
            res.append((f"{key} {label}", [w for w in o[3] if w.startswith("reference_" + key)], mand_digest(o) == want))
    ok = (all(r[2] for r in res)
          and res[0][1] == ["reference_units_unusable: reference_limit_exceeded"]
          and res[1][1] == ["reference_system_unusable: reference_limit_exceeded"]
          and all(r[1] == [f"reference_{r[0].split()[0]}_unusable: reference_changed_during_read"] for r in res[2:]))
    return ok, str(res)


# ===================================================== decode memory (A.8)

_TC = {}


def _tc_fixture(kind):
    """A TuneConfig payload of exactly tuneconfig_bytes (64 MiB): the XML
    first (inside the peek window), then filler up to the limit."""
    if kind in _TC:
        return _TC[kind]
    L = LIM()["tuneconfig_bytes"]
    s = M.spec()
    xml = M.tuneconfig_xml(s)
    fill = L - len(s["payload_prefix"]) - len(xml) - 1 - len(b"\x00SYNTAIL")
    if kind == "random":
        import random as _r
        filler = _r.Random(7).randbytes(fill).replace(b"<", b"(")
        s["tc_leaf"] = lambda p: M.xz_leaf(p, stream=lzma.compress(p, format=lzma.FORMAT_XZ, preset=0))
        lim = LIM(input_bytes=80 * MiB, tree_bytes=80 * MiB)
    else:
        filler = b"A" * fill
        s["tc_leaf"] = lambda p: M.xz_leaf(p, dict_size=(256 << 10) if kind == "256k" else (32 << 20))
        lim = LIM()
    s["tuneconfig"] = xml + b"\x00" + filler
    payload = M.tuneconfig_payload(s)
    assert len(payload) == L
    b = M.build(s)
    _TC[kind] = (s, b, lim, hashlib.sha256(payload).hexdigest(), hashlib.sha256(xml).hexdigest())
    return _TC[kind]


def _y30(kind):
    """C-XZ-DEC window (accepted helper semantics) with the outcome required:
    locate_tuneconfig must return, at most one full decode, peak <=
    xz_decoder_bytes + tuneconfig_bytes + 1 MiB."""
    s, b, lim, _, _ = _tc_fixture(kind)
    t, fw = fw_of(b, lim)
    ceiling = lim["xz_decoder_bytes"] + lim["tuneconfig_bytes"] + MiB
    gc.collect()
    tracemalloc.start()
    with T.XZCount() as z:
        try:
            D.locate_tuneconfig(t, fw, lim)
            r = "returned"
        except C.M1Refusal as e:
            r = e.code
    pk = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    o = code_of(outcome(b, lim))
    ok = r == "returned" and z.full <= 1 and pk <= ceiling and o == "extracted"
    return ok, (f"locate {r}; full decodes {z.full}; peak {pk:,} B (ceiling {ceiling:,}); leaf {len(b) / MiB:.1f} MiB package; "
                f"pipeline {o}" + (" " + cfg(lim) if lim != LIM() else ""))


@y("Y-30a", "TuneConfig of exactly tuneconfig_bytes (64 MiB), compressible, 256 KiB dictionary -> decodes; peak <= decoder + tuneconfig + 1 MiB")
def y30a():
    return _y30("256k")


@y("Y-30b", "same, 32 MiB dictionary -> decodes; peak <= ceiling")
def y30b():
    return _y30("32m")


@y("Y-30c", "same, incompressible payload (leaf ~ 64 MiB) -> decodes; peak <= ceiling")
def y30c():
    return _y30("random")


@y("Y-30d", "Y-30a-c: tuneConfigPayloadSha256 / tuneConfigXmlSha256 equal SHA-256 of the payload and of the XML")
def y30d():
    res = []
    for kind in ("256k", "32m", "random"):
        s, b, lim, psha, xsha = _tc_fixture(kind)
        t, fw = fw_of(b, lim)
        got_p, xml = D.locate_tuneconfig(t, fw, lim)
        res.append((kind, got_p == psha, hashlib.sha256(xml).hexdigest() == xsha))
    _TC.clear()
    return all(a and b for _, a, b in res), str(res)


def _corpus():
    loc = H.load_locator(False)
    if loc is None:
        raise Harness("corpus locator absent")
    cor = H.Corpus(loc)
    return [(k, cor.raw(k)) for k in sorted(loc["packages"])]


@y("Y-31", "every corpus package: tree.reads records the TuneConfig leaf (N45 through leaf_view)")
def y31():
    res = []
    for k, raw in _corpus():
        x = A._mandatory(raw, LIM())
        buf = C.unwrap(raw, LIM())[0]
        t = C.Tree(buf, LIM())
        fw = [c for c in S.find_package_root(t).children if c.x == 0x05][0]
        D.locate_tuneconfig(t, fw, LIM())
        cands = D.xz_candidates(t, fw)
        tc = [n for n in cands if b"<TuneConfig" in D._peek(t.leaf_view(n), LIM())]
        res.append(len(tc) == 1 and t.reads.count(tc[0].off) >= 3)
        del x
    return all(res) and len(res) == 13, f"{sum(res)}/{len(res)} corpus packages record the TuneConfig leaf (walk, peek, decode)"


# ============================================================== XML (X)

SITES = ("tuneconfig", "objs_prop", "reference")
SITE_CODES = {"tuneconfig": ("dictionary_limit_exceeded", "dictionary_unparseable"),
              "objs_prop": ("package_properties_limit_exceeded", "package_properties_unparseable"),
              "reference": ("reference_limit_exceeded", "reference_unparseable")}


def site_parse(site, xml, xml_depth=64):
    """The site's own bounded parse; returns "admitted" or the site code."""
    try:
        if site == "tuneconfig":
            D._parse_xml(xml, xml_depth)
        elif site == "objs_prop":
            A._disabled_axes({"_objsProp": xml}, xml_depth)
        else:
            R._xml(xml, xml_depth)
        return "admitted"
    except C.M1Refusal as e:
        return e.code
    except R.ReferenceError_ as e:
        return e.code


class ETCount:
    def __enter__(self):
        self.n = 0
        real = C.ET.fromstring

        def counted(x, *a, **k):
            self.n += 1
            return real(x, *a, **k)
        self._p = patched(C.ET, "fromstring", counted)
        self._p.__enter__()
        return self

    def __exit__(self, *e):
        self._p.__exit__(None, None, None)
        return False


_TCX = None


def _tc_with(inner):
    """The default TuneConfig with ``inner`` placed inside <Project>."""
    global _TCX
    if _TCX is None:
        _TCX = M.tuneconfig_xml(M.spec())
    a = b'<Project Name="Synthetic Firmware"/>'
    assert _TCX.count(a) == 1
    return _TCX.replace(a, b'<Project Name="Synthetic Firmware">' + inner + b"</Project>")


def _deep(k, tag=b"n"):
    return b"<%s>" % tag * k + b"</%s>" % tag * k


def _tc_outcome(xml, lim=None):
    return code_of(outcome(M.build(M.spec(tuneconfig=xml)), lim))


@y("Y-40a", "default TuneConfig + 994 nested levels through extract_bytes -> dictionary_limit_exceeded; no RecursionError")
def y40a():
    r = _tc_outcome(_tc_with(_deep(994)))
    return r == "dictionary_limit_exceeded", r


@y("Y-40b", "5,000 and 200,000 nested levels -> dictionary_limit_exceeded; no RecursionError")
def y40b():
    res = {k: _tc_outcome(_tc_with(_deep(k))) for k in (5000, 200_000)}
    return all(v == "dictionary_limit_exceeded" for v in res.values()), str(res)


@y("Y-40c", "document depth exactly xml_depth (64) accepted, 65 refused; and 256 / 257 with xml_depth = 256 (tier N)")
def y40c():
    res = {}
    for xd in (64, 256):
        lim = LIM(xml_depth=xd)
        k = xd - 2                       # TuneConfig (1) / Project (2) / k nested levels
        res[(xd, xd)] = _tc_outcome(_tc_with(_deep(k)), lim)
        res[(xd, xd + 1)] = _tc_outcome(_tc_with(_deep(k + 1)), lim)
    ok = all(v == "extracted" for (x, d), v in res.items() if d == x) and \
        all(v == "dictionary_limit_exceeded" for (x, d), v in res.items() if d == x + 1)
    return ok, "(xml_depth, document depth): " + str(res)


@y("Y-40d", "nested BuiltIn.Group/Items at xml_depth -> accepted; item path is the dotted group path as in C1; one more level refused")
def y40d():
    def at(g):
        path = ".".join(f"G{i}" for i in range(g)) + ".Deep"
        s = M.spec()
        s["items"] = s["items"] + [M.P(path, "f32", 0x10, "deg")]
        o = outcome(M.build(s))
        return o, path
    g, last = 1, None
    while True:
        o, path = at(g)
        if code_of(o) != "extracted":
            break
        last = (g, o, path)
        g += 1
    g0, o0, p0 = last
    ids = [i.id for i in o0[1]]
    hit = [i for i in ids if i.endswith(p0)]
    ok = code_of(o) == "dictionary_limit_exceeded" and len(hit) == 1
    return ok, f"deepest accepted: {g0} groups (item {hit}); {g0 + 1} groups -> {code_of(o)}"


_C1_SNAPSHOT = ROOT / "local" / "motec-m1" / "work" / "run-034" / "C1-snapshot" / "motec_m1_dictionary.py"


def _c1_dictionary():
    import importlib.util
    if not _C1_SNAPSHOT.exists():
        raise Harness("C1 dictionary snapshot absent")
    if hashlib.sha256(_C1_SNAPSHOT.read_bytes()).hexdigest() != \
            "b0b69a5116ce429c88dfcff44635a44a887ef7495b076f22b58a7a67253729e3":
        raise Harness("C1 dictionary snapshot hash differs")
    spec = importlib.util.spec_from_file_location("c1_dictionary_snapshot", _C1_SNAPSHOT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@y("Y-40e", "every corpus TuneConfig: dictionary (items: paths, order, entries; enums; sections; identity) identical to C1's parse")
def y40e():
    c1 = _c1_dictionary()
    res = []
    for k, raw in _corpus():
        buf = C.unwrap(raw, LIM())[0]
        t = C.Tree(buf, LIM())
        fw = [c for c in S.find_package_root(t).children if c.x == 0x05][0]
        _, xml = D.locate_tuneconfig(t, fw, LIM())
        new = D.parse(bytes(xml), LIM())
        old = c1.parse(bytes(xml), LIM())
        new = {k: v for k, v in new.items() if k not in ("fixedIo", "enableTags")}   # added in 0.3.0
        res.append(canonical_bytes({"d": new}) == canonical_bytes({"d": old}))
    return all(res) and len(res) == 13, f"{sum(res)}/{len(res)} corpus dictionaries byte-identical (canonical) to C1's parse"


def _objs_outcome(objs, lim=None):
    return code_of(outcome(M.build(M.spec(objs=objs)), lim))


def _ref_outcome(units_xml, lim=None):
    b = M.build(M.spec())
    plain = outcome(b, lim)
    o = outcome(b, lim, {"units": write("u-%s.xml" % hashlib.sha256(units_xml).hexdigest()[:10], units_xml)})
    w = [x for x in o[3] if x.startswith("reference_units")]
    return w, mand_digest(o) == mand_digest(plain)


@y("Y-40f", "xml_depth + 1 in objs-prop XML and in reference XML -> package_properties_limit_exceeded refusal (mandatory site, as C1's objs codes) / reference_limit_exceeded warning, mandatory output identical; no RecursionError")
def y40f():
    objs = _objs_outcome(('<?xml version="1.0"?>\n<Objs>' + "<n>" * 64 + "</n>" * 64 + "</Objs>"))
    objs_ok = _objs_outcome(('<?xml version="1.0"?>\n<Objs>' + "<n>" * 63 + "</n>" * 63 + "</Objs>"))
    deep_units = M.UNITS_XML.replace(b'<Quantities version="9.9">', b'<Quantities version="9.9">' + _deep(64), 1)
    w, same = _ref_outcome(deep_units)
    huge = _objs_outcome('<Objs>' + "<n>" * 200_000 + "</n>" * 200_000 + "</Objs>", LIM(objs_prop_bytes=8 * MiB))
    ok = (objs == "package_properties_limit_exceeded" and objs_ok == "extracted" and huge == objs
          and w == ["reference_units_unusable: reference_limit_exceeded"] and same)
    return ok, f"objs depth 65 {objs}; depth 64 {objs_ok}; 200,000 levels {huge}; reference {w}, mandatory identical {same}"


def _wide(n):
    return b"<r>" + b"<a/>" * n + b"</r>"


@y("Y-40g", "XML_NODES + 1 <a/> elements at each of the 3 sites -> site limit code; no ElementTree allocated (peak <= 4 MiB)")
def y40g():
    doc = _wide(C.XML_NODES)                       # r + XML_NODES a = XML_NODES + 1 nodes
    res = []
    for site in SITES:
        with ETCount() as et:
            r, pk = peak(lambda: site_parse(site, doc))
        res.append((site, r, et.n, pk, r == SITE_CODES[site][0] and et.n == 0 and pk <= 4 * MiB))
    tc = _tc_outcome(_tc_with(b"<a/>" * C.XML_NODES))
    ob = _objs_outcome("<Objs>" + "<a/>" * C.XML_NODES + "</Objs>", LIM(objs_prop_bytes=8 * MiB))
    w, same = _ref_outcome(b"<Quantities>" + b"<a/>" * C.XML_NODES + b"</Quantities>")
    ok = all(x[4] for x in res) and tc == "dictionary_limit_exceeded" and ob == "package_properties_limit_exceeded" \
        and w == ["reference_units_unusable: reference_limit_exceeded"] and same
    return ok, (f"bounded parse (site, code, ET calls, peak): {[x[:4] for x in res]}; "
                f"pipeline: TuneConfig {tc}, objs {ob}, units {w} (mandatory identical {same})")


def _exact_nodes(unit, per, n=None):
    """A document of exactly ``n`` nodes (default XML_NODES): root with pad
    attributes + k copies of ``unit`` (``per`` nodes each)."""
    n = C.XML_NODES if n is None else n
    k, pad = divmod(n - 1, per)
    root = b"<r" + b"".join(b' p%d="1"' % i for i in range(pad)) + b">"
    return root + unit * k + b"</r>"


_H_UNITS = {"text": (b"<t>some text</t>", 1),
            "attr8": (b"<e" + b"".join(b' a%d="v%d"' % (i, i) for i in range(8)) + b"/>", 9),
            "corpus-like": (b'<BuiltIn.Parameter Name="P"><Properties><Value Type="f32" Address="0x10" Unit="deg"/>'
                            b'</Properties></BuiltIn.Parameter>', 7)}


@y("Y-40h", "text / 8-attribute / corpus-like shapes at exactly XML_NODES (admitted, peak <= 291 B x nodes + payload) and XML_NODES + 1 (refused)")
def y40h():
    res = []
    for name, (unit, per) in _H_UNITS.items():
        doc = _exact_nodes(unit, per)
        r, pk = peak(lambda: site_parse("tuneconfig", doc))
        bound = C.MODEL_COEFFICIENTS["xml_node"] * C.XML_NODES + len(doc)
        r2 = site_parse("tuneconfig", _exact_nodes(unit, per, C.XML_NODES + 1))
        res.append((name, r, pk, bound, r2, r == "admitted" and pk <= bound and r2 == "dictionary_limit_exceeded"))
        del doc
        gc.collect()
    return all(x[5] for x in res), "(shape, at cap, peak, bound, at cap + 1): " + str([x[:5] for x in res])


@y("Y-40i", "one start tag longer than MAX_TAG_BYTES (2**20 attributes) at each site -> site limit code; peak <= 1 MiB")
def y40i():
    doc = b"<r " + b" ".join(b'a%d=""' % i for i in range(1 << 20)) + b"/>"
    res = []
    for site in SITES:
        with ETCount() as et:
            r, pk = peak(lambda: site_parse(site, doc))
        res.append((site, r, pk, r == SITE_CODES[site][0] and pk <= MiB and et.n == 0))
    return all(x[3] for x in res), str([x[:3] for x in res])


@y("Y-40j", "tag guard: '>' and '<' inside comments, CDATA, PIs and quoted values -> same decision as expat; a tag of exactly MAX_TAG_BYTES admitted, + 1 refused")
def y40j():
    docs = [b'<r a="x>y" b=\'1>2\'><!-- > < <x --><![CDATA[ < > <y ]]><?pi > < ?>t</r>',
            b"<r><!-- unterminated comment </r>",
            b'<r a="unterminated></r>',
            b"<r><![CDATA[ x </r>",
            b'<r a="&gt;&lt;">&lt;</r>',
            b"<r><?pi no end </r>"]
    res = []
    for d in docs:
        try:
            _expat.ParserCreate().Parse(d, True)
            ex = "admitted"
        except _expat.ExpatError:
            ex = "dictionary_unparseable"
        got = site_parse("tuneconfig", d)
        res.append((ex, got, ex == got))
    cap = C.MAX_TAG_BYTES

    def tag_of(total):
        head = b'<r a="'
        tail = b'"/>'
        return head + b"x" * (total - len(head) - len(tail)) + tail
    at = site_parse("tuneconfig", tag_of(cap))
    over = site_parse("tuneconfig", tag_of(cap + 1))
    ok = all(x[2] for x in res) and at == "admitted" and over == "dictionary_limit_exceeded"
    return ok, f"(expat, guard+parse): {[x[:2] for x in res]}; tag of {cap} B {at}; {cap + 1} B {over}"


@y("Y-40k", "precedence: depth excess before a malformation -> limit code; malformation before a depth excess -> unparseable code (each site)")
def y40k():
    deep_then_bad = b"<a>" * 70 + b"<b></a>"
    bad_then_deep = b"<a><b></a>" + b"<c>" * 70
    res = []
    for site in SITES:
        a = site_parse(site, deep_then_bad)
        b = site_parse(site, bad_then_deep)
        res.append((site, a, b, a == SITE_CODES[site][0] and b == SITE_CODES[site][1]))
    return all(x[3] for x in res), str([x[:3] for x in res])


# ================================================ resources and admission

IMG4 = 4 * MiB


def table_spec(k, stores=1, differ=False, display=False, cells=(1024, 1020), img=IMG4):
    """k aggregate tables over one image (ported from pipeline_memory.py)."""
    s = (M.two_store_spec if stores == 2 else M.spec)(image_size=img, section_size=img,
                                                      groups=[(0, (0x000, 0x080)), (1, (0x080, img)), (2, (0, 0))])
    s["items"] = s["items"] + [M.T(f"Agg.T{i}", M.AX(None, "f32", 0x1000, "deg" if display else None),
                                   {"x": M.AX(cells[0], "f32", 0x0), "y": M.AX(cells[1], "f32", 0x0)},
                                   display=("dADV", "1") if display else None) for i in range(k)]
    if differ:
        im = bytearray(M.make_image(s["words"], s["image_size"]))
        for o in range(0x2000, img, 4096):
            im[o:o + 4] = b"\x00\x00\x80\x3f"
        s["stores"][1]["image"] = bytes(im)
    return s


def scalar_spec(n, stores=1):
    s = M.two_store_spec() if stores == 2 else M.spec()
    if stores == 2:
        im = bytearray(M.make_image(s["words"], s["image_size"]))
        im[0x10:0x14] = b"\x00\x00\x80\x3f"
        s["stores"][1]["image"] = bytes(im)
    s["items"] = s["items"] + [M.P(f"Wide.P{i}", "f32", 0x10, "deg", display=("dADV", "1")) for i in range(n)]
    return s


def m1sys_big(nrec):
    hw = M.hardware_xml()
    inner = M.cont(0x04, [M.cont(0x09, [M.prop("name", M.string("09.09.09.0009"))]),
                          M.cont(0x03, [M.cont(0x09, [M.prop("name", M.string("hardware.xml"))]), M.rec(0x07, 0, 1, hw)]),
                          M.cont(0x01, [M.leaf(0x02, b"")] * nrec)])
    return M.cont(0x04, [M.rec(0x04, 0, 3, b"sys"), M.blob(inner)])


@y("Y-41a", "defaults; 8 tables x 1,044,480 cells over one 4 MiB image -> tables beyond the budget get table_resource_limit_exceeded (not table_dimensions_invalid)")
def y41a():
    o = outcome(M.build(table_spec(8)), LIM(input_bytes=16 * MiB))
    if o[0] != "items":
        return False, code_of(o)
    agg = {i.id: i for i in o[1] if i.level == "tables" and "Agg.T" in i.id}
    st = {k: i.meta.get("status") for k, i in agg.items()}
    lim_ = sorted(k for k, v in st.items() if v == V.TABLE_RESOURCE_STATUS)
    dec = sorted(k for k, i in agg.items() if i.value is not None)
    ok = len(agg) == 8 and len(dec) == 2 and len(lim_) == 6 and "table_dimensions_invalid" not in st.values()
    warn = [w for w in o[3] if w.startswith("table_resource_limit_exceeded")]
    return ok, f"decoded {len(dec)}, resource-limited {len(lim_)}, statuses {sorted(set(map(str, st.values())))}; warning {warn}"


CEIL = dict(C.CEILINGS)


@y("Y-41b", "all native ceilings at once through extract_bytes -> limits_invalid before the input is read")
def y41b():
    sig = inspect.signature(A.extract_bytes)
    ok, r, touched = T._entry_rejects(A.extract_bytes, sig, dict(CEIL))
    est = C.admission_estimate(dict(CEIL))
    return ok, f"{r}; input touched {touched}; model estimate {est / GiB:.2f} GiB"


@y("Y-41c", "each accepted-test override at its entry: records=10**9 through C.Tree validates; the others are admitted at extract_bytes")
def y41c():
    b = M.build(M.spec())
    res = []
    try:
        C.Tree(M.build_tree(M.spec()), LIM(records=10 ** 9))
        res.append(("records=10**9 C.Tree", "validated", True))
    except Exception as e:                                   # noqa: BLE001
        res.append(("records=10**9 C.Tree", repr(e), False))
    for over in _OVERRIDES[:-1]:
        o = outcome(b, LIM(**over))
        res.append((over, code_of(o), not (o[0] == "raised" and "limits_invalid" in o[1]),
                    round(C.admission_estimate(LIM(**over)) / GiB, 2)))
    return all(x[2] for x in res), str(res)


SUPPORTED_MAX = {"input_bytes": 247_918_528, "tree_bytes": 247_918_528, "tuneconfig_bytes": 247_918_528,
                 "records": 718_079, "image_bytes": 49_396_720, "reference_bytes": 197_586_880,
                 "m1sys_bytes": 214_364_096, "objs_prop_bytes": 185_003_968, "table_cells_total": 3_294_566}


@y("Y-41d", "each key at its tier-S maximum (05 section 3) through extract_bytes validates; maximum + 1 -> limits_invalid; stores / XZ keys admitted at their native ceilings")
def y41d():
    b = M.build(M.spec())
    res = []
    for k, v in SUPPORTED_MAX.items():
        a = code_of(outcome(b, LIM(**{k: v})))
        r = _raises_invalid(lambda: A.extract_bytes(b, limits=LIM(**{k: v + 1})))
        res.append((k, a, r, a == "extracted" and r == "ValueError(limits_invalid)"))
    for k in ("stores", "xz_dictionary_bytes", "xz_decoder_bytes"):
        a = code_of(outcome(b, LIM(**{k: C.CEILINGS[k]})))
        res.append((k, a, "-", a == "extracted"))
    return all(x[3] for x in res), str([x[:3] for x in res])


def _items_spec(n_total):
    s = M.spec()
    base = len(A._mandatory(M.build(s), LIM())["dic"]["items"])
    s["items"] = s["items"] + [M.P(f"Cap.P{i}", "f32", 0x10, "deg") for i in range(n_total - base)]
    return s, base


@y("Y-41e", "DICTIONARY_ITEMS dictionary items -> extracts; DICTIONARY_ITEMS + 1 -> dictionary_limit_exceeded")
def y41e():
    s, base = _items_spec(C.DICTIONARY_ITEMS)
    a = code_of(outcome(M.build(s)))
    s2, _ = _items_spec(C.DICTIONARY_ITEMS + 1)
    b = code_of(outcome(M.build(s2)))
    return a == "extracted" and b == "dictionary_limit_exceeded", f"{C.DICTIONARY_ITEMS} items {a}; +1 {b} (fixture base {base} items)"


# ---- children (one subprocess per measurement: clean tracemalloc baseline)

T16 = {"input_bytes": 16 * MiB}


def _child_cases():
    n_cap = C.DICTIONARY_ITEMS - len(A._mandatory(M.build(M.spec()), LIM())["dic"]["items"])
    return {
        "f: 2 stores different + display tables": lambda: (table_spec(4, 2, differ=True, display=True), "units", T16),
        "f: scalar items at the cap, 2 stores different + display": lambda: (scalar_spec(n_cap, 2), "units", T16),
        "f: axis-heavy + display": lambda: (table_spec(4, 1, cells=(1, 1_044_480), display=True), "units", T16),
        "f: 2 stores different + units + system": lambda: (table_spec(4, 2, differ=True, display=True), "both", T16),
        "g: tables k=2 1 store + display": lambda: (table_spec(2, 1, display=True, cells=(1024, 255)), "units", T16),
        "g: tables k=6 1 store + display": lambda: (table_spec(6, 1, display=True, cells=(1024, 255)), "units", T16),
        "g: scalars 15,000, 2 stores different + display": lambda: (scalar_spec(15_000, 2), "units", T16),
        "g: scalars 60,000, 2 stores different + display": lambda: (scalar_spec(60_000, 2), "units", T16),
    }


def child(name):
    if name.startswith("node:"):
        _, shape, n = name.split(":")
        unit, per = _H_UNITS[shape]
        doc = _exact_nodes(unit, per, int(n))
        gc.collect()
        tracemalloc.start()
        C.parse_xml_bounded(doc, 64, lambda: RuntimeError("limit"), lambda: RuntimeError("bad"))
        pk = tracemalloc.get_traced_memory()[1]
        print(json.dumps({"peak": pk, "units": int(n)}))
        return
    if name.startswith("m1sys:"):
        n = int(name.split(":")[1])
        p = write("s%d.m1sys" % n, m1sys_big(n))
        gc.collect()
        tracemalloc.start()
        R.load_system(p, LIM(m1sys_bytes=8 * MiB))
        pk = tracemalloc.get_traced_memory()[1]
        print(json.dumps({"peak": pk, "units": n}))
        return
    spec, refs, over = _child_cases()[name]()
    p = write("child.m1pkg", M.build(spec))
    r = None
    if refs == "units":
        r = H.refs(units=M.UNITS_XML)
    elif refs == "both":
        r = H.refs(units=M.UNITS_XML, system=H.SYS)
    lim = LIM(**over)
    gc.collect()
    tracemalloc.start()
    t0 = time.perf_counter()
    env = A.run(p, references=r, limits=lim)
    pk = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    tabs = [i for i in env["content"]["items"] if i.get("level") == "tables"] if isinstance(env.get("content"), dict) else []
    print(json.dumps({"peak": pk, "s": round(time.perf_counter() - t0, 1), "estimate": C.admission_estimate(lim),
                      "cfg": C.effective_configuration(lim)[1], "items": len(env["content"]["items"]),
                      "tables": len(tabs)}))


def run_child(name):
    import subprocess
    out = subprocess.run([sys.executable, __file__, "--child", name], capture_output=True, text=True)
    try:
        return json.loads(out.stdout.strip().splitlines()[-1])
    except Exception:                                        # noqa: BLE001
        raise Harness(f"child {name} failed: {out.stderr[-400:]}")


@y("Y-41f", "measured run(path) peak <= the model's estimate for the same configuration (4 configurations; recorded, not a guarantee)")
def y41f():
    res = []
    for name in [n for n in _child_cases() if n.startswith("f:")]:
        r = run_child(name)
        res.append((name[3:], r["peak"], r["estimate"], r["s"], r["cfg"][:16], r["peak"] <= r["estimate"]))
    return all(x[5] for x in res), "; ".join(
        f"{n}: peak {p / MiB:.1f} MiB <= estimate {e / MiB:.0f} MiB ({s} s, cfg {c})" for n, p, e, s, c, _ in res)


@y("Y-41g", "slopes re-measured on the implementation: per charged unit, per item, per XML node, per m1sys record, each <= its model coefficient")
def y41g():
    K = C.MODEL_COEFFICIENTS
    a, b = run_child("g: tables k=2 1 store + display"), run_child("g: tables k=6 1 store + display")
    unit = 1024 * 255 + 1024 + 255
    s_unit = (b["peak"] - a["peak"]) / (4 * unit)
    a, b = run_child("g: scalars 15,000, 2 stores different + display"), run_child("g: scalars 60,000, 2 stores different + display")
    s_item = (b["peak"] - a["peak"]) / 45_000
    s_node = 0
    for shape in _H_UNITS:
        a, b = run_child(f"node:{shape}:262144"), run_child(f"node:{shape}:1048576")
        s_node = max(s_node, (b["peak"] - a["peak"]) / (1048576 - 262144))
    a, b = run_child("m1sys:50000"), run_child("m1sys:150000")
    s_rec = (b["peak"] - a["peak"]) / 100_000
    rows = [("charged unit", s_unit, K["charged_unit"]), ("value item", s_item, K["item"]),
            ("XML node (max of 3 shapes)", s_node, K["xml_node"]), ("m1sys record", s_rec, K["m1sys_record"])]
    return all(s <= c for _, s, c in rows), "; ".join(f"{n} {s:.1f} B (coefficient {c})" for n, s, c in rows)


@y("Y-41h", "tier T: a raised SUPPORTED_PEAK_BYTES is visible only inside the test context; no public entry has a parameter that changes it")
def y41h():
    lim = LIM(table_cells_total=4 * MiB)
    before = _raises_invalid(lambda: C.admit_limits(lim))
    with tier_t(4 * GiB):
        inside = _raises_invalid(lambda: C.admit_limits(lim))
    after = _raises_invalid(lambda: C.admit_limits(lim))
    params = set()
    for mod in (A, C, D, S, V, R):
        for name, obj in vars(mod).items():
            if not name.startswith("_") and inspect.isfunction(obj) and obj.__module__ == mod.__name__:
                params |= set(inspect.signature(obj).parameters)
    leaky = sorted(p for p in params if any(w in p.lower() for w in ("peak", "budget", "supported", "tier")))
    ok = before == after == "ValueError(limits_invalid)" and inside == "returned" and not leaky
    return ok, f"outside {before}; inside {inside}; after {after}; suspicious public parameters {leaky}"


# ======================================================= table budget (B5)

def _tables(o):
    return {i.id: i for i in o[1] if i.level == "tables"}


def _charges(spec, n_images):
    dic = A._mandatory(M.build(spec), LIM())["dic"]
    tabs = [i for i in dic["items"] if i["kind"] == "Table" and (i.get("axes", {}).get("body") or {}).get("base") == 0]
    per = [(i["path"], n_images * V.table_charge(i, LIM()["table_cells"])) for i in tabs]
    return [p for p in per if p[1] > 0]


def _diff_spec():
    d = M.default_spec()
    im = bytearray(M.make_image(d["words"], d["image_size"]))
    im[0x70:0x74] = b"\x00\x00\x80\x3f"                  # Tab.One body cell 0
    s = M.two_store_spec()
    s["stores"][1]["image"] = bytes(im)
    return s


def _budget_run(spec, total, refs=None):
    o = outcome(M.build(spec), LIM(table_cells_total=total), refs)
    if o[0] != "items":
        raise Harness(f"fixture refused: {code_of(o)}")
    tabs = _tables(o)
    return {"o": o, "resource": sorted(k for k, i in tabs.items() if i.meta.get("status") == V.TABLE_RESOURCE_STATUS),
            "otherCopy": sorted(k for k, i in tabs.items() if "otherCopy" in i.meta),
            "counts": o[2]["tables"], "warn": [w for w in o[3] if w.startswith("table_resource_limit_exceeded")],
            "words": [w for w in o[3] if w.startswith("copies_differ_words")]}


@y("Y-42a", "1 store, table_cells_total = full charge -> all decoded; full - 1 -> the last table resource-limited (extracted - 1, unknown + 1)")
def y42a():
    s = M.spec()
    ch = _charges(s, 1)
    full = sum(c for _, c in ch)
    a, b = _budget_run(s, full), _budget_run(s, full - 1)
    ok = (a["resource"] == [] and b["resource"] == [ch[-1][0]]
          and b["counts"]["extracted"] == a["counts"]["extracted"] - 1 and b["counts"]["unknown"] == a["counts"]["unknown"] + 1)
    return ok, f"charges {ch}; full {full}: {a['counts']}; full - 1: {b['counts']}, resource-limited {b['resource']}"


@y("Y-42b", "2 identical stores, full / full - 1 -> the same eligible set in both copies; no otherCopy")
def y42b():
    s = M.two_store_spec()
    full = sum(c for _, c in _charges(s, 2))
    a, b = _budget_run(s, full), _budget_run(s, full - 1)
    ok = a["resource"] == [] and len(b["resource"]) == 1 and a["otherCopy"] == b["otherCopy"] == []
    return ok, f"full: resource {a['resource']}, otherCopy {a['otherCopy']}; full - 1: resource {b['resource']}, otherCopy {b['otherCopy']}"


@y("Y-42c", "2 different stores (one genuine difference), full / full - 1 -> otherCopy = only the genuine difference; the last table resource-limited in both")
def y42c():
    s = _diff_spec()
    ch = _charges(s, 2)
    full = sum(c for _, c in ch)
    a, b = _budget_run(s, full), _budget_run(s, full - 1)
    ok = a["otherCopy"] == b["otherCopy"] == ["Tab.One"] and a["resource"] == [] and b["resource"] == [ch[-1][0]]
    return ok, f"full: otherCopy {a['otherCopy']}; full - 1: otherCopy {b['otherCopy']}, resource {b['resource']}"


@y("Y-42d", "2 different stores; the differing table ineligible -> resource-limited in both copies; no otherCopy for it; image-word warning unchanged")
def y42d():
    s = _diff_spec()
    ch = _charges(s, 2)
    k = [p for p, _ in ch].index("Tab.One")
    cut = max(1, sum(c for _, c in ch[:k]))           # table_cells_total >= 1
    a, b = _budget_run(s, sum(c for _, c in ch)), _budget_run(s, cut)
    ok = "Tab.One" in b["resource"] and b["otherCopy"] == [] and a["words"] == b["words"] and a["words"]
    return ok, f"budget {cut}: resource {b['resource']}, otherCopy {b['otherCopy']}; word warning full {a['words']} / cut {b['words']}"


@y("Y-42e", "resource-limited item shape: provenance unknown, value null, meta {bodyType, bodyUnit, status}, counted tables.unknown")
def y42e():
    s = M.spec()
    ch = _charges(s, 1)
    b = _budget_run(s, sum(c for _, c in ch) - 1)
    it = _tables(b["o"])[ch[-1][0]]
    ok = (it.provenance == "unknown" and it.value is None
          and set(it.meta) == {"bodyType", "bodyUnit", "status"} and it.meta["status"] == V.TABLE_RESOURCE_STATUS)
    return ok, f"{it.id}: provenance {it.provenance}, value {it.value}, meta {it.meta}, tables {b['counts']}"


@y("Y-42f", "coverage warning only when N >= 1, with exact N, first path and U of T; absent on the whole corpus")
def y42f():
    s = M.spec()
    ch = _charges(s, 1)
    full = sum(c for _, c in ch)
    a = _budget_run(s, full)
    cut = sum(c for _, c in ch[:-3])
    b = _budget_run(s, cut)
    want = ("table_resource_limit_exceeded: 3 table(s) not decoded (dictionary order from %s); charged %d of %d units"
            % (ch[-3][0], cut, cut))
    corpus = []
    for k, raw in _corpus():
        o = outcome(raw)
        corpus.append(o[0] == "items" and not any(w.startswith("table_resource_limit_exceeded") for w in o[3]))
    ok = a["warn"] == [] and b["warn"] == [want] and all(corpus) and len(corpus) == 13
    return ok, f"N=0: {a['warn']}; N=3: {b['warn']}; corpus without the warning {sum(corpus)}/{len(corpus)}"


@y("Y-42g", "display enrichment on a resource-limited table -> display item with status no_stored_value, value null")
def y42g():
    s = table_spec(1, display=True, cells=(4, 4), img=0x2000)
    ch = _charges(s, 1)
    b = _budget_run(s, sum(c for _, c in ch) - 1, H.refs(units=M.UNITS_XML))
    disp = [i for i in b["o"][1] if i.level.startswith("enrichment") and i.meta.get("itemRef") == "Agg.T0"]
    ok = (b["resource"] == ["Agg.T0"] and len(disp) == 1 and disp[0].value is None
          and disp[0].meta.get("status") == "no_stored_value")
    return ok, f"resource {b['resource']}; display items {[(i.id, i.value, i.meta.get('status')) for i in disp]}"


@y("Y-42h", "eligibility is computed before the first image read: V.table is never called for an ineligible table in any store")
def y42h():
    s = _diff_spec()
    ch = _charges(s, 2)
    cut = sum(c for _, c in ch[:2])
    calls, order = [], []
    real_t, real_e = V.table, A.table_eligibility

    def table(image, it, *a, **k):
        calls.append(it["path"])
        order.append("table")
        return real_t(image, it, *a, **k)

    def elig(*a, **k):
        order.append("eligibility")
        return real_e(*a, **k)
    with patched(V, "table", table), patched(A, "table_eligibility", elig):
        b = _budget_run(s, cut)
    inel = set(b["resource"])
    ok = inel and not (inel & set(calls)) and order[0] == "eligibility" and order.count("eligibility") == 1
    return ok, f"ineligible {sorted(inel)}; V.table calls {len(calls)} ({sorted(set(calls))}); first event {order[0]}"


# ============================================= enrichment lifetimes (B7)

@y("Y-43a", "2 different stores + units + system: output identical to the C1 flow (no release); tree, images and decoded released before the first reference read")
def y43a():
    s = _diff_spec()
    b = M.build(s)
    refs = H.refs(units=M.UNITS_XML, system=H.SYS)
    lim = LIM()
    x = A._mandatory(b, lim)                                # the C1 flow: nothing released
    items, counts, warns = A._build_items(x)
    e_items, e_counts, e_warn = R.enrich(x, items, refs, limits=lim)
    ref_digest = canon(items + e_items)
    del x, items, e_items
    seen = {}
    real_m, real_read = A._mandatory, C.read_file

    def mand(data, limits):
        r = real_m(data, limits)
        seen["tree"] = weakref.ref(r["tree"])
        seen["x"] = r
        return r

    def read(path, limit):
        if "at_read" not in seen:
            gc.collect()
            seen["at_read"] = (sorted(k for k in ("tree", "images", "decoded") if k in seen["x"]),
                               seen["tree"]() is None)
        return real_read(path, limit)
    with patched(A, "_mandatory", mand), patched(C, "read_file", read):
        o = outcome(b, lim, refs)
    keys, dead = seen.get("at_read", (None, None))
    ok = o[0] == "items" and canon(o[1]) == ref_digest and keys == [] and dead
    return ok, f"identical {o[0] == 'items' and canon(o[1]) == ref_digest}; at first reference read: keys left {keys}, tree collected {dead}"


@y("Y-43b", "m1sys with 150,000 records: load_system transient <= 181 B per record + raw; no Tree retained after return")
def y43b():
    n = 150_000
    raw = m1sys_big(n)
    p = write("s150k.m1sys", raw)
    trees = []
    real = C.Tree

    class Spy(real):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            trees.append(weakref.ref(self))
    with patched(C, "Tree", Spy):
        r, pk = peak(lambda: R.load_system(p, LIM(m1sys_bytes=8 * MiB)))
    gc.collect()
    bound = C.MODEL_COEFFICIENTS["m1sys_record"] * n + len(raw)
    alive = sum(1 for t in trees if t() is not None)
    ok = not isinstance(r, Exception) and pk <= bound and trees and alive == 0
    return ok, f"peak {pk:,} B <= bound {bound:,} B ({n:,} records, raw {len(raw):,} B); trees built {len(trees)}, alive after return {alive}"


@y("Y-43c", "reference failure (limit, changed, unparseable) for units and system -> warning only; mandatory output byte-identical")
def y43c():
    b = M.build(M.spec())
    want = mand_digest(outcome(b))
    res = []
    bad_units = write("bad-units.xml", b"<Quantities><Quantity>")
    bad_sys = write("bad.m1sys", b"Mo\x00\x00not a system file")
    for key, path, label in (("units", bad_units, "unparseable"), ("system", bad_sys, "unparseable")):
        o = outcome(b, LIM(), {key: path})
        res.append((key, label, [w for w in o[3] if w.startswith("reference_" + key)], mand_digest(o) == want))
    lim = LIM(reference_bytes=len(M.UNITS_XML) - 1, m1sys_bytes=len(H.SYS) - 1)
    for key, data in (("units", M.UNITS_XML), ("system", H.SYS)):
        o = outcome(b, lim, H.refs(**{key: data}))
        res.append((key, "limit", [w for w in o[3] if w.startswith("reference_" + key)], mand_digest(o) == want))
    for key, data in (("units", M.UNITS_XML), ("system", H.SYS)):
        raw = Raw(data, chunk_cap=64, after=(2, lambda q: q.trunc(10)))

        def fake(p, limit, raw=raw):
            return C.read_bounded(raw, limit, stat_of(raw))
        with patched(C, "read_file", fake):
            o = outcome(b, LIM(), H.refs(**{key: data}))
        res.append((key, "changed", [w for w in o[3] if w.startswith("reference_" + key)], mand_digest(o) == want))
    ok = all(r[3] and len(r[2]) == 1 for r in res)
    return ok, str(res)


# ================================================== input copies (B6)

@y("Y-44a", "archive, 16 MiB incompressible tree -> unwrap peak <= 1.1 x tree; tree byte-identical to C1's (zlib of the tail)")
def y44a():
    import random as _r
    s = M.spec(archive=True, image_size=16 * MiB, section_size=16 * MiB,
               groups=[(0, (0x000, 0x080)), (1, (0x080, 16 * MiB)), (2, (0, 0))])
    s["stores"][0]["image"] = _r.Random(3).randbytes(16 * MiB)
    data = M.build(s)
    lim = LIM(input_bytes=64 * MiB, tree_bytes=64 * MiB, image_bytes=16 * MiB)
    ref = zlib.decompress(data[20:])
    (out, pk) = peak(lambda: C.unwrap(data, lim))
    tree = out[0]
    ok = bytes(tree) == ref and pk <= 1.1 * len(ref)
    return ok, f"tree {len(ref) / MiB:.1f} MiB; unwrap peak {pk / MiB:.1f} MiB = {pk / len(ref):.3f} x tree; identical {bytes(tree) == ref}"


@y("Y-44b", "archive inflating past the declared size -> archive_truncated / archive_limit_exceeded (C1 codes); the output buffer is never larger than declared and never holds more than declared bytes")
def y44b():
    tree = M.build_tree(M.spec())
    lim = LIM(tree_bytes=MiB)
    res = []
    for label, data, want in (("declared < actual", M.archive(tree, declared=len(tree) - 100), "archive_truncated"),
                              ("inflates past tree_bytes", M.archive(tree + bytes(8 * MiB), declared=MiB), "archive_limit_exceeded"),
                              ("declared > actual", M.archive(tree, declared=len(tree) + 100), "archive_truncated")):
        declared = struct.unpack_from(">I", data, 16)[0]
        sizes, stored = [], [0]

        class Out(bytearray):
            def __setitem__(self, k, v):
                stored[0] = max(stored[0], k.stop if isinstance(k, slice) else k + 1)
                return super().__setitem__(k, v)

        def rec(n=0):
            sizes.append(n)
            return Out(n)
        C.bytearray = rec                                   # module global shadows the builtin in _inflate
        try:
            C.unwrap(data, lim)
            code = "ok"
        except C.M1Refusal as e:
            code = e.code
        finally:
            del C.bytearray
        res.append((label, code, sizes, stored[0], code == want and sizes == [declared] and stored[0] <= declared))
    return all(x[4] for x in res), "(case, code, output buffers, max bytes stored): " + str([x[:4] for x in res])


@y("Y-44c", "AST: no bytes(<input>) conversion and no unbounded slice copy of the input or tree in the container stage")
def y44c():
    tree = ast.parse(_src("motec_m1_container"))
    funcs = {f.name: f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)}
    bad = []
    for fname in ("unwrap", "_inflate"):
        for n in ast.walk(funcs[fname]):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "bytes":
                bad.append(f"{fname}:{n.lineno} bytes()")
            if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id in ("data", "buf", "out") \
                    and isinstance(n.slice, ast.Slice):
                lo, hi = n.slice.lower, n.slice.upper
                const = all(x is None or isinstance(x, ast.Constant) for x in (lo, hi)) and hi is not None
                if not const and not (n.value.id == "out" and isinstance(n.ctx, ast.Store)):
                    bad.append(f"{fname}:{n.lineno} {ast.unparse(n)}")
    tf = [c for c in ast.walk(tree) if isinstance(c, ast.ClassDef) and c.name == "Tree"][0]
    init = [f for f in tf.body if isinstance(f, ast.FunctionDef) and f.name == "__init__"][0]
    for n in ast.walk(init):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "bytes":
            bad.append(f"Tree.__init__:{n.lineno} bytes()")
    return not bad, f"violations {bad}"


# ================================================================ runner

def header():
    text, sha = C.effective_configuration(C.LIMITS)
    return [f"# M1-B C1-r2 Y-series (tests/m1_amendment_tests.py)",
            f"# effective configuration (limits + constants, canonical JSON): {text}",
            f"# effective configuration sha256: {sha}"]


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--only")
    ap.add_argument("--child")
    a = ap.parse_args(argv)
    if a.child:
        child(a.child)
        return 0
    only = set(a.only.split(",")) if a.only else None
    for line in header():
        print(line, flush=True)
    for tid, label, f in Y:
        if only and tid not in only:
            continue
        t0 = time.perf_counter()
        try:
            ok, detail = f()
            st = "PASS" if ok else "FAIL"
        except Harness as e:
            st, detail = "HARNESS", str(e)
        except Exception as e:                               # noqa: BLE001
            import traceback
            st, detail = "FAIL", f"{type(e).__name__}: {e} | " + traceback.format_exc(limit=3).replace("\n", " ")[-500:]
        RESULTS.append({"id": tid, "status": st, "label": label, "detail": str(detail),
                        "seconds": round(time.perf_counter() - t0, 1)})
        print(f"{tid:7s} {st:7s} {label}\n        {detail}", flush=True)
    tally = collections.Counter(r["status"] for r in RESULTS)
    print("# totals: " + ", ".join(f"{k} {v}" for k, v in sorted(tally.items())))
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps({"header": header(), "results": RESULTS}, indent=1), encoding="utf-8")
    return 0 if tally.get("PASS", 0) == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
