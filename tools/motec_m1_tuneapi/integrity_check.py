"""M1-A investigation tool: prove original M1 sources are unchanged.

Compares every file listed in a baseline hash list (sha256sum format, as
written before the first M1 Tune session) against its current content, and
lists files that appeared in, or disappeared from, the watched directories
(M1 Tune's package store and workspace tree, the install Archives folder).

Usage:  python -I integrity_check.py BASELINE.txt [WATCHED_DIR ...]
Exit status 0 only if every baseline file is present and byte-identical.
New files in a watched directory are reported, not failed: M1 Tune may
write its own application state; whether such a file is a problem is
judged from the report, never hidden.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys


def norm(p: str) -> pathlib.Path:
    # baseline paths are Git-Bash style (/c/Users/..., /d/Program Files/...)
    if len(p) > 2 and p[0] == "/" and p[2] == "/":
        p = p[1].upper() + ":" + p[2:]
    return pathlib.Path(p)


def main(argv):
    base = {}
    for line in pathlib.Path(argv[1]).read_text(encoding="utf-8").splitlines():
        if len(line) > 66 and line[64:66] == " *":
            base[str(norm(line[66:]).resolve())] = line[:64]
    changed, missing, same = [], [], 0
    for path, digest in base.items():
        p = pathlib.Path(path)
        if not p.exists():
            missing.append(path)
        elif hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            changed.append(path)
        else:
            same += 1
    new = []
    for d in argv[2:]:
        for f in pathlib.Path(d).rglob("*"):
            if f.is_file() and str(f.resolve()) not in base:
                new.append(str(f))
    report = {"baseline_files": len(base), "unchanged": same,
              "changed": changed, "missing": missing, "new_in_watched": sorted(new)}
    print(json.dumps(report, indent=1))
    return 0 if not changed and not missing else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
