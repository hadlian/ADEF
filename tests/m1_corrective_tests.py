"""M1-B corrective tests: test specification r5 as amended by r6.

Registered into tests/run_motec_m1_tests.py by ``register(ns)``, which passes
the runner's namespace (helpers such as ``ext``, ``refusal``, ``refs``). Every
test here carries an owning phase and a failing-before (FB) expectation in
tests/m1_phase_ledger.json; the runner's ``--phase`` mode classifies results
against it (plan r3 section 1).

Test interfaces the corrective implementation must keep (C0 clarification
record, CLAR-03): record nodes are constructed through the name ``Node`` in
motec_m1_container; XZ decoders through ``lzma.LZMADecompressor`` reached via
the module-level name ``lzma`` in motec_m1_dictionary; reference numbers
through the name ``Fraction`` in motec_m1_reference. The counting wrappers
below replace exactly those names, so a test can count constructions without
any production test hook (X-06i).

Every package, reference and stream here is synthetic (tests/m1_synth.py).
"""
from __future__ import annotations

import ast
import contextlib
import json
import lzma
import math
import pathlib
import re
import struct
import subprocess
import tracemalloc
import inspect
import types
import unicodedata
import weakref
from fractions import Fraction

import m1_synth as M
from adef.adapters import motec_m1_adapter as A
from adef.adapters import motec_m1_container as C
from adef.adapters import motec_m1_dictionary as D
from adef.adapters import motec_m1_reference as R
from adef.adapters import motec_m1_store as S
from adef.adapters import motec_m1_values as V

H = None                       # runner namespace, set by register()
TESTS = []

# m1-limits-2 (plan r2 section 1, r3 section 2). Until C1 adds them to
# LIMITS, LIM() supplies the new keys; 0.1.0 ignores keys it does not read.
L2_NEW = {"xz_dictionary_bytes": 32 << 20, "xz_decoder_bytes": 48 << 20,
          "reference_number_chars": 32, "reference_exponent_abs": 30,
          "rational_digits": 40, "free_text_chars": 64}


def LIM(**over):
    """A complete m1-limits-2 configuration with ``over`` applied (r6
    owner point 12)."""
    base = dict(C.LIMITS)
    for k, v in L2_NEW.items():
        base.setdefault(k, v)
    unknown = set(over) - set(base)
    if unknown:
        raise KeyError(f"not an m1-limits-2 key: {sorted(unknown)}")
    base.update(over)
    return base


def test(tid, label):
    def deco(f):
        TESTS.append((tid, label, f))
        return f
    return deco


class _Live:
    """Live view of the runner's globals (names defined after register()
    are still visible)."""

    def __init__(self, ns):
        object.__setattr__(self, "_ns", ns)

    def __getattr__(self, name):
        return self._ns[name]


def register(ns):
    global H
    H = _Live(ns)
    for tid, label, f in TESTS:
        ns["test"](tid, label)(f)


# ------------------------------------------------------------- helpers

def ext(b, refs=None, limits=None):
    return H.ext(b, refs, C.LIMITS if limits is None else limits)


def outcome(b, refs=None, limits=None):
    """('items', items) or ('refused', M1Refusal) or ('raised', exc)."""
    try:
        return "items", ext(b, refs, limits)
    except C.M1Refusal as e:
        return "refused", e
    except Exception as e:                       # noqa: BLE001 - classified, never silent
        return "raised", e


def describe(o):
    kind, v = o
    if kind == "items":
        return "extracted (no refusal)"
    if kind == "refused":
        return f"refused code={v.code} layer={v.layer} copies={v.copies}"
    return f"raised {type(v).__name__}: {str(v)[:160]}"


def expect_refusal(b, code, layer=None, refs=None, limits=None, copy_code=None, copy_index=None):
    o = outcome(b, refs, limits)
    ok = o[0] == "refused" and o[1].code == code and (layer is None or o[1].layer == layer)
    if ok and copy_code is not None:
        ok = any(c["code"] == copy_code and (copy_index is None or c["index"] == copy_index)
                 for c in o[1].copies)
    return ok, describe(o)


def expect_items(b, refs=None, limits=None):
    o = outcome(b, refs, limits)
    return (o[1][0] if o[0] == "items" else None), describe(o)


def snap(items):
    return items["snapshot"].meta


def all_text(items, counts=None, warns=None):
    """Every emitted byte as one string (privacy / sentinel scans)."""
    def enc(i):
        return dict(id=i.id, level=i.level, kind=i.kind, provenance=i.provenance, value=i.value,
                    unit=i.unit, meta=i.meta)
    return json.dumps({"items": [enc(i) for i in items.values()], "counts": counts,
                       "warnings": warns}, sort_keys=True, default=str)


def sentinel_forms(sentinel, max_chars=64):
    """Every representation in which a rejected value could leak (C0-r2,
    AG-M1B-C0-02): the value itself; with control / non-printable / non-ASCII
    characters removed or replaced ('?', U+FFFD); its NFKC form; its first
    ``max_chars`` characters (a truncated leak); and the JSON-escaped (ASCII
    and non-ASCII) and repr-escaped spelling of each. Forms shorter than 4
    characters are not used."""
    base = {sentinel,
            "".join(ch for ch in sentinel if 0x20 <= ord(ch) < 0x7F),
            "".join(ch if 0x20 <= ord(ch) < 0x7F else "?" for ch in sentinel),
            "".join(ch if 0x20 <= ord(ch) < 0x7F else "\ufffd" for ch in sentinel),
            unicodedata.normalize("NFKC", sentinel)}
    if len(sentinel) > max_chars:
        base.add(sentinel[:max_chars])
    forms = set(base)
    for v in base:
        forms.add(json.dumps(v)[1:-1])
        forms.add(json.dumps(v, ensure_ascii=False)[1:-1])
        forms.add(repr(v)[1:-1])
    return {f for f in forms if len(f) >= 4}


def _strings(x, path="$"):
    """Every string in a returned structure, dictionary keys included."""
    if isinstance(x, str):
        yield path, x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from _strings(k, f"{path}.<key>")
            yield from _strings(v, f"{path}.{k}")
    elif isinstance(x, (list, tuple, set, frozenset)):
        for n, v in enumerate(x):
            yield from _strings(v, f"{path}[{n}]")
    elif hasattr(x, "__dict__"):
        yield from _strings(vars(x), path)


def leaks(sentinel, items, counts=None, warns=None):
    """Where a rejected value appears: structured inspection of every
    returned value, key and warning, plus the serialized text (ASCII and
    non-ASCII JSON). Empty list: absent in every form."""
    forms = sentinel_forms(sentinel)
    where = []
    seq = list(items.values()) if isinstance(items, dict) else list(items)
    for path, text in _strings({"items": seq, "counts": counts, "warnings": list(warns or [])}):
        if any(f in text for f in forms):
            where.append(path)
    for ensure in (True, False):
        text = json.dumps({"items": [vars(i) for i in seq], "counts": counts, "warnings": list(warns or [])},
                          sort_keys=True, default=str, ensure_ascii=ensure)
        if any(f in text for f in forms):
            where.append(f"serialized(ensure_ascii={ensure})")
    return where


def mand_except(items, snap_drop=(), image_changed=False):
    """Mandatory items, with the given snapshot keys and the source/tree
    hashes removed from the snapshot (identity checks between two fixtures
    that differ only in one field). With ``image_changed`` the stores'
    imageSha256 (a hash of the changed stored bytes) is left out too."""
    drop = set(snap_drop) | {"sourceSha256", "treeSha256", "withheld"}
    out = {}
    for k, i in items.items():
        if i.level.startswith("enrichment"):
            continue
        meta = i.meta
        if k == "snapshot":
            meta = {a: b for a, b in meta.items() if a not in drop}
        elif i.level == "stores" and image_changed:
            meta = {a: b for a, b in meta.items() if a != "imageSha256"}
        out[k] = (i.level, i.kind, i.provenance, i.unit,
                  json.dumps(i.value, sort_keys=True), json.dumps(meta, sort_keys=True))
    return out


def fdigits(f):
    f = Fraction(f)
    return max(len(str(abs(f.numerator))), len(str(f.denominator)))


class Blown(Exception):
    """Raised by a counting wrapper when a budget is exceeded, so a test of
    0.1.0 stops instead of allocating without bound."""


@contextlib.contextmanager
def patched(obj, name, value):
    old = getattr(obj, name)
    setattr(obj, name, value)
    try:
        yield
    finally:
        setattr(obj, name, old)


class NodeCount:
    """Counts record-node constructions (C.Node); raises Blown at ``abort``."""

    def __init__(self, abort=None):
        self.n = 0
        self.abort = abort

    def __enter__(self):
        outer = self
        base = C.Node

        class Counted(base):
            __slots__ = ()

            def __init__(self, *a, **kw):
                outer.n += 1
                if outer.abort is not None and outer.n >= outer.abort:
                    raise Blown(f"node constructions reached {outer.n}")
                super().__init__(*a, **kw)

        self._old = base
        C.Node = Counted
        return self

    def __exit__(self, *exc):
        C.Node = self._old
        return False


class XZCount:
    """Counting replacement for motec_m1_dictionary's ``lzma`` name: counts
    decoder constructions, tracks live decoders (finalisation), output per
    decoder and keyword arguments (memlimit)."""

    def __enter__(self):
        outer = self
        self.made = 0
        self.live = 0
        self.max_live = 0
        self.outputs = []
        self.first = []
        self.kwargs = []
        self.oneshot = 0

        def fin():
            outer.live -= 1

        class Dec:
            def __init__(self, *a, **kw):
                outer.made += 1
                outer.live += 1
                outer.max_live = max(outer.max_live, outer.live)
                outer.kwargs.append(dict(kw))
                self._i = len(outer.outputs)
                outer.outputs.append(0)
                outer.first.append(None)
                weakref.finalize(self, fin)
                self._d = lzma.LZMADecompressor(*a, **kw)

            def decompress(self, data, max_length=-1):
                out = self._d.decompress(data, max_length)
                if outer.first[self._i] is None and out:
                    outer.first[self._i] = bytes(out[:4096])
                outer.outputs[self._i] += len(out)
                return out

            def __getattr__(self, name):
                return getattr(self._d, name)

        def decompress(*a, **kw):
            outer.oneshot += 1
            return lzma.decompress(*a, **kw)

        ns = types.SimpleNamespace(**{k: getattr(lzma, k) for k in dir(lzma) if not k.startswith("__")})
        ns.LZMADecompressor = Dec
        ns.decompress = decompress
        self._old = D.lzma
        D.lzma = ns
        return self

    def __exit__(self, *exc):
        D.lzma = self._old
        return False

    @property
    def full(self):
        """Decoders that produced more than one 4 KiB peek, plus one-shot calls."""
        return sum(1 for n in self.outputs if n > 4096) + self.oneshot

    def summary(self):
        return (f"decoders={self.made} fullDecodes={self.full} maxLive={self.max_live} "
                f"outputs={self.outputs} memlimits={[k.get('memlimit') for k in self.kwargs]}")


class FractionCount:
    """Records every text argument given to motec_m1_reference's Fraction
    and the largest digit count of any Fraction it creates."""

    def __enter__(self):
        outer = self
        self.texts = []
        self.max_digits = 0
        self.calls = 0

        def F(*a, **kw):
            outer.calls += 1
            for x in a:
                if isinstance(x, str):
                    outer.texts.append(x)
            v = Fraction(*a, **kw)
            outer.max_digits = max(outer.max_digits, fdigits(v))
            return v

        self._old = R.Fraction
        R.Fraction = F
        return self

    def __exit__(self, *exc):
        R.Fraction = self._old
        return False


def tc_spec(stream_fn=None, extra=(), **kw):
    """A package whose TuneConfig leaf uses ``stream_fn(payload)`` as its XZ
    stream (None: the r3 encoding) and with ``extra`` extra firmware leaves."""
    s = M.spec(**kw)
    if stream_fn is not None:
        s["tc_leaf"] = lambda p: M.xz_leaf(p, stream=stream_fn(p))
    s["extra_fw_leaves"] = list(extra)
    return s


def one_block(**kw):
    return lambda p: M.xz_multiblock([dict(data=p, **kw)])


def two_blocks(first, second, cut=1000):
    return lambda p: M.xz_multiblock([dict(data=p[:cut], **first), dict(data=p[cut:], **second)])


def other_leaf(data=b"not a dictionary, a few dozen bytes long....", stream=None, declared=None, **kw):
    """A non-TuneConfig compressed leaf in the firmware bundle."""
    st = stream if stream is not None else (M.xz_multiblock([dict(data=data, **kw)]) if kw else None)
    return M.xz_leaf(data, declared=declared, x=0x2C, stream=st)


def _fw_bundle(b, lim):
    buf = C.unwrap(b, lim)[0]
    t = C.Tree(buf, lim)
    root = S.find_package_root(t)
    return t, [c for c in root.children if c.x == 0x05][0]


def xz_window(spec_, limits, family):
    """Spec r5 section 4.2 (AG-M1B-C0-03): ``locate_tuneconfig`` measured
    alone on a pre-parsed tree. C-XZ-PRE (refused before decoding):
    decompressors created = 0, peak <= 1 MiB + the largest firmware-bundle
    leaf. C-XZ-DEC (decoded): full decodes <= 1, peak <= xz_decoder_bytes +
    tuneconfig_bytes + 1 MiB. Ceilings are computed from the limits given."""
    lim = limits or LIM()
    t, fw = _fw_bundle(M.build(spec_), lim)
    leaf = max((c.len for c in fw.walk() if not c.is_container), default=0)
    if family == "PRE":
        ceiling = (1 << 20) + leaf
    else:
        ceiling = lim["xz_decoder_bytes"] + lim["tuneconfig_bytes"] + (1 << 20)
    tracemalloc.start()
    res = "returned"
    with XZCount() as z:
        try:
            D.locate_tuneconfig(t, fw, lim)
        except C.M1Refusal as e:
            res = e.code
        except Exception as e:                      # noqa: BLE001
            res = type(e).__name__
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    oracle = z.made == 0 if family == "PRE" else z.full <= 1
    ok = oracle and peak <= ceiling
    return ok, (f"C-XZ-{family}: locate_tuneconfig alone {res}; decoders={z.made} fullDecodes={z.full}; "
                f"peak={peak} B (ceiling {ceiling} B) {'ok' if ok else 'EXCEEDED' if peak > ceiling else 'oracle failed'}")


_XZ_LIVE = []


def xz_instrumentation_live():
    """Control (AG-M1B-C0-07): the decoder counter sees the decoder that a
    conforming package needs, so a bypassed hook cannot satisfy a
    '0 decompressors' assertion."""
    with XZCount() as z:
        o = outcome(M.build(M.spec()))
    return o[0] == "items" and z.made >= 1, z.made


def xz_case(spec_, code, limits=None, max_decoders=None, ceiling=None):
    """Run a package under the XZ counter; check the refusal code (or
    extraction when ``code`` is None) and, optionally, the decoder count
    (with the instrumentation control) and the C-XZ ceiling family."""
    b = M.build(spec_)
    with XZCount() as z:
        o = outcome(b, limits=limits)
    if code is None:
        ok = o[0] == "items"
    else:
        ok = o[0] == "refused" and o[1].code == code
    msg = f"{describe(o)}; {z.summary()}"
    if max_decoders is not None:
        ok = ok and z.made <= max_decoders
        if max_decoders == 0:
            live, n = xz_instrumentation_live()
            ok = ok and live
            msg += f"; counter live (control decoders={n})"
    if ceiling is not None:
        c_ok, c_msg = xz_window(spec_, limits, ceiling)
        ok = ok and c_ok
        msg += f"; {c_msg}"
    return ok, msg, z, o


@test("R-XZ", "xz_multiblock fixtures: lzma.decompress round-trip exact; declared dictionaries as requested")
def r_xz():
    data = b"<TuneConfig>" + bytes(range(256)) * 64
    cases = [
        ([dict(data=data, dict_size=1 << 16)], [1 << 16]),
        ([dict(data=data[:1000], dict_size=1 << 16), dict(data=data[1000:], declared_dict=16 << 20)],
         [1 << 16, 16 << 20]),
        ([dict(data=data, declared_dict=32 << 20)], [32 << 20]),
        ([dict(data=data, filters=[{"id": lzma.FILTER_X86}, {"id": lzma.FILTER_LZMA2, "dict_size": 1 << 16}])],
         [1 << 16]),
    ]
    out = []
    for blocks, dicts in cases:
        s = M.xz_multiblock(blocks)
        joined = b"".join(b["data"] for b in blocks)
        rt = lzma.decompress(s) == joined
        # parse each block header's LZMA2 props back to a dictionary size
        got, off = [], 12
        for b in blocks:
            hsize = (s[off] + 1) * 4
            hdr = s[off:off + hsize]
            nf = (hdr[1] & 3) + 1
            p, props = 2, None
            for _ in range(nf):
                fid, psz = hdr[p], hdr[p + 1]
                if fid == 0x21:
                    props = hdr[p + 2:p + 2 + psz]
                p += 2 + psz
            got.append(lzma._decode_filter_properties(lzma.FILTER_LZMA2, props)["dict_size"])
            comp = lzma.compress(b["data"], format=lzma.FORMAT_RAW,
                                 filters=b.get("filters") or [{"id": lzma.FILTER_LZMA2,
                                                               "dict_size": b.get("dict_size", 1 << 16)}])
            off += hsize + len(comp) + ((-len(comp)) & 3) + 4
        out.append(rt and got == dicts)
    return all(out), f"round-trip and declared dictionaries: {out}"


# ===================================================================== C1
# ---------------------------------------------------------- X-03 records

def _records_in(b):
    with NodeCount() as n:
        C.Tree(C.unwrap(b, LIM(records=10 ** 9))[0], LIM(records=10 ** 9))
    return n.n


def _flat(k, x=0x0F):
    return M.cont(x, [M.rec(0x01, 2, 1, b"")] * k)


@test("X-03a", "exactly `records` records -> extracts")
def x03a():
    s = M.spec(extra_root=[_flat(50)])
    b = M.build(s)
    n = _records_in(b)
    items, d = expect_items(b, limits=LIM(records=n))
    # the counter must see at least the 50 added records (AG-M1B-C0-07)
    return items is not None and n >= 50, f"records in package={n}; limit={n}: {d}"


def _budget_case(b, limit):
    with NodeCount(abort=limit + 2) as n:
        o = outcome(b, limits=LIM(records=limit))
    # n.n >= 1: the counter saw the parse (AG-M1B-C0-07); a bypassed hook counts 0
    ok = o[0] == "refused" and o[1].code == "container_record_limit_exceeded" and 1 <= n.n <= limit + 1
    return ok, f"{describe(o)}; nodes constructed={n.n} (ceiling {limit + 1}; counter live: {n.n >= 1})"


@test("X-03b", "`records`+1 siblings -> container_record_limit_exceeded; nodes constructed <= records+1")
def x03b():
    L = 1000
    return _budget_case(M.build(M.spec(extra_root=[_flat(L + 1)])), L)


@test("X-03c", "`records`+1 nested / in an embedded tree -> same")
def x03c():
    L = 1000
    nested = M.cont(0x0F, [M.cont(0x01, [M.cont(0x02, [M.cont(0x03, [_flat(L + 1, 0x04)])])])])
    embedded = M.cont(0x0F, [M.blob(_flat(L + 1, 0x04))])
    a = _budget_case(M.build(M.spec(extra_root=[nested])), L)
    b = _budget_case(M.build(M.spec(extra_root=[embedded])), L)
    return a[0] and b[0], f"nested: {a[1]} | embedded: {b[1]}"


def _b_node():
    return H.LEDGER.get("constants", {}).get("B_node")


@test("X-03d", "3M-record tree, default limits -> refused; Node count <= records+1; ceiling C-IMG")
def x03d():
    k = 3_000_000
    root = M.cont(0x0F, [b"Mo" + bytes([0, 0, 2, 1, 0, 1]) + bytes(4)] * k)
    b = M.build(M.spec(extra_root=[root]))
    lim = LIM()
    buf = C.unwrap(b, lim)[0]
    bn = _b_node()
    ceiling = None if bn is None else (lim["records"] + 1) * 2 * bn + (1 << 20)
    tracemalloc.start()
    err = None
    with NodeCount(abort=lim["records"] + 2) as n:
        try:
            C.Tree(buf, lim)
        except C.M1Refusal as e:
            err = e
        except Blown as e:
            err = e
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    code = getattr(err, "code", None)
    ok = (code == "container_record_limit_exceeded" and 1 <= n.n <= lim["records"] + 1
          and ceiling is not None and peak <= ceiling)
    return ok, (f"input={len(b)} B; result={code or type(err).__name__ if err else 'parsed'}; "
                f"nodes constructed={n.n} (ceiling {lim['records'] + 1}); peak={peak} B "
                f"(C-IMG ceiling {ceiling}, B_node={bn})")


# ------------------------------------------------------------- X-04 XZ

@test("X-04a", "TuneConfig stream declaring a 64 MiB LZMA2 dictionary -> xz_dictionary_limit_exceeded; 0 decompressors")
def x04a():
    ok, msg, z, _ = xz_case(tc_spec(one_block(declared_dict=64 << 20)), "xz_dictionary_limit_exceeded",
                            limits=LIM(), max_decoders=0, ceiling="PRE")
    return ok, msg


@test("X-04b", "non-TuneConfig leaf of a few dozen bytes, dictionary over the cap -> same; 0 decompressors")
def x04b():
    s = tc_spec(extra=[other_leaf(declared_dict=(32 << 20) + (16 << 20))])
    ok, msg, z, _ = xz_case(s, "xz_dictionary_limit_exceeded", limits=LIM(), max_decoders=0, ceiling="PRE")
    return ok, msg


@test("X-04c", "2-block stream: block 1 within the cap, block 2 over it -> same; 0 decompressors")
def x04c():
    s = tc_spec(two_blocks({"dict_size": 1 << 16}, {"declared_dict": 64 << 20}))
    ok, msg, z, _ = xz_case(s, "xz_dictionary_limit_exceeded", limits=LIM(), max_decoders=0, ceiling="PRE")
    return ok, msg


@test("X-04d", "dictionary exactly xz_dictionary_bytes -> extracts")
def x04d():
    s = tc_spec(one_block(declared_dict=32 << 20))
    ok, msg, z, _ = xz_case(s, None, limits=LIM(), ceiling="DEC")
    return ok, msg


@test("X-04e", "TuneConfig index truthfully declares 2 MiB, tuneconfig_bytes 1 MiB -> dictionary_limit_exceeded after the peek only")
def x04e():
    s = M.spec()
    s["tc_leaf"] = lambda p: M.xz_leaf(p + bytes(2 << 20))
    ok, msg, z, _ = xz_case(s, "dictionary_limit_exceeded", limits=LIM(tuneconfig_bytes=1 << 20), ceiling="DEC")
    ok = ok and z.made <= 1 and z.full == 0
    return ok, msg


@test("X-04f", "two TuneConfig candidates of 20 MB -> dictionary_ambiguous; 2 peeks, 0 full decodes, <= 1 live decoder")
def x04f():
    pad = bytes(20 * 1000 * 1000)
    s = M.spec()
    s["tc_leaf"] = lambda p: M.xz_leaf(p + pad)
    s["extra_fw_leaves"] = [M.xz_leaf(M.tuneconfig_payload(M.spec()) + pad, x=0x2C)]
    ok, msg, z, _ = xz_case(s, "dictionary_ambiguous", limits=LIM(), ceiling="DEC")
    ok = ok and z.made == 2 and z.full == 0 and z.max_live <= 1
    return ok, msg


@test("X-04g", "xz_dictionary_bytes 1 GiB, xz_decoder_bytes 8 MiB, 16 MiB dictionary -> xz_decoder_limit_exceeded")
def x04g():
    ok, msg, z, _ = xz_case(tc_spec(one_block(declared_dict=16 << 20)), "xz_decoder_limit_exceeded",
                            limits=LIM(xz_dictionary_bytes=1 << 30, xz_decoder_bytes=8 << 20))
    return ok, msg


@test("X-04h", "same override; the 16 MiB dictionary is in block 2 only -> xz_decoder_limit_exceeded")
def x04h():
    s = tc_spec(two_blocks({"dict_size": 1 << 16}, {"declared_dict": 16 << 20}))
    ok, msg, z, _ = xz_case(s, "xz_decoder_limit_exceeded",
                            limits=LIM(xz_dictionary_bytes=1 << 30, xz_decoder_bytes=8 << 20))
    return ok, msg


@test("X-04i", "xz_dictionary_bytes 8 MiB, xz_decoder_bytes 1 GiB, 16 MiB dictionary -> xz_dictionary_limit_exceeded")
def x04i():
    ok, msg, z, _ = xz_case(tc_spec(one_block(declared_dict=16 << 20)), "xz_dictionary_limit_exceeded",
                            limits=LIM(xz_dictionary_bytes=8 << 20, xz_decoder_bytes=1 << 30), max_decoders=0,
                            ceiling="PRE")
    return ok, msg


@test("X-04j", "filter chain not exactly LZMA2 / props 41 / reserved flag / overrunning entry -> dictionary_unparseable; 0 decompressors")
def x04j():
    l2 = {"id": lzma.FILTER_LZMA2, "dict_size": 1 << 16}
    cases = {
        "i BCJ+LZMA2": one_block(filters=[{"id": lzma.FILTER_X86}, l2]),
        "ii delta+LZMA2": one_block(filters=[{"id": lzma.FILTER_DELTA, "dist": 4}, l2]),
        "iii props 41": one_block(props_override=b"\x29"),
        "iv reserved flag": one_block(flags_extra=0x04),
        "v overrun": one_block(filter_flags=M._vli(0x21) + M._vli(40) + b"\x10"),
    }
    out, ok = [], True
    for name, fn in cases.items():
        r, msg, z, _ = xz_case(tc_spec(fn), "dictionary_unparseable", limits=LIM(), max_decoders=0, ceiling="PRE")
        ok = ok and r
        out.append(f"{name}: {'ok' if r else 'NO'} {msg}")
    return ok, " | ".join(out)


@test("X-04k", "index / footer inconsistent with the stream (TuneConfig and other leaf) -> dictionary_unparseable; 0 decompressors")
def x04k():
    def bad_backward(p):
        return M.xz_multiblock([dict(data=p)], backward_size=7)

    def bad_index(p):
        blk, unpadded, n = M.xz_block(p)
        return M.xz_multiblock([dict(data=p)], index_records=[(unpadded + 4, n)])
    other = b"other stream contents"
    o_blk, o_unp, o_n = M.xz_block(other)
    cases = {
        "TuneConfig backward size": tc_spec(bad_backward),
        "TuneConfig index sizes": tc_spec(bad_index),
        "other leaf index sizes": tc_spec(extra=[other_leaf(other, stream=M.xz_multiblock(
            [dict(data=other)], index_records=[(o_unp + 4, o_n)]))]),
    }
    out, ok = [], True
    for name, s in cases.items():
        r, msg, z, _ = xz_case(s, "dictionary_unparseable", limits=LIM(), max_decoders=0, ceiling="PRE")
        ok = ok and r
        out.append(f"{name}: {'ok' if r else 'NO'} {msg}")
    return ok, " | ".join(out)


@test("X-04l", "liblzma messages pinned; memlimit -> xz_decoder_limit_exceeded, corrupt data -> dictionary_unparseable")
def x04l():
    big = M.xz_multiblock([dict(data=b"x" * 100, declared_dict=16 << 20)])
    try:
        lzma.LZMADecompressor(memlimit=1 << 20).decompress(big)
        m1 = None
    except lzma.LZMAError as e:
        m1 = str(e)
    good = lzma.compress(b"abcdefgh" * 4096, format=lzma.FORMAT_XZ)
    bad = bytearray(good)
    bad[len(bad) // 2] ^= 0xFF
    try:
        lzma.LZMADecompressor().decompress(bytes(bad))
        m2 = None
    except lzma.LZMAError as e:
        m2 = str(e)
    pinned = m1 == "Memory usage limit exceeded" and m2 == "Corrupt input data"
    a, ma, _, _ = xz_case(tc_spec(one_block(declared_dict=16 << 20)), "xz_decoder_limit_exceeded",
                          limits=LIM(xz_dictionary_bytes=1 << 30, xz_decoder_bytes=8 << 20))

    def corrupt(p):
        s = bytearray(M.xz_multiblock([dict(data=p)]))
        hsize = (s[12] + 1) * 4
        s[12 + hsize + 40] ^= 0xFF          # inside the LZMA2 data, headers untouched
        return bytes(s)
    b, mb, _, _ = xz_case(tc_spec(corrupt), "dictionary_unparseable", limits=LIM())
    return pinned and a and b, f"messages {m1!r} / {m2!r}; memlimit: {ma} | corrupt: {mb}"


@test("X-04m", "truncated stream / size prefix != index total -> dictionary_unparseable (prefix check before any decoder)")
def x04m():
    def truncated(p):
        return lzma.compress(p, format=lzma.FORMAT_XZ)[:-20]
    a, ma, _, _ = xz_case(tc_spec(truncated), "dictionary_unparseable", limits=LIM())
    s = M.spec()
    s["tc_leaf"] = lambda p: M.xz_leaf(p, declared=len(p) + 1)
    b, mb, _, _ = xz_case(s, "dictionary_unparseable", limits=LIM(), max_decoders=0, ceiling="PRE")
    data = b"other leaf payload"
    c, mc, _, _ = xz_case(tc_spec(extra=[M.xz_leaf(data, declared=len(data) + 1, x=0x2C)]),
                          "dictionary_unparseable", limits=LIM(), max_decoders=0, ceiling="PRE")
    return a and b and c, f"(i) truncated: {ma} | (ii-a) TuneConfig prefix: {mb} | (ii-b) other-leaf prefix: {mc}"


@test("X-04n", "non-TuneConfig stream declaring more than tuneconfig_bytes -> extracts; not decoded past the peek")
def x04n():
    data = bytes(2 << 20)
    s = tc_spec(extra=[M.xz_leaf(data, x=0x2C)])
    ok, msg, z, _ = xz_case(s, None, limits=LIM(tuneconfig_bytes=1 << 20), ceiling="DEC")
    other = [n for n, f in zip(z.outputs, z.first) if f is None or b"<TuneConfig" not in f]
    ok = ok and other and all(n <= 4096 for n in other)
    return ok, msg


# ----------------------------------------------------- X-05 trailing data

def _trailing(extra_bytes):
    return lambda p: lzma.compress(p, format=lzma.FORMAT_XZ) + extra_bytes


@test("X-05a", "TuneConfig stream + garbage -> dictionary_trailing_data")
def x05a():
    return expect_refusal(M.build(tc_spec(_trailing(b"GARBAGE!"))), "dictionary_trailing_data", "dictionary",
                          limits=LIM())


@test("X-05b", "TuneConfig stream + a second XZ stream -> dictionary_trailing_data")
def x05b():
    second = lzma.compress(b"second stream", format=lzma.FORMAT_XZ)
    return expect_refusal(M.build(tc_spec(_trailing(second))), "dictionary_trailing_data", "dictionary",
                          limits=LIM())


@test("X-05c", "TuneConfig stream + 4 NUL stream padding -> dictionary_trailing_data")
def x05c():
    return expect_refusal(M.build(tc_spec(_trailing(bytes(4)))), "dictionary_trailing_data", "dictionary",
                          limits=LIM())


@test("X-05d", "non-TuneConfig leaf + garbage -> dictionary_trailing_data (every XZ leaf)")
def x05d():
    data = b"other leaf payload"
    leaf = M.xz_leaf(data, x=0x2C, stream=lzma.compress(data, format=lzma.FORMAT_XZ) + b"GARBAGE!")
    return expect_refusal(M.build(tc_spec(extra=[leaf])), "dictionary_trailing_data", "dictionary",
                          limits=LIM())


# ------------------------------------------------------- X-06 limits

@test("X-06a", "complete limits, objs_prop_bytes 10, via extract_bytes -> package_properties_limit_exceeded")
def x06a():
    return expect_refusal(M.build(M.spec()), "package_properties_limit_exceeded", limits=LIM(objs_prop_bytes=10))


@test("X-06b", "complete limits, table_cells 1 -> table status table_dimensions_invalid")
def x06b():
    items, d = expect_items(M.build(M.spec()), limits=LIM(table_cells=1))
    st = items and items["Tab.One"].meta.get("status")
    return st == "table_dimensions_invalid", f"{d}; Tab.One status={st}"


@test("X-06c", "complete limits, security_groups 1 -> dictionary_sections_invalid")
def x06c():
    return expect_refusal(M.build(M.spec()), "dictionary_sections_invalid", "dictionary",
                          limits=LIM(security_groups=1))


def _ref_limit(kind, key):
    b = M.build(M.spec())
    base = ext(b, limits=LIM())[0]
    r = H.refs(units=M.UNITS_XML) if kind == "units" else H.refs(system=H.SYS)
    o = outcome(b, r, LIM(**{key: 100}))
    if o[0] != "items":
        return False, describe(o)
    items, _, warns = o[1]
    hit = [w for w in warns if "reference_limit_exceeded" in w]
    same = H.mandatory_bytes(items) == H.mandatory_bytes(base)
    return bool(hit) and same, f"warnings={[w for w in warns if 'reference' in w]}; mandatory identical={same}"


@test("X-06d", "complete limits, reference_bytes 100, units reference -> reference_limit_exceeded warning; mandatory identical")
def x06d():
    return _ref_limit("units", "reference_bytes")


@test("X-06e", "complete limits, m1sys_bytes 100, system reference -> same")
def x06e():
    return _ref_limit("system", "m1sys_bytes")


MODULES = ("motec_m1_adapter", "motec_m1_container", "motec_m1_dictionary", "motec_m1_store",
           "motec_m1_values", "motec_m1_reference")


def _src(mod):
    return (H.ROOT / "adef" / "adapters" / f"{mod}.py").read_text(encoding="utf-8")


@test("X-06f", "source scan: no LIMITS[...] lookup outside parameter defaults")
def x06f():
    hits = []
    for mod in MODULES:
        for n, line in enumerate(_src(mod).splitlines(), 1):
            if re.search(r"\bLIMITS\[", line):
                hits.append(f"{mod}:{n}")
    return not hits, f"LIMITS[...] sites: {hits}"


class Sentinel:
    """An input that records any access."""

    def __init__(self):
        object.__setattr__(self, "touched", [])

    def _t(self, what):
        self.touched.append(what)
        raise RuntimeError("sentinel input accessed")

    def __len__(self):
        return self._t("len")

    def __getitem__(self, k):
        return self._t("getitem")

    def __bytes__(self):
        return self._t("bytes")

    def __iter__(self):
        return self._t("iter")

    def __fspath__(self):
        return self._t("fspath")

    def __str__(self):
        return self._t("str")

    def __getattr__(self, name):          # C0-r2: attribute access is access too
        if name.startswith("__"):
            raise AttributeError(name)
        return self._t("attr:" + name)

    def __buffer__(self, flags):
        return self._t("buffer")


def _limits_invalid(lim):
    out = []
    for fn in (A.extract_bytes, A.extract):
        s = Sentinel()
        try:
            fn(s, limits=lim)
            r = "returned"
        except ValueError as e:
            r = f"ValueError({e.args[0] if e.args else ''})"
        except Exception as e:                      # noqa: BLE001
            r = f"{type(e).__name__}({str(e)[:60]})"
        out.append((fn.__name__, r, list(s.touched)))
    ok = all(r == "ValueError(limits_invalid)" and not t for _, r, t in out)
    return ok, out


@test("X-06g", "limits missing one key -> ValueError('limits_invalid') before the input is read")
def x06g():
    res = []
    for key in ("input_bytes", "xz_decoder_bytes", "objs_prop_bytes"):
        lim = LIM()
        del lim[key]
        res.append((key,) + _limits_invalid(lim))
    return all(r[1] for r in res), "; ".join(f"without {k}: {o}" for k, _, o in res)


@test("X-06h", "limits with an unknown key / zero / negative / non-int / bool value -> ValueError('limits_invalid')")
def x06h():
    bad = {"unknown key": dict(LIM(), surplus_key=1), "zero": LIM(records=0), "negative": LIM(depth=-1),
           "float": LIM(stores=2.0), "string": LIM(image_bytes="4194304"),
           "bool True (an int subclass)": LIM(stores=True), "bool False": LIM(records=False)}
    res = [(k,) + _limits_invalid(v) for k, v in bad.items()]
    return all(r[1] for r in res), "; ".join(f"{k}: {o}" for k, _, o in res)


def limit_entries():
    """Every public function, and every class constructor, defined in the
    adapter modules whose signature has a ``limits`` parameter. Found by
    signature, so an entry added in C1+ is covered too (plan r3 section 4)."""
    out = []
    for mod in (A, C, D, S, V, R):
        short = mod.__name__.rsplit(".", 1)[1]
        for name, obj in sorted(vars(mod).items()):
            if name.startswith("_") or getattr(obj, "__module__", None) != mod.__name__:
                continue
            if not (inspect.isfunction(obj) or (inspect.isclass(obj) and not issubclass(obj, BaseException))):
                continue
            try:
                sig = inspect.signature(obj)
            except (TypeError, ValueError):
                continue
            if "limits" in sig.parameters:
                out.append((f"{short}.{name}", obj, sig))
    return out


def _entry_rejects(obj, sig, lim):
    """Call one entry with sentinel inputs and invalid limits."""
    args, sents = [], []
    for pname, prm in sig.parameters.items():
        if pname == "limits":
            break
        if prm.default is inspect.Parameter.empty and prm.kind in (prm.POSITIONAL_ONLY, prm.POSITIONAL_OR_KEYWORD):
            st = Sentinel()
            sents.append(st)
            args.append(st)
    try:
        obj(*args, limits=lim)
        r = "returned"
    except ValueError as e:
        r = f"ValueError({e.args[0] if e.args else ''})"
    except Exception as e:                          # noqa: BLE001
        r = f"{type(e).__name__}"
    touched = [t for st in sents for t in st.touched]
    return r == "ValueError(limits_invalid)" and not touched, r, touched


@test("X-06j", "every module entry taking `limits` (found by signature) -> ValueError('limits_invalid') before any input is read")
def x06j():
    entries = limit_entries()
    missing = LIM()
    del missing["records"]
    bads = {"missing key": missing, "bool": LIM(stores=True), "zero": LIM(depth=0)}
    res = {}
    for name, obj, sig in entries:
        res[name] = [(b,) + _entry_rejects(obj, sig, lim) for b, lim in bads.items()]
    good = [n for n, rs in res.items() if all(r[1] for r in rs)]
    detail = {n: [(b, r) for b, ok, r, _ in rs if not ok][:1] for n, rs in res.items() if n not in good}
    ok = bool(entries) and len(good) == len(entries) and len(entries) >= 10
    return ok, f"{len(good)}/{len(entries)} entries reject invalid limits before reading input; entries {sorted(res)}; failing {detail}"


@test("X-06i", "public signatures exactly extract(path, references=None, limits=LIMITS) / extract_bytes(data, ...)")
def x06i():
    tree = ast.parse(_src("motec_m1_adapter"))
    got = {}
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name in ("extract", "extract_bytes"):
            a = n.args
            got[n.name] = ([x.arg for x in a.args], [ast.unparse(d) for d in a.defaults],
                           [x.arg for x in a.kwonlyargs], a.vararg is not None, a.kwarg is not None)
    want_def = (["None", "C.LIMITS"], ["None", "LIMITS"])
    ok = (set(got) == {"extract", "extract_bytes"}
          and got["extract"][0] == ["path", "references", "limits"]
          and got["extract_bytes"][0] == ["data", "references", "limits"]
          and all(g[1] in want_def and not g[2] and not g[3] and not g[4] for g in got.values()))
    return ok, str(got)


# ------------------------------------------------- N46 / N47 alignment

def _tree():
    return M.build_tree(M.spec())


@test("N46a", "4 trailing zero bytes after the root -> container_malformed")
def n46a():
    return expect_refusal(_tree() + bytes(4), "container_malformed", "container")


@test("N46b", "8 trailing zero bytes after the root -> container_malformed")
def n46b():
    return expect_refusal(_tree() + bytes(8), "container_malformed", "container")


@test("N46c", "11 trailing zero bytes after the root -> container_malformed")
def n46c():
    return expect_refusal(_tree() + bytes(11), "container_malformed", "container")


@test("N46d", "0, 1, 2, 3 trailing zero bytes after the root -> extracts")
def n46d():
    out = []
    for n in range(4):
        items, d = expect_items(_tree() + bytes(n))
        out.append((n, items is not None, d))
    return all(o[1] for o in out), str(out)


@test("N46e", "exactly 4 trailing zero bytes -> container_malformed")
def n46e():
    return expect_refusal(_tree() + bytes(4), "container_malformed", "container")


@test("N46f", "1, 2, 3 trailing non-zero bytes after an aligned root -> container_malformed")
def n46f():
    out = [expect_refusal(_tree() + b"\x01" * n, "container_malformed", "container") for n in (1, 2, 3)]
    return all(o[0] for o in out), " | ".join(o[1] for o in out)


def _unaligned_root(pad, inner_pad=None):
    """The package root with an odd-length last child, so the root record
    ends off a 4-byte boundary and is followed by ``pad``. With
    ``inner_pad`` the odd child is followed by a sibling inside the root and
    the alignment bytes between them are ``inner_pad``."""
    t = _tree()
    odd = b"Mo" + struct.pack(">HBBHI", 0, 2, 1, 0x0B, 1) + b"\x01"
    payload = t[12:]
    if inner_pad is None:
        payload = payload + odd
    else:
        payload = payload + odd + inner_pad + M.leaf(0x0B, b"\x02\x02\x02\x02")
    return t[:8] + struct.pack(">I", len(payload)) + payload + pad


@test("N47", "non-zero alignment pad (after the root / between siblings) -> container_malformed")
def n47():
    a = expect_refusal(_unaligned_root(b"\x01\x00\x00"), "container_malformed", "container")
    b = expect_refusal(_unaligned_root(b"", inner_pad=b"\x00\x07\x00"), "container_malformed", "container")
    return a[0] and b[0], f"root pad: {a[1]} | sibling pad: {b[1]}"


@test("N47b", "zero alignment pad after a non-aligned record -> extracts")
def n47b():
    a = expect_items(_unaligned_root(bytes(3)))
    b = expect_items(_unaligned_root(b"", inner_pad=bytes(3)))
    return a[0] is not None and b[0] is not None, f"root pad: {a[1]} | sibling pad: {b[1]}"


@test("S-06b", "SectionGroup index -1, start = end = -0x10 -> dictionary_sections_invalid")
def s06b():
    xml = M.tuneconfig_xml(M.spec()).replace(
        b"</SectionGroups>", b'<SectionGroup SecurityGroupIndex="-1" Start="-0x10" End="-0x10"/></SectionGroups>')
    return expect_refusal(M.build(M.spec(tuneconfig=xml)), "dictionary_sections_invalid", "dictionary")


@test("N35b", "as N35, store stage measured alone -> image_size_exceeds_limit; ceiling C-STORE")
def n35b():
    s = H._layout([(0, (0, 0x80)), (1, (0xFFFFFF00, 0xFFFFFF80)), (2, (0, 0))], 0x100, 0x100)
    b = M.build(s)
    lim = LIM()
    buf = C.unwrap(b, lim)[0]
    tree = C.Tree(buf, lim)
    root = S.find_package_root(tree)
    dic = D.load(tree, [c for c in root.children if c.x == 0x05][0], lim)
    tracemalloc.start()
    try:
        S.discover(tree, dic["groups"], lim)
        r = None
    except C.M1Refusal as e:
        r = e
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    ceiling = lim["image_bytes"] + (1 << 20)
    ok = (r is not None and r.code == "calibration_copy_invalid"
          and any(c["code"] == "image_size_exceeds_limit" for c in r.copies) and peak <= ceiling)
    return ok, f"{getattr(r, 'code', None)} {getattr(r, 'copies', None)} peak={peak} B (C-STORE ceiling {ceiling})"


# ===================================================================== C2

def _store_props_spec(props, form_spec=None):
    st = dict(form_spec or {"form": "A_wrapped"})
    st["props"] = props
    return M.spec(stores=[st])


@test("G-05a", "15-byte x=0x44 leaf in store properties -> firmware_guid_malformed")
def g05a():
    return expect_refusal(M.build(_store_props_spec([M.leaf(0x44, bytes(15))])), "firmware_guid_malformed", "store")


@test("G-05b", "17-byte x=0x44 leaf in store properties -> firmware_guid_malformed")
def g05b():
    return expect_refusal(M.build(_store_props_spec([M.leaf(0x44, bytes(17))])), "firmware_guid_malformed", "store")


@test("G-05c", "x=0x44 container in a store -> firmware_guid_malformed")
def g05c():
    return expect_refusal(M.build(_store_props_spec([M.cont(0x44, [M.leaf(0x01, b"\x00\x00\x00\x00")])])),
                          "firmware_guid_malformed", "store")


@test("G-05d", "3 extra agreeing GUID records -> extracts; guidRecordCount = 4")
def g05d():
    items, d = expect_items(M.build(_store_props_spec([M.leaf(0x44, M.GUID)] * 3)))
    n = items and items["store:0"].meta.get("guidRecordCount")
    return n == 4, f"{d}; guidRecordCount={n}"


def _wrapper(**kw):
    st = {"form": "A_wrapped"}
    st.update(kw)
    return M.build(M.spec(stores=[st]))


def _copy_form(**kw):
    return expect_refusal(_wrapper(**kw), "calibration_copy_invalid", "store",
                          copy_code="unknown_copy_form", copy_index=0)


@test("S-07a", "wrapper magic2 != 0x14 -> per-copy unknown_copy_form")
def s07a():
    return _copy_form(wrapper_m2=0x15)


@test("S-07b", "wrapper without a label -> per-copy unknown_copy_form")
def s07b():
    return _copy_form(labels=0)


@test("S-07c", "x=0x08 leaf missing / 0 bytes / doubled; x=0x07 missing / doubled -> per-copy unknown_copy_form")
def s07c():
    cases = {"x08 missing": dict(sigs=[]), "x08 0 bytes": dict(sigs=[0]), "x08 doubled": dict(sigs=[32, 32]),
             "x07 missing": dict(holder_unwrapped=True), "x07 doubled": dict(extra_blobs=1)}
    out = [(k,) + _copy_form(**v) for k, v in cases.items()]
    return all(o[1] for o in out), " | ".join(f"{k}: {m}" for k, _, m in out)


def _store_meta(items, key):
    return items and items["store:0"].meta.get(key)


@test("S-07d", "corpus-shaped wrapper (192-byte x=0x08 leaf) -> extracts; wrapper fields recorded")
def s07d():
    items, d = expect_items(_wrapper(sigs=[192]))
    got = {k: _store_meta(items, k) for k in ("wrapperMagic2", "wrapperLabelCount", "signatureLeafBytes")}
    return got == {"wrapperMagic2": 0x14, "wrapperLabelCount": 1, "signatureLeafBytes": 192}, f"{d}; {got}"


@test("S-07e", "x=0x08 leaf of 191 / 300 bytes -> extracts; signatureLeafBytes 191 / 300 (no length rule)")
def s07e():
    out = []
    for n in (191, 300):
        items, d = expect_items(_wrapper(sigs=[n]))
        out.append((n, _store_meta(items, "signatureLeafBytes"), d))
    return all(a == b for a, b, _ in out), str(out)


@test("C-08b", "[B_plain, A_wrapped] -> store_state_unrecognised")
def c08b():
    s = M.two_store_spec()
    s["stores"] = [s["stores"][1], s["stores"][0]]
    return expect_refusal(M.build(s), "store_state_unrecognised", "store")


def _crc68_pad(pos):
    def h(c):
        x = bytearray(M.header("crc32_68", c["base"], c["data"]))
        x[pos] = 1
        return bytes(x)
    s = M.spec(stores=[{"form": "A_wrapped", "mutate": H.mutate_sg(0, header=h)}])
    return expect_refusal(M.build(s), "calibration_copy_invalid", "store", copy_code="header_pad_nonzero",
                          copy_index=0)


@test("N13b", "crc32_68 with valid CRC, h[8] = 1 -> per-copy header_pad_nonzero")
def n13b():
    return _crc68_pad(8)


@test("N13c", "crc32_68 with valid CRC, h[19] = 1 -> per-copy header_pad_nonzero")
def n13c():
    return _crc68_pad(19)


@test("N13d", "crc32_68 with valid CRC, h[20] = 1 -> per-copy header_pad_nonzero")
def n13d():
    return _crc68_pad(20)


def _enum_table(n_items, max_sites):
    s = M.spec()
    s["enums"].append(("9", {"name": "Sites", "items": [(i, f"S{i}") for i in range(n_items)]}))
    s["items"].append(M.T("Tab.Enum", M.AX(None, "f32", 0x154), {"x": M.AX(max_sites, "enum", None, enum="9")}))
    items, d = expect_items(M.build(s))
    return (items["Tab.Enum"].meta.get("status") if items else None), d


@test("P04b", "enum axis: 0 items, MaxSites 2 -> table_dimensions_invalid")
def p04b():
    st, d = _enum_table(0, 2)
    return st == "table_dimensions_invalid", f"{d}; status={st}"


@test("P04c", "enum axis: 4 items, MaxSites 6 -> table_dimensions_invalid")
def p04c():
    st, d = _enum_table(4, 6)
    return st == "table_dimensions_invalid", f"{d}; status={st}"


@test("P04d", "enum axis: items = MaxSites -> extracts")
def p04d():
    st, d = _enum_table(6, 6)
    return st == "plausible", f"{d}; status={st}"


@test("P04e", "enum axis: 7 items, MaxSites 6 -> table_dimensions_invalid")
def p04e():
    st, d = _enum_table(7, 6)
    return st == "table_dimensions_invalid", f"{d}; status={st}"


@test("X-08a", "second root block with a conflicting allowlisted field -> package_properties_ambiguous")
def x08a():
    s = M.spec(extra_blocks=[[M.prop("Summary.Product", M.string("OTHER"))]])
    return expect_refusal(M.build(s), "package_properties_ambiguous", "properties")


@test("X-08b", "second root block with an agreeing allowlisted field -> package_properties_ambiguous")
def x08b():
    s = M.spec(extra_blocks=[[M.prop("Summary.Product", M.string("SYN"))]])
    return expect_refusal(M.build(s), "package_properties_ambiguous", "properties")


@test("X-08c", "three root blocks without duplicates -> extracts; rootPropertyBlocks 3")
def x08c():
    s = M.spec(extra_blocks=[[M.prop("other.a", M.string("a"))], [M.prop("other.b", M.string("b"))]])
    items, d = expect_items(M.build(s))
    n = items and snap(items).get("rootPropertyBlocks")
    return n == 3, f"{d}; rootPropertyBlocks={n}"


@test("X-08d", "one root block -> extracts; rootPropertyBlocks 1")
def x08d():
    items, d = expect_items(M.build(M.spec()))
    n = items and snap(items).get("rootPropertyBlocks")
    return n == 1, f"{d}; rootPropertyBlocks={n}"


# ===================================================================== C3
# ------------------------------------------------- X-09 metadata formats

def _with_props(repl, **kw):
    return M.build(M.spec(prop_override=dict(repl), **kw))


def _withheld(field, repl, sentinel):
    """X-09: ``field`` (snapshot key and warning field name) withheld when
    its property is replaced by ``repl``; every other mandatory item equal
    to the conforming fixture."""
    base = ext(M.build(M.spec()))[0]
    o = outcome(_with_props(repl))
    if o[0] != "items":
        return False, describe(o)
    items, counts, warns = o[1]
    where = leaks(sentinel, items, counts, warns)
    s = snap(items)
    checks = {
        "value null": s.get(field, "absent") is None,
        "withheld marker": (s.get("withheld") or {}).get(field) == "format",
        "warning": f"metadata_withheld: {field}" in warns,
        "sentinel absent": not where,
        "others identical": mand_except(items, (field,)) == mand_except(base, (field,)),
    }
    return all(checks.values()), f"{checks}; {field}={s.get(field)!r}; sentinel found at {where[:4]}"


SENT = "SENTINEL-7Q"


@test("X-09a", "non-conforming firmwareVersion -> withheld, warning names the field, others identical")
def x09a():
    return _withheld("firmwareVersion", {"Summary.Firmware Version": M.string(SENT + "fv")}, SENT + "fv")


@test("X-09b", "non-conforming systemVersion -> withheld")
def x09b():
    return _withheld("systemVersionReferenced", {"Summary.System Version": M.string(SENT + "sv")}, SENT + "sv")


@test("X-09c", "boardType outside 0-255 -> withheld")
def x09c():
    v = 0x5E5E5E5E
    return _withheld("boardType", {"device.boardtype": M.u32prop(v)}, str(v))


@test("X-09d", "non-conforming units-reference version -> withheld; sentinel in no output or warning")
def x09d():
    b = M.build(M.spec())
    u = M.UNITS_XML.replace(b'version="9.9"', ('version="%s"' % (SENT + "uv")).encode())
    o = outcome(b, H.refs(units=u))
    if o[0] != "items":
        return False, describe(o)
    items, counts, warns = o[1]
    where = leaks(SENT + "uv", items, counts, warns)
    ok = not where and "metadata_withheld: unitsVersion" in warns
    return ok, f"sentinel present={bool(where)} at {where[:3]}; warnings={[w for w in warns if 'units' in w.lower()]}"


@test("X-09e", "firmwareName of 65 characters / with a control character -> withheld")
def x09e():
    a = _withheld("firmwareName", {"Summary.Firmware": M.string("N" * 64 + "Q")}, "N" * 64 + "Q")
    b = _withheld("firmwareName", {"Summary.Firmware": M.string("Name\x07Bell")}, "Name\x07Bell")
    return a[0] and b[0], f"65 chars: {a[1]} | control: {b[1]}"


@test("X-09f", "firmwareName of 64 printable characters -> emitted")
def x09f():
    name = "N" * 63 + "~"
    items, d = expect_items(_with_props({"Summary.Firmware": M.string(name)}))
    got = items and snap(items).get("firmwareName")
    return got == name, f"{d}; firmwareName length={len(got) if got else None}"


@test("X-09g", "non-conforming systemVersionReferenced with a system reference -> system_version_unlocatable + withheld warning")
def x09g():
    b = _with_props({"Summary.System Version": M.string(SENT + "sg")})
    o = outcome(b, H.refs(system=H.SYS))
    if o[0] != "items":
        return False, describe(o)
    items, counts, warns = o[1]
    bases = sorted({i.meta.get("basis") for i in items.values() if i.level == "enrichment-io"})
    ok = bases == ["system_version_unlocatable"] and "metadata_withheld: systemVersionReferenced" in warns
    return ok, f"io bases={bases}; withheld warning={'metadata_withheld: systemVersionReferenced' in warns}"


# ------------------------------------------- P11 calibration selections

SCHEMAS = [{"k": "CalibrationSchema", "path": "Fuel.Calibration.Transform"},
           {"k": "CalibrationSchema", "path": "Ign.Calibration.Transform"}]
SEL = [("Fuel.Calibration.Proxy", "Fuel Base A"), ("Ign.Calibration.Proxy", "Ign Map 2")]


def cal_spec(records=SEL, extra_blocks=None, cal_prop=None):
    s = M.spec()
    s["items"] = s["items"] + [dict(x) for x in SCHEMAS]
    s["extra_props"] = [cal_prop if cal_prop is not None else M.calibrations(records)]
    if extra_blocks:
        s["extra_blocks"] = extra_blocks
    return s


def sel_items(items):
    return {k: i for k, i in items.items() if i.level == "calibration-selections"}


@test("P11a", "pkg.calibrations with 2 valid records -> 2 calibration-selections items, basis stored_selection")
def p11a():
    o = outcome(M.build(cal_spec()))
    if o[0] != "items":
        return False, describe(o)
    items, counts, _ = o[1]
    sel = sel_items(items)
    got = {k: (i.value, i.kind, i.provenance, i.meta.get("basis")) for k, i in sel.items()}
    want = {k: (v, "calibration-selection", "named", "stored_selection") for k, v in SEL}
    c = counts.get("calibration-selections")
    ok = got == want and c == {"expected": 2, "discovered": 2, "extracted": 2, "unknown": 0}
    return ok, f"calibration-selections items={len(sel)}; {got}; counts={c}"


def _p11_refused(code, **kw):
    return expect_refusal(M.build(cal_spec(**kw)), code, "properties")


@test("P11b", "value not x=0x09 / child not x=0x0A / 1 or 3 children / non-string leaf / key without schema -> package_properties_unparseable")
def p11b():
    k, v = SEL[0]
    cases = {
        "i value not x09": dict(cal_prop=M.prop(M.CAL_KEY, M.string("flat"))),
        "ii child not x0A": dict(records=[M.cont(0x0B, [M.string(k), M.string(v)])]),
        "iii one child": dict(records=[M.cont(0x0A, [M.string(k)])]),
        "iii three children": dict(records=[M.cont(0x0A, [M.string(k), M.string(v), M.string(v)])]),
        "iv value not a string": dict(records=[M.cont(0x0A, [M.string(k), M.leaf(0x01, b"v\x00\x00\x00")])]),
        "iv key not a string": dict(records=[M.cont(0x0A, [M.leaf(0x01, k.encode()), M.string(v)])]),
        "v no schema group": dict(records=[("Spark.Calibration.Proxy", "x")]),
        "v not a proxy key": dict(records=[("Fuel.Calibration.Other", "x")]),
    }
    out = [(n,) + _p11_refused("package_properties_unparseable", **c) for n, c in cases.items()]
    return all(o[1] for o in out), " | ".join(f"{n}: {m}" for n, _, m in out)


@test("P11c", "control character / 65 characters / non-ASCII byte in a value -> that item withheld, warning; others identical")
def p11c():
    good = ext(M.build(cal_spec()))[0]
    out, ok = [], True
    for name, val in (("control", "Fuel\x07A"), ("65 chars", "V" * 65), ("non-ASCII", "Fuel\xe9A")):
        recs = [(SEL[0][0], val), SEL[1]]
        o = outcome(M.build(cal_spec(records=recs)))
        if o[0] != "items":
            ok = False
            out.append(f"{name}: {describe(o)}")
            continue
        items, counts, warns = o[1]
        it = items.get(SEL[0][0])
        w = it is not None and it.level == "calibration-selections" and it.value is None and \
            it.provenance == "unknown" and it.meta.get("withheld") == "format" and \
            it.meta.get("basis") == "stored_selection"
        warn = "metadata_withheld: calibration-selection" in warns
        others = mand_except({k: v for k, v in items.items() if k != SEL[0][0]}) == \
            mand_except({k: v for k, v in good.items() if k != SEL[0][0]})
        where = leaks(val, items, counts, warns)
        ok = ok and w and warn and others and not where
        out.append(f"{name}: withheld={w} warning={warn} othersIdentical={others} sentinelAbsent={not where} {where[:3]}")
    return ok, " | ".join(out)


@test("P11d", "duplicate selection key: same / different value -> package_properties_ambiguous, no items")
def p11d():
    k, v = SEL[0]
    a = _p11_refused("package_properties_ambiguous", records=[(k, v), (k, v)])
    b = _p11_refused("package_properties_ambiguous", records=[(k, v), (k, v + "2")])
    return a[0] and b[0], f"same: {a[1]} | different: {b[1]}"


@test("P11e", "pkg.calibrations in two root blocks -> package_properties_ambiguous")
def p11e():
    return _p11_refused("package_properties_ambiguous", extra_blocks=[[M.calibrations([SEL[1]])]])


@test("P11f-i", "allowlisted key nested below a root-block record (not pkg.calibrations) -> not read; snapshot unchanged (direct-child traversal)")
def p11f_i():
    nested = M.prop("misc.group", M.cont(0x09, [M.prop("Summary.Product", M.string("NESTED"))]))
    s = M.spec(extra_props=[nested])
    items, d = expect_items(M.build(s))
    got = items and snap(items).get("product")
    return got == "SYN", f"{d}; product={got!r}"


@test("P11f-ii", "allowlisted key inside the pkg.calibrations container -> package_properties_unparseable (P11b v), never read as a property")
def p11f_ii():
    return _p11_refused("package_properties_unparseable", records=[("Summary.Product", "NESTED")])


@test("P11g", "empty pkg.calibrations container -> 0 items, extracts")
def p11g():
    o = outcome(M.build(cal_spec(records=[])))
    if o[0] != "items":
        return False, describe(o)
    items, counts, _ = o[1]
    return not sel_items(items) and "calibration-selections" not in counts, \
        f"items={len(sel_items(items))} level present={'calibration-selections' in counts}"


@test("J-05", "J-01..J-03 fixtures through extract and extract_bytes: strict JSON")
def j05():
    out = []
    for name, s in (("single", M.spec()), ("two-store", M.two_store_spec())):
        b = M.build(s)
        r = H.refs(units=M.UNITS_XML, system=H.SYS)
        for via in ("extract_bytes", "extract"):
            res = A.extract_bytes(b, r) if via == "extract_bytes" else A.extract(H.write(f"j05-{name}.m1pkg", b), r)
            items, counts, warns, _ = res
            payload = {"items": [dict(id=i.id, value=i.value, meta=i.meta) for i in items],
                       "counts": counts, "warnings": warns}
            try:
                json.dumps(payload, allow_nan=False)
                out.append(True)
            except ValueError:
                out.append(False)
    return all(out), f"strict JSON: {out}"


@test("J-06", "a non-finite injected into meta (test-local replacement of _build_items) -> output_not_strict_json")
def j06():
    orig = A._build_items

    def inject(x):
        items, counts, warns = orig(x)
        items[0].meta["injected"] = float("nan")
        return items, counts, warns
    A._build_items = inject
    try:
        o = outcome(M.build(M.spec()))
    finally:
        A._build_items = orig
    ok = o[0] == "refused" and o[1].code == "output_not_strict_json"
    return ok and A._build_items is orig, describe(o)


# ===================================================================== C4

def units_with(extra):
    return M.UNITS_XML.replace(b"</Quantities>", extra.encode() + b"\n</Quantities>")


BIG_Q = ('<Quantity Name="Big"><Unit Symbol="bu"><SI2Unit Scalar="%s" Offset="%s"/></Unit>'
         '<Unit Symbol="bd"><SI2Unit Scalar="%s" Offset="%s"/></Unit></Quantity>')


def big_case(sf, st, of="0", ot="0", limits=None, value=2.0):
    """f32 parameter Eng.Big stored in 'bu', displayed in 'bd'."""
    s = M.spec()
    s["items"].append(M.P("Eng.Big", "f32", 0x154, "bu", display=("bd", "1")))
    s["words"][0x154] = M.f32(value)
    u = units_with(BIG_Q % (sf, of, st, ot))
    return outcome(M.build(s), H.refs(units=u), limits)


def disp(items, iid):
    return items.get("enrichment-display:" + iid)


def _out_of_range(o):
    if o[0] != "items":
        return False, describe(o)
    items = o[1][0]
    d = disp(items, "Eng.Big")
    other = disp(items, "Eng.Temp")
    ok = (d is not None and d.value is None and d.provenance == "unknown"
          and d.meta.get("status") == "conversion_out_of_range" and "formula" not in d.meta
          and other is not None and other.value == 212.0)
    return ok, (f"Eng.Big value={None if d is None else d.value!r} status={None if d is None else d.meta.get('status')} "
                f"formula={'formula' in d.meta if d else None}; Eng.Temp={None if other is None else other.value}")


def _unparseable_units(scalar):
    b = M.build(M.spec())
    base = ext(b)[0]
    u = M.UNITS_XML.replace(b'<SI2Unit Scalar="1.8" Offset="-459.67"/>',
                            ('<SI2Unit Scalar="%s" Offset="-459.67"/>' % scalar).encode())
    o = outcome(b, H.refs(units=u))
    if o[0] != "items":
        return False, describe(o)
    items, _, warns = o[1]
    w = "reference_units_unusable: reference_unparseable" in warns
    same = H.mandatory_bytes(items) == H.mandatory_bytes(base)
    return w and same, f"warning={w}; mandatory identical={same}; display items={sum(1 for i in items.values() if i.level == 'enrichment-display')}"


@test("U-12a", "Scalar -1e400 -> reference_unparseable; mandatory identical")
def u12a():
    return _unparseable_units("-1e400")


@test("U-12b", "Scalar 1e-400 -> reference_unparseable; mandatory identical")
def u12b():
    return _unparseable_units("1e-400")


@test("U-12c", "Scalar -1e-5000 -> reference_unparseable; mandatory identical")
def u12c():
    return _unparseable_units("-1e-5000")


@test("U-12d", "Scalar_from 1e-30, Scalar_to 1e30 (k = 10^60) -> conversion_out_of_range; others unaffected")
def u12d():
    return _out_of_range(big_case("1e-30", "1e30"))


@test("U-12d2", "Offset_from 1e30, Scalar_from 1e-30, Scalar_to 1e1 (c = -10^61) -> conversion_out_of_range")
def u12d2():
    return _out_of_range(big_case("1e-30", "1e1", of="1e30"))


@test("U-12e", "Scalar of 10,000 digits -> reference_unparseable; Fraction never called with that text")
def u12e():
    text = "1" + "0" * 9999
    b = M.build(M.spec())
    u = M.UNITS_XML.replace(b'<SI2Unit Scalar="1.8"', ('<SI2Unit Scalar="%s"' % text).encode())
    with FractionCount() as f:
        o = outcome(b, H.refs(units=u))
    warned = o[0] == "items" and "reference_units_unusable: reference_unparseable" in o[1][2]
    called = text in f.texts
    lim = LIM()["rational_digits"]
    with FractionCount() as g:                       # control: the counter sees a conforming load
        outcome(b, H.refs(units=M.UNITS_XML))
    live = g.calls >= 1
    ok = warned and not called and f.max_digits <= lim and live
    return ok, (f"{describe(o)}; unparseable warning={warned}; Fraction called with the 10,000-digit text={called}; "
                f"largest Fraction digits={f.max_digits} (limit {lim}); counter live (control calls={g.calls})")


@test("U-12f", "numeric text of 32 / 33 characters -> accepted / reference_unparseable before any Fraction")
def u12f():
    t32, t33 = "1." + "0" * 30, "1." + "0" * 31
    b = M.build(M.spec())
    res = []
    for t in (t32, t33):
        u = M.UNITS_XML.replace(b'<SI2Unit Scalar="1.8"', ('<SI2Unit Scalar="%s"' % t).encode())
        with FractionCount() as f:
            o = outcome(b, H.refs(units=u))
        bad = o[0] == "items" and "reference_units_unusable: reference_unparseable" in o[1][2]
        res.append((len(t), bad, t in f.texts, f.calls))
    # the 32-character case is parsed, so the counter must see Fraction calls (AG-M1B-C0-07)
    ok = res[0][1] is False and res[0][3] >= 1 and res[1][1] is True and res[1][2] is False
    return ok, f"(chars, unparseable, Fraction called with text, Fraction calls): {res}"


@test("U-12g", "reference_exponent_abs 400, rational_digits 1000; Scalar_to 1e300, Scalar_from 1e-300 -> conversion_out_of_range")
def u12g():
    return _out_of_range(big_case("1e-300", "1e300", limits=LIM(reference_exponent_abs=400, rational_digits=1000)))


@test("U-12h", "k of exactly 40 digits -> converted with exact formula; 41 digits -> conversion_out_of_range")
def u12h():
    o40 = big_case("1e-20", "1e19")
    ok40, d40 = False, describe(o40)
    if o40[0] == "items":
        d = disp(o40[1][0], "Eng.Big")
        k = Fraction(10) ** 39
        ok40 = (d is not None and d.provenance == "named" and d.meta.get("formula", {}).get("k") == str(k)
                and fdigits(k) == 40 and d.value == float(k) * 2.0)
        d40 = f"40 digits: value={None if d is None else d.value!r} k={None if d is None else d.meta.get('formula', {}).get('k')}"
    ok41, d41 = _out_of_range(big_case("1e-20", "1e20"))
    return ok40 and ok41, f"{d40} | 41 digits: {d41}"


def _axis_only_spec(extra_items, channels=None):
    s = M.spec()
    s["items"] = s["items"] + extra_items
    if channels is not None:
        s["channels"] = channels
    return s


AXONLY = M.T("Tab.AxOnly", M.AX(None, "f32", 0x154, "ratio"), {"x": M.AX(2, "f32", 0x15C, "deg", inp="Ch.Angle")})


@test("U-13a", "axis DisplayUnit, no body DisplayUnit -> item; axes converted; bodyStatus no_display_unit; body null")
def u13a():
    s = _axis_only_spec([AXONLY])
    s["words"][0x15C], s["words"][0x160] = M.f32(1.0), M.f32(2.0)
    o = outcome(M.build(s), H.refs(units=M.UNITS_XML))
    if o[0] != "items":
        return False, describe(o)
    d = disp(o[1][0], "Tab.AxOnly")
    if d is None:
        return False, "no enrichment-display item for the axis-only table"
    k = Fraction("-5.7295779e1") / Fraction("5.7295779e1")
    ax = (d.value or {}).get("axes", {}).get("x")
    ok = (d.value is not None and d.value.get("body") is None and d.meta.get("bodyStatus") == "no_display_unit"
          and ax == [float(k) * 1.0, float(k) * 2.0] and d.provenance == "named" and d.meta.get("status") == "axes_only")
    return ok, f"value={d.value} meta.status={d.meta.get('status')} bodyStatus={d.meta.get('bodyStatus')}"


@test("U-13b", "body-only display table -> unchanged (body converted exactly, no bodyStatus)")
def u13b():
    t = M.T("Tab.BodyOnly", M.AX(None, "f32", 0x154, "Pa"), {"x": M.AX(2, "f32", 0x15C)}, display=("kPa", "1"))
    s = _axis_only_spec([t])
    s["words"][0x154], s["words"][0x158] = M.f32(1500.0), M.f32(-2.5)
    s["words"][0x15C], s["words"][0x160] = M.f32(1.0), M.f32(2.0)
    o = outcome(M.build(s), H.refs(units=M.UNITS_XML))
    if o[0] != "items":
        return False, describe(o)
    d = disp(o[1][0], "Tab.BodyOnly")
    k = Fraction("0.001")
    ok = (d is not None and d.provenance == "named" and d.value["body"] == [float(k) * 1500.0, float(k) * -2.5]
          and "bodyStatus" not in d.meta and d.value["axes"] == {} and d.meta.get("status") == "manufacturer_documented")
    return ok, f"value={None if d is None else d.value} meta keys={None if d is None else sorted(d.meta)}"


@test("U-13c", "k = 10^300 (overridden limits) on a finite f32 cell of 1e38: float overflow (no exception) -> item unknown, conversion_out_of_range, counted unknown")
def u13c():
    k = Fraction(10) ** 300
    cell = struct.unpack(">f", struct.pack(">f", 1e38))[0]
    try:
        prod = float(k) * cell
        premise = math.isinf(prod)
        pmsg = f"float(k)*cell={prod!r} (no exception)"
    except OverflowError as e:          # recorded, never assumed
        premise, pmsg = False, f"OverflowError {e}"
    t = M.T("Tab.Huge", M.AX(None, "f32", 0x154, "su"), {"x": M.AX(2, "f32", 0x15C)}, display=("sd", "1"))
    s = _axis_only_spec([t])
    s["words"][0x154], s["words"][0x158] = M.f32(1.0), M.f32(1e38)
    s["words"][0x15C], s["words"][0x160] = M.f32(1.0), M.f32(2.0)
    u = units_with('<Quantity Name="Huge"><Unit Symbol="su"><SI2Unit Scalar="1e-150"/></Unit>'
                   '<Unit Symbol="sd"><SI2Unit Scalar="1e150"/></Unit></Quantity>')
    o = outcome(M.build(s), H.refs(units=u), LIM(reference_exponent_abs=400, rational_digits=1000))
    if o[0] != "items":
        return False, f"premise: {pmsg}; {describe(o)}"
    items, counts, _ = o[1]
    d = disp(items, "Tab.Huge")
    c = counts.get("enrichment-display", {})
    n_unknown = sum(1 for i in items.values() if i.level == "enrichment-display" and i.value is None)
    ok = (premise and d is not None and d.provenance == "unknown" and d.meta.get("status") == "conversion_out_of_range"
          and c.get("unknown") == n_unknown and n_unknown >= 1)
    return ok, (f"premise: {pmsg}; item provenance={None if d is None else d.provenance} "
                f"status={None if d is None else d.meta.get('status')} body={None if d is None else (d.value or {}).get('body')}; "
                f"counts={c}")


def display_bearing(dic, chan):
    """Display-bearing items: f32 parameters with a DisplayUnit; f32-body
    tables with a body DisplayUnit or an addressed f32 axis whose input
    channel has one."""
    n = 0
    for it in dic["items"]:
        if it["kind"] == "Parameter" and it.get("type") == "f32" and it.get("base") == 0 \
                and it.get("display", {}).get("DisplayUnit"):
            n += 1
        elif it["kind"] == "Table" and (it["axes"].get("body") or {}).get("type") == "f32" \
                and (it["axes"].get("body") or {}).get("base") == 0:
            if it.get("display", {}).get("DisplayUnit"):
                n += 1
            elif any(r != "body" and a.get("type") == "f32" and a.get("offset") is not None
                     and (chan.get(a.get("input") or "") or (None, {}))[1].get("DisplayUnit")
                     for r, a in it["axes"].items()):
                n += 1
    return n


@test("U-13d", "N display-bearing items (axis-only included) -> expected = N")
def u13d():
    s = _axis_only_spec([AXONLY])
    b = M.build(s)
    o = outcome(b, H.refs(units=M.UNITS_XML))
    if o[0] != "items":
        return False, describe(o)
    x = A._mandatory(b, C.LIMITS)
    n = display_bearing(x["dic"], x["dic"]["channelDisplay"])
    got = o[1][1].get("enrichment-display", {}).get("expected")
    return got == n, f"display-bearing N={n}; expected={got}"


@test("U-13e", "stored -inf axis cell with a body display unit -> structured non-finite carried; extracted, named")
def u13e():
    o = outcome(M.build(M.spec()), H.refs(units=M.UNITS_XML))
    if o[0] != "items":
        return False, describe(o)
    d = disp(o[1][0], "Tab.One")
    ax = d.value["axes"]["x"] if d and d.value else None
    ok = d is not None and d.provenance == "named" and ax and ax[3] == {"nonfinite": "neg_infinity", "raw": "0xFF800000"}
    return ok, f"provenance={None if d is None else d.provenance} x={ax}"


@test("U-13f", "axis-only table: all axes convert -> named, axes_only; unit_unknown + conversion_out_of_range -> unknown, conversion_out_of_range")
def u13f():
    s = _axis_only_spec([AXONLY])
    o = outcome(M.build(s), H.refs(units=M.UNITS_XML))
    a_ok, a_msg = False, describe(o)
    if o[0] == "items":
        d = disp(o[1][0], "Tab.AxOnly")
        a_ok = (d is not None and d.provenance == "named" and d.meta.get("status") == "axes_only"
                and (d.meta.get("axes") or {}).get("x", {}).get("status") in ("manufacturer_documented", "natively_observed"))
        a_msg = f"(i) {None if d is None else (d.provenance, d.meta.get('status'), d.meta.get('axes'))}"
    t = M.T("Tab.Mixed", M.AX(None, "f32", 0x154, "ratio"),
            {"x": M.AX(2, "f32", 0x15C, "zz", inp="Ch.Odd"), "y": M.AX(2, "f32", 0x164, "deg/s", inp="Ch.Rpm")})
    s2 = _axis_only_spec([t], channels=M.CHANNELS + [("Ch.Odd", "zz", ("rpm", "0"))])
    # C0-r2 (AG-M1B-C0-01): rational_digits 11 lets every number of the units
    # reference load (largest: rpm 9.5492965855 = 19098593171/2000000000, 11
    # digits), while the composed deg/s -> rpm factor needs 12, so (ii)
    # exercises the composition failure and not a load refusal (U-12e).
    nums = [Fraction(v.decode()) for v in re.findall(rb'(?:Scalar|Offset)="([^"]+)"', M.UNITS_XML)]
    load_max = max(fdigits(v) for v in nums)
    k_y = Fraction("9.5492965855") / Fraction("5.7295779e1")
    premise = load_max <= 11 < fdigits(k_y)
    o2 = outcome(M.build(s2), H.refs(units=M.UNITS_XML), LIM(rational_digits=11))
    b_ok, b_msg = False, describe(o2)
    if o2[0] == "items":
        d = disp(o2[1][0], "Tab.Mixed")
        axes = (d.meta.get("axes") if d else None) or {}
        b_ok = (d is not None and d.provenance == "unknown" and d.meta.get("status") == "conversion_out_of_range"
                and axes.get("x", {}).get("status") == "unit_unknown"
                and axes.get("y", {}).get("status") == "conversion_out_of_range")
        b_msg = f"(ii) {None if d is None else (d.provenance, d.meta.get('status'), {r: a.get('status') for r, a in axes.items()})}"
    return a_ok and b_ok and premise, (f"{a_msg} | {b_msg} | premise: load digits max {load_max} <= 11 < "
                                       f"composed k digits {fdigits(k_y)}: {premise}")


# ----------------------------------------------------------- H-14 hardware

def _io_bases(sys_bytes):
    items, counts, warns, base = H.io_names(H.io_spec([0x6101, 0, 0, 0, 0]), sys_bytes)
    io = [i for i in items.values() if i.level == "enrichment-io"]
    return io, all_text(items, counts, warns)


@test("H-14a", "io defined only in board 5's <ecu> -> not used for board 9's names")
def h14a():
    hw = M.hardware_xml(extra_ecu='<ecu id="e5" display="OTHER" board="5">'
                                  '<io id="X9" display="Board Five Only Line"/></ecu>',
                        devices='<device device_type="devA"><io_din index="1" io="X9"/></device>')
    io, text = _io_bases(M.m1sys(hw))
    leaked = "Board Five Only Line" in text
    return io and not leaked, f"bases={[i.meta['basis'] for i in io]} leaked={leaked}"


@test("H-14b", "device index -1 -> reference_conflict")
def h14b():
    hw = M.hardware_xml(devices='<device device_type="devA"><io_din index="-1" io="X1"/>'
                                '<io_din index="1" io="X1"/></device>')
    io, _ = _io_bases(M.m1sys(hw))
    b = sorted({i.meta["basis"] for i in io})
    return b == ["reference_conflict"], f"bases={b}"


@test("H-14c", "device index 256 -> reference_conflict")
def h14c():
    hw = M.hardware_xml(devices='<device device_type="devA"><io_din index="256" io="X2"/>'
                                '<io_din index="1" io="X1"/></device>')
    io, _ = _io_bases(M.m1sys(hw))
    b = sorted({i.meta["basis"] for i in io})
    return b == ["reference_conflict"], f"bases={b}"


@test("H-14d", "pin without position -> pin omitted, pinsIncomplete, no 'None'")
def h14d():
    hw = M.hardware_xml().replace(b'<pin connector="A" position="3"/>', b'<pin connector="A"/>')
    io, text = _io_bases(M.m1sys(hw))
    named = [i for i in io if i.value]
    ok = (named and all(i.value["pins"] == [] and i.meta.get("pinsIncomplete") is True for i in named)
          and "ANone" not in text)
    return ok, f"values={[i.value for i in io]} pinsIncomplete={[i.meta.get('pinsIncomplete') for i in io]} 'ANone' present={'ANone' in text}"


@test("H-14f", "linked device without own pins -> its members' pins, in order")
def h14f():
    hw = M.hardware_xml(ecu_extra='<io id="L1" display="Linked 1"><io_din index="0" io="X1"/><io_din index="1" io="X2"/></io>')
    root = __import__("xml.etree.ElementTree").etree.ElementTree.fromstring(hw)
    d = R.board_tables(root, 9)[1]
    want = d["X1"][1] + d["X2"][1]
    import m1_regression_diff as RD                  # the contract permits added pins on a linked device only
    v = lambda io, pins, show="n": {"io": io, "display": show, "pins": pins}
    contract = [RD._linked_pins(v("BRIDGE_1", []), v("BRIDGE_1", ["C18", "C1"])),
                RD._linked_pins(v("AV1", []), v("AV1", ["C14"])),
                RD._linked_pins(v("BRIDGE_1", ["C1"]), v("BRIDGE_1", ["C2"])),
                RD._linked_pins(v("BRIDGE_1", []), v("BRIDGE_1", ["C1"], "other"))]
    ok = len(want) == 2 and d["L1"] == ("Linked 1", want, False) and contract == [True, False, False, False]
    return ok, f"L1={d['L1']} members={want} contract={contract}"


@test("H-14e", "duplicate device_type id with a different magic -> reference_conflict")
def h14e():
    hw = M.hardware_xml().replace(b"</device_types>",
                                  b'<device_type id="devA" display="DevA2" chan="8" magic="\'c\'"/></device_types>')
    io, _ = _io_bases(M.m1sys(hw))
    b = sorted({i.meta["basis"] for i in io})
    return b == ["reference_conflict"], f"bases={b}"


# ===================================================================== C5

def _x07(b, code, layer, limits=None, copy_code=None):
    return expect_refusal(b, code, layer, limits=limits, copy_code=copy_code)


@test("X-07a", "r3 code input_limit_exceeded: exact code and layer")
def x07a():
    return _x07(M.build(M.spec()), "input_limit_exceeded", "container", limits=LIM(input_bytes=100))


@test("X-07b", "r3 code container_record_limit_exceeded: exact code and layer")
def x07b():
    return _x07(M.build(M.spec()), "container_record_limit_exceeded", "container", limits=LIM(records=10))


@test("X-07c", "r3 code dictionary_limit_exceeded: exact code and layer")
def x07c():
    return _x07(M.build(M.spec()), "dictionary_limit_exceeded", "dictionary", limits=LIM(tuneconfig_bytes=100))


@test("X-07d", "r3 code dictionary_ambiguous: exact code and layer")
def x07d():
    s = M.spec(extra_xz=[M.tuneconfig_payload(M.spec())])
    return _x07(M.build(s), "dictionary_ambiguous", "dictionary")


@test("X-07e", "r3 per-copy code chunk_count_exceeds_limit: exact code and layer")
def x07e():
    return _x07(M.build(M.spec()), "calibration_copy_invalid", "store", limits=LIM(chunks_per_store=1),
                copy_code="chunk_count_exceeds_limit")


@test("X-07f", "r3 code package_properties_ambiguous: exact code and layer")
def x07f():
    s = M.spec(extra_props=[M.prop("Summary.Product", M.string("SYN"))])
    return _x07(M.build(s), "package_properties_ambiguous", "properties")


@test("X-07g", "r3 code package_properties_unparseable: exact code and layer")
def x07g():
    return _x07(M.build(M.spec(objs="<Objs><Table")), "package_properties_unparseable", "properties")


@test("X-07h", "r3 code package_properties_limit_exceeded: exact code and layer")
def x07h():
    big = "<Objs>" + " " * (C.LIMITS["objs_prop_bytes"]) + "</Objs>"
    return _x07(M.build(M.spec(objs=big)), "package_properties_limit_exceeded", "properties")


@test("X-07i", "undeclared enum value -> item status enum_value_undeclared; raw value; snapshot not refused; others identical")
def x07i():
    s = M.spec()
    s["words"][0x0C] = M.s32(7)
    items, d = expect_items(M.build(s))
    good = ext(M.build(M.spec()))[0]
    if not items:
        return False, d
    it = items["Eng.Mode"]
    ok = (it.meta.get("status") == "enum_value_undeclared" and it.value == 7 and it.meta.get("rawWord") == "0x00000007"
          and it.meta.get("enumId") == "1" and it.meta.get("enumName") is None and it.provenance == "named")
    others = mand_except({k: v for k, v in items.items() if k != "Eng.Mode"}, image_changed=True) == \
        mand_except({k: v for k, v in good.items() if k != "Eng.Mode"}, image_changed=True)
    return ok and others, f"status={it.meta.get('status')} value={it.value} meta={it.meta}; others identical={others}"


def _git_patch(fail_on):
    """Replace subprocess.run so that a git call whose argument list starts
    with ``fail_on`` returns rc 128 (as outside a checkout); other calls run."""
    real = subprocess.run

    def fake(args, *a, **kw):
        if isinstance(args, (list, tuple)) and list(args[:len(fail_on)]) == list(fail_on):
            return subprocess.CompletedProcess(args, 128, stdout="", stderr="fatal: not a git repository")
        return real(args, *a, **kw)
    return patched(subprocess, "run", fake)


@test("E-04b", "git ls-files fails (patched) -> the E-04 routine returns failure")
def e04b():
    with _git_patch(["git", "ls-files"]):
        ok, msg = H.e04()
    return not ok, f"E-04 under a failing git ls-files: ok={ok} ({msg})"


@test("E-04c", "empty governance scope -> the E-04 routine returns failure")
def e04c():
    real = subprocess.run

    def fake(args, *a, **kw):
        if isinstance(args, (list, tuple)) and list(args[:2]) == ["git", "ls-files"]:
            return subprocess.CompletedProcess(args, 0, stdout="README.md\n", stderr="")
        return real(args, *a, **kw)
    with patched(subprocess, "run", fake):
        ok, msg = H.e04()
    return not ok, f"E-04 with no file in scope: ok={ok} ({msg})"


@test("E-04d", "outside a git checkout (patched git rev-parse) -> E-04 and P10 FAIL with 'precondition: git checkout required'")
def e04d():
    res = {}
    with _git_patch(["git", "rev-parse"]):
        for name in ("e04", "p10"):
            ok, msg = getattr(H, name)()
            res[name] = (ok, msg)
    good = all(not ok and "precondition: git checkout required" in msg for ok, msg in res.values())
    return good, "; ".join(f"{k}: ok={v[0]} msg={v[1][:90]}" for k, v in res.items())
