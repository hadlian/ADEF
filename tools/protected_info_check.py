"""Protected-information check for anything that leaves the git-ignored local/ tree (GOVERNANCE.md A.6).

Usage:  python -I tools/protected_info_check.py FOLDER_OR_FILE... [--words FILE] [--vins FILE] [--log FILE]

It looks only for the information A.6 still protects:
  - VINs: any VIN-shaped token, and the exact VINs listed in --vins (one per line, private);
  - e-mail addresses;
  - personal directory names in paths (C:\\Users\\<name>, /home/<name>, /Users/<name>);
  - passwords, credentials, API keys, access tokens and private keys;
  - personal names and owner-designated confidential terms listed in --words (private, one per line).

It does not look for engineering information, which A.6 permits: vehicle and ECU makes, models and platforms,
calibration file names, calibration values, firmware addresses, units, file hashes, research methods.

A hit is reported by file, line and category only. The matched text is never printed, so the log can be shared.
Exit status: 0 when nothing is found, 1 when something is found, 2 on a usage error. Standard library only.
"""
import argparse
import re
import sys
from pathlib import Path

VIN = re.compile(r"(?<![A-Za-z0-9])(?=[A-HJ-NPR-Za-hj-npr-z0-9]{0,16}[A-HJ-NPR-Za-hj-npr-z])(?=[A-Za-z]{0,16}[0-9])"
                 r"[A-HJ-NPR-Za-hj-npr-z0-9]{17}(?![A-Za-z0-9])")
MADE_UP_VINS = {"1AAAA11A1A1000001", "12345678901234567"}
HEX = re.compile(r"[0-9a-fA-F]{17}")
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![\w-])")
PLACEHOLDER_EMAILS = re.compile(r"@(example\.(com|org|net)|anthropic\.com)$", re.IGNORECASE)
PERSONAL_PATH = re.compile(r"(?i)(?:[A-Z]:[\\/]+(?:Documents and Settings|Users)|(?<![\w.])/home|(?<![\w.])/Users)[\\/]+"
                           r"(?!(?:Public|Default|All Users|Default User|runner|<[^>]*>|\$\w+|%\w+%|\*|\.\.\.)(?:[\\/\s\"']|$))[\w .-]+")
CREDENTIAL = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"
    r"|\bgh[pousr]_[A-Za-z0-9]{30,}\b"
    r"|\bxox[abprs]-[A-Za-z0-9-]{10,}\b"
    r"|\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}\b"
    r"|\bAIza[0-9A-Za-z_-]{35}\b"
    r"|(?i:\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)\b"
    r"\s*[:=]\s*[\"']?"
    r"(?![\"']?\s*(?:$|<|\$\{|%|\*{3}|\"\"|''))"                       # empty, a placeholder or a variable
    r"(?!(?:None|null|True|False|return|self|input|getpass|os|environ|getenv|settings|config)\b)"   # code, not a value
    r"[^\s\"',;()\[\]{}]{6,}(?![\w.]*[(\[]))")                          # not a call or a subscript


LETTER = dict(zip("ABCDEFGHJKLMNPRSTUVWXYZ", [1, 2, 3, 4, 5, 6, 7, 8, 1, 2, 3, 4, 5, 7, 9, 2, 3, 4, 5, 6, 7, 8, 9]))
WEIGHT = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]
WINDOW = re.compile(r"(?i)(?=([A-HJ-NPR-Z0-9]{17}))")


def check_digit_ok(v):
    """True for a 17-character string whose ninth character is a valid North American VIN check digit."""
    v = v.upper()
    s = sum((int(c) if c.isdigit() else LETTER[c]) * k for c, k in zip(v, WEIGHT)) % 11
    return len(set(v)) > 6 and v[-4:].isdigit() and v[8] == ("X" if s == 10 else str(s))


def embedded_vin(line):
    """A VIN joined to other letters or digits (tune<VIN>.bin), found by its check digit."""
    return any(check_digit_ok(m.group(1)) and vin_like(m.group(1)) and re.search("[A-Za-z]", m.group(1))
               for m in WINDOW.finditer(line))


def vin_like(token):
    """A VIN-shaped token: one letter case only (not a camelCase name such as hardwareXmlSha256), not a made-up
    test VIN and not a run of hexadecimal digits (part of a hash)."""
    return ((token.isupper() or token.islower()) and token.upper() not in MADE_UP_VINS
            and not HEX.fullmatch(token))


def scan_text(text, vins=(), words=()):
    """Return [(line number, category)] for every protected item in text. Never returns the matched text."""
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        up = line.upper()
        if any(v in up for v in vins):
            hits.append((n, "a listed VIN"))
        elif any(vin_like(m.group()) for m in VIN.finditer(line)) or embedded_vin(line):
            hits.append((n, "a VIN-shaped identifier"))
        if any(not PLACEHOLDER_EMAILS.search(m.group()) for m in EMAIL.finditer(line)):
            hits.append((n, "an e-mail address"))
        if PERSONAL_PATH.search(line):
            hits.append((n, "a personal directory in a path"))
        if CREDENTIAL.search(line):
            hits.append((n, "a credential, key or token"))
        if any(w in up for w in words):
            hits.append((n, "a listed personal name or confidential term"))
    return hits


def masked(name, vins=(), words=()):
    """The file name as it may be printed: VINs, e-mail addresses, personal folders and listed words replaced."""
    for v in vins:
        name = re.sub(re.escape(v), "[VIN]", name, flags=re.IGNORECASE)
    for w in words:
        name = re.sub(re.escape(w), "[withheld]", name, flags=re.IGNORECASE)
    spans = [(m.start(), m.start() + 17) for m in WINDOW.finditer(name)
             if check_digit_ok(m.group(1)) and vin_like(m.group(1)) and re.search("[A-Za-z]", m.group(1))]
    spans += [m.span() for m in VIN.finditer(name) if vin_like(m.group())]
    for a, b in sorted(spans, reverse=True):
        name = name[:a] + "[VIN]" + name[b:]
    name = EMAIL.sub("[e-mail]", name)
    return PERSONAL_PATH.sub("[personal folder]", name)


def scan_paths(paths, vins=(), words=()):
    """Return [(relative file name, line, category)]. File names are checked as well as contents."""
    found = []
    for root in map(Path, paths):
        files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
        for p in files:
            real = str(p.relative_to(root) if root.is_dir() else p.name)
            name = masked(real, vins, words)
            found += [(name, 0, k) for _, k in scan_text(real, vins, words)]
            data = p.read_bytes()
            if b"\0" in data[:8192]:
                text = data.decode("latin-1")          # binary: still look for VINs, names and keys in its strings
            else:
                text = data.decode("utf-8", errors="replace")
            found += [(name, n, k) for n, k in scan_text(text, vins, words)]
    return found


def _listed(path):
    if not path:
        return ()
    return tuple({w.strip().upper() for w in Path(path).read_text(encoding="utf-8").splitlines() if w.strip()})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--vins", help="private file: the VINs of the source files, one per line")
    ap.add_argument("--words", help="private file: personal names and confidential terms, one per line")
    ap.add_argument("--log", help="write the result here as well (it holds no matched text)")
    a = ap.parse_args(argv)
    if not all(Path(p).exists() for p in a.paths):
        print("no such file or folder", file=sys.stderr)
        return 2
    found = scan_paths(a.paths, _listed(a.vins), _listed(a.words))
    lines = ["protected-information check (GOVERNANCE.md A.6): %s" % ", ".join(Path(p).name for p in a.paths),
             "listed VINs: %s; listed words: %s" % ("used" if a.vins else "none given", "used" if a.words else "none given")]
    lines += ["%s:%d: %s" % f for f in found]
    lines.append("result: %d item(s) found" % len(found))
    print("\n".join(lines))
    if a.log:
        Path(a.log).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
