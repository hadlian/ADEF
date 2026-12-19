"""Tests of tools/protected_info_check.py (GOVERNANCE.md A.6). Standard library only.

Run:  python -I tests/run_protected_info_tests.py

Every protected value below is made up, and is built from pieces at run time so that this file is not itself
a hit for the check.
"""
import io
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import protected_info_check as c  # noqa: E402

FAKE_VIN = "1G1YB2D7" + "1K5100042"            # 17 characters, letters and digits, valid check digit
FAKE_MAIL = "jane.doe" + "@" + "mailhost.net"
FAKE_HOME = "C:\\Users\\" + "jdoe\\Documents\\ADEF"
FAKE_KEY = "ghp_" + "Ab1" * 12

PROTECTED = {
    "VIN-shaped": FAKE_VIN,
    "VIN in a file name": "tune" + FAKE_VIN + ".bin",
    "VIN in lower case": FAKE_VIN.lower(),
    "e-mail": "sent to " + FAKE_MAIL,
    "Windows home folder": "opened " + FAKE_HOME,
    "Windows home, forward slashes": "C:/Users/" + "jdoe/AppData/Local/Temp/x",
    "Linux home": "/home/" + "jdoe/adef",
    "macOS home": "/Users/" + "jdoe/adef",
    "password": "password = " + "hunter2hunter",
    "API key": "api_key: " + "abcdef0123456789",
    "GitHub token": FAKE_KEY,
    "private key": "-----BEGIN RSA " + "PRIVATE KEY-----",
    "Anthropic-style key": "sk-ant-" + "x" * 30,
    "password, letters only": "password = " + "hunterhunter",
    "quoted password, letters only": "PASSWORD: \"" + "correcthorse" + "\"",
    "API key, letters only": "api_key: " + "abcdefghijklmnop",
    "API key, digits only": "API-KEY=" + "0123456789012345",
    "client secret, mixed": "client_secret = '" + "Zx9-Qw8_Er7" + "'",
    "access token, letters only": "access_token: " + "qwertyuiopasdf",
    "secret, short letters": "secret=" + "abcdefgh",
}

PERMITTED = {
    "platform and ECU": "LT4 Corvette, GM E92, operating system 12678648",
    "calibration file name": "12678648_LT4_stock_calibration.bin",
    "calibration values": "idle speed 750 rpm at 90 °C; table 16 x 21; axis 0.0 to 6.5 g/s",
    "firmware address and disassembly": "FUN_00310fac at 0x0A2468: lbz r3,0x134(r13)",
    "file hash": "sha256 7d6efa20" + "0" * 56,
    "hex run in a hash": "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8",
    "made-up test VIN": "1AAAA11A1A1000001",
    "public folder": "C:\\Users\\Public\\Documents\\x",
    "placeholder home": "C:\\Users\\<you>\\Documents\\ADEF",
    "environment variable": "%USERPROFILE%\\ADEF and $HOME/adef",
    "installation path": "C:\\Program Files\\HP Tuners\\VCM Suite\\VCM Editor.exe",
    "worktree placeholder": "<local>\\out\\manifest.json",
    "example e-mail": "reviewer" + "@" + "example.com",
    "empty password field": "password = None",
    "placeholder password": "password: <your password>",
    "units and scaling": "factor 1.8, offset 32, °C difference to °F",
    "password read by code": "password = get_password()",
    "key from the environment": "api_key = os.environ[\"API_KEY\"]",
    "key from settings": "api_key = settings.API_KEY",
    "keyword as a name in code": 'if path.split("/")[-1] in SECRET: return "(value, not shared)"',
    "password from a variable": "password = ${DB_PASSWORD}",
    "masked password": "password: ***",
    "empty quoted secret": 'secret = ""',
    "camelCase field name": '"hardwareXmlSha256": "a3f5"',
}


def tests():
    """Every test as (name, function). A function returns None when the test passes, or a failure message."""
    out = []
    for name, text in PROTECTED.items():
        out.append(("protected: " + name, lambda t=text: None if c.scan_text(t) else "missed"))
    for name, text in PERMITTED.items():
        out.append(("permitted: " + name, lambda t=text: c.scan_text(t) and "flagged %s" % c.scan_text(t)))
    out.append(("listed VIN in lower case",
                lambda: None if c.scan_text("file of " + FAKE_VIN.lower(), vins=(FAKE_VIN,)) else "missed"))
    out.append(("listed personal name",
                lambda: None if c.scan_text("prepared by Quentin Example", words=("QUENTIN EXAMPLE",)) else "missed"))
    out.append(("files, log and exit statuses", files_log_and_exit))
    return out


def files_log_and_exit():
    """Names, text and binary files; the log never holds matched text; exit statuses 0, 1 and 2."""
    problems = []
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "pkg"
        (root / "sub").mkdir(parents=True)
        (root / "clean.md").write_text("\n".join(PERMITTED.values()), encoding="utf-8")
        (root / "sub" / ("tune" + FAKE_VIN + ".txt")).write_text("nothing here", encoding="utf-8")
        (root / "notes.txt").write_text("line one\n" + FAKE_MAIL + "\n", encoding="utf-8")
        (root / "blob.bin").write_bytes(b"\0\1\2" + FAKE_VIN.encode() + b"\0")
        got = {(Path(f).name, n, k) for f, n, k in c.scan_paths([root])}
        want = {("tune[VIN].txt", 0, "a VIN-shaped identifier"),
                ("notes.txt", 2, "an e-mail address"),
                ("blob.bin", 1, "a VIN-shaped identifier")}
        if got != want:
            problems.append("files: got %s" % sorted(got))
        log = Path(d) / "log.txt"
        out = io.StringIO()
        with redirect_stdout(out):
            status = c.main([str(root), "--log", str(log)])
        text = out.getvalue() + log.read_text(encoding="utf-8")
        if status != 1:
            problems.append("exit status with hits: %r" % status)
        if FAKE_MAIL in text or FAKE_VIN in text:
            problems.append("the log shows matched text")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            clean = c.main([str(root / "clean.md")])
            missing = c.main([str(root / "no-such-file")])
        if clean != 0 or missing != 2:
            problems.append("exit statuses clean/missing: %r/%r" % (clean, missing))
    return "; ".join(problems) or None


def run(selected):
    """Run every test; an exception is a failure. Returns (passed, failed) as lists of names."""
    passed, failed = [], []
    for name, fn in selected:
        try:
            problem = fn()
        except Exception as e:   # a test that crashes has failed
            problem = "error: %s: %s" % (type(e).__name__, e)
        if problem:
            failed.append(name)
            print("FAIL %s: %s" % (name, problem))
        else:
            passed.append(name)
    return passed, failed


if __name__ == "__main__":
    passed, failed = run(tests())
    print("protected-information tests: %d run, %d passed, %d failed" % (len(passed) + len(failed), len(passed), len(failed)))
    sys.exit(1 if failed else 0)
