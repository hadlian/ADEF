#!/usr/bin/env python3
"""M1-B C1-r2 combined acceptance gate (OD-T1 r3, AC-G1/AC-G2 r3).

Accepts only if all of these hold:

1. the accepted M1 runner, run here in-process at ``--phase C1``, gives
   exactly the 240 accepted outcome classes of the C1 exit
   (tests/m1_c1_accepted_classes.json, SHA pinned below): no class changed,
   no result missing, duplicated or not in that set; the runner's own gate
   is MET; K-14 passes;
2. the five existing regression suites give 306/306;
3. the frozen Y manifest (tests/m1_amendment_required.json) is nonempty and
   its SHA-256 equals ``PINNED_MANIFEST_SHA256``, checked at gate time;
4. the Y result set (tests/m1_amendment_tests.py, plus Y-90..Y-93 computed
   here) equals the manifest exactly: no Y result missing, duplicated,
   unexpected, or other than the required "PASS" (SKIP, HARNESS and FAIL
   are rejected).

Y-92 injects each defect class into ``gate()`` (the function this script
uses for its own decision) with the real collected inputs. Nothing here
modifies an accepted test file, a baseline or a manifest.

Usage:  python tests/m1_c1r2_gate.py [--out DIR]
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
sys.path[:0] = [str(ROOT), str(TESTS)]

PINNED_MANIFEST_SHA256 = "12901fdc39e5ef83bc30cd76d4216749efb9fbbafdba697e318704cc7ae10ca0"
PINNED_CLASSES_SHA256 = "35ce259b2c6200c1fe2a9484148f993541f230f77550339dceba5ae74405581b"
BASELINE_MANIFEST_SHA256 = "3dbd4e42209350dfe289acb75eb93d0a53ce3d492cf4ac792dc8848baabe0dad"
EXPECTED_NEW_SHA256 = "d7166b85fb9bb06c76edb6fdeca3f6999183920e7c6b58e82a5fa04562088d9f"
LEDGER_SHA256 = "8865db04ef951b36f3a5aa90829e25dd0627ac1c10bdd340b0ce4607c89151cf"
SUITES = [("run_tests", 52), ("run_timeseries_tests", 148), ("run_maxxecu_log_tests", 34),
          ("run_aim_xrk_adapter_tests", 56), ("run_aim_xrk_validation_tests", 16)]
_COUNT = re.compile(r"(\d+)/(\d+) tests passed")


class GateError(Exception):
    pass


def gate(accepted, c1_results, runner_gate, regress, k14_ok, manifest_bytes, pinned_sha, y_results):
    """accepted: {id: class} (must be 240); c1_results: [(id, class)];
    regress: (passed, total); y_results: [(id, status)]."""
    errs = []
    if len(accepted) != 240:
        errs.append(f"accepted ledger has {len(accepted)} entries, not 240")
    got = {}
    for i, c in c1_results:
        got.setdefault(i, []).append(c)
    for i, cs in got.items():
        if len(cs) > 1:
            errs.append(f"C1 duplicate {i}")
        if i not in accepted:
            errs.append(f"C1 unauthorized {i}")
    for i, c in accepted.items():
        if i not in got:
            errs.append(f"C1 missing {i}")
        elif got[i][0] != c:
            errs.append(f"C1 {i}: {got[i][0]}, accepted class {c}")
    if runner_gate != "MET":
        errs.append(f"accepted runner gate {runner_gate}")
    if tuple(regress) != (306, 306):
        errs.append(f"regressions {regress[0]}/{regress[1]}")
    if k14_ok is not True:
        errs.append("K-14 not successful")
    if hashlib.sha256(manifest_bytes).hexdigest() != pinned_sha:
        errs.append("Y manifest SHA-256 differs from the pinned value")
    try:
        man = json.loads(manifest_bytes)
    except ValueError:
        man = None
    if not isinstance(man, dict) or not man:
        errs.append("Y manifest empty or not an object")
        man = {}
    seen = {}
    for i, o in y_results:
        seen.setdefault(i, []).append(o)
    for i, os_ in seen.items():
        if len(os_) > 1:
            errs.append(f"Y duplicate {i}")
        if i not in man:
            errs.append(f"Y unexpected {i}")
    for i, w in man.items():
        if i not in seen:
            errs.append(f"Y missing {i}")
        elif seen[i][0] != w:
            errs.append(f"Y {i}: {seen[i][0]}, required {w}")
    if errs:
        raise GateError("; ".join(errs))
    return "ACCEPT"


class Tee(io.TextIOBase):
    def __init__(self, *streams):
        self.streams = streams

    def write(self, s):
        for st in self.streams:
            st.write(s)
        return len(s)

    def flush(self):
        for st in self.streams:
            st.flush()


def run_accepted(out_dir):
    """The accepted runner at --phase C1, in-process; returns its results,
    classes, runner gate line and transcript text."""
    import run_motec_m1_tests as H
    buf = io.StringIO()
    old_argv, old_out = sys.argv, sys.stdout
    sys.argv = ["run_motec_m1_tests.py", "--phase", "C1"]
    sys.stdout = Tee(old_out, buf)
    rc = None
    try:
        H.main()
    except SystemExit as e:
        rc = e.code
    finally:
        sys.argv, sys.stdout = old_argv, old_out
    text = buf.getvalue()
    (out_dir / "m1-suite-phase-C1.txt").write_text(text + f"\n rc={rc}\n", encoding="utf-8")
    results = list(H.RESULTS)
    classes = [(tid, H.classify(tid, st, msg, "C1", H.LEDGER)[0]) for tid, _, st, msg in results]
    m = re.search(r"^phase C1 gate: (.+)$", text, re.M)
    k14 = [st for tid, _, st, _ in results if tid == "K-14"]
    return results, classes, (m.group(1) if m else "absent"), k14 == ["PASS"], text


def run_regressions(out_dir):
    lines, passed, total = [f"Python {sys.version.split()[0]}"], 0, 0
    for name, n in SUITES:
        p = subprocess.run([sys.executable, str(TESTS / f"{name}.py")], capture_output=True, text=True, cwd=ROOT)
        tail = [ln for ln in p.stdout.splitlines() if "tests passed" in ln]
        m = _COUNT.search(tail[-1]) if tail else None
        a, b = (int(m.group(1)), int(m.group(2))) if m else (0, n)
        if b != n:
            a, b = 0, n                                  # a suite that changed size fails the gate
        passed += a if p.returncode == 0 else 0
        total += n
        lines.append(f"{name}: {tail[-1] if tail else 'no summary line'}\n rc={p.returncode}")
    (out_dir / "existing-suites-306.txt").write_text("\n".join(lines) + f"\ntotal {passed}/{total}\n", encoding="utf-8")
    return passed, total


def run_y(out_dir):
    js = out_dir / "y-results.json"
    p = subprocess.run([sys.executable, str(TESTS / "m1_amendment_tests.py"), "--json", str(js)],
                       capture_output=True, text=True, cwd=ROOT)
    (out_dir / "m1-amendment-y-series.txt").write_text(p.stdout + (p.stderr and "\n# stderr\n" + p.stderr),
                                                      encoding="utf-8")
    return json.loads(js.read_text(encoding="utf-8")), p.stdout


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def y90(results, classes, runner_gate, k14_ok, regress, accepted):
    """Y-90: the accepted suite unchanged, frozen inputs untouched."""
    import run_motec_m1_tests as H
    got = dict(classes)
    same = len(classes) == 240 and all(got.get(k) == v for k, v in accepted.items())
    base = H.BASELINE_DIR / "MANIFEST.json"
    checks = {
        "240 classes identical": same,
        "runner gate MET": runner_gate == "MET",
        "306/306": tuple(regress) == (306, 306),
        "K-14": k14_ok,
        "baseline MANIFEST.json": base.exists() and sha(base) == BASELINE_MANIFEST_SHA256,
        "39 baselines + manifest": base.exists() and len(list(base.parent.iterdir())) == 40,
        "expected-new-items": H.EXPECTED_NEW_PATH.exists() and sha(H.EXPECTED_NEW_PATH) == EXPECTED_NEW_SHA256,
        "phase ledger": sha(TESTS / "m1_phase_ledger.json") == LEDGER_SHA256,
    }
    return all(checks.values()), str(checks)


def y91(c1_text):
    """Y-91: the Y-series is not in the accepted ledger and raises nothing there."""
    ys = re.findall(r"^\[[A-Z -]+\] (Y-\S+)", c1_text, re.M)
    bad = re.findall(r"^\[(UNEXPECTED|FAIL|STOP)\] ", c1_text.split("----- phase ledger: C1 -----")[-1], re.M)
    return not ys and not bad, f"Y ids in the accepted transcript {ys}; UNEXPECTED/FAIL/STOP in its ledger {bad}"


def y92(args):
    """Y-92 r4: each defect class injected into gate() with the real inputs."""
    a0 = copy.deepcopy(args)
    acc = a0["accepted"]
    first = next(iter(acc))
    other = {"PASS": "XFAIL"}.get(acc[first], "PASS")
    man = json.loads(a0["manifest_bytes"])
    # a clean Y set (every required ID with its required result), so this row
    # tests the gate's rejection classes, not the outcome of the other Y rows
    y0 = [(i, w) for i, w in man.items()]
    a0["y_results"] = y0

    def variant(**kw):
        a = copy.deepcopy(a0)
        a.update(kw)
        return a
    empty = b"{}"
    cases = [
        ("clean run", "ACCEPT", variant()),
        ("C1 result reclassified", "accepted class", variant(c1_results=[(first, other)] + a0["c1_results"][1:])),
        ("C1 result missing", "C1 missing", variant(c1_results=a0["c1_results"][1:])),
        ("C1 unauthorized result", "C1 unauthorized", variant(c1_results=a0["c1_results"] + [("Z-99", "PASS")])),
        ("C1 duplicate result", "C1 duplicate", variant(c1_results=a0["c1_results"] + a0["c1_results"][:1])),
        ("ledger not 240", "not 240", variant(accepted={k: v for k, v in list(acc.items())[1:]})),
        ("regressions 305/306", "regressions", variant(regress=(305, 306))),
        ("K-14 failed", "K-14", variant(k14_ok=False)),
        ("runner gate not MET", "runner gate", variant(runner_gate="FAILED")),
        ("manifest edited after pinning", "SHA-256", variant(manifest_bytes=a0["manifest_bytes"].replace(b'"PASS"', b'"SKIP"', 1))),
        ("empty pinned manifest", "empty", variant(manifest_bytes=empty, pinned_sha=hashlib.sha256(empty).hexdigest(), y_results=[])),
        ("Y missing", "Y missing", variant(y_results=y0[1:])),
        ("Y duplicate", "Y duplicate", variant(y_results=y0 + y0[:1])),
        ("Y unexpected", "Y unexpected", variant(y_results=y0 + [("Y-99", "PASS")])),
        ("Y SKIP", ": SKIP, required", variant(y_results=[(y0[0][0], "SKIP")] + y0[1:])),
        ("Y HARNESS", ": HARNESS, required", variant(y_results=[(y0[0][0], "HARNESS")] + y0[1:])),
        ("Y FAIL (wrong code)", ": FAIL, required", variant(y_results=[(y0[0][0], "FAIL")] + y0[1:])),
    ]
    out = []
    for label, want, a in cases:
        try:
            r = gate(**a)
        except GateError as e:
            r = str(e)
        ok = (r == "ACCEPT") if want == "ACCEPT" else (want in r and r != "ACCEPT")
        out.append((label, ok))
    return all(ok for _, ok in out) and len(man) == 105, \
        f"{sum(ok for _, ok in out)}/{len(out)} cases as required: " + ", ".join(f"{l} {'ok' if ok else 'NO'}" for l, ok in out)


def y93(y_doc, y_text):
    """Y-93: the effective configuration in every Y transcript, never in the canonical output."""
    from adef.adapters import motec_m1_container as C, motec_m1_adapter as A
    import m1_synth as M
    from adef.core.envelope import canonical_bytes
    text, digest = C.effective_configuration(C.LIMITS)
    in_text = f"effective configuration sha256: {digest}" in y_text and text in y_text
    in_json = any(digest in h for h in y_doc["header"])
    items, counts, warns, _ = A.extract_bytes(M.build(M.spec()))
    out = canonical_bytes({"items": [i.__dict__ for i in items], "counts": counts, "warnings": warns})
    # the digest and the configuration document must not appear; the existing
    # C1 output field ``limitsVersion`` (accepted, in the baselines) is not
    # part of the OD-P2 provenance and is expected
    absent = (digest.encode() not in out and text.encode() not in out
              and b"XZ_STRUCTURE_STEPS" not in out and b"SUPPORTED_PEAK_BYTES" not in out)
    return in_text and in_json and absent, \
        f"digest {digest[:16]} in transcript {in_text}, in JSON {in_json}; absent from canonical output {absent}"


def main():
    out_dir = pathlib.Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else \
        ROOT / "local" / "motec-m1" / "work" / "c1r2-gate"
    out_dir.mkdir(parents=True, exist_ok=True)
    acc_bytes = (TESTS / "m1_c1_accepted_classes.json").read_bytes()
    if hashlib.sha256(acc_bytes).hexdigest() != PINNED_CLASSES_SHA256:
        sys.exit("accepted-class file differs from its pinned SHA-256")
    accepted = json.loads(acc_bytes)["classes"]
    print("== accepted M1 suite, --phase C1 (in-process) ==", flush=True)
    results, classes, runner_gate, k14_ok, c1_text = run_accepted(out_dir)
    print("== existing regression suites ==", flush=True)
    regress = run_regressions(out_dir)
    print(f"regressions {regress[0]}/{regress[1]}", flush=True)
    print("== Y-series ==", flush=True)
    y_doc, y_text = run_y(out_dir)
    y_results = [(r["id"], r["status"]) for r in y_doc["results"]]
    manifest_bytes = (TESTS / "m1_amendment_required.json").read_bytes()
    args = dict(accepted=accepted, c1_results=classes, runner_gate=runner_gate, regress=regress,
                k14_ok=k14_ok, manifest_bytes=manifest_bytes, pinned_sha=PINNED_MANIFEST_SHA256,
                y_results=[r for r in y_results])
    extra = []
    for tid, fn in (("Y-90", lambda: y90(results, classes, runner_gate, k14_ok, regress, accepted)),
                    ("Y-91", lambda: y91(c1_text)),
                    ("Y-93", lambda: y93(y_doc, y_text))):
        try:
            ok, detail = fn()
        except Exception as e:                               # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e}"
        extra.append((tid, "PASS" if ok else "FAIL", detail))
    y92_args = dict(args, y_results=args["y_results"] + [(t, s) for t, s, _ in extra] + [("Y-92", "PASS")])
    try:
        ok, detail = y92(y92_args)
    except Exception as e:                                   # noqa: BLE001
        ok, detail = False, f"{type(e).__name__}: {e}"
    extra.append(("Y-92", "PASS" if ok else "FAIL", detail))
    args["y_results"] += [(t, s) for t, s, _ in extra]
    lines = [f"{t:7s} {s:7s} {d}" for t, s, d in sorted(extra)]
    try:
        verdict = gate(**args)
    except GateError as e:
        verdict = f"REJECT: {e}"
    tally = {}
    for _, c in classes:
        tally[c] = tally.get(c, 0) + 1
    ys = {}
    for _, s in args["y_results"]:
        ys[s] = ys.get(s, 0) + 1
    report = [f"accepted suite: {len(classes)} results; classes {dict(sorted(tally.items()))}; runner gate {runner_gate}; K-14 {'PASS' if k14_ok else 'FAIL'}",
              f"regressions: {regress[0]}/{regress[1]}",
              f"Y manifest: {len(json.loads(manifest_bytes))} required; sha256 {hashlib.sha256(manifest_bytes).hexdigest()} (pinned {PINNED_MANIFEST_SHA256})",
              f"Y results: {len(args['y_results'])}; statuses {dict(sorted(ys.items()))}",
              *lines,
              f"COMBINED GATE: {verdict}"]
    print("\n".join(report))
    (out_dir / "combined-gate.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    sys.exit(0 if verdict == "ACCEPT" else 1)


if __name__ == "__main__":
    main()
