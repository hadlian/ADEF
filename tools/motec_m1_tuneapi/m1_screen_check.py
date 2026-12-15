"""M1-A investigation tool: check transcribed M1 Tune screen readings against
the independent file decode (m1_decode.py JSON).

Observations file (JSON list): {"path": item path, "screen": "text as shown",
"display_unit": "unit as shown"}; for enums the screen text is the item name;
for I/O resources it is the pin abbreviation shown in the Resources view.

Display conversions below are OBSERVED behaviour of M1 Tune 1.5.0.439 (each
one confirmed on screen or by bit-exact clipboard comparison; see FINDINGS).
They are display semantics, never applied to stored values.

Usage: python -I m1_screen_check.py DECODE.json OBS.json
"""
import json
import sys

CONV = {  # (stored unit, display unit) -> f(stored)
    ("ratio", "%"): lambda v: v * 100.0,
    ("ratio", "%Trim"): lambda v: (v - 1.0) * 100.0,
    ("deg", "dBTDC"): lambda v: -v,
    ("deg", "°"): lambda v: v,
    ("deg", "dATDC"): lambda v: v,
    ("deg", "dRTD"): lambda v: v,  # retard: provisional, checked by clipboard below
    ("ratio/V", "%/V"): lambda v: v * 100.0,
    ("deg/s", "rpm"): lambda v: v / 6.0,
    ("s", "ms"): lambda v: v * 1e3,
    ("s", "us"): lambda v: v * 1e6,
    ("s", "µs"): lambda v: v * 1e6,
    ("A", "mA"): lambda v: v * 1e3,
    ("m3", "ul"): lambda v: v * 1e9,
    ("m3", "µl"): lambda v: v * 1e9,
    ("m3/s", "ml/s"): lambda v: v * 1e6,
    ("dPa", "ΔkPa"): lambda v: v / 1e3,
    ("Pa", "kPa"): lambda v: v / 1e3,
    ("C", "°C"): lambda v: v,
    # Legacy M800 drive-by-wire gain units: single observation each (V06).
    ("ratio/ratio", "M800 DBW P"): lambda v: v * 10.0,
    ("ratio/(ratio.s)", "M800 DBW I"): lambda v: v / 10.0,
    ("ratio/(ratio/s)", "M800 DBW D"): lambda v: v * 1100.0,
}


def main(dec, obs):
    d = json.load(open(dec, encoding="utf-8"))
    by = {i["path"]: i for i in d["items"]}
    res = {"checked": 0, "match": 0, "results": []}
    for o in json.load(open(obs, encoding="utf-8")):
        it = by.get(o["path"])
        r = {"path": o["path"], "screen": o["screen"]}
        if it is None:
            r["ok"] = False
            r["why"] = "path not in decode"
        elif it["kind"] == "IOResourceParameter":
            r["decoded"] = it.get("pin_observed_name") or "(unassigned)"
            r["ok"] = r["decoded"] == o["screen"]
        elif it.get("type") == "enum":
            r["decoded"] = it.get("enum_name")
            r["ok"] = r["decoded"] == o["screen"]
        else:
            v = it["stored"]
            du = o.get("display_unit") or it.get("unit")
            f = CONV.get((it.get("unit"), du)) or (lambda x: x)
            shown = o["screen"]
            dps = len(shown.split(".")[1]) if "." in shown else 0
            disp = f(v)
            r["decoded"] = ("%." + str(dps) + "f") % disp
            r["ok"] = float(r["decoded"]) == float(shown)
        res["checked"] += 1
        res["match"] += bool(r["ok"])
        res["results"].append(r)
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return 0 if res["match"] == res["checked"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
