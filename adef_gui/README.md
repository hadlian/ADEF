# ADEF for Windows

A window for ADEF: choose or drop calibration files, extract them, read the
complete result, and ask Claude about it. No terminal and no typed paths.

## Install

Set up the MCP server first, as **[adef_mcp/README.md](../adef_mcp/README.md)**
says; the application uses the same environment and the same settings file and
needs no further package. Then, once, with your own path:

```powershell
$adef = "C:\ADEF"
```
```powershell
& "$adef\local\mcp\venv\Scripts\pythonw.exe" -I "$adef\adef_gui\app.py" --create-shortcut
```

This puts **ADEF** on the desktop. The button "Desktop shortcut" in the window
does the same. Without a settings file, the first start makes one that
authorizes only `local\inputs`.

## Use

1. **Drop files or a folder** on the window, or press **Browse files**. The
   Windows file picker opens in the folder you used last and goes to every
   drive. "Browse from" starts in an authorized folder or on a drive.
2. Press **Extract**. ADEF finds the format by itself. The bar counts the files
   that are finished, extracted or failed; the extraction reports no percentage
   within one file. **Cancel** stops at once: the bar keeps the true count, the
   interrupted file is "Cancelled", even if its extraction was just ending, and files that were not started stay
   "Ready". Extract starts both again. Closing the window during an extraction
   asks first, then stops the extraction process.
3. Read the result: **Summary**, **All extracted items** with every table and
   complete record, and **Warnings and limitations**. Lists that are too wide
   scroll sideways. "Name and value check" and "What the terms mean" explain the
   adapter's classes in plain words, beside the class itself. "Show result file"
   and "Save copy" give the complete canonical JSON.
4. **Analyze with Claude** writes the question and opens it in a new chat of
   Claude Desktop. Select several results to compare them. Press Enter there to
   send it.

## Save copy

A copy is always a **new `.json` file**. ADEF never replaces anything, also when
Windows asked "replace it?" and you answered yes. It refuses its own folders for
settings, results and definitions, and network places. The copy appears whole or
not at all.

## Files outside the authorized folders

ADEF reads only folders that you authorized. For any other file it offers to
**import a copy** into `local\inputs`, together with the companion files it
lists. It copies the files in the list and no others. The original is only read,
and every copy is checked by SHA-256. You can instead authorize the file's own
folder. A whole drive, your whole user folder and Windows are refused. Nothing is
copied or authorized without your click. If the import folder itself is not
authorized yet, the window says that importing authorizes it.

Before you agree, ADEF opens only the file you chose, and that only if it is a
`.json` list. What the list names is treated by where it is:

| Named file | What ADEF does |
|---|---|
| Below the chosen file's folder | Looks whether it is there, lists it, does not open it |
| In an authorized folder | The same, and may open it |
| In another folder, by a relative path | Shows the path without looking. Tick its folder to copy it too |
| By a full path | Shows the path without looking. Never copied, because the copy would not be found: authorize its folder under **Folders** if it is needed |
| On a network | Left alone |

If a file you agreed to is a list itself, ADEF opens it then. When it names more
files, the window comes back with those marked NEW, and nothing is copied before
you agree again. Links and junctions are not followed. Files that are only named
alike are not offered, except the exact names in `companions.json`.

Limits: 2,000 files, 4 steps from list to list, 32 MB for a list that is
searched, 200,000 texts in it, 128 MB
for all lists together, 1 GB for one import, and the server's own limit
for one file.

**Folders** shows and changes the authorized folders. They are the MCP server's,
so Claude may read the same ones. Claude Desktop takes a change after it is
started again, but reads finished results at once.

## What it does not do

- It does not read Haltech `.nexmap` or HP Tuners `.hpt` files and says so.
  "Supported formats" lists what is registered, with the limits of each format.
- It changes no calibration and writes to no ECU.
- It judges nothing. "Name rests on" and "Value check" are the adapter's own
  classes; "not stated" means that the adapter does not say.
- Tables are shown to six digits; "Complete record" has the full numbers.
- The question for Claude holds result ids, not the name or path of a file.
  What Claude then reads from the result goes to Anthropic. The link prefills
  the question; the clipboard holds it too.

## When something is wrong

The bottom line says whether ADEF is ready and whether Claude Desktop uses the
same settings. A refused file shows the reason on the right. A defect of the
window itself is written to `gui-errors.log` beside the settings, on this
computer only.

## Tests

```powershell
& "$adef\local\mcp\venv\Scripts\python.exe" "$adef\tests\run_gui_tests.py"
```
