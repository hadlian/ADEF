"""Synthetic XZ fixtures for the C1-r2 Y-series (tests/m1_amendment_tests.py).

Every byte here is invented at run time; nothing proprietary is used. The
builders are ported from the C1 amendment research prototypes
(fixtures_xz.py, adversarial_work.py, differential.py; r1-r3 packages) and
Grok's counterexample builder (verbatim, run-031 evidence supplement). A
"valid" fixture is checked against liblzma by the test that uses it; a premise
failure is reported as HARNESS, never PASS.
"""
from __future__ import annotations

import hashlib
import lzma
import random
import struct
import zlib

MAGIC = b"\xfd7zXZ\x00"
CHECK_SIZE = {0: 0, 1: 4, 4: 8, 10: 32}


def crc(b):
    return struct.pack("<I", zlib.crc32(b) & 0xFFFFFFFF)


def vli(n):
    out = bytearray()
    while n >= 0x80:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    out.append(n)
    return bytes(out)


def _crc64(data):
    poly, c = 0xC96C5795D7870F42, 0xFFFFFFFFFFFFFFFF
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ (poly if c & 1 else 0)
    return c ^ 0xFFFFFFFFFFFFFFFF


def check_of(kind, data):
    if kind == 0:
        return b""
    if kind == 1:
        return crc(data)
    if kind == 4:
        return struct.pack("<Q", _crc64(data))
    if kind == 10:
        return hashlib.sha256(data).digest()
    return bytes(4)                                       # reserved IDs 2/3: 4-byte field


def stream_header(check=1, flags=None):
    f = bytes([0, check]) if flags is None else flags
    return MAGIC + f + crc(f)


def footer(index_len, check=1, flags=None):
    f = bytes([0, check]) if flags is None else flags
    bs = struct.pack("<I", index_len // 4 - 1)
    return crc(bs + f) + bs + f + b"YZ"


def index(records):
    body = b"\x00" + vli(len(records)) + b"".join(vli(u) + vli(n) for u, n in records)
    body += bytes((-len(body)) & 3)
    return body + crc(body)


def lzma2_raw_uncompressed(payload):
    """LZMA2 uncompressed chunks (0x01 first, then 0x02), then the end marker."""
    out, first = bytearray(), True
    for i in range(0, len(payload), 65536):
        part = payload[i:i + 65536]
        out += (b"\x01" if first else b"\x02") + struct.pack(">H", len(part) - 1) + part
        first = False
    return bytes(out) + b"\x00"


def block_header(csize=None, usize=None, filters=((0x21, b"\x10"),), reserved=0,
                 nfilters=None, pad_byte=0, bad_crc=False, size_byte=None, raw_filters=None):
    """A block header. ``raw_filters`` replaces the encoded filter flags."""
    flags = ((0x40 if csize is not None else 0) | (0x80 if usize is not None else 0)
             | (((len(filters) if nfilters is None else nfilters) - 1) & 3) | reserved)
    body = bytes([flags])
    if csize is not None:
        body += csize if isinstance(csize, bytes) else vli(csize)
    if usize is not None:
        body += usize if isinstance(usize, bytes) else vli(usize)
    if raw_filters is not None:
        body += raw_filters
    else:
        for fid, props in filters:
            body += vli(fid) + vli(len(props)) + props
    total = 1 + len(body) + 4
    pad = (-total) & 3
    total += pad
    h = bytes([total // 4 - 1 if size_byte is None else size_byte]) + body + bytes([pad_byte]) * pad
    c = crc(h)
    if bad_crc:
        c = bytes([c[0] ^ 1]) + c[1:]
    return h + c


def build(blocks, check=1, flags=None, records=None, index_bytes=None, footer_bytes=None,
          header_bytes=None):
    """One stream from blocks: dicts with ``raw`` (LZMA2 data), ``data``
    (uncompressed, for the check value) and optional ``header``,
    ``padding`` (bytes), ``check_bytes``. Returns (stream, declared)."""
    out = stream_header(check, flags) if header_bytes is None else header_bytes
    recs, total = [], 0
    csz = CHECK_SIZE.get(check, 4)
    for b in blocks:
        h = b.get("header") or block_header()
        raw = b["raw"]
        pad = b.get("padding", bytes((-len(raw)) & 3))
        chk = b.get("check_bytes", check_of(check, b["data"]))
        out += h + raw + pad + chk
        recs.append((len(h) + len(raw) + csz, len(b["data"])))
        total += len(b["data"])
    idx = index(recs if records is None else records) if index_bytes is None else index_bytes
    out += idx
    out += footer(len(idx), check, flags) if footer_bytes is None else footer_bytes
    return out, total


def block(data, check=1, dict_props=0x10, sizes=(False, False), raw=None, props_override=None):
    comp = raw if raw is not None else lzma.compress(
        data, format=lzma.FORMAT_RAW, filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 1 << 16}])
    p = dict_props if props_override is None else props_override
    h = block_header(csize=len(comp) if sizes[0] else None, usize=len(data) if sizes[1] else None,
                     filters=((0x21, bytes([p])),))
    chk = check_of(check, data)
    return h + comp + bytes((-len(comp)) & 3) + chk, len(h) + len(comp) + len(chk), len(data)


def stream(blocks, check=1):
    """blocks: list of (data, kwargs) -> a valid single stream."""
    out, recs = stream_header(check), []
    for data, kw in blocks:
        b, u, n = block(data, check=check, **kw)
        out += b
        recs.append((u, n))
    idx = index(recs)
    return out + idx + footer(len(idx), check), sum(n for _, n in recs)


def leaf_blob(s, declared):
    return struct.pack(">I", declared) + s


def oracle(s):
    """liblzma's single-stream decision: ("ok"|"trailing"|"error", length)."""
    d = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
    try:
        out = d.decompress(s)
    except lzma.LZMAError:
        return "error", None
    if not d.eof:
        return "error", None
    return ("ok", len(out)) if not d.unused_data else ("trailing", len(out))


# ------------------------------------------------------- counterexamples

def ag_embedded_footer():
    """Antigravity's counterexample: a 4-aligned CRC-valid footer inside an
    uncompressed chunk (valid stream, 45-byte payload)."""
    bs = struct.pack("<I", 1) + b"\x00\x01"
    emb = crc(bs) + bs + b"YZ"
    payload = b"A" + emb + b"B" * 32
    raw = b"\x01" + struct.pack(">H", len(payload) - 1) + payload + b"\x00"
    bh_body = b"\x02\x00\x21\x01\x10\x00\x00\x00"
    bh = bh_body + crc(bh_body)
    blk = bh + raw + bytes((-len(raw)) & 3) + crc(payload)
    idx = index([(len(bh) + len(raw) + 4, len(payload))])
    s = stream_header(1) + blk + idx + footer(len(idx), 1)
    return leaf_blob(s, len(payload)), payload


def consistent_embedded_stream_end():
    """AUTHOR-NEW-01: a valid stream whose uncompressed chunk carries a
    complete fake index + footer tiling [12, 28)."""
    fake_idx = index([(16, 1)])
    payload = b"\x55" + fake_idx + footer(8, 1) + b"tail of an honest payload" * 4
    raw = lzma2_raw_uncompressed(payload)
    bh_body = b"\x02\x00\x21\x01\x10\x00\x00\x00"
    bh = bh_body + crc(bh_body)
    blk = bh + raw + bytes((-len(raw)) & 3) + crc(payload)
    idx = index([(len(bh) + len(raw) + 4, len(payload))])
    s = stream_header(1) + blk + idx + footer(len(idx), 1)
    assert s[28:36] == fake_idx and s[46:48] == b"YZ"
    return leaf_blob(s, len(payload)), payload


def eof_masking_construct():
    """AUTHOR-NEW-02: a genuine stream followed by 88 crafted bytes whose
    end-anchored footer/index describe one block spanning [12, end)."""
    s1 = lzma.compress(b"honest first stream " * 8, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32)
    filler_len = 64
    body_end = len(s1) + filler_len
    assert body_end % 4 == 0
    fake_idx = index([(body_end - 12, 999)])
    s = s1 + bytes(filler_len) + fake_idx + footer(len(fake_idx), 1)
    return leaf_blob(s, 999), s1


def crafted(zero_mb, k):
    """F-01: zero region + k crafted footers pointing back to the header."""
    hdr = stream_header(1)
    out = bytearray(hdr + bytes(zero_mb << 20))
    for _ in range(k):
        f = len(out)
        back = (f - 12) - ((f - 12) % 4)
        bs = struct.pack("<I", back // 4 - 1) + b"\x00\x01"
        out += crc(bs) + bs + b"YZ"
    return struct.pack(">I", 0) + bytes(out)


def vli_bypass(k):
    """Antigravity: an index that passes O(1) VLI pre-checks, + k footers."""
    cnt = 100_000
    body = b"\x00" + vli(cnt) + b"\x08\x01" * cnt
    body += bytes((-len(body)) & 3)
    out = bytearray(stream_header(1) + body + b"\xde\xad\xbe\xef")
    for _ in range(k):
        f = len(out)
        bs = struct.pack("<I", (f - 12) // 4 - 1) + b"\x00\x01"
        out += crc(bs) + bs + b"YZ"
    return struct.pack(">I", 0) + bytes(out)


def tiny_chunks(nbytes):
    """Valid pathological stream: ``nbytes`` of payload as 1-byte uncompressed
    LZMA2 chunks. Steps = 1 stream + 1 block + nbytes chunks + 1 end marker
    + 1 index record."""
    payload = bytes(range(256)) * (nbytes // 256)
    raw = (b"\x01\x00\x00" + payload[:1]
           + b"".join(b"\x02\x00\x00" + payload[i:i + 1] for i in range(1, len(payload))) + b"\x00")
    s, n = stream([(payload, {"raw": raw})], check=1)
    return struct.pack(">I", n) + s


def many_embedded_footers(k):
    """Valid: k aligned CRC-valid footers inside an uncompressed chunk."""
    bs = struct.pack("<I", 1) + b"\x00\x01"
    emb = crc(bs) + bs + b"YZ"
    payload = b"A" + emb * k + b"B" * 3
    s, n = stream([(payload, {"raw": lzma2_raw_uncompressed(payload)})], check=1)
    return struct.pack(">I", n) + s


def far_footers(k, filler=200_000):
    """GROK-2: a valid stream with k aligned CRC-valid footers inside its
    data, each pointing far back (a footer scan spends ~k*n/2 CRC bytes)."""
    payload = bytearray(b"A")
    for i in range(k):
        payload += bytes([0x41 + (i % 26)]) * filler
        pos_in_stream = 27 + len(payload)          # chunk payload starts at offset 27
        pad = (-pos_in_stream) & 3
        payload += b"P" * pad
        f = 27 + len(payload)
        bs = struct.pack("<I", (f - 12) // 4 - 1) + b"\x00\x01"
        payload += crc(bs) + bs + b"YZ"
    payload += b"Z" * 3
    s, n = stream([(bytes(payload), {"raw": lzma2_raw_uncompressed(bytes(payload))})], check=1)
    return struct.pack(">I", n) + s


# ---------------- Grok's code, verbatim (run-031 evidence supplement) ----------------
XZ_HEADER_MAGIC = b"\xfd7zXZ\x00"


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
    return lzma._encode_filter_properties(
        {"id": lzma.FILTER_LZMA2, "dict_size": dict_size})


def xz_index(records):
    body = b"\x00" + _vli(len(records)) + b"".join(
        _vli(u) + _vli(n) for u, n in records)
    body += bytes((-len(body)) & 3)
    return body + _crc(body)


def build_decodable(align_pad):
    flags = b"\x00\x01"
    hdr = XZ_HEADER_MAGIC + flags + _crc(flags)
    props = lzma2_props(1 << 16)
    ff = _vli(0x21) + _vli(1) + props
    body = bytes([0]) + ff
    total = 1 + len(body) + 4
    pad = (-total) & 3
    total += pad
    bhdr = bytes([total // 4 - 1]) + body + bytes(pad)
    bhdr += _crc(bhdr)
    payload_at = len(hdr) + len(bhdr)
    prefix_len = 0
    while (payload_at + 1 + 2 + prefix_len) % 4 != 0:
        prefix_len += 1
    prefix_len += align_pad
    literals_len = prefix_len + 12
    footer_at = payload_at + 1 + 2 + prefix_len
    back = footer_at - 12
    back -= back % 4
    bs = struct.pack("<I", back // 4 - 1) + flags
    footer = _crc(bs) + bs + b"YZ"
    literals = b"\x11" * prefix_len + footer
    chunk = bytes([0x01]) + struct.pack(">H", literals_len - 1) + literals + bytes([0x00])
    blk = bhdr + chunk + bytes((-len(chunk)) & 3) + _crc(literals)
    unpadded = len(bhdr) + len(chunk) + 4
    idx = xz_index([(unpadded, len(literals))])
    stream = hdr + blk + idx
    bsize = struct.pack("<I", len(idx) // 4 - 1)
    stream += _crc(bsize + flags) + bsize + flags + b"YZ"
    return struct.pack(">I", len(literals)) + stream, footer_at
# ---------------- end of Grok's code ----------------

GROK_STREAM_SHA = "381d064bc11353a1d1383d85eadf1cc1370fc97a4bb747976b49f63fa28f7593"
GROK_PREFIXED_SHA = "5e6cb6c31c0b0989ce47163bd3e99be625ff8e287b216fd39300be6b53d9845a"


# ------------------------------------------------------------ differential

def valid_streams(rng):
    out = []
    for check in (lzma.CHECK_NONE, lzma.CHECK_CRC32, lzma.CHECK_CRC64, lzma.CHECK_SHA256):
        for size in (0, 1, 100, 5000, 70000, 300000):
            data = rng.randbytes(size) if rng.random() < .5 else (b"<x a='1'/>" * (size // 10 + 1))[:size]
            out.append(lzma.compress(data, format=lzma.FORMAT_XZ, check=check, preset=rng.choice([0, 1, 6])))
    big = rng.randbytes(3 << 20)
    out.append(lzma.compress(big, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32, preset=0))
    for k in (1, 2, 5):
        blocks = [(rng.randbytes(rng.randrange(1, 4000)), {"sizes": (rng.random() < .5, rng.random() < .5)})
                  for _ in range(k)]
        out.append(stream(blocks, check=rng.choice([0, 1, 4]))[0])
    for k in (1, 3):
        blocks = [(p, {"raw": lzma2_raw_uncompressed(p)})
                  for p in (rng.randbytes(rng.randrange(1, 200000)) for _ in range(k))]
        out.append(stream(blocks, check=1)[0])
    out.append(ag_embedded_footer()[0][4:])
    out.append(consistent_embedded_stream_end()[0][4:])
    text = b"".join(b"<Item id='%d' v='%d'/>" % (i, rng.randrange(10 ** 6)) for i in range(140_000))
    out.append(lzma.compress(text, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32, preset=6))
    mixed = b"".join((rng.randbytes(1 << 17) if i % 2 else text[i << 17:(i + 1) << 17]) for i in range(24))
    out.append(lzma.compress(mixed, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, preset=1))
    return out


def chunk_offsets(s):
    v, off, res = memoryview(s), 12, []
    while off < len(v) and v[off] != 0:
        h = (v[off] + 1) * 4
        p = off + h
        while p < len(v):
            c = v[p]
            res.append(p)
            if c == 0:
                p += 1
                break
            if c >= 0x80:
                p += 5 + (1 if c >= 0xC0 else 0) + (v[p + 3] << 8) + v[p + 4] + 1
            elif c in (1, 2):
                p += 3 + (v[p + 1] << 8) + v[p + 2] + 1
            else:
                return res
        comp = p - (off + h)
        off = p + ((-comp) & 3) + CHECK_SIZE[v[7]]
    return res


def mutate(rng, s):
    if rng.random() < 0.35:
        offs = chunk_offsets(s)
        s = bytearray(s)
        if offs:
            p = rng.choice(offs)
            i = p + rng.randrange(0, 6)
            if i < len(s):
                s[i] = rng.choice([0x00, 0x01, 0x02, 0x03, 0x7F, 0x80, 0x9F, 0xA0, 0xC0, 0xE0, 0xFF,
                                   rng.randrange(256)])
        return bytes(s)
    s = bytearray(s)
    kind = rng.randrange(6)
    if kind == 0 and len(s) > 1:
        s[rng.randrange(len(s))] ^= 1 << rng.randrange(8)
    elif kind == 1:
        s[rng.randrange(min(len(s), 80))] = rng.randrange(256)
    elif kind == 2:
        s[len(s) - 1 - rng.randrange(min(len(s), 64))] = rng.randrange(256)
    elif kind == 3:
        del s[rng.randrange(len(s)):]
    elif kind == 4:
        s += rng.choice([b"\x00" * 4, b"\x00" * 8, b"GARBAGE!", b"\x00",
                         lzma.compress(b"two", format=lzma.FORMAT_XZ)])
    else:
        i = rng.randrange(12, max(13, len(s) - 12))
        s[i:i] = rng.randbytes(rng.randrange(1, 9))
    return bytes(s)


def differential_cases(seed, count):
    rng = random.Random(seed)
    base = valid_streams(rng)
    base_len = {s: oracle(s)[1] for s in base}
    cases = [("valid", s, base_len[s]) for s in base]
    for s in base:
        cases += [("trailing", s + t, base_len[s]) for t in (b"\x00" * 4, b"!", b"GARBAGE!", s)]
    for _ in range(count):
        b0 = rng.choice(base)
        cases.append(("mutant", mutate(rng, b0), base_len[b0]))
    return cases
