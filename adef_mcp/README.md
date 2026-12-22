# ADEF MCP server

Lets an AI application such as Claude extract and read automotive files with
ADEF, on this computer. You ask in plain language; ADEF does the decoding.

> Read D:\Tunes\my-car.bin. What format is it, what is in it, and how sure are
> the values?

## Three different things

| | What it is | Who deals with it |
|---|---|---|
| **Adapter registry** (`adef/core/registry.py`) | ADEF's own list of the formats it can read, 11 now | ADEF. Never registered with Claude |
| **MCP server** (`adef_mcp/server.py`) | One program that offers ADEF's common extraction command as five tools | You register it once with each AI application |
| **AI application** (Claude Code, another MCP client) | Starts the server, calls its tools, explains the results | You talk to it |

A format that is added to the registry later is available through the server
at once. Nothing has to be registered again.

## Install (Windows)

Needed: Python 3.11 or later (tested with 3.13), Git, and Internet access for
the installation only. `adef/` and `tools/` still use nothing but Python; the
official MCP Python SDK (`mcp` 2.4.0, all versions pinned in
`requirements.txt`) goes into an environment of its own.

In PowerShell, with your own path in the first line:

```powershell
$adef = "C:\ADEF"
```
```powershell
python -m venv "$adef\local\mcp\venv"
```
```powershell
& "$adef\local\mcp\venv\Scripts\python.exe" -m pip install -r "$adef\adef_mcp\requirements.txt"
```

**Garage snapshot.** Several adapters use Garage's parsers, and without the
snapshot no format can be read. Skip this if `vendor\garage-snapshot` is there.
Otherwise run the two Garage commands of the [main README](../README.md),
section "Running it", in the ADEF folder. The commit must be
`c10fcb13383a873ff591b8ab302998dc2facc661`.

**Private data.** GM E92 needs `definitions-r9b.json` and
`hpt-reference-r9.json`. They are looked for in `local\gm-e92`, or in the
folder that the environment variable `ADEF_GM_E92_DATA` names. That folder must
be in `referenceDirs`. A Haltech definition manifest may name files elsewhere;
their folder must be in `inputDirs` or `referenceDirs`. The other formats need
nothing more.

## Settings

Copy `adef_mcp\settings.example.json` to `local\mcp\settings.json` and put in
your folders. In JSON every `\` of a path is written `\\`.

| Setting | Meaning |
|---|---|
| `inputDirs` | Folders, with all below them, whose files may be extracted. At least one; not a whole drive |
| `referenceDirs` | Folders with private definitions and reference files. Only files directly in them, and only for the extraction itself; the AI cannot name them as a source |
| `resultsDir` | Where the results are kept. Without it, `local\mcp\results`. It may not overlap the others |
| `limits` | Optional: `maxInputBytes` (256 MB), `maxResultBytes` (512 MB), `maxStoreBytes` (10 GB), `timeoutSeconds` (300), `maxResponseCharacters` (24,000) |

Authorize the folder that holds your tunes, not your whole user folder. Then
check the installation:

```powershell
& "$adef\local\mcp\venv\Scripts\python.exe" -I "$adef\adef_mcp\server.py" --config "$adef\local\mcp\settings.json" --check
```

It should say `ready: 11 adapters`.

## Connect Claude Code

Once, for all projects of your user:

```powershell
claude mcp add --scope user adef -- "$adef\local\mcp\venv\Scripts\python.exe" -I "$adef\adef_mcp\server.py" --config "$adef\local\mcp\settings.json"
```

If `ADEF_GM_E92_DATA` is needed, add `-e ADEF_GM_E92_DATA=FOLDER` before the
`--`. `claude mcp list`, run in a folder that Claude Code trusts, shows whether
the server connects, and `claude mcp remove --scope user adef` removes it. To try it in one session
without registering anything, put this in a file and start Claude Code with
`claude --strict-mcp-config --mcp-config FILE`:

```json
{"mcpServers": {"adef": {"command": "C:\\ADEF\\local\\mcp\\venv\\Scripts\\python.exe",
  "args": ["-I", "C:\\ADEF\\adef_mcp\\server.py", "--config", "C:\\ADEF\\local\\mcp\\settings.json"]}}}
```

**Other MCP clients** need the same three things: the command, its arguments,
and stdio as the transport. Many take the JSON above as it is.

**Starting and stopping.** The client starts the server when it needs it and
the server ends with the client. There is nothing to start by hand, and it
listens on no network port. After a change of the settings, start the client again.

## Asking

- "Which file formats can ADEF read, and what are the limits of each?"
- "Extract D:\Tunes\my-car.bin and summarize it. What was not extracted?"
- "Show the complete open loop fuel table with its axes and units. What does
  its name rest on, and were these values checked?"
- "Which parameters in this file have an identity that is not proven?"
- "Compare the rev limits of these two files."

## Tools

| Tool | Gives |
|---|---|
| `list_supported_formats` | Every registered adapter, its version, extensions, method and limits |
| `extract_file` | Detects, extracts and keeps a file; gives a `resultId` and the summary |
| `get_result_summary` | Source hash, coverage, verification, warnings, limitations, counts by class |
| `list_items` | Items by text, level, kind, category, identity class, verification class, provenance or status, in pages |
| `get_item` | Everything of one item: value or whole table, unit, stored numbers, scaling, axes, evidence, warnings |

- **Nothing is cut silently.** What is too large for one answer is replaced by
  a marker with `"notShown": true`, its size and SHA-256, and the `at` that
  gets it. With `at`, `offset` and `limit` every part can be read in full.
- **Identity is not verification.** `identityClass` tells what a name rests on,
  `valueVerification` what was checked of this file's values. Many adapters
  state neither, and the server then says "not stated". It never fills one in,
  raises one or hides one.
- **Results stay.** A result is the complete canonical envelope, in
  `resultsDir\<resultId>\<adapter>\<source>.json`. The id is the beginning of the
  content hash: the same file gives the same id, in a later conversation too,
  and a result that was changed on disk is refused. Results are never deleted
  automatically; delete a folder to remove one.
- **MoTeC M1** values are in stored units and I/O pins are not named, as with
  the common command. `tools/motec_m1_extract.py` takes MoTeC's reference files.

## What the server may touch

- Source files are only read. Only `resultsDir` is written.
- A path is judged by where it really is, after links and junctions. Network
  and device paths, `..`, and alternate data streams are refused.
- Each extraction runs in a process of its own, where every file that is opened
  is checked. This covers companion files that a source names. One forbidden
  file refuses the whole extraction. The process may not write elsewhere, start
  programs or open connections, and is stopped at the time limit.
- There is no tool that changes a calibration, writes to an ECU or runs a
  command. Refusals of ADEF, such as the M1 holdout locks and protected
  Haltech files, are passed on with their reason.

Limits of this: it protects against a wrong or hostile file or request, not
against changed ADEF code. A hard link in an input folder cannot be told from a
file. There is no memory limit beyond the file sizes and the time. **What the
tools return goes to the AI application, and with a cloud model to its
provider.** Personal data that a parser does not know may be in free text of a
file.

## Refusals

A refusal has a `status`, a `message` and `refusedBy`: `adef` for the extraction
itself, with the status and text of the common command, or `mcp-server`.

| Status | What to do |
|---|---|
| `access-denied` | Give the full path; if the file lies elsewhere, add its folder to `inputDirs` and start the client again |
| `companion-refused` | The source needs another file outside the folders: add that folder to `inputDirs`, or private definitions to `referenceDirs` |
| `no-adapter-detected` | ADEF does not read this format; see `list_supported_formats` |
| `extraction-failed` | The adapter refused the file; the message is its reason |
| `setup-incomplete` | The Garage snapshot is missing |
| `timed-out`, `input-too-large`, `result-too-large`, `store-full` | Raise the limit, or remove old results |
| `ambiguous-item` | Several items have this id: give `occurrence` |
| `unknown-result`, `result-damaged` | Extract the file again, after removing the damaged folder |

**The server does not connect:** run the `--check` line above; it says what is
wrong. The server's log goes to stderr, which the client keeps; it holds tool
names, outcomes and times, never a path or a value.

## Tests

```powershell
& "$adef\local\mcp\venv\Scripts\python.exe" "$adef\tests\run_mcp_tests.py"
```
