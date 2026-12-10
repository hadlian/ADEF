"""AiM .xrk byte reader (E3.4-B): the independent reader validated in
E3.4-A (REPORT.md §44, §45), moved here unchanged except where marked
"E3.4-B", so the production adapter (aim_xrk_adapter.py) and the
validation tool (tools/aim_xrk_validation.py) share ONE decoding
implementation instead of two copies.

Independent validation is preserved by references that do not use this
code: the vendor DLL dumps (tools/aim_xrk_dll_reference.py, offline, never
imported by adef/), the pinned Garage parser, and a per-sample re-read of
the published values directly from the source bytes at each published
record offset (tools/aim_xrk_validation.py `reconcile`).

What this module does:
  * container grammar: <h + tag4 + u32 size + flag + '>', payload, closer
    '<' + tag4 + u16 16-bit byte-sum checksum + '>';
  * definitions only from structurally valid containers, repeated
    definitions kept apart as identical or conflicting (E3.4-A-F03);
  * decoding only for the evidence-backed (record kind, dtype, width)
    combinations in DECODE_SUPPORT; anything else is framed and counted,
    never decoded;
  * a sequential walk that assigns every byte to exactly one span
    (container, record, excluded repeated copy, or unknown);
  * per decoded sample: the native integer-ms record timestamp, the stored
    value, the source-record byte offset and the in-record ordinal, and for
    8-byte states the ASCII label (E3.4-A-F06);
  * the byte-periodic repeated run: excluded ONLY for an approved source
    whose established boundaries and structural evidence are reproduced
    (E3.4-B binding restriction); for any other source the run is preserved
    and reported as an observation.

Not registered in adef.core.registry; it is a library for the AiM adapter.
Standard library only. No GPS coordinate leaves this module except as
recorded integers in the walk's own results.
"""
from __future__ import annotations

import collections
import hashlib
import json
import math
import struct

REPEAT_PERIOD = 65536          # the period of the 914 repeated run
# Metadata tags whose text can identify a person or a private place: only
# presence and length are ever reported by callers.
REDACT_TAGS = {"NDV", "RCR", "VEH", "CMP", "CMT", "NTE", "RAC", "RACM", "DVE",
               "VET", "SRC", "MAN", "MOD"}
# Tags reported as text (public circuit name, session type, local date/time).
TEXT_TAGS = {"TRK", "VTY", "TMD", "TMT"}

# E3.4-B binding restriction (independent review, 2026-12-09): repeated-run
# exclusion applies ONLY to this verified source, and only when the run the
# reader locates reproduces these established boundaries and every
# structural criterion of repeat_decision() holds (REPORT.md §45.6, §46).
APPROVED_REPEAT_EXCLUSIONS = {
    "b50764ff2dd5fc7fbc4fe0766cc6acfdad4572e1bd33f413dc5a33dc5b446b5f": {
        "recording": "porsche-914 (E3.4-A acceptance corpus)",
        "boundaries": {"periodicFrom": 28445942, "end": 134352118,
                       "excludedStart": 28511478, "fullCopies": 1615,
                       "trailerBytes": 134},
        "evidence": "REPORT.md §45.6 (structure, no new samples, vendor inventory)",
    },
}


def _f32(b, o):
    return struct.unpack_from("<f", b, o)[0]


def _num(v):
    """JSON-safe exact representation of a decoded value."""
    if isinstance(v, float):
        if math.isnan(v):
            return "NaN"
        if math.isinf(v):
            return "Infinity" if v > 0 else "-Infinity"
        return repr(v)
    return v



# --------------------------------------------------------------------------
# repeated-run detection

def find_repeat_run(data, P=REPEAT_PERIOD):
    """(s, m) with data[k] == data[k + P] for every k in [s, m - P), i.e.
    [s, s+P) is the first instance and [s+P, m) are byte-identical copies;
    None when the file has no run of at least one full copy."""
    n = len(data)
    x = n - 2 * P
    if x < P:
        return None
    # look for any page near the end equal to its predecessor
    probe = None
    for start in range(x, max(P, x - 64 * P), -P):
        if data[start:start + P] == data[start - P:start]:
            probe = start
            break
    if probe is None:
        return None
    s = probe - P
    while s - P >= 0 and data[s - P:s] == data[s:s + P]:
        s -= P
    while s > 0 and data[s - 1] == data[s - 1 + P]:
        s -= 1
    m = s + P
    while m + P <= n and data[m:m + P] == data[m - P:m]:
        m += P
    while m < n and data[m] == data[m - P]:
        m += 1
    if m - (s + P) < P:
        return None
    return s, m


# --------------------------------------------------------------------------
# header: channel table and stream groups

def _containers(data, tag):
    """Structurally valid <h{tag}> containers only: a 12-byte opener, a closer
    with the same tag, and a verified payload checksum. Yields (offset, payload)."""
    t = tag.encode("ascii").ljust(4, b"\x00")
    n = len(data)
    pos = 0
    while True:
        i = data.find(b"<h" + t, pos)
        if i < 0:
            return
        pos = i + 1
        if i + 12 > n or data[i + 11] != 0x3E:
            continue
        end = i + 12 + struct.unpack_from("<I", data, i + 6)[0]
        if end + 8 > n or data[end:end + 5] != b"<" + t or data[end + 7] != 0x3E:
            continue
        if sum(data[i + 12:end]) & 0xFFFF != struct.unpack_from("<H", data, end + 5)[0]:
            continue
        yield i, bytes(data[i + 12:end])


def _chs_fields(b):
    """One 112-byte channel definition. Field offsets are Garage's documented
    ones, restated here."""
    return {
        "index": struct.unpack_from("<I", b, 0)[0] & 0xFFFF,
        "indexHigh": struct.unpack_from("<I", b, 0)[0] >> 16,
        "group": struct.unpack_from("<I", b, 8)[0],
        "declaredSamples": struct.unpack_from("<I", b, 16)[0],
        "dtype": struct.unpack_from("<I", b, 20)[0],
        "short": b[24:32].split(b"\x00")[0].decode("ascii", "replace").strip(),
        "name": b[32:64].split(b"\x00")[0].decode("ascii", "replace").strip(),
        "periodField": struct.unpack_from("<I", b, 64)[0],
        "width": struct.unpack_from("<I", b, 72)[0],
        "acq": [struct.unpack_from("<I", b, 80)[0], struct.unpack_from("<I", b, 84)[0]],
        "zeroOffset": _num(_f32(b, 96)),
        "field100": _num(_f32(b, 100)),
        "limits": [_num(_f32(b, 104)), _num(_f32(b, 108))],
    }


def definitions(data):
    """Channel and group definitions from structurally valid containers only
    (E3.4-A-F03). Repeated definitions are kept apart as 'identical duplicates'
    or 'conflicting'; a conflict is never resolved by overwriting. Returns
    (channels, groups, report). A conflicting channel is never decoded; it is
    framed only if every variant declares the same width. A conflicting group
    is not used at all, so its records stay unaccounted-for as unknown bytes."""
    chs = collections.OrderedDict()
    odd = []
    for off, b in _containers(data, "CHS"):
        if len(b) != 112:
            odd.append({"offset": off, "payloadBytes": len(b)})
            continue
        chs.setdefault(struct.unpack_from("<I", b, 0)[0] & 0xFFFF, []).append((off, b))
    chans = []
    for idx, lst in chs.items():
        c = _chs_fields(lst[0][1])
        variants = {b for _, b in lst}
        c["definitionOffsets"] = [o for o, _ in lst]
        c["definitionStatus"] = ("single" if len(lst) == 1 else
                                 "identical duplicates" if len(variants) == 1 else "conflicting")
        if c["definitionStatus"] == "conflicting":
            widths = {_chs_fields(b)["width"] for b in variants}
            c["conflictingFields"] = sorted(
                k for k in _chs_fields(lst[0][1])
                if len({json.dumps(_chs_fields(b)[k]) for b in variants}) > 1)
            if len(widths) != 1:
                c["width"] = None          # cannot be framed
        chans.append(c)
    grp = collections.OrderedDict()
    for off, body in _containers(data, "GRP"):
        if len(body) < 4:
            odd.append({"offset": off, "payloadBytes": len(body), "tag": "GRP"})
            continue
        g, cnt = struct.unpack_from("<HH", body, 0)
        if 4 + 2 * cnt > len(body):
            odd.append({"offset": off, "payloadBytes": len(body), "tag": "GRP"})
            continue
        grp.setdefault(g, []).append((off, tuple(struct.unpack_from(f"<{cnt}H", body, 4))))
    groups, gstat = {}, {}
    for g, lst in grp.items():
        variants = {m for _, m in lst}
        st = ("single" if len(lst) == 1 else
              "identical duplicates" if len(variants) == 1 else "conflicting")
        gstat[g] = {"status": st, "offsets": [o for o, _ in lst]}
        if st != "conflicting":
            groups[g] = list(lst[0][1])
    rep = {
        "rule": "definitions read only from containers with a matching closer and "
                "a verified payload checksum",
        "channelDefinitionContainers": sum(len(l) for l in chs.values()),
        "channels": len(chans),
        "channelStatus": dict(collections.Counter(c["definitionStatus"] for c in chans)),
        "duplicateOrConflicting": [
            {"index": c["index"], "status": c["definitionStatus"],
             "offsets": c["definitionOffsets"],
             **({"conflictingFields": c["conflictingFields"]} if "conflictingFields" in c else {})}
            for c in chans if c["definitionStatus"] != "single"],
        "groupDefinitionContainers": sum(len(l) for l in grp.values()),
        "groupStatus": dict(collections.Counter(v["status"] for v in gstat.values())),
        "groupsNotUsed (conflicting)": [g for g, v in gstat.items() if v["status"] == "conflicting"],
        "unexpectedPayloads": odd,
    }
    return chans, groups, rep


# Supported decoding, by (record kind, dtype, width) -- E3.4-A-F03. Each entry
# is backed by exact DLL agreement on at least one channel of the verified
# recordings (REPORT.md §44.6, §45). Any other combination is framed and
# accounted for but NOT decoded; nothing is guessed from width alone.
DECODE_SUPPORT = {
    ("(G", 6, 4): "float32", ("(S", 6, 4): "float32", ("(c", 6, 4): "float32",
    ("(G", 15, 8): "state", ("(S", 15, 8): "state", ("(c", 15, 8): "state",
    ("(S", 20, 2): "binary16", ("(M", 20, 2): "binary16", ("(c", 20, 2): "binary16",
    ("(S", 12, 4): "int32", ("(S", 24, 4): "int32",
    ("(c", 4, 2): "int16",
    ("(c", 5, 1): "uint8",
    # E3.4-C (REPORT.md §48): three record kinds for dtype/width combinations
    # whose rule was already established in other kinds, each now shown by the
    # independent vendor reference on every compared pair of every channel it
    # decodes in the frozen working corpus (C2 rule study, tool 0.5.0):
    #   (G 20/2) binary16 -- V07, V08, V10, V11: 43 of 47 channels exact on every
    #            pair; the other 4 exact on every finite pair, differing only
    #            where the stored half is -inf (0xFC00), which the vendor shows
    #            as 0 (a vendor substitution; the recorded value is published)
    #   (G 4/2)  int16    -- V07, V08, V10, V11: 12 of 13 exposed channels exact
    #            on every pair; the 13th stores the constant 0xCFFF (-12,289),
    #            which the vendor shows as 0 (cf. D-02)
    #   (M 6/4)  float32  -- V03, V11: 6 of 6 channels exact on every pair
    # Not adopted (evidence insufficient or contradicting): dtype 1 width 2 in
    # any kind, (G 11/2), (S 3/4), (S 0/4), (G 13/1), 26/12, 27/12.
    ("(G", 20, 2): "binary16", ("(G", 4, 2): "int16", ("(M", 6, 4): "float32",
}


_PACK = {"float32": "<f", "binary16": "<e", "int16": "<h", "int32": "<i"}


def _lossless(rule, value, raw, label=None):
    """E3.4-B: True only if the value as it will be PUBLISHED re-encodes to
    exactly the stored bytes. Floats are checked after a repr() round trip
    (the time-series serialization), so e.g. a NaN whose payload would be
    lost is refused, not published. A state's label must be printable
    ASCII that re-encodes, NUL-padded, to the stored 6 label bytes."""
    if rule in ("float32", "binary16"):
        return struct.pack(_PACK[rule], float(repr(value))) == raw
    if rule in ("int16", "int32"):
        return struct.pack(_PACK[rule], value) == raw
    if rule == "uint8":
        return bytes([value]) == raw
    if rule == "state":
        if any(not 0x20 <= ord(ch) < 0x7F for ch in label):
            return False
        return (struct.pack("<H", value) + label.encode("ascii").ljust(6, b"\x00")) == raw
    return False


# --------------------------------------------------------------------------
# the walk

class Walk:
    """Sequential byte accounting plus record decoding over one file."""

    def __init__(self, data, chans, groups, repeat):
        self.data = data
        self.n = len(data)
        self.chans = {c["index"]: c for c in chans if c.get("width") is not None}
        self.groups = groups
        self.repeat = repeat
        self.spans = []            # (start, length, category, kind)
        self.kinds = collections.Counter()
        self.kind_bytes = collections.Counter()
        self.decoded = collections.Counter()
        self.not_decoded = collections.Counter()
        self.unknown = []
        self.checksum_ok = 0
        self.checksum_bad = 0
        self.closer_mismatch = 0
        self.samples = collections.defaultdict(list)   # key -> [(ts, value)]
        self.batches = collections.Counter()           # (M) records per channel
        self.gps = []
        self.laps = []
        self.meta = []
        self.state_labels = collections.defaultdict(dict)
        self.labels = collections.defaultdict(list)       # per-sample label, 8-byte values
        self.recids = collections.defaultdict(list)       # per-sample source-record byte offset
        self.undecoded_ch = collections.Counter()         # framed records with no rule
        self.undecoded_kinds = collections.defaultdict(collections.Counter)
        self.setids = collections.defaultdict(list)       # compact-set serial per sample
        self._c_open = {}                                 # cid -> offset of its open set
        self._in_c = False
        self._c_set, self._c_set_n = {}, 0
        self._c_tsd = {}                                  # E3.4-B: cid -> open set's timestamp
        self._rec = 0
        self._recpos = None
        self._c_ord = {}
        self._kind = None
        self.ch_kinds = collections.defaultdict(collections.Counter)  # cid -> record kind -> samples
        self.ordinals = collections.defaultdict(list)     # per-sample ordinal within its record/set
        self.lossy = collections.Counter()                # E3.4-B: values refused as lossy
        self.gps_pos = []                                 # E3.4-B: byte offset of each GPS fix
        self.lap_pos = []                                 # E3.4-B: byte offset of each LAP record
        # E3.4-B-F03: compact-set integrity
        self._c_valid = {}                                # cid -> open set decoded so far
        self._c_state = {}                                # cid -> (ts, first half) of a pending 8-byte state
        self.c_integrity = collections.Counter()          # structural rejections by reason

    def _undec(self, cid, kind=None):
        """A framed record of this channel that was not decoded."""
        self.undecoded_ch[cid] += 1
        self.undecoded_kinds[cid][kind or self._kind] += 1

    def _add(self, cid, pair, ordinal=0):
        """One decoded sample. Its source-record identity (byte offset of the
        record, or of the set-opening record for a compact set) and its
        ordinal within that record or set are kept beside it (F06)."""
        self.samples[("ch", cid)].append(pair)
        self.ch_kinds[cid][self._kind] += 1
        self.ordinals[cid].append(ordinal)
        self.recids[cid].append(self._c_open.get(cid, self._recpos) if self._in_c
                                else self._recpos)
        self.setids[cid].append(self._c_set.get(cid) if self._in_c else None)

    # -- accounting
    def _span(self, start, length, cat, kind):
        self.spans.append((start, length, cat, kind))
        if cat in ("container", "record"):
            self.kinds[kind] += 1
            self.kind_bytes[kind] += length

    def _unknown(self, start, end):
        if end > start:
            self.spans.append((start, end - start, "unknown", None))
            self.unknown.append((start, end - start))

    # -- decoding of one member value by declared width/dtype
    def _value(self, cid, raw):
        """Decode one stored value under DECODE_SUPPORT, or say why not."""
        c = self.chans.get(cid)
        if c is None:
            return None, "no channel definition"
        if c["definitionStatus"] == "conflicting":
            return None, "conflicting channel definitions"
        rule = DECODE_SUPPORT.get((self._kind, c["dtype"], len(raw)))
        if rule is None:
            return None, f"unsupported combination {self._kind} dtype {c['dtype']} width {len(raw)}"
        label = None
        if rule == "binary16":
            v = struct.unpack("<e", raw)[0]
        elif rule == "int16":
            v = struct.unpack("<h", raw)[0]
        elif rule == "float32":
            v = struct.unpack("<f", raw)[0]
        elif rule == "int32":
            v = struct.unpack("<i", raw)[0]
        elif rule == "uint8":
            v = raw[0]
        else:                                                 # "state"
            v = struct.unpack_from("<H", raw, 0)[0]
            label = raw[2:].split(b"\x00")[0].decode("ascii", "replace")
        # E3.4-B: never publish a value that does not re-encode to the
        # stored bytes (lossy conversion refused, record left undecoded)
        if not _lossless(rule, v, raw, label):
            self.lossy[cid] += 1
            return None, f"not losslessly representable under rule {rule}"
        if label is not None:
            self.state_labels[cid][v] = label
            self.labels[cid].append(label)
        return v, None

    def run(self):
        d, n = self.data, self.n
        rep = self.repeat
        pos = 0
        ustart = None
        self.rep_start = None
        while pos < n:
            if rep and self.rep_start is None and rep[0] + REPEAT_PERIOD <= pos < rep[1]:
                # the first walk position inside the byte-periodic run: from
                # here to the run's end every byte repeats the byte one period
                # earlier, so the run is set aside here (decided by
                # repeat_decision), never walked byte by byte.
                self.rep_after = ("unknown" if ustart is not None else
                                  self.spans[-1][2] if self.spans else None)
                if ustart is not None:
                    self._unknown(ustart, pos)
                    ustart = None
                self.rep_start = pos
                self._span(pos, rep[1] - pos, "repeated-copy", "repeat")
                pos = rep[1]
                continue
            got = self._try(pos)
            if got:
                if ustart is not None:
                    self._unknown(ustart, pos)
                    ustart = None
                pos = got
            else:
                if ustart is None:
                    ustart = pos
                pos += 1
        if ustart is not None:
            self._unknown(ustart, n)
        # E3.4-B-F03: an 8-byte state still waiting for its second half at the
        # end of the walk is incomplete: its opening record is not decoded.
        for cid in sorted(self._c_state):
            self._c_reject(cid, "incompleteStateAtEnd", kind="(c")
        self._c_state = {}

    def _try(self, pos):
        d, n = self.data, self.n
        c0 = d[pos]
        if c0 == 0x3C:                                   # '<'
            if d[pos + 1:pos + 2] == b"h" and pos + 12 <= n and d[pos + 11] == 0x3E:
                tag = d[pos + 2:pos + 6]
                size = struct.unpack_from("<I", d, pos + 6)[0]
                end = pos + 12 + size
                if tag == b"CNF\x00":
                    # the header container: its children are walked in place;
                    # its closer is matched separately below
                    if end + 8 <= n and d[end:end + 5] == b"<CNF\x00" and d[end + 7] == 0x3E:
                        self._cnf = (pos + 12, end)
                        self._span(pos, 12, "container", "<hCNF open")
                        self.decoded["<hCNF open"] += 1
                        return pos + 12
                    return None
                if end + 8 <= n and d[end] == 0x3C and d[end + 1:end + 5] == tag \
                        and d[end + 7] == 0x3E:
                    ck = struct.unpack_from("<H", d, end + 5)[0]
                    if sum(d[pos + 12:end]) & 0xFFFF == ck:
                        self.checksum_ok += 1
                    else:
                        self.checksum_bad += 1
                        return None
                    name = "<h" + tag.decode("latin1").rstrip("\x00 ")
                    self._span(pos, end + 8 - pos, "container", name)
                    self._container(name[2:], d[pos + 12:end], pos)
                    return end + 8
            if d[pos:pos + 5] == b"<CNF\x00" and pos + 8 <= n and d[pos + 7] == 0x3E:
                cnf = getattr(self, "_cnf", None)
                if cnf and cnf[1] == pos:
                    ck = struct.unpack_from("<H", d, pos + 5)[0]
                    if sum(d[cnf[0]:cnf[1]]) & 0xFFFF == ck:
                        self.checksum_ok += 1
                    else:
                        self.checksum_bad += 1
                    self._span(pos, 8, "container", "<CNF close")
                    self.decoded["<CNF close"] += 1
                    return pos + 8
            return None
        if c0 != 0x28 or pos + 2 > n:                   # '('
            return None
        self._rec += 1
        self._recpos = pos
        k = d[pos + 1]
        self._kind = "(" + chr(k)
        if k == 0x53:                                    # (S
            if pos + 8 > n:
                return None
            cid = struct.unpack_from("<H", d, pos + 6)[0]
            c = self.chans.get(cid)
            if c is None:
                return None
            end = pos + 8 + c["width"]
            if end >= n or d[end] != 0x29:
                return None
            ts = struct.unpack_from("<I", d, pos + 2)[0]
            v, why = self._value(cid, d[pos + 8:end])
            self._span(pos, end + 1 - pos, "record", "(S")
            if why:
                self.not_decoded["(S"] += 1
                self._undec(cid)
            else:
                self.decoded["(S"] += 1
                self._add(cid, (ts, v))
            return end + 1
        if k == 0x47:                                    # (G
            if pos + 8 > n:
                return None
            g = struct.unpack_from("<H", d, pos + 6)[0]
            members = self.groups.get(g)
            if not members or any(m not in self.chans for m in members):
                return None
            widths = [self.chans[m]["width"] for m in members]
            end = pos + 8 + sum(widths)
            if end >= n or d[end] != 0x29:
                return None
            ts = struct.unpack_from("<I", d, pos + 2)[0]
            o = pos + 8
            bad = False
            for m, w in zip(members, widths):
                v, why = self._value(m, d[o:o + w])
                if why:
                    bad = True
                    self._undec(m)
                else:
                    self._add(m, (ts, v))
                o += w
            self._span(pos, end + 1 - pos, "record", "(G")
            (self.not_decoded if bad else self.decoded)["(G"] += 1
            return end + 1
        if k == 0x4D:                                    # (M
            if pos + 10 > n:
                return None
            cid, cnt = struct.unpack_from("<HH", d, pos + 6)
            c = self.chans.get(cid)
            if c is None or cnt == 0:
                return None
            end = pos + 10 + cnt * c["width"]
            if end >= n or d[end] != 0x29:
                return None
            ts = struct.unpack_from("<I", d, pos + 2)[0]
            o = pos + 10
            bad = False
            vals = []
            for _ in range(cnt):
                v, why = self._value(cid, d[o:o + c["width"]])
                bad |= bool(why)
                vals.append(v)
                o += c["width"]
            self._span(pos, end + 1 - pos, "record", "(M")
            if bad:
                self.not_decoded["(M"] += 1
                self._undec(cid)
            else:
                self.decoded["(M"] += 1
                self.batches[cid] += 1
                # one native timestamp for the whole batch; no per-sample time
                # is invented -- each value keeps the batch timestamp and its
                # position within the batch.
                for j, v in enumerate(vals):
                    self._add(cid, (ts, v), j)
            return end + 1
        if k == 0x63:                                    # (c
            if pos + 7 > n or d[pos + 5] != 0x84:
                return None
            ln = d[pos + 6]
            end = pos + 7 + ln
            if end >= n or d[end] != 0x29:
                return None
            self._span(pos, end + 1 - pos, "record", "(c")
            self._compact(pos, d[pos + 2], struct.unpack_from("<H", d, pos + 3)[0],
                          d[pos + 7:end])
            return end + 1
        return None

    C_OPEN, C_CONTINUE = 0, 1     # the only established compact-record flags

    def _compact(self, pos, flag, ref, body):
        """Compact record (framing restated from Garage's documented rule):
        flag 0 opens a set with a u32 timestamp, flag 1 continues it; the
        channel index is ref bits 3-11. Values are kept in stored order, each
        with its set identity (offset of the opening record) and ordinal.

        E3.4-B (finding B-01): the set timestamp is kept PER CHANNEL, like the
        set identity and ordinal. Before, one timestamp was shared by all
        channels, so a continuation record that followed another channel's
        set opening took that channel's timestamp.

        E3.4-B-F03: only flags 0 and 1 are accepted. A record with any other
        flag, or an opening too short to hold its timestamp, is not decoded
        and CLOSES the channel's set, so no later continuation reuses stale
        state. A continuation is decoded only if its channel has an open set
        whose every record so far decoded; an orphaned continuation, or one
        that follows an undecoded record of its set, is not decoded. An
        8-byte state is decoded only when both halves are present; a state
        interrupted by a new opening, by a malformed continuation or by the
        end of the walk is not decoded, and neither half counts as decoded.
        Every rejection is counted by reason in c_integrity."""
        cid = (ref & 0xFFF) >> 3
        self._in_c = True
        try:
            if flag == self.C_OPEN:
                if len(body) < 4:
                    self._c_close(cid, "malformedOpening")
                    self._c_reject(cid, "malformedOpening")
                    return
                self._c_close(cid, None)          # a pending half-state is interrupted
                self._c_tsd[cid] = struct.unpack_from("<I", body, 0)[0]
                self._c_set_n += 1
                self._c_set[cid] = self._c_set_n
                self._c_open[cid] = pos
                self._c_ord[cid] = 0
                self._c_valid[cid] = True
                self._compact_body(flag, cid, body[4:])
            elif flag == self.C_CONTINUE:
                if cid not in self._c_tsd:
                    self._c_reject(cid, "orphanedContinuation")
                elif not self._c_valid.get(cid):
                    self._c_reject(cid, "continuationOfUndecodedSet")
                else:
                    self._compact_body(flag, cid, body)
            else:
                self._c_close(cid, "unestablishedFlag")
                self._c_reject(cid, "unestablishedFlag")
        finally:
            self._in_c = False

    def _c_reject(self, cid, reason, kind=None):
        self.c_integrity[reason] += 1
        self.not_decoded["(c"] += 1
        self._undec(cid, kind)

    def _c_close(self, cid, reason):
        """Forget the channel's open set; a pending half-state is incomplete."""
        if cid in self._c_state:
            self._c_state.pop(cid)
            self._c_reject(cid, "interruptedState", kind="(c")
        for d in (self._c_tsd, self._c_open, self._c_ord, self._c_set, self._c_valid):
            d.pop(cid, None)

    def _compact_body(self, flag, cid, body):
        ts = self._c_tsd[cid]
        c = self.chans.get(cid)
        if c is None:
            self._c_valid[cid] = False
            self._c_reject(cid, "noChannelDefinition")
            return
        w = c["width"]
        if w == 8:
            # an 8-byte state spans an opening and a continuing record
            if flag == self.C_OPEN:
                if len(body) != 4:
                    self._c_valid[cid] = False
                    self._c_reject(cid, "stateOpeningNotHalfState")
                else:
                    self._c_state[cid] = (ts, body)    # counted when resolved
            elif cid not in self._c_state:
                self._c_valid[cid] = False
                self._c_reject(cid, "stateContinuationWithoutOpening")
            elif len(body) != 4:
                self._c_valid[cid] = False
                self._c_close(cid, None)                     # opening -> interruptedState
                self._c_reject(cid, "stateContinuationNotHalfState")
            else:
                t0, first = self._c_state.pop(cid)
                v, why = self._value(cid, first + body)
                if why:
                    self._c_valid[cid] = False
                    self._c_reject(cid, "stateNotDecodable")   # the opening half
                    self._c_reject(cid, "stateNotDecodable")   # the continuation
                else:
                    self._add(cid, (t0, v), 0)
                    self.decoded["(c"] += 2                    # both halves
            return
        if not body or len(body) % w or (w == 4 and (flag != 0 or len(body) != 4)):
            self._c_valid[cid] = False
            self._c_reject(cid, "bodyNotWholeValues")
            return
        vals = []
        for j in range(0, len(body), w):
            v, why = self._value(cid, body[j:j + w])
            if why:
                self._c_valid[cid] = False
                self._c_reject(cid, "valueNotDecodable")
                return
            vals.append(v)
        for v in vals:
            self._add(cid, (ts, v), self._c_ord.get(cid, 0))
            self._c_ord[cid] = self._c_ord.get(cid, 0) + 1
        self.decoded["(c"] += 1

    def _container(self, tag, payload, pos):
        if tag == "GPS" and len(payload) == 56:
            f = struct.unpack("<14i", payload)
            self.gps.append(f)
            self.gps_pos.append(pos)
            self.decoded["<hGPS"] += 1
        elif tag == "LAP" and len(payload) == 20:
            self.laps.append(struct.unpack("<HHIIII", payload))
            self.lap_pos.append(pos)
            self.decoded["<hLAP"] += 1
        elif tag in ("CHS", "GRP"):
            self.decoded["<h" + tag] += 1
        elif tag in TEXT_TAGS or tag in REDACT_TAGS:
            txt = payload.split(b"\x00")[0].decode("ascii", "replace").strip()
            self.meta.append((pos, tag, txt))
            self.decoded["<h" + tag] += 1
        else:
            self.not_decoded["<h" + tag] += 1

    # -- results
    def accounting(self):
        spans = sorted(self.spans)
        cursor = 0
        overlaps = gaps = 0
        for s, l, _c, _k in spans:
            if s < cursor:
                overlaps += 1
            elif s > cursor:
                gaps += s - cursor
            cursor = max(cursor, s + l)
        cats = collections.Counter()
        for _s, l, c, _k in spans:
            cats[c] += l
        total = sum(cats.values())
        rep = None
        if self.repeat and self.rep_start is not None:
            s, m = self.rep_start, self.repeat[1]
            rep = {"excludedStart": s, "period": REPEAT_PERIOD, "excludedEnd": m,
                   "excludedBytes": m - s, "fullCopies": (m - s) // REPEAT_PERIOD,
                   "partialCopyBytes": (m - s) % REPEAT_PERIOD,
                   "verification": "every byte in [excludedStart, excludedEnd) equals "
                                   "the byte one period earlier"}
        return {
            "fileBytes": self.n,
            "bytesByCategory": dict(cats),
            "sumOfSpans": total,
            "unaccountedBytes": self.n - total - 0 if not overlaps else None,
            "overlappingSpans": overlaps,
            "gapBytesBetweenSpans": gaps,
            "complete": overlaps == 0 and gaps == 0 and total == self.n,
            "recognisedByKind": {k: {"count": self.kinds[k], "bytes": self.kind_bytes[k]}
                                 for k in sorted(self.kinds)},
            "decodedByKind": dict(sorted(self.decoded.items())),
            "recognisedNotDecodedByKind": dict(sorted(self.not_decoded.items())),
            "containerChecksums": {"verified": self.checksum_ok, "failed": self.checksum_bad,
                                   "rule": "closer u16 == 16-bit sum of payload bytes"},
            "unknownSpans": {"count": len(self.unknown),
                             "bytes": sum(l for _, l in self.unknown),
                             "first20": [[s, l] for s, l in self.unknown[:20]]},
            "repeatedTail": rep,
            "compactSetIntegrity": dict(sorted(self.c_integrity.items())),
        }


MIN_FULL_COPIES = 2


def _triples(w):
    return {(k[1], t, _num(v)) for k, l in w.samples.items() for t, v in l}


def repeat_decision(data, rep, chans, groups, main_walk):
    """Source-bound exclusion rule for a byte-identical periodic run
    (E3.4-A-F04). The run is excluded from samples only if ALL hold:
      1. at least MIN_FULL_COPIES full copies of the period;
      2. everything after the run, to the end of the file, is structurally
         valid containers (the closing metadata trailer) -- no sample record;
      3. the walk without the run ends exactly where the run begins (the run
         starts on a record boundary of the preceding data);
      4. every sample decoded from a two-period window of the run duplicates
         a (channel, timestamp, value) sample already decoded before the run,
         i.e. the run adds no new sample and no new time.
    Otherwise the run is walked as ordinary records. Repetition alone never
    excludes data. Returns (excluded, report)."""
    s0, m = rep
    n = len(data)
    cs = main_walk.rep_start
    if cs is None:                     # the walk never entered the run
        return False, {"decision": "NOT excluded: walked as ordinary records",
                       "reason": "no walk position inside the run"}
    full = (m - cs) // REPEAT_PERIOD
    tw = Walk(data[m:], chans, groups, None)
    tw.run()
    trailer_ok = all(c == "container" for _, _, c, _ in tw.spans) and \
        tw.accounting()["complete"]
    boundary = main_walk.rep_after in ("record", "container")
    win = Walk(data[cs:cs + 2 * REPEAT_PERIOD], chans, groups, None)
    win.run()
    before = _triples(main_walk)
    wt = _triples(win)
    new = len(wt - before)
    per_copy = collections.Counter()
    for cid, offs in win.recids.items():
        per_copy[cid] = sum(1 for o in offs if o < REPEAT_PERIOD)
    crit = {"fullCopies": full, "minFullCopies": MIN_FULL_COPIES,
            "fullCopiesOk": full >= MIN_FULL_COPIES,
            "trailerBytes": n - m, "trailerContainersOnly": trailer_ok,
            "excludedStart": cs,
            "excludedStartFollowsRecordOrContainer": boundary,
            "windowSamples": sum(len(l) for l in win.samples.values()),
            "windowSamplesNotAlreadyRecorded": new,
            "noNewSamples": new == 0 and bool(wt)}
    ok = crit["fullCopiesOk"] and trailer_ok and boundary and crit["noNewSamples"]
    crit["decision"] = ("excluded from samples (all criteria hold)" if ok else
                        "NOT excluded: walked as ordinary records")
    crit["samplesPerCopyByChannel"] = {str(k): v for k, v in sorted(per_copy.items()) if v}
    return ok, crit

def read(data, sha256=None):
    """One recording, fully read: definitions, the repeated-run decision
    under the E3.4-B source restriction, and the walk. Returns a dict:
    {"sha256", "chans", "groups", "definitions", "walk", "accounting",
     "repeat": {"located", "approved", "excluded", "report"} | None}.

    For an APPROVED source the run is excluded only if the located run's
    boundaries equal the established ones AND every repeat_decision()
    criterion holds; otherwise it is walked in full and
    report["approvedExclusionReproduced"] is False (a caller may refuse).
    For ANY OTHER source a detected run is never excluded: it is walked as
    ordinary records, and the criteria are evaluated only as a disclosed
    observation ("criteriaWouldHaveHeld")."""
    sha = sha256 or hashlib.sha256(data).hexdigest()
    chans, groups, defrep = definitions(data)
    rep = find_repeat_run(data)
    approved = APPROVED_REPEAT_EXCLUSIONS.get(sha)
    info = None
    if rep is None:
        w = Walk(data, chans, groups, None)
        w.run()
        if approved:
            # E3.4-B-F04: the approved source must reproduce its established
            # exclusion; with no periodic run detected at all it does not.
            info = {"located": None, "approved": True, "excluded": False,
                    "report": {"byteRunLocated": None, "sourceApprovedForExclusion": True,
                               "establishedBoundaries": approved["boundaries"],
                               "locatedBoundaries": None,
                               "establishedBoundariesReproduced": False,
                               "approvedExclusionReproduced": False,
                               "approvalEvidence": approved["evidence"],
                               "decision": "NOT excluded: approved source, but no periodic "
                                           "run was detected (established exclusion not "
                                           "reproduced)"}}
    else:
        probe = Walk(data, chans, groups, rep)
        probe.run()
        ok, crit = repeat_decision(data, rep, chans, groups, probe)
        located = {"periodicFrom": rep[0], "end": rep[1],
                   "excludedStart": probe.rep_start,
                   "fullCopies": crit.get("fullCopies"),
                   "trailerBytes": crit.get("trailerBytes")}
        crit = {"byteRunLocated": {"periodicFrom": rep[0], "end": rep[1]}, **crit}
        if approved:
            reproduced = located == approved["boundaries"]
            excluded = ok and reproduced
            crit.update(sourceApprovedForExclusion=True,
                        establishedBoundaries=approved["boundaries"],
                        locatedBoundaries=located,
                        establishedBoundariesReproduced=reproduced,
                        approvedExclusionReproduced=excluded,
                        approvalEvidence=approved["evidence"])
        else:
            excluded = False
            crit.update(sourceApprovedForExclusion=False,
                        criteriaWouldHaveHeld=ok,
                        locatedBoundaries=located)
        if excluded:
            w = probe
            crit["decision"] = ("excluded from samples: approved source, established "
                                "boundaries reproduced, all criteria hold")
        else:
            w = Walk(data, chans, groups, None)
            w.run()
            crit["decision"] = ("NOT excluded: preserved and walked as ordinary records" +
                                ("" if approved else "; source not approved for exclusion "
                                 "(periodic run reported as an observation only)"))
        info = {"located": located, "approved": bool(approved), "excluded": excluded,
                "report": crit}
    acc = w.accounting()
    if info:
        acc["repeatedRun"] = info["report"]
    return {"sha256": sha, "chans": chans, "groups": groups, "definitions": defrep,
            "walk": w, "accounting": acc, "repeat": info}
