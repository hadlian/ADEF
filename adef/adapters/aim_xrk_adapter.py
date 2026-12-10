"""aim-xrk-shim: an AiM .xrk recording as a published, verified time-series
dataset (E3.4-B; accepted design REPORT.md §44.11, §45.7, binding
decisions of the E3.4-A independent review and the E3.4-B authorization).

Reads with the shared, E3.4-A-validated byte reader (aim_xrk_reader.py);
no Garage, no vendor DLL, no RaceStudio, no third-party dependency.

  structure        every byte of the file is assigned to exactly one span
                   (container, record, excluded repeated copy, or unknown);
                   overlapping or missing spans REFUSE the source. Container
                   checksums are verified; a failing container is not
                   trusted and its bytes stay unknown.
  repeated run     excluded ONLY for the approved source sha256 in
                   aim_xrk_reader.APPROVED_REPEAT_EXCLUSIONS, and only when
                   the established boundaries and every structural criterion
                   are reproduced; for that source a failure to reproduce
                   REFUSES (fail closed). For every other source a periodic
                   run is preserved, walked as records and disclosed.
  native samples   one value channel per decoded source channel: the stored
                   value in stored order at its native integer-ms record
                   timestamp on the logger clock (duplicates and irregular
                   steps kept as found). Batch ((M) and compact-set ((c)
                   values keep the record timestamp; NO in-record time is
                   synthesized.
  companions       row-aligned, recorded companion channels (core metadata
                   rowAlignedWith, verified by verify_dataset()):
                     <ch>#record   source-record byte offset (for a compact
                                   set: the offset of its set-opening record)
                     <ch>#ordinal  in-record ordinal (channels with (M/(c
                                   records only; it is 0 for every other kind)
                     <ch>#label    ASCII label of an 8-byte state
  values           decoded only under DECODE_SUPPORT (record kind, dtype,
                   width); a value that does not re-encode to its stored
                   bytes is refused (left undecoded), never published lossy.
                   Disputed values (e.g. int32 -12,290) are published as
                   recorded; no sentinel substitution.
  vendor views     not published: the vendor's label-as-number reading,
                   compact-set rotation, synthesized in-record times,
                   resampled GPS and its session-end lap.
  GPS              each recorded fix field as raw int32 at the fix's native
                   timestamp, full precision (GOVERNANCE A.9: local only).
  laps             recorded LAP records only.
  coverage         bytes, containers, records (framed-but-undecoded records
                   are `unknown`, never dropped), sourceChannels, channels,
                   sourceSamples, companionSamples, samples.
  provenance       per channel: record kinds, dtype/width, decoding rule,
                   definition status, declared period, clock identity; for
                   the two verified sources only (sha256-bound,
                   aim_xrk_validated_sources.json) the five accepted verdicts.
  units            (E3.4-B-F01) `unit` is the unit of the PUBLISHED number:
                   set only where the verified recording's vendor comparison
                   establishes it (identity on every compared pair, or an
                   exact x0.001 scaling that names the milli-unit), else
                   unknown. The vendor display unit, the demonstrated
                   conversion and the confidence are separate fields.
  publication      stage_generation -> write_channel_samples ->
                   write_manifest -> envelope -> finalize_generation:
                   verify_dataset() is mandatory, row alignment included,
                   and a failed generation never replaces a published one.

Privacy: no source filename or path anywhere; session text that can name a
person is reported by tag and length only; channel names pass ADEF's
email-/VIN-shaped redaction.

NOT registered in adef.core.registry (same reason as maxxecu-log-shim,
REPORT.md §39.4): call build_dataset() directly.
"""
from __future__ import annotations

import collections
import hashlib
import json
import pathlib

from adef.adapters import aim_xrk_reader as reader
from adef.adapters.haltech_definition_adapter import _sanitize_pii
from adef.core import timeseries as ts
from adef.core.envelope import CanonicalItem, build_envelope, canonical_bytes, sha256_hex

ADAPTER_ID = "aim-xrk-shim"
ADAPTER_VERSION = "0.5.0"   # E3.4-C F02: source-bound validity companions
CLOCK_DOMAIN = "logger-ms"
SAMPLE_KINDS = ("(S", "(G", "(M", "(c")

_PROV_PATH = pathlib.Path(__file__).with_name("aim_xrk_validated_sources.json")

# GPS fix payload: 14 x int32. Field 0 is the fix's logger timestamp (ms, read
# as u32) and is the timestamp of every published GPS field; fields 1-13 are
# published raw. Meanings only where the vendor reference established them on
# the verified recordings (REPORT.md §44.6); every other field is preserved
# but not interpreted.
GPS_FIELDS = {
    1: "ITOW (identical to the vendor reference)",
    2: "not interpreted",
    3: "low 16 bits: GPS week (identical to the vendor reference); high 16 bits "
       "not interpreted",
    4: "ECEF position X, stored cm (vendor reference = raw x 0.01 m, demonstrated)",
    5: "ECEF position Y, stored cm (vendor reference = raw x 0.01 m, demonstrated)",
    6: "ECEF position Z, stored cm (vendor reference = raw x 0.01 m, demonstrated)",
    7: "not interpreted",
    8: "ECEF velocity X, stored cm/s (vendor reference = raw x 0.01 m/s, demonstrated)",
    9: "ECEF velocity Y, stored cm/s (vendor reference = raw x 0.01 m/s, demonstrated)",
    10: "ECEF velocity Z, stored cm/s (vendor reference = raw x 0.01 m/s, demonstrated)",
    11: "not interpreted",
    12: "byte 3 (file byte 51 of the fix): satellites in use (identical to the "
        "vendor reference); other bytes not interpreted",
    13: "not interpreted",
}
# LAP payload <HHIIII: field0, lap number, duration ms, field8, field12, end ms.
LAP_FIELDS = (("field0", 0, "not interpreted"),
              ("durationMs", 2, "lap duration in ms (exact against the vendor "
                                "reference on the verified recordings)"),
              ("field8", 3, "not interpreted"),
              ("field12", 4, "not interpreted"))


# E3.4-B-F01: units. The canonical channel unit is the unit of the PUBLISHED
# (stored) number, never a vendor display unit applied to a differently scaled
# value. It is set only where the verified recording's vendor comparison
# establishes it, and otherwise left unknown (None); the vendor display unit,
# the demonstrated conversion and the confidence are kept apart in metadata.
_NOT_A_UNIT = ("", "#")
# exact decimal scalings whose stored unit follows from the display unit by an
# SI prefix (stored x 0.001 = display  ->  stored is milli-display)
_MILLI_CONVERSIONS = ("*0.001", "*0.001->f32", "*0.001 in float32",
                      "*0.001 in float32->f32")
_MILLI_UNITS = ("V", "A", "W", "s", "m", "g")


def _all_exact(cmp_) -> bool:
    return bool(cmp_) and bool(cmp_.get("compared")) and cmp_.get("exact") == cmp_["compared"]


def _how(c: dict) -> str:
    """The comparison method and coverage behind one comparison (E3.4-C r2
    F08): how the pairs were formed, never described as more than it is."""
    if c.get("method", "").startswith("vendor compact-set rotation"):
        how = ("under the vendor's compact-set rotation (values re-paired by the vendor's "
               "rule; not native timestamp identity)")
    elif c.get("correspondence", "").startswith("record-order"):
        how = "in record order (the vendor synthesises in-record times)"
    elif c.get("correspondence", "").startswith("native timestamp"):
        how = "at native timestamps"
        if (c.get("vendorClockAlignment") or "").startswith("lap 2..n"):
            how += " (vendor clock aligned by lap 2..n consensus)"
    else:
        how = f"by {c.get('correspondence') or 'an unrecorded comparison method'}"
    cov = []
    if c.get("rawUnmatched"):
        cov.append(f"{c['rawUnmatched']} recorded samples unmatched")
    if c.get("dllUnmatched"):
        cov.append(f"{c['dllUnmatched']} vendor samples unmatched")
    if c.get("nonFinitePairs"):
        cov.append(f"{c['nonFinitePairs']} non-finite pairs excluded")
    return how + (f" ({'; '.join(cov)})" if cov else "")


def _units(p) -> dict:
    """Stored unit, vendor display unit, conversion and confidence for one
    value channel, from its verified-recording provenance `p` (or None).
    E3.4-C r2 (F07): a stored unit follows only from exact agreement that
    DISCRIMINATES one scale (>= 2 distinct finite values, one nonzero, no
    other scale also exact); constant or vacuous agreement leaves it unknown.
    F08: the basis names the comparison method the claim rests on."""
    if p is None:
        return {"unit": None, "storedUnit": None, "vendorDisplayUnit": None,
                "vendorConversion": None, "unitConfidence": "unknown",
                "unitBasis": "the file stores no unit, and this source is not a verified "
                             "recording"}
    vu = p.get("vendorDisplayUnit")
    out = {"vendorDisplayUnit": vu, "vendorConversion": None}
    rec, rot = p.get("recordedValueComparison"), p.get("compactSetRotationComparison")
    # values agree exactly with the vendor, either at their recorded pairing
    # or under the vendor's compact-set rotation (a re-pairing; values unchanged)
    exact = next((c for c in (rec, rot) if _all_exact(c)), None)
    disc = bool(exact and exact.get("discriminatesConversion"))
    if disc:
        out["vendorConversion"] = ("display = stored" if exact["conversion"] == "identity"
                                   else f"display = stored {exact['conversion']}")
    vu_s = (vu or "").strip()
    if vu is None or vu_s in _NOT_A_UNIT:
        stored, basis = None, (f"vendor display unit {vu!r} is not a unit" if vu is not None
                               else "no vendor display unit; the file stores none")
    elif not rec and not rot:
        stored, basis = None, ("no recorded value of this channel was compared with the "
                               "vendor reference: the stored unit is not established")
    elif exact is None:
        c = rec or {}
        stored, basis = None, (f"recorded values equal the vendor display values on "
                               f"{c.get('exact', 0)} of {c.get('compared', 0)} compared "
                               f"pairs (best conversion {c.get('conversion')!r}): the "
                               f"stored unit is not established")
    elif not disc:
        stored, basis = None, (f"every compared value agrees {_how(exact)}, but the values "
                               f"({exact.get('valueEvidence')!r}, "
                               f"{exact.get('finiteRecordedDistinct')} distinct) agree under "
                               f"scales {exact.get('scalesAlsoExact')}: they do not "
                               f"distinguish one conversion, so the stored unit is not "
                               f"established")
    elif exact["conversion"] == "identity":
        stored, basis = vu_s, (f"every compared recorded value equals the vendor display "
                               f"value (identity) {_how(exact)}, discriminating one scale "
                               f"({exact.get('finiteRecordedDistinct')} distinct finite "
                               f"values) on this verified recording")
    elif exact["conversion"] in _MILLI_CONVERSIONS and vu_s in _MILLI_UNITS:
        stored, basis = "m" + vu_s, (f"derived: every compared vendor display value in "
                                     f"{vu_s} equals the recorded value "
                                     f"{exact['conversion']} {_how(exact)}, discriminating "
                                     f"one scale, so the stored number is in m{vu_s}")
    else:
        stored, basis = None, (f"every compared vendor display value equals the recorded "
                               f"value {exact['conversion']} {_how(exact)}, but no stored "
                               f"unit follows from {vu_s!r} by that conversion")
    out.update(unit=stored, storedUnit=stored,
               unitConfidence=("probable (vendor reference on this verified recording; "
                               "not independently verified)") if stored else "unknown",
               unitBasis=basis)
    return out


class SourceRefused(Exception):
    """The source is not published. Messages carry counts and offsets only."""


def detect(path) -> bool:
    p = pathlib.Path(path)
    if p.suffix.lower() != ".xrk":
        return False
    with open(p, "rb") as f:
        return f.read(2) == b"<h"


def _provenance_table() -> dict:
    return json.loads(_PROV_PATH.read_text(encoding="utf-8"))["sources"]


def _file_for(cid: str) -> str:
    return "channels/" + cid.replace("/", ".").replace("#", ".") + ".tsv"


def _rule_of(c: dict, kinds) -> str | None:
    rules = {reader.DECODE_SUPPORT.get((k, c["dtype"], c["width"])) for k in kinds}
    rules.discard(None)
    if len(rules) > 1:
        raise SourceRefused(f"channel {c['index']}: more than one decoding rule "
                            f"({len(rules)})")
    if rules:
        return rules.pop()
    any_rule = {r for (k, dt, wd), r in reader.DECODE_SUPPORT.items()
                if (dt, wd) == (c["dtype"], c["width"])}
    return any_rule.pop() if len(any_rule) == 1 else None


def extract(path) -> dict:
    """Everything except writing: read, checked and assembled in memory.
    Raises SourceRefused for an unusable source."""
    data = pathlib.Path(path).read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    r = reader.read(data, sha)
    acc, w, chans = r["accounting"], r["walk"], r["chans"]
    if not chans:
        raise SourceRefused("no structurally valid channel definition")
    if not acc["complete"]:
        raise SourceRefused(f"byte accounting incomplete: {acc['overlappingSpans']} "
                            f"overlapping span(s), {acc['gapBytesBetweenSpans']} gap bytes")
    rep = r["repeat"]
    if rep and rep["approved"] and not rep["excluded"]:
        raise SourceRefused("approved repeated-run exclusion not reproduced (established "
                            "boundaries or structural criteria differ); refused rather "
                            "than publishing known duplicated records")

    warnings: list[str] = []
    clock_id = ts.clock_identity(sha, CLOCK_DOMAIN)
    clock = {"clockIdentity": clock_id, "timestampUnit": "ms",
             "timestampBasis": "relative"}
    prov_all = _provenance_table().get(sha)
    member_of = {m: g for g, ms in r["groups"].items() for m in ms}

    channels = []        # (id, origin, valueType, samples, meta, unit)
    not_published = []   # source channels with framed records but no publishable value
    for c in chans:
        idx = c["index"]
        cid = str(idx)
        smp = w.samples.get(("ch", idx), [])
        kinds = dict(w.ch_kinds.get(idx, {}))
        undecoded = w.undecoded_ch.get(idx, 0)
        if c.get("width") is None or (not smp and undecoded):
            # E3.4-B-F02: everything known about the channel is kept
            not_published.append({
                "index": idx,
                "name": _sanitize_pii(f"channel {idx} name", c["name"], warnings),
                "dtype": c.get("dtype"), "width": c.get("width"),
                "widthNote": (None if c.get("width") is not None else
                              "unknown: conflicting definitions declare different widths"),
                "definitionStatus": c["definitionStatus"],
                "definitionOffsets": c["definitionOffsets"],
                "streamGroup": member_of.get(idx),
                "framedNotDecodedRecordsByKind": dict(sorted(
                    w.undecoded_kinds.get(idx, {}).items())),
                "framedNotDecodedRecords": undecoded,
                "decodedSamples": len(smp),
                "reason": ("conflicting definitions with different widths: records "
                           "cannot be framed") if c.get("width") is None else
                          "framed records, none decodable under DECODE_SUPPORT"})
            continue
        rule = _rule_of(c, kinds)
        recids, ords = w.recids.get(idx, []), w.ordinals.get(idx, [])
        labels = w.labels.get(idx, []) if rule == "state" else None
        if len(recids) != len(smp) or len(ords) != len(smp) or \
                (labels is not None and len(labels) != len(smp)):
            raise SourceRefused(f"channel {idx}: per-sample record identity, ordinal or "
                                f"label count differs from its sample count")
        vtype = "float" if rule in ("float32", "binary16") else "int"
        p = (prov_all or {}).get("channels", {}).get(cid) if prov_all else None
        if prov_all is not None and (p is None or p["name"] != c["name"]):
            raise SourceRefused(f"channel {idx}: validated-source provenance does not "
                                f"match the channel definition")
        u = _units(p)
        unit = u["unit"]
        name = _sanitize_pii(f"channel {idx} name", c["name"], warnings)
        has_ord = bool(set(kinds) & {"(M", "(c"})
        meta = {
            **clock, "derivation": "recorded", "channelOrigin": "source",
            "sourceIndex": idx, "name": name,
            "shortName": _sanitize_pii(f"channel {idx} short name", c["short"], warnings),
            "recordKinds": dict(sorted(kinds.items())),
            "dtype": c["dtype"], "width": c["width"],
            "decodingRule": rule,
            "decodingRuleBasis": "DECODE_SUPPORT (record kind, dtype, width), each backed "
                                 "by exact vendor-reference agreement (REPORT.md §44.6, §45.2)",
            "definitionStatus": c["definitionStatus"],
            "definitionOffsets": c["definitionOffsets"],
            "streamGroup": member_of.get(idx),
            "declaredPeriodField": c["periodField"],
            "declaredPeriodNote": "channel-definition field (microseconds); metadata only, "
                                  "never used to synthesize a timestamp",
            "declaredSamplesField": c["declaredSamples"],
            "declaredSamplesNote": "channel-definition field; not established as a sample "
                                   "denominator",
            "batchRecords": w.batches.get(idx, 0),
            "framedNotDecodedRecords": undecoded,
            "lossyValuesRefused": w.lossy.get(idx, 0),
            "timestampSource": "native record timestamp (u32 ms, logger clock)",
            "inRecordTime": ("not stored: every value carries its record's timestamp; its "
                             "position is the #ordinal companion; no in-record time is "
                             "synthesized") if has_ord else "one value per record",
            **u,
            "validation": ({"source": prov_all["recording"],
                            "evidence": prov_all.get("evidence", "REPORT.md §44-§46"),
                            "verdicts": p["verdicts"],
                            "conversionDemonstrated": p["conversionDemonstrated"],
                            "recordedValueComparison": p.get("recordedValueComparison"),
                            "compactSetRotationComparison":
                                p.get("compactSetRotationComparison")}
                           if p else {"source": None, "verdicts": None,
                                      "note": "source not among the E3.4 verified "
                                              "recordings; no independent validation"}),
        }
        companions = [f"{cid}#record"] + ([f"{cid}#ordinal"] if has_ord else []) + \
                     ([f"{cid}#label"] if rule == "state" else [])
        meta["companions"] = companions
        if rule == "state":
            meta["stateValueNote"] = ("u16 state as recorded; its ASCII label is the "
                                      "#label companion; the vendor's label-as-number "
                                      "reading is not published")
        channels.append((cid, "source", vtype, list(smp), meta, unit))
        tstamps = [t for t, _ in smp]

        def comp(suffix, vt, values, meaning):
            channels.append((f"{cid}#{suffix}", "companion", vt, list(zip(tstamps, values)),
                             {**clock, "derivation": "recorded", "channelOrigin": "companion",
                              "rowAlignedWith": cid, "companionOf": cid,
                              "meaning": meaning}, None))
        comp("record", "int", recids, "source-record byte offset (compact set: offset of "
                                      "its set-opening record)")
        if has_ord:
            comp("ordinal", "int", ords, "in-record (or in-set) ordinal, from 0, in stored "
                                         "order")
        if rule == "state":
            comp("label", "string", labels, "ASCII label stored with the 8-byte state")
        # E3.4-C F02: validity companion, only where this exact source's
        # provenance carries source-bound suspected codes for this channel
        codes = (p or {}).get("suspectedCodes") or []
        if codes:
            classes, rules = _validity_classes(idx, smp, recids, ords, codes, prov_all)
            vid = f"{cid}#validity"
            meta["validityChannel"] = vid
            meta["validityRules"] = rules
            channels.append((vid, "validity", "string", list(zip(tstamps, classes)),
                             {**clock, "derivation": "calculated",
                              "channelOrigin": "validity", "channelRole": ts.VALIDITY_ROLE,
                              "validityOf": cid, "rowAlignedWith": cid,
                              "meaning": "per-sample validity classification "
                                         "(unflagged / suspected / unassessed) from "
                                         "source-bound evidence; recorded values are "
                                         "unchanged in the parent; not a measurement"},
                             None))

    # ---- GPS fixes: raw fields at native fix timestamps
    gps_prov = (prov_all or {}).get("gpsFields", {})
    if w.gps:
        tsg = [f[0] & 0xFFFFFFFF for f in w.gps]
        base = "gps/f01"
        for k in range(1, 14):
            gid = f"gps/f{k:02d}"
            gp = gps_prov.get(str(k))
            gmeta = {**clock, "derivation": "recorded", "channelOrigin": "source",
                     "gpsField": k, "fieldBytes": [4 * k, 4 * k + 4],
                     "meaning": GPS_FIELDS[k], "storedType": "int32 (raw, full precision)",
                     "timestampSource": "fix field 0 (u32 ms, logger clock)",
                     "validation": ({"source": prov_all["recording"], **gp} if gp else None),
                     "privacy": "recorded GPS: kept locally at full precision; never in "
                                "shared evidence (GOVERNANCE A.9)"}
            if k > 1:
                gmeta["rowAlignedWith"] = base
            channels.append((gid, "source", "int",
                             [(t, f[k]) for t, f in zip(tsg, w.gps)], gmeta, None))
        channels.append(("gps#record", "companion", "int", list(zip(tsg, w.gps_pos)),
                         {**clock, "derivation": "recorded", "channelOrigin": "companion",
                          "rowAlignedWith": base, "companionOf": "gps",
                          "meaning": "byte offset of the GPS fix container"}, None))
        warnings.append(f"GPS: {len(w.gps)} recorded fix(es) preserved as raw int32 fields "
                        f"at full precision (local only, GOVERNANCE A.9); no geodetic "
                        f"conversion; the vendor's resampled GPS channels are not published")
    else:
        warnings.append("GPS: no GPS fix container in this recording")

    # ---- recorded LAP records
    if w.laps:
        tl = [x[5] for x in w.laps]
        channels.append(("lap/number", "source", "int", [(t, x[1]) for t, x in zip(tl, w.laps)],
                         {**clock, "derivation": "recorded", "channelOrigin": "source",
                          "meaning": "lap number of a recorded LAP record, at its lap-end "
                                     "time (payload +16, u32 ms, logger clock)",
                          "validation": ({"source": prov_all["recording"],
                                          **prov_all["laps"]} if prov_all else None)},
                         None))
        for name, i, meaning in LAP_FIELDS:
            channels.append((f"lap/{name}", "source", "int",
                             [(t, x[i]) for t, x in zip(tl, w.laps)],
                             {**clock, "derivation": "recorded", "channelOrigin": "source",
                              "rowAlignedWith": "lap/number", "meaning": meaning}, None))
        channels.append(("lap#record", "companion", "int", list(zip(tl, w.lap_pos)),
                         {**clock, "derivation": "recorded", "channelOrigin": "companion",
                          "rowAlignedWith": "lap/number", "companionOf": "lap",
                          "meaning": "byte offset of the LAP container"}, None))
    warnings.append("laps: recorded LAP records only; a lap derived from the session end "
                    "(as the vendor reference reports one) is not recorded and not published")

    # ---- session metadata containers (text only for public tags)
    meta_items = []
    for pos, tag, txt in w.meta:
        m = {"tag": tag, "offset": pos}
        if tag in reader.TEXT_TAGS:
            m["text"] = _sanitize_pii(f"session metadata {tag}", txt, warnings)
        else:
            m.update(redacted=True, length=len(txt),
                     note="free text that can identify a person or place: length only")
        meta_items.append(CanonicalItem(id=f"metadata/{tag}@{pos}", level="metadata",
                                        kind="session-metadata", provenance="named", meta=m))

    # ---- disclosures
    if rep:
        rr = rep["report"]
        if rep["excluded"]:
            warnings.append(f"repeated run: {rr['fullCopies']} full byte-identical copies "
                            f"({acc['bytesByCategory'].get('repeated-copy', 0)} bytes from "
                            f"offset {rr['excludedStart']}) excluded from samples; this "
                            f"source is approved for exclusion and the established "
                            f"boundaries and criteria were reproduced (REPORT.md §45.6, §46)")
        else:
            warnings.append(f"repeated run observed (byte-periodic from offset "
                            f"{rr['byteRunLocated']['periodicFrom']} to "
                            f"{rr['byteRunLocated']['end']}); NOT excluded: this source is "
                            f"not approved for exclusion, so every record in it is "
                            f"preserved as recorded")
    unk = acc["unknownSpans"]
    if unk["bytes"]:
        warnings.append(f"bytes: {unk['bytes']} byte(s) in {unk['count']} unknown span(s) "
                        f"(not framed by any known container or record)")
    n_undec = sum(w.not_decoded[k] for k in SAMPLE_KINDS)
    if n_undec:
        warnings.append(f"records: {n_undec} framed sample record(s) not decoded (no "
                        f"evidence-backed rule, or not losslessly representable); kept in "
                        f"coverage, never published as values")
    if not_published:
        warnings.append(f"sourceChannels: {len(not_published)} channel(s) with framed "
                        f"records but no publishable value: "
                        f"{[x['index'] for x in not_published]}")
    warnings.append("time: native integer milliseconds on the logger clock, relative; the "
                    "file stores no absolute time base and no time zone")
    warnings.append("batch and compact-set values carry their record timestamp and an "
                    "in-record ordinal; no in-record time is stored or synthesized")
    warnings.append("vendor interpretations (label-as-number, compact-set rotation, "
                    "synthesized in-record times, resampled GPS, session-end lap) are not "
                    "published")
    n_units = sum(1 for c in channels if c[5])
    n_open = sum(1 for c in channels if not c[5] and
                 (c[4].get("vendorDisplayUnit") or "").strip() not in _NOT_A_UNIT)
    warnings.append(f"units: the file stores none; {n_units} channel(s) carry a probable "
                    f"stored unit established by the vendor reference on a verified "
                    f"recording; {n_open} channel(s) have a vendor display unit whose "
                    f"relation to the stored number is not established (unit unknown; "
                    f"the vendor display unit is kept separately)")
    warnings.append("samples: no independent per-channel sample denominator (the channel "
                    "table's declared-sample field is not established as one)")
    if prov_all is None:
        warnings.append("validation: this source is not among the E3.4 verified "
                        "recordings; decoding rules rest on the verified recordings of "
                        "REPORT.md §44-§48 and are not independently validated here")

    return {"sha256": sha, "channels": channels, "metaItems": meta_items,
            "accounting": acc, "definitions": r["definitions"], "walk": w,
            "notPublished": not_published, "nDefinitions": len(chans),
            "provenance": prov_all, "warnings": warnings}


def _validity_classes(idx, smp, recids, ords, codes, prov_all):
    """E3.4-C F02 (S03, S04): one class per published row of channel `idx`
    and the rules that attribute them, from the provenance's source-bound
    suspected codes. A row is classified by its SOURCE IDENTITY (record
    offset, ordinal) and the vendor-pairing evidence for that identity,
    never by its value alone:

      substituted row of a code  -> "suspected"
      unpaired row at a code     -> "unassessed" (the evidence does not cover it)
      every other row            -> "unflagged"  (non-finite rows keep their
                                     value-level category; no flag is set)

    Refuses (SourceRefused) if any listed identity is absent, holds a value
    other than its code, or if a row holds a code without being listed."""
    pos = {(r, o): i for i, (r, o) in enumerate(zip(recids, ords))}
    if len(pos) != len(smp):
        raise SourceRefused(f"channel {idx}: source identities are not unique")
    classes = ["unflagged"] * len(smp)
    rules = []
    sha = (prov_all or {}).get("recording")
    for c_ in codes:
        code = c_["code"]
        for cls, key, suffix, basis in (
                ("suspected", "substitutedRows", "substituted",
                 f"recorded code {code!r}: at every compared pair the vendor reference "
                 f"shows {c_['vendorValue']!r} instead (a substitution no conversion "
                 f"scale explains), and every other finite pair is exact; the recorded "
                 f"value is kept unchanged"),
                ("unassessed", "unmatchedRowsAtCode", "unmatched",
                 f"recorded code {code!r} at rows the vendor reference did not pair: "
                 f"the substitution evidence does not cover them")):
            rows = []
            for r in c_[key]:
                i = pos.get((r[0], r[1]))
                if i is None or smp[i][1] != code or classes[i] != "unflagged":
                    raise SourceRefused(f"channel {idx}: validity evidence row {r} does "
                                        f"not match the recorded code {code!r}")
                classes[i] = cls
                rows.append(i)
            if not rows:
                continue
            rows.sort()
            rules.append({
                "ruleId": f"aim-sentinel-{code}-{suffix}", "class": cls, "basis": basis,
                "evidence": {"provenance": "adef/adapters/aim_xrk_validated_sources.json",
                             "recording": sha, "sourceIndex": idx,
                             "comparison": c_["correspondence"],
                             "pairsAtCode": c_["pairsAtCode"],
                             "vendorValue": c_["vendorValue"],
                             "unmatchedRowsAtCode": len(c_["unmatchedRowsAtCode"]),
                             "exactOtherPairs": c_["exactOtherPairs"],
                             "nonFinitePairs": c_["nonFinitePairs"],
                             "comparedPairs": c_["comparedPairs"],
                             "rawUnmatched": c_["rawUnmatched"],
                             "dllUnmatched": c_["dllUnmatched"]},
                "rows": ts.validity_rule_ranges(rows), "rowCount": len(rows)})
    stray = sum(1 for i, (_t, v) in enumerate(smp)
                if classes[i] == "unflagged" and any(v == c_["code"] for c_ in codes))
    if stray:
        raise SourceRefused(f"channel {idx}: {stray} row(s) hold a suspected code but "
                            f"are not covered by the validity evidence")
    return classes, rules


def _level_counts(x: dict) -> dict:
    w, acc = x["walk"], x["accounting"]
    rec_exp = sum(acc["recognisedByKind"].get(k, {}).get("count", 0) for k in SAMPLE_KINDS)
    rec_dec = sum(w.decoded[k] for k in SAMPLE_KINDS)
    rec_und = sum(w.not_decoded[k] for k in SAMPLE_KINDS)
    if rec_dec + rec_und != rec_exp:
        raise SourceRefused(f"record accounting does not reconcile: {rec_dec} decoded + "
                            f"{rec_und} not decoded != {rec_exp} framed")
    con = {k: v["count"] for k, v in acc["recognisedByKind"].items() if k.startswith("<")}
    con_dec = sum(v for k, v in w.decoded.items() if k.startswith("<"))
    con_und = sum(v for k, v in w.not_decoded.items() if k.startswith("<"))
    if con_dec + con_und != sum(con.values()):
        raise SourceRefused("container accounting does not reconcile")
    src = [c for c in x["channels"] if c[1] == "source"]
    cmp_ = [c for c in x["channels"] if c[1] == "companion"]
    published_src = sum(1 for c in src if "sourceIndex" in c[4])

    def samples(chs):
        return ts.channel_sample_coverage([{"declared": None, "read": len(c[3])} for c in chs])
    return {
        "bytes": {"expected": acc["fileBytes"],
                  "extracted": acc["fileBytes"] - acc["unknownSpans"]["bytes"],
                  "unknown": acc["unknownSpans"]["bytes"]},
        "containers": {"expected": sum(con.values()), "extracted": con_dec,
                       "unknown": con_und},
        "records": {"expected": rec_exp, "extracted": rec_dec, "unknown": rec_und},
        "sourceChannels": {"expected": x["nDefinitions"], "extracted": published_src,
                           "unknown": len(x["notPublished"])},
        # E3.4-C F02 (V-A08): validity companions are auxiliary and are not
        # counted as extracted channels or samples
        "channels": {"expected": None,
                     "extracted": sum(1 for c in x["channels"] if c[1] != "validity"),
                     "unknown": len(x["notPublished"])},
        "sourceSamples": samples(src), "companionSamples": samples(cmp_),
        "samples": samples(src + cmp_),
    }


def build_dataset(path, dataset_root) -> dict:
    """Refuse-or-stage: read and assembled in memory first (nothing is
    written for a refused source), then one generation is staged and the
    mandatory verification (row alignment included) decides publication.
    Returns {"generationId", "published", "verification", "contentHash"}; a
    failed verification leaves any previously published generation current."""
    x = extract(path)
    levels = _level_counts(x)
    gen_id, gen_dir = ts.stage_generation(dataset_root)
    manifest, items = [], []
    for cid, origin, vtype, samples, meta, unit in x["channels"]:
        rel = _file_for(cid)
        wm = ts.write_channel_samples(gen_dir / rel, samples, vtype, "int")
        manifest.append({"id": cid, "file": rel, "valueType": vtype,
                         "timestampType": "int", **wm})
        full = {**meta, "samplesFile": rel, "samplesSha256": wm["sha256"],
                "samplesLines": wm["lines"], "samplesBytes": wm["bytes"],
                "samplesValueType": vtype, "samplesTimestampType": "int"}
        ts.validate_channel_metadata(full)
        items.append(CanonicalItem(id=cid, level="channels", kind="timeseries-channel",
                                   provenance="named", unit=unit, meta=full))
    ts.write_manifest(gen_dir, manifest)
    for u in x["notPublished"]:
        items.append(CanonicalItem(id=f"undecoded/{u['index']}", level="sourceChannels",
                                   kind="framed-not-decoded", provenance="unknown", meta=u))
    prov = x["provenance"]
    verification = ({"scope": "source-bound",
                     "note": f"this exact source (sha256) is the verified recording "
                             f"'{prov['recording']}' of the "
                             f"{prov.get('corpus', 'E3.4 acceptance corpus')}; its "
                             f"per-channel verdicts "
                             f"({prov.get('evidence', 'REPORT.md §44-§46')}) travel in each "
                             f"channel's provenance"} if prov else None)
    env = build_envelope(ADAPTER_ID, ADAPTER_VERSION, x["sha256"], items + x["metaItems"],
                         levels, x["warnings"], verification)
    acc = dict(x["accounting"])
    acc["unknownSpans"] = dict(acc["unknownSpans"])
    env["content"]["byteAccounting"] = acc
    env["content"]["definitions"] = x["definitions"]
    env["runMetadata"]["contentHash"] = sha256_hex(canonical_bytes(env["content"]))
    (gen_dir / "envelope.json").write_text(
        json.dumps(env, sort_keys=True, ensure_ascii=False), encoding="utf-8")
    result = ts.finalize_generation(dataset_root, gen_id)
    return {"generationId": gen_id, "published": bool(result), "verification": dict(result),
            "contentHash": env["runMetadata"]["contentHash"]}
