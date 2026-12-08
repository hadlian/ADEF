# Antigravity / REA / Ghidra research prompt — Haltech NSP

Prepared for the car owner's own use in their separate Antigravity
environment, per the 2026-12-08 engineering instruction's priority 6
("Prepare a targeted Antigravity research prompt for REA and Ghidra").
ADEF does not run REA or Ghidra itself and this document proposes no
action for ADEF to take — it is handed off, complete, for a human (or an
Antigravity-orchestrated agent) to act on separately, against software the
owner has purchased and runs locally. It stays outside ADEF's own
pipeline: nothing in `adef/`, `tools/`, or the test suite depends on it or
assumes it has been acted on.

**Scope note for whoever runs this**: reverse-engineering a licensed
application may be subject to its EULA. This prompt is for interoperability
and data-format research on software the owner already owns and runs
offline, consistent with this project's standing purpose (manufacturer-
blind extraction of a car's own tuning data) — worth keeping in mind before
redistributing anything produced from it.

## 1. What this investigation is for

ADEF's own application-driven extraction (reading Haltech NSP's UI via
Windows UI Automation, offline, no ECU connected) has independently
confirmed 41 of FP Miata's and 53 of the Maserati's tables against Garage's
own hand-transcribed evidence, with zero mismatches (REPORT.md §25,
§17–§24). That work is **not blocked** on anything below — it continues
in parallel (ENGINEERING_BACKLOG.md). This prompt exists for the handful
of things NSP's own UI and Garage's own evidence cannot settle, where
looking at the compiled application itself might.

## 2. Already known — read this first, do not re-derive it

- **NSP is a modern, fully managed .NET application, not a native binary.**
  Installed at `C:\Program Files (x86)\Haltech\Nexus Software\Haltech NSP\`
  (the exact path is machine-specific; this is this project's own
  development machine). `NSP.exe` (173,096 bytes) is the host executable;
  **`NSP.dll` (4,040,192 bytes) is the actual application assembly** and
  the primary target for everything below. It runs on .NET 9
  (`coreclr.dll`, `hostfxr.dll`, `runtimepack.Microsoft.NETCore.App.
  Runtime.win-x86/9.0.14` in `NSP.deps.json`), a WinForms/WPF hybrid
  (`System.Windows.Forms.dll`, `PresentationCore`/`PresentationFramework`
  are present as runtime dependencies even though not vendored locally),
  with an embedded WebView2 control (`Microsoft.Web.WebView2.*`) — NSP's
  own help panels or similar may be rendered as web content, not WinForms,
  which is itself worth checking since web content can carry its own
  plain-text data.
- **`NSP.deps.json` lists `Obfuscar/2.2.49` as a build dependency.**
  Treat `NSP.dll`'s class/method/field names as likely renamed to short,
  meaningless identifiers (Obfuscar's standard behavior) before assuming a
  plain decompile will show readable symbol names. This is a concrete,
  load-bearing fact for scoping the investigation, not a guess — do not
  assume a `dotPeek`/`ILSpy` decompile will immediately surface a class
  literally named `MapTable` or `TableUnits`; expect to work from
  structure (what calls what, what shape of data a method touches) more
  than from names, at least until any un-obfuscated string literals
  (`TableUnits`, `AxisChannel`, a unit label, an error message) anchor
  specific methods.
- **Because NSP.dll is managed IL, not native machine code, a .NET
  decompiler (ILSpy, dnSpy, dotPeek, or Ghidra's own PE/.NET-aware loader
  if the installed Ghidra version has one) is the directly applicable tool
  for reading its logic — plain Ghidra native disassembly of a managed PE
  will show the CLR header and method stubs, not meaningful logic, unless
  Ghidra's .NET support is specifically used.** REA's value here is most
  likely in navigating and explaining the *decompiled* C# (post-Obfuscar
  renaming) rather than in disassembling machine code from scratch. State
  this explicitly in whatever Antigravity session runs this, rather than
  rediscovering it partway through.
- **Other dependencies worth knowing about before starting, not after**:
  `Microsoft.Data.SqlClient`, `Azure.Identity`, `Microsoft.Identity.
  Client*`, `RestSharp` are all present — NSP evidently has a cloud/
  licensing/sign-in component. **Do not assume table/parameter/unit
  definitions are necessarily embedded in `NSP.dll` as a resource** just
  because that would be the simplest answer — it is equally possible some
  of this metadata is fetched from a remote service at runtime, in which
  case `NSP.dll`'s own code for *constructing* the request (what it asks
  for, by what identifier) is still informative even if the data itself
  isn't local. This is an open question (§4.5 below), not resolved by this
  document.
- **`System.ServiceModel.NetNamedPipe`/`NetFramingBase` are present.** NSP
  may run (or be able to run) a local named-pipe service — worth checking
  whether this exposes a structured data channel (e.g. to the separately-
  installed Haltech Datalog Viewer, or another Haltech tool) that could
  answer "potential for direct extraction without manually navigating
  NSP" more directly than UI Automation ever could. Not yet investigated;
  do not assume it does or doesn't carry map/table data before checking.
- **The native FTDI driver (`FTDI2XX.dll`, `FTD2XX.Net`)** is almost
  certainly scoped to live ECU/USB communication, not to the local
  `.nexmap` file format or in-memory table representation — ADEF's own
  standing rule (and this project's entire methodology) keeps NSP strictly
  offline with no ECU connected, so this is listed for completeness, not
  as a priority: skip it unless the investigation specifically turns
  toward the wire protocol, which is out of this project's scope.
- **The `.nexmap`/`.hdef` files themselves are encrypted** (Garage's own
  `haltech_nsp.py` module and its README already establish this, and this
  project has never opened one except as an offline working copy inside
  NSP's own UI — never parsed directly). Don't re-attempt what Garage
  already tried and documented as not working; if `NSP.dll`'s own
  decryption routine becomes legible, that is new ground, worth pursuing
  — but starting from "the file is encrypted, here's the key" is not
  knowledge this project already has, and should not be assumed solved
  by pointing at it.

## 3. What NOT to re-investigate (already answered by ADEF/Garage)

- NSP's `table_copy` clipboard method and its four equivalent text
  encodings — fully characterized, REPORT.md §13.2. No richer format
  exists on the clipboard than what `AxisChannel1/2`, `AxisValues1/2`,
  `TableUnits`, `CellValues` already expose.
- Whether a captured table's raw integers need a `divide_by`/`convert` —
  established per-table via `map-ids.json` and independently re-verified
  against Garage's own hand transcriptions throughout E2.3–E2.5, for every
  table this project has captured so far (zero mismatches). Don't
  re-derive a `divide_by` from scratch for a table already confirmed;
  check `tools/reconcile_configs/<car>.json` and REPORT.md §25 first.
- Whether NSP's nav tree is UI-Automation-addressable for navigation —
  confirmed NOT to have a `Tree`/`TreeItem` control at any level
  (REPORT.md §15.3); this is a UI-framework fact already settled by
  testing, not something a binary-level investigation needs to re-answer
  (though §4.7 below asks a related but different question: whether the
  underlying page/table *model* NSP holds in memory has a enumerable
  structure that bypasses the UI tree's own limitation).
- The disabled-function documentation pattern (Boost Control, Fuel Pump,
  Main Limiter, Cam Control, etc. all `state: off` but still holding real
  table data) — established methodology, REPORT.md §25.14/§25.20, not a
  binary-level question.

## 4. Specific questions, in priority order (per the 2026-12-08 instruction)

### 4.1 `TableUnits` numeric code definitions

Observed so far, directly from raw captures (not invented): `2` (Base
Fuel), `6` (Target Lambda, Maserati), `13` (several ignition-angle-degree
tables), `97` (Idle Control Proportional Gain), `28` (Primary Fuel
Density, kg/m³), `0` (several dimensionless/count fields). No on-screen
legend maps these integers to unit names (`ENGINEERING_BACKLOG.md`'s
standing open item). **Question**: is this an enum defined as a class,
static readonly array, or embedded resource in `NSP.dll`? If found, the
full enum (not just the ~6 codes this project has observed) would let
every future capture report its true engineering unit without having to
infer it from NSP's on-screen label.

### 4.2 Axis-channel identifiers and engineering units

Raw captures already carry numeric `AxisChannel1`/`AxisChannel2` IDs
alongside the breakpoint values, e.g. (from this project's own captures)
`229`/`224` (RPM/Manifold Pressure-shaped axes), `1446` (an Idle Control
axis), `1097`/`459` were coordinate values from an unrelated UI probe —
don't confuse the two. **Question**: do these IDs form a stable, enumerable
parameter-ID space (e.g. "channel 229 is always RPM, everywhere, on every
calibration") that `NSP.dll` defines directly? If so, this would let a
captured table's axis be identified by ID rather than by NSP's own
(sometimes ambiguous — e.g. several different "Long Term Trim" pages
exist) on-screen label.

### 4.3 Parameter identifiers and their relationship to map entries

`map-ids.json` (Garage's own file, e.g.
`vendor/garage-snapshot/cars/fp-miata/data/haltech-elite1000-3.01.2-map-ids.json`)
already resolves most named tables to a byte offset and `divide_by`/
`convert` pair by value-matching against the unlocked map (Maserati only
— FP Miata has none). **Question**: does `NSP.dll` carry a parameter-ID ↔
map-offset table directly (the actual map-compiler's own schema), which
would let *any* table be identified by ID rather than Garage's
value-matching heuristic — including on FP Miata, which currently has no
unlocked map at all to value-match against?

### 4.4 Location of scaling and conversion definitions

This project's own `divide_by`/`convert` values (`haltech_map_xml.py`'s
`CONVERT` dict, each car's `map-ids.json`) have all been independently
checked against raw captures and Garage's transcriptions — never assumed
correct on faith. **Question**: are these values themselves sourced from
`NSP.dll`'s own compiled definition data (i.e., is Garage's own
`divide_by`/`convert` a transcription of something NSP computes from a
table ID, not an independently-derived constant)? If so, reading them
directly from the binary would be a genuine independent cross-check
against Garage's numbers — not a second copy of the same derivation,
which is the distinction that matters here.

### 4.5 Availability of application metadata and definition-file information

Per §2 above: check whether `NSP.dll` embeds table/parameter/unit
definitions as a .NET resource (`ildasm`/`ILSpy`'s own resource browser can
list embedded resources without needing to defeat Obfuscar's renaming
first — this is a cheap first check), versus fetching them from a remote
service at runtime (the `Microsoft.Data.SqlClient`/`Azure.Identity`/
`RestSharp` dependencies noted in §2 make this plausible and worth ruling
in or out before assuming everything is local).

### 4.6 Independent verification of currently unlocated calibration tables

Concrete, already-named open items, not hypothetical: FP Miata's
`Manifold Pressure Filter Scale` is in that car's own `map-ids.json`
`not_located` list — "three distinct values... match 7 entries; nearly
constant, so value-matching cannot say which" (REPORT.md §25.13/§25.16).
The one `INCONCLUSIVE` table on FP Miata, `Transient Throttle Ignition
Correction`, is all-zero in every source this project has and so can never
be resolved by more calibration data alone (REPORT.md §25.17) — this is
the single clearest case where a binary-level scale-factor lookup (§4.4)
would make a real, otherwise-impossible difference, not just a
nice-to-have cross-check.

### 4.7 Potential for direct extraction without manually navigating NSP

This project's own finding (REPORT.md §15.3): the nav tree is not
UI-Automation-addressable, so every capture still needs a human or
computer-use click to land on the right page. **Question**: does
`NSP.dll` hold its page/table model in a form that could be enumerated
directly (reflection against a loaded, running NSP process; or a parsed,
decrypted `.nexmap`/`.hdef` — see §2's caveat that these are encrypted and
this project has not broken that encryption) rather than requiring a
screen navigation per table? Also worth checking per §2: the
`NetNamedPipe` service dependency, if NSP actually runs such a service,
as a possible existing (not reverse-engineered) structured channel.

## 5. Reporting back

Nothing here commits ADEF to using whatever this investigation finds.
Bring back answers (or "investigated, inconclusive, here's why") against
each numbered question above, plus anything genuinely new and unprompted
the investigation turns up — the same "don't assume, verify independently"
discipline this project already runs on applies here too.
