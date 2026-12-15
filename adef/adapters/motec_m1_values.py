"""Stored-value decoding for motec-m1-pkg (M1-B, mandatory layer).

Binding rules:
  * NUMERIC-PRECISION-POLICY.md section 1: stored values are exact. f32 is
    widened exactly to float64; s32/enum signed; u32 unsigned; s32e7 keeps
    the raw integer as the value (meta scaleExponent -7). -0.0 is kept.
  * R-24 / D-9: no non-finite float ever appears in output. A non-finite f32
    is {"nonfinite": "neg_infinity"|"pos_infinity"|"nan", "raw": "0x........"},
    with the word (and any NaN payload) preserved bit-exactly.
  * R-12: every read goes through ``read_word``. Negative, non-integer or
    out-of-image offsets are rejected; Python negative indexing is never used.
  * Big-endian throughout (M1-A report section 4; K-07 competitor check).
  * C1-r2 (OD-B5 r3, OD-C2): ``table_charge`` gives a table's charged units
    per decoded image (body cells + MaxSites of every addressed axis, i.e.
    the cells read from each image); a table refused on its dictionary
    dimensions before any read is charged 0. The adapter decides eligibility
    from it, in dictionary order, before any image is decoded.
"""
from __future__ import annotations

import struct

from adef.adapters.motec_m1_container import LIMITS, validate_limits


class ReadError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def read_word(image, offset, width=4):
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ReadError("invalid_offset")
    if offset + width > len(image):
        raise ReadError("offset_out_of_image")
    return image[offset:offset + width]


def word_hex(w):
    return "0x" + w.hex().upper()


def is_nonfinite_word(w):
    return (w[0] & 0x7F) == 0x7F and (w[1] & 0x80) == 0x80


def nonfinite(w):
    mant = ((w[1] & 0x7F) << 16) | (w[2] << 8) | w[3]
    if mant == 0:
        kind = "neg_infinity" if w[0] & 0x80 else "pos_infinity"
    else:
        kind = "nan"
    return {"nonfinite": kind, "raw": word_hex(w)}


def decode(w, typ):
    """Decode one 4-byte word as the declared type. Returns the canonical
    value (never a bare non-finite float)."""
    if typ == "f32":
        if is_nonfinite_word(w):
            return nonfinite(w)
        return struct.unpack(">f", w)[0]
    if typ in ("s32", "s32e7", "enum"):
        return struct.unpack(">i", w)[0]
    if typ == "u32":
        return struct.unpack(">I", w)[0]
    raise ReadError("unsupported_type")


def is_finite_value(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def in_validator(v, vd):
    """None if not applicable. The 1e-6 relative margin is carried over from
    the probe (decoder 0.2.4) and affects the status only, never a value."""
    if vd is None or not is_finite_value(v):
        return None
    mn, mx = vd.get("min"), vd.get("max")
    if mn is not None and v < mn - 1e-6 * max(1, abs(mn)):
        return False
    if mx is not None and v > mx + 1e-6 * max(1, abs(mx)):
        return False
    return True


def classify(finite_ok, violations):
    """Status vocabulary (plan r1 section 4, carried into r4)."""
    if not finite_ok:
        return "nonfinite"
    if violations:
        return ("outside_validator_zero_unexplained" if all(v == 0 for v in violations)
                else "outside_validator_nonzero")
    return "plausible"


# ------------------------------------------------------------------ scalars

def scalar(image, it, enums):
    """Parameter (incl. enum-typed) at Base 0. Returns (value, meta, status,
    extracted)."""
    typ = it.get("type")
    meta = {"type": typ}
    if typ not in ("f32", "s32", "u32", "enum", "s32e7"):
        return None, meta, "unsupported_type", False
    try:
        w = read_word(image, it.get("offset"))
    except ReadError as e:
        return None, meta, e.code, False
    v = decode(w, typ)
    meta["rawWord"] = word_hex(w)
    if typ == "enum":
        e = enums.get(it.get("enumId"))
        meta["enumId"] = it.get("enumId")
        name = e["items"].get(v) if e else None
        meta["enumName"] = name
        return v, meta, ("plausible" if name is not None else "enum_value_undeclared"), True
    if typ == "s32e7":
        meta["scaleExponent"] = -7
        meta["derived"] = {"value": v / 10 ** 7, "basis": "raw / 10**7, float64, derived"}
    if isinstance(v, dict):
        return v, meta, "nonfinite", True
    ok = in_validator(v, it.get("validator"))
    meta["validator"] = it.get("validator")
    return v, meta, classify(True, [v] if ok is False else []), True


def io_resource(image, it):
    """Five raw words, never interpreted here (R-22, plan r4 section 4)."""
    meta = {}
    off = it.get("offset")
    try:
        read_word(image, off)                       # start inside the image
        words = [struct.unpack(">I", read_word(image, off + 4 * i))[0] for i in range(5)]
    except ReadError as e:
        code = e.code if e.code == "invalid_offset" else "incomplete_record"
        return None, meta, code, False
    assigned = any(words)
    names = {"din": 0, "dout": 1, "ain": 2, "cfg": 4}
    meta["slotHandles"] = {k: words[i] for k, i in names.items() if words[i]}
    meta["slot3"] = words[3]
    return {"words": words, "assigned": assigned}, meta, (
        "assigned" if assigned else "unassigned"), True


# ------------------------------------------------------------------- tables

def _padding(tail, last):
    if not tail:
        return "none"
    if all(isinstance(v, dict) for v in tail):
        kinds = {v["nonfinite"] for v in tail}
        return kinds.pop() if len(kinds) == 1 else "other"
    if any(isinstance(v, dict) for v in tail):
        return "other"
    if all(v == 0 for v in tail):
        return "zero"
    if all(v == last for v in tail):
        return "repeat_last"
    return "other"


def used_prefix(vals):
    """Strictly increasing prefix length (inferred rule, L-2)."""
    n = 1 if vals else 0
    while (n < len(vals) and is_finite_value(vals[n]) and is_finite_value(vals[n - 1])
           and vals[n] > vals[n - 1]):
        n += 1
    return n


TABLE_RESOURCE_STATUS = "table_resource_limit_exceeded"


def table_charge(it, table_cells):
    """Charged units of one table per decoded image (OD-B5 r3): body cells
    plus the MaxSites of each addressed axis (offset present, Base 0).
    0 when ``table`` would refuse the dictionary dimensions before reading
    anything (MaxSites not a positive int, or more than ``table_cells``
    body cells): such a table keeps ``table_dimensions_invalid``."""
    ax = it.get("axes", {})
    body = 1
    for r in ("x", "y", "z"):
        if r in ax:
            n = ax[r].get("maxSites")
            if not isinstance(n, int) or n <= 0:
                return 0
            body *= n
            if body > table_cells:
                return 0
    addressed = sum(ax[r]["maxSites"] for r in ("x", "y", "z")
                    if r in ax and ax[r].get("offset") is not None and ax[r].get("base") == 0)
    return body + addressed


def resource_limited(it):
    """The item for a table not decoded because the charged-unit budget was
    exhausted (OD-C2): dictionary metadata only, identical in every copy."""
    body = it.get("axes", {}).get("body") or {}
    return None, {"bodyType": body.get("type"), "bodyUnit": body.get("unit")}, TABLE_RESOURCE_STATUS, False


def table(image, it, enums, disabled_roles, limits=LIMITS):
    """Returns (value, meta, status, extracted)."""
    limits = validate_limits(limits)
    ax = it.get("axes", {})
    body = ax.get("body") or {}
    meta = {"bodyType": body.get("type"), "bodyUnit": body.get("unit")}
    roles = [r for r in ("x", "y", "z") if r in ax]
    sizes = []
    for r in roles:
        n = ax[r].get("maxSites")
        if not isinstance(n, int) or n <= 0:
            return None, meta, "table_dimensions_invalid", False
        sizes.append(n)
    total = 1
    for n in sizes:
        total *= n
        if total > limits["table_cells"]:
            return None, meta, "table_dimensions_invalid", False
    if body.get("type") not in ("f32", "s32", "u32", "enum", "s32e7"):
        return None, meta, "unsupported_type", False
    axes_out, used, finite_ok, viol = {}, {}, True, []
    try:
        for r in roles:
            a, n = ax[r], ax[r]["maxSites"]
            dis = r in disabled_roles
            if a.get("offset") is not None and a.get("base") == 0:
                if a.get("type") not in ("f32", "s32", "u32", "enum", "s32e7"):
                    return None, meta, "unsupported_type", False
                vals = [decode(read_word(image, a["offset"] + 4 * i), a["type"]) for i in range(n)]
                if dis:
                    u, basis = 1, "axis_disabled_in_objs_prop"
                else:
                    u, basis = used_prefix(vals), "strictly_increasing_prefix_inferred"
                if not dis:
                    if any(isinstance(v, dict) for v in vals[:u]):
                        finite_ok = False
                    ok_vals = [v for v in vals[:u] if not isinstance(v, dict)]
                    viol += [v for v in ok_vals if in_validator(v, a.get("validator")) is False]
                axes_out[r] = {"kind": "addressed", "disabled": dis, "maxSites": n, "type": a.get("type"),
                               "unit": a.get("unit"), "stored": vals, "usedSites": u,
                               "usedSitesBasis": basis,
                               "padding": _padding(vals[u:], vals[u - 1] if u else None)}
            elif a.get("enumId") is not None and a.get("offset") is None:
                e = enums.get(a["enumId"])
                if e is None:
                    return None, meta, "table_dimensions_invalid", False
                keys = sorted(e["items"])[:n]
                u = 1 if dis else n
                axes_out[r] = {"kind": "enum_fixed", "disabled": dis, "maxSites": n,
                               "enumId": a["enumId"], "sites": keys,
                               "siteNames": [e["items"][k] for k in keys], "usedSites": u,
                               "usedSitesBasis": ("axis_disabled_in_objs_prop" if dis
                                                  else "enum_fixed_all_sites")}
            else:
                return None, meta, "table_dimensions_invalid", False
            used[r] = axes_out[r]["usedSites"]
        boff = body.get("offset")
        if body.get("base") != 0 or boff is None:
            return None, meta, "table_dimensions_invalid", False
        read_word(image, boff)
        read_word(image, boff + 4 * (total - 1))      # whole body inside the image
        cells = [decode(read_word(image, boff + 4 * i), body["type"]) for i in range(total)]
    except ReadError as e:
        return None, meta, e.code, False
    nx = ax["x"]["maxSites"] if "x" in ax else 1
    ny = ax["y"]["maxSites"] if "y" in ax else 1
    ux, uy, uz = used.get("x", 1), used.get("y", 1), used.get("z", 1)
    used_cells = [cells[(z * ny + y) * nx + x] for z in range(uz) for y in range(uy) for x in range(ux)]
    if any(isinstance(v, dict) for v in used_cells):
        finite_ok = False
    viol += [v for v in used_cells if not isinstance(v, dict)
             and in_validator(v, body.get("validator")) is False]
    meta["usedCells"] = len(used_cells)
    return {"axes": axes_out, "body": cells}, meta, classify(finite_ok, viol), True
