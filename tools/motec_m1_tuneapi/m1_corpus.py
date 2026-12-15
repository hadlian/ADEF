"""M1-A investigation tool: file-level identity of MoTeC M1 packages.

Independent of M1 Tune: reads bytes only, via Garage's unmodified
parsers/motec_m1pkg.py (read from the pinned vendor snapshot, never
written). For each source it records

  - sha256 and size of the file as found (the source identity);
  - container form, and sha256 of the unwrapped record tree, so an
    .m1pkg-archive and an .m1pkg can be compared on equal terms;
  - the package's self-declared identity (Summary.* text, decoded numeric
    leaves such as version and device serial);
  - the encrypted calibration section's fingerprint (ciphertext sha256);
    the body is hashed only, never decrypted or attacked;
  - sha256 of the TuneConfig firmware dictionary payload.

Usage:  python -I tools/motec_m1_tuneapi/m1_corpus.py OUT.json FILE...

Confidentiality: the output is written to the git-ignored local/ tree only.
It carries package comments and vehicle ids verbatim, which may identify a
third party, so it is never itself shared evidence; shared evidence uses
corpus ids only.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
GARAGE = ROOT / "vendor" / "garage-snapshot"
sys.path.insert(0, str(GARAGE))
from parsers import motec_m1pkg as m  # noqa: E402  (Garage, unmodified)

TOOL_VERSION = "0.1.0"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def identify(path: pathlib.Path) -> dict:
    data = path.read_bytes()
    raw = m.unwrap(data)
    form = "m1pkg-archive" if data[:4] == m.MAGIC else "m1pkg"
    d = m.describe(str(path))
    summary = {k: v for k, v in d["summary"].items()
               if k != "Firmware Description"}
    enc = m.encrypt_fingerprint(raw) or {}
    tc = m.tune_config(raw)
    tcx = m.xml_from_payload(tc) if tc else b""
    return {
        "source_sha256": sha(data),
        "source_size": len(data),
        "container": form,
        "tree_sha256": sha(raw),
        "tree_size": len(raw),
        "summary": summary,
        "serial": d["serial"],
        "numeric": d["numeric"],
        "encrypted_section": {k: enc.get(k) for k in (
            "label", "ciphertext_len", "ciphertext_sha256",
            "ciphertext_entropy_bits", "envelope_sha256")},
        "tune_config_sha256": sha(tcx) if tcx else None,
        "tune_config_size": len(tcx),
    }


def main(argv):
    out = pathlib.Path(argv[1])
    rows = []
    for f in argv[2:]:
        p = pathlib.Path(f)
        rows.append({"path": str(p), **identify(p)})
    out.write_text(json.dumps({"tool": "m1_corpus", "tool_version": TOOL_VERSION,
                               "sources": rows}, indent=1, ensure_ascii=False),
                   encoding="utf-8")
    for r in rows:
        print(r["source_sha256"][:12], r["container"], r["tree_sha256"][:12],
              (r["encrypted_section"]["ciphertext_sha256"] or "-")[:12],
              (r["tune_config_sha256"] or "-")[:12], r["serial"],
              r["summary"].get("Firmware"), r["summary"].get("Firmware Version"))


if __name__ == "__main__":
    main(sys.argv)
