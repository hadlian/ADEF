"""A consumer that reads ONLY canonical content + run metadata (never an
adapter module, never a parser) and answers three questions per file:
what do we know, how sure are we, what is missing. T12.
"""
from __future__ import annotations


def describe(envelope: dict) -> str:
    c = envelope["content"]
    lines = [f"{c['adapter']} v{c['adapterVersion']}  (source sha256 "
             f"{c['sourceSha256'][:12]}...)",
             f"  extraction status: {c['extractionStatus']}"]
    v = c["verification"]
    lines.append(f"  verification scope: {v['scope']}")
    if v.get("note"):
        lines.append(f"    {v['note']}")
    for level, cov in sorted(c["coverage"].items()):
        pct = (f"{cov['extractedOfExpected']*100:.1f}%"
               if cov["extractedOfExpected"] is not None else "n/a (no independent denominator)")
        lines.append(f"  [{level}] extracted {cov['extracted']}"
                     + (f"/{cov['expected']}" if cov["expected"] is not None else "")
                     + f"  unknown {cov['unknown']}  -> {pct}")
    if c["warnings"]:
        lines.append(f"  {len(c['warnings'])} warning(s):")
        for w in c["warnings"]:
            lines.append(f"    - {w}")
    if c["limitations"]:
        lines.append(f"  {len(c['limitations'])} limitation(s) (confidence caveats):")
        for lim in c["limitations"]:
            lines.append(f"    - {lim}")
    named = sum(1 for i in c["items"] if i["provenance"] == "named")
    typed_unknown = sum(1 for i in c["items"] if i["provenance"] == "typed-unknown")
    lines.append(f"  {len(c['items'])} canonical items: {named} named, "
                 f"{typed_unknown} typed-unknown")
    return "\n".join(lines)
