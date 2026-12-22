# MMS Controls Scenario Register: database toolkit

> **Changed 21 December 2026.** The database moved from `out\mms_register.db` to
> `mms_register.db` at the repository root, and it is now tracked in git. The
> repository holds the document of truth; SharePoint holds dated snapshots
> exported at release points. See `AGENTS.md` for the full rule and the reason.
>
> This guide was rewritten for that model on 22 December 2026.  The toolkit and the
> database now arrive together, by cloning the repository, instead of as a zip file
> and a separately delivered database.

Start here. This file explains what the toolkit is, how to set it up, and which
command to run for each task. Two longer documents hold the detail:

* **`UPDATING_GUIDE.md`**: how to add new scenarios and signals, edit existing
  content, and undo a mistake.
* **`DATABASE_GUIDE.md`**: what is inside the database (every table and view), what
  each output file is, and how to browse the database yourself.

### Windows and Mac

The toolkit works on both. In all four documents (this README, `UPDATING_GUIDE.md`,
`DATABASE_GUIDE.md`, and `migration\README_MIGRATION.md`), every command is shown in two forms
wherever the two systems differ: **Windows (PowerShell)** and **Mac (Terminal)**. Two rules explain
every difference:

* **Commands:** a Mac uses `python3` where Windows uses `python`, and `./` where Windows uses `.\`.
* **Paths:** a Mac uses forward slashes. A path written in running text, such as
  `out\backups`, uses Windows backslashes; on a Mac it is `out/backups`.

Keyboard shortcuts differ the same way (Ctrl on Windows, Cmd on a Mac). The common commands side
by side:

| Task | Windows (PowerShell) | Mac (Terminal) |
|---|---|---|
| Check the database | `python .\check_integrity.py` | `python3 ./check_integrity.py` |
| Make an Excel workbook | `python .\export_excel.py out\name.xlsx` | `python3 ./export_excel.py out/name.xlsx` |
| Back up the database | `python .\backup_db.py` | `python3 ./backup_db.py` |
| Preview adding scenarios | `python .\add_scenarios.py` | `python3 ./add_scenarios.py` |
| Add scenarios for real | `python .\add_scenarios.py --apply` | `python3 ./add_scenarios.py --apply` |
| Check a different database file | `python .\check_integrity.py path\to\other.db` | `python3 ./check_integrity.py path/to/other.db` |
| Undo changes not yet committed | `git restore mms_register.db` | `git restore mms_register.db` |
| Undo: restore a session backup | `Copy-Item out\backups\NAME.db mms_register.db -Force` | `cp out/backups/NAME.db mms_register.db` |
| Change the workbook design | `python .\capture_template.py` | `python3 ./capture_template.py` |
| Rebuild from a workbook (rare) | `python .\migration\run_all.py` | `python3 ./migration/run_all.py` |

If a folder name contains spaces, put the whole path in quotes when you type it.

## 1. What this is

The MMS Controls Scenario Register began as a 21-tab Excel workbook. Its contents now
live in a SQLite database file, `mms_register.db`. The database stores each fact once
and computes everything that can be computed (applicable configurations, state paths,
likelihood tiers, all Verification Matrix rows, signal usage counts), so the copies of
the same fact that used to drift out of step in the workbook can no longer disagree.

**The database is the master copy.** Content changes are made in the database. The
Excel workbook that partners receive is generated from it on demand, with the same tabs,
layout, and look as before.

As of 22 December 2026 the database holds 610 scenarios (the original 597 plus 13 gearbox
scenarios, MG-SCN-598 to 610), 175 signals, 5,165 state rows, 5,314 transitions, and the
11,966 verification rows that the view `v_verification_rows` computes.  A workbook exported
from it has the same tabs, filters, dropdowns, color rules, and styling as the original
(section 6).  Exported workbooks are not tracked in git.

**Versions.**  Two series are tagged in this repository, and the tag name says which:

* **`toolkit-vN`** versions the code and the guides.  The zip-era releases ran to v18 (the
  number in the zip file's name), so the first git-era toolkit release is `toolkit-v19`.
* **`register-vN_M`** versions the register content and continues the workbook series.
  The last workbook issued before the database entered git was v14.5, so the first tag will
  be `register-v14_6`.  A workbook issued at a release is built from the database at that tag.

Two older tags are kept as they are: `20261006_v16_mms_register_toolkit`, the imported
snapshot, and `v17`.  The tag `v17` was numbered before anyone noticed that the zip series
had already reached v18, so it belongs to neither new series.  It marks the any-of resource
rule and the documented register design decisions (commit 3d6dfae).

**Two rules to remember before you do anything else:**

1. **The master database is `mms_register.db` at the root of this repository. Replace it only on purpose.** Nothing in
   the toolkit rebuilds it from a workbook. The old migration scripts live in the
   `migration\` folder and write only to `migration_out\`, so they cannot overwrite the
   master (section 7). The one way to damage the master is to copy an older database file
   over it by hand, so before you do that, take a backup.
2. **Every change follows the same routine: backup, change, check, commit, export.** To undo
   a change that is not yet committed, run `git restore mms_register.db`, or copy a backup
   file from `out\backups` over `mms_register.db`.  Git history is the backup of record.

## 2. Setup (about five minutes)

**Requirements:** Python 3.9 or later and the `openpyxl` package. The database tools use
Python's built-in `sqlite3`. For browsing the database by hand, install the free
[DB Browser for SQLite](https://sqlitebrowser.org/) (see the end of this section).

* **Windows:** install Python from <https://www.python.org/downloads/> (tick "Add
  python.exe to PATH" in the installer), then run `pip install openpyxl` in PowerShell.
* **Mac:** open Terminal (Applications, then Utilities, then Terminal) and run
  `python3 --version`. If it prints 3.9 or higher, you are set. If the command is missing or
  the version is older, install Python from <https://www.python.org/downloads/> (the macOS
  installer) or, if you use Homebrew, run `brew install python`. Then install openpyxl:

  ```
  python3 -m pip install openpyxl
  ```

  If that prints an `externally-managed-environment` error (common with Homebrew's
  Python), use a virtual environment instead. Run these three commands from inside the
  toolkit folder (step 1 below shows how to get there):

  ```
  python3 -m venv venv
  source venv/bin/activate
  python3 -m pip install openpyxl
  ```

  Your prompt now starts with `(venv)`. Each time you open a new Terminal window, run
  `source venv/bin/activate` from the toolkit folder before the other commands in this README.

1. Get the repository and open a command window in it.  The toolkit and the database
   arrive together, because the database is tracked in git.  Keep the clone outside OneDrive,
   SharePoint, and any other synced folder.
   * **Windows:** in PowerShell, run
     `git clone https://github.com/gmmoran-kgm/hover-controls-scenario-db C:\github\hover-controls-scenario-db`
     (the repository is private, so the GitHub account needs access), then
     `cd C:\github\hover-controls-scenario-db`.
   * **Mac:** open Terminal and run
     `git clone https://github.com/gmmoran-kgm/hover-controls-scenario-db ~/github/hover-controls-scenario-db`.
     Then type `cd ` (the letters c and d, then one space), drag the
     `hover-controls-scenario-db` folder from Finder into the Terminal window, and press
     Return.  Type `ls` and press Return.  You should see `README.md`, `check_integrity.py`,
     and `mms_register.db` in the list.  If you do not, Terminal is not in the right folder.
2. Create a folder named `out` inside it (if it is not already there).  It is gitignored and
   holds exported workbooks and session backups.  Make it in File Explorer or Finder, or type
   `mkdir out` (this works in both PowerShell and Terminal).
3. Leave the database alone.  `mms_register.db` is already at the root of the folder and is the
   document of truth.  Do not copy another database over it.  On a Mac, Finder can hide file
   extensions, so confirm the name by typing `ls` in Terminal: you should see `mms_register.db`,
   not `mms_register`.
4. If you will commit changes, install the commit hook once per clone.  `.git/hooks/` is not
   tracked, so cloning does not install it:

   ```
   Windows:  Copy-Item tools\pre-commit .git\hooks\pre-commit
   Mac:      cp tools/pre-commit .git/hooks/pre-commit
   ```

   The hook runs `tools/dump_db.py` and stages `fingerprint/mms_register.sql`, so the dump
   always matches the database.  It calls `python`, so on a Mac activate the virtual
   environment first (it provides `python`).  The Mac steps have not been tested on a real Mac.
5. Run the check:

   ```
   Windows:  python .\check_integrity.py
   Mac:      python3 ./check_integrity.py
   ```

   It should end with `Clean:` followed by the scenario count and `no structural problems
   found` (610 scenarios on 22 December 2026).  The check reports no escalation flag
   disagreements.  MG-SCN-196 and MG-SCN-212 used to appear there as two deliberate
   exceptions; the flag was set to Yes on 11 December 2026.
6. Make a workbook:

   ```
   Windows:  python .\export_excel.py out\my_copy.xlsx
   Mac:      python3 ./export_excel.py out/my_copy.xlsx
   ```

   Nothing else is needed for this step: no reference workbook, no other files. The
   workbook design ships inside the package (`templates\style_template.pkl`).

   Open the workbook in Excel (Excel for Mac works the same way). You should see:
   * It opens on the **README & Navigation** tab.
   * On **Scenario Register**: filter arrows on the header row, colored Severity and
     Likelihood Tier cells, a dropdown in the Severity column, and small group buttons above
     the column letters (the columns are grouped so they can be collapsed). The zoom is 70%.
   * Every scenario in your database, including any you added, with the same colors,
     dropdowns, and filters as the rest.

You do **not** need `tabs.pkl`, the original Excel workbook, or any change to
`config.py`. `config.py` only matters for `capture_template.py` and the migration scripts,
which you will not normally run.

### SQLite and DB Browser, in plain terms

*This part is optional background. To go straight to the everyday commands, skip to
section 3.*

**SQLite** is the format of the database file. `mms_register.db` is a single ordinary file
that holds all the register's data as **tables**: think of a workbook whose tabs are
linked to each other so that each fact is stored only once. There is no server, no
account, and nothing to install beyond what Python already includes. You copy it, back it
up, and send it like any other file. It has 31 tables (one row per scenario, per signal,
and so on) and 7 **views**. A view is a table that is computed live from the others (for
example, which configurations a scenario applies to), so it can never be out of date.

**DB Browser for SQLite** is a free program that opens that file and shows its tables as
grids, the way Excel opens a workbook. You can sort, filter, read, and edit cells in it. It
is optional: every everyday task in this toolkit works without it. You need it only to look
around or to make a small manual change.

**Install it** (once): go to <https://sqlitebrowser.org/>.

* **Windows:** download the "Standard installer for 64-bit Windows" and run it. No settings
  need changing.
* **Mac:** download the macOS version (a `.dmg` file), open it, and drag DB Browser for SQLite
  into your Applications folder. (If you use Homebrew, `brew install --cask
  db-browser-for-sqlite` does the same.) The first time you open it, macOS may say it cannot
  verify the developer. In Applications, Control-click (or right-click) the app, choose
  **Open**, and then choose **Open** again. The menus and tabs are the same as on Windows.

**A five-minute first look:**

1. Start DB Browser for SQLite. Use **File, Open Database Read Only** and choose
   `mms_register.db`. (Read only means you cannot change anything by accident.)
2. Click the **Browse Data** tab. Use the **Table** drop-down at the top left to pick
   `scenarios`. You see all 610 scenarios as rows.
3. Click a column header to sort. Type in the small filter box above a column to search
   it (type `gearbox` above `scenario_title` to see the 13 gearbox scenarios).
4. Pick other tables from the drop-down: `signals`, `scenario_signals`, `configurations`.
   Views such as `v_scenario_configs` are in the same list.
5. The **Database Structure** tab lists every table and view with their columns.

**Four words of SQL.** Reading and changing the database uses a small language called SQL.
You do not need to learn it; `UPDATING_GUIDE.md` gives ready-made recipes. The four words
are:

| Word | What it does | Changes data? |
|---|---|---|
| `SELECT` | Looks at data | No, never |
| `UPDATE` | Changes values in existing rows | Yes |
| `INSERT` | Adds a new row | Yes |
| `DELETE` | Removes rows | Yes |

**The safety rules for SQL, in one place:**

* Every `UPDATE` and `DELETE` needs a **`WHERE`** that names the rows. Without it the
  change applies to every row in the table. (Tested: an `UPDATE` on `scenarios` with no
  `WHERE` reports 610 rows affected; with `WHERE scenario_id = 'MG-SCN-599'` it reports 1.)
* **Preview first.** Run a `SELECT` with the same `WHERE`, look at the rows it returns, and
  only then run the `UPDATE`. The "rows affected" count after an `UPDATE` should match.
* Changes in DB Browser are **pending until you press Write Changes** (Ctrl+S on Windows,
  Cmd+S on a Mac). **Revert
  Changes** throws them away. If a count looks wrong, press Revert Changes.
* Run `python .\backup_db.py` (Mac: `python3 ./backup_db.py`) before any manual edit, and
  close DB Browser before you run any of the toolkit's scripts.

## 3. What do I want to do?

Both forms are shown. (The same commands, with their options, are in the table in "Windows and
Mac" near the top of this file.)

| Task | Windows (PowerShell) | Mac (Terminal) | Detail |
|---|---|---|---|
| Check the database is sound | `python .\check_integrity.py` | `python3 ./check_integrity.py` | Section 5 |
| Make an Excel workbook | `python .\export_excel.py out\name.xlsx` | `python3 ./export_excel.py out/name.xlsx` | Section 5 |
| Add new scenarios or signals | Fill in CSV files, then `python .\add_scenarios.py` (preview) and `python .\add_scenarios.py --apply` | Fill in CSV files, then `python3 ./add_scenarios.py` (preview) and `python3 ./add_scenarios.py --apply` | `UPDATING_GUIDE.md` section 3 |
| Edit existing content | `python .\backup_db.py`, then edit in DB Browser for SQLite | `python3 ./backup_db.py`, then edit in DB Browser for SQLite | `UPDATING_GUIDE.md` section 4 |
| Undo a change | `Copy-Item out\backups\NAME.db mms_register.db -Force` | `cp out/backups/NAME.db mms_register.db` | `UPDATING_GUIDE.md` section 6 |
| Look around inside the database | Open `mms_register.db` in DB Browser for SQLite | Open `mms_register.db` in DB Browser for SQLite | `DATABASE_GUIDE.md` section 10 |
| Change the look of the workbook | `python .\capture_template.py` | `python3 ./capture_template.py` | Section 6 |

The routine for any change is the same: **backup, change, check, export.**

### Adding scenarios: the short version

**Try the examples first.** A dry run builds the new content in a throwaway copy and
prints a report. It changes nothing, so you can run it as often as you like:

```
Windows:  python .\add_scenarios.py --scenarios inputs\EXAMPLE_new_scenarios.csv --signals inputs\EXAMPLE_new_signals.csv
Mac:      python3 ./add_scenarios.py --scenarios inputs/EXAMPLE_new_scenarios.csv --signals inputs/EXAMPLE_new_signals.csv
```

The report lists what would be added and marks each text field `[new]` (from your CSV)
or `[inherited]` (copied from the base scenario).

**Then add your own:**

1. Open `inputs\new_scenarios.csv` in Excel (it has only the header row). Add one row per
   new scenario. Each row needs a base scenario to copy from (`clone_from`, for example
   `MG-SCN-166`), a title, a trigger, a likelihood score, a severity, and an involvement
   level. Any text you leave blank is inherited from the base. Save as **CSV UTF-8** (in
   Excel, on Windows or Mac: File, Save As, then the file format "CSV UTF-8 (Comma delimited)").
   The base scenario must have the **same resource profile** as the new one (Wind only,
   PV only, and so on), because the new scenario inherits its resource requirements and
   its configuration lists from the base.
2. Preview: `python .\add_scenarios.py` (Mac: `python3 ./add_scenarios.py`)
3. Close DB Browser for SQLite if it is open, then apply: `python .\add_scenarios.py --apply`
   (Mac: `python3 ./add_scenarios.py --apply`).
   It saves a backup in `out\backups\` first and changes nothing if any check fails.
4. Check and export: `python .\check_integrity.py`, then
   `python .\export_excel.py out\<name>.xlsx`. (Mac: `python3 ./check_integrity.py`, then
   `python3 ./export_excel.py out/<name>.xlsx`.)
5. Empty `inputs\new_scenarios.csv` back to its header row (or move it elsewhere) so an old
   file is not used again by mistake.

New signals use a second file, `inputs\new_signals.csv`. The column-by-column
explanation, how to choose a base scenario, and every message you may see are in
`UPDATING_GUIDE.md` section 3.

## 4. Folder layout

Paths are shown with Windows backslashes. On a Mac the separators are forward slashes
(`out/backups/`).

```
hover-controls-scenario-db\
  mms_register.db                                     THE DOCUMENT OF TRUTH (tracked in git)
  README.md  UPDATING_GUIDE.md  DATABASE_GUIDE.md      the guides
  AGENTS.md  CLAUDE.md                                 ground rules for anyone, human or agent
  config.py                                           settings (paths); rarely edited
  check_integrity.py  export_excel.py                 everyday tools
  add_scenarios.py  backup_db.py                      tools for changing the database
  capture_template.py                                 only if the workbook design changes
  mapping.py  views.sql                               shared code and the view definitions
  fingerprint\mms_register.sql                        complete text dump, regenerated at every commit
  tools\                                              dump_db.py and the pre-commit hook
  history\                                            the design record: logical model and ETL versions
  migration\                                          the one-time migration code (section 7);
                                                      writes only to migration_out\
  inputs\                                             CSV files for add_scenarios.py, plus two EXAMPLE files
  templates\                                          the workbook design and a header list (used by the exporter)
  reference\                                          the schema and column_map.csv: where each original workbook column went
  out\                                                derived and gitignored: exported workbooks, backups\,
                                                      change_log.txt
  migration_out\                                      created only if you run the migration code
```

## 5. The everyday tools

**`check_integrity.py`** checks every scenario currently in the database, whatever its
origin: foreign keys and overall integrity; exactly one row in each table that needs
exactly one; a complete state machine; at least one assigned signal; a non-empty
computed list of applicable configurations; the six register rules listed in
`DATABASE_GUIDE.md`; valid signal resource classes; that the
standards that apply to all scenarios are linked to every scenario; and that any stored
Verification ID overrides match real rows. It needs only the database. Run it after every
change. It prints `PROBLEM:` lines for anything wrong, and `add_scenarios.py` uses it to
refuse to apply content that fails. To check a different database file, give its path:
`python .\check_integrity.py path\to\other.db` (Mac: `python3 ./check_integrity.py path/to/other.db`).

**`export_excel.py`** writes the Excel workbook from the database. Give it a file name
(Windows: `python .\export_excel.py out\20261006_v14_4_Microgrid_Controls_Scenario_Register.xlsx`;
Mac: `python3 ./export_excel.py out/20261006_v14_4_Microgrid_Controls_Scenario_Register.xlsx`)
or it writes `out\regenerated_register.xlsx`. The workbook has the same 21 tabs, the
same layout, colors, filters, dropdowns, and conditional formatting as the original (section 6),
the Dashboard with its live formulas and chart, and the one cell comment on Scenario Register.
Every computed value is generated fresh from the database.

**`add_scenarios.py`** adds new scenarios, and new signals if needed, from CSV files.
It is a dry run unless you add `--apply`, it validates everything before touching the
database, it saves a timestamped backup before replacing the database, and it logs what
it added. Full instructions are in `UPDATING_GUIDE.md`.

**`backup_db.py`** saves a timestamped copy of the database to `out\backups\`. Run it
before any manual edit.  It is a safety net within a working session.  Git history is the
backup of record, so commit after each batch of changes (see `AGENTS.md`).

## 6. How the workbook gets its look, and changing it

`export_excel.py` writes the data, and a design template supplies everything else. The
template ships in `templates\style_template.pkl`. It was captured from the original v13.0
workbook, and it holds:

* **Styles:** the exact style of every header cell (they differ by column, for example the
  group colors on Scenario Register), the style of every data column, fonts, borders, wrapping
  and alignment, plus row heights, column widths, and the collapsible column groups.
* **Features:** the column filters, the dropdown lists (Severity, Likelihood Tier, and the
  signal matrix's Required? column), the conditional formatting on Scenario Register (severity
  and likelihood colors), zoom levels, page setup, frozen panes, and tab colors.
* **The narrative tabs** (README, Dashboard with its formulas and chart, Design Basis, the
  divider tabs, and Likelihood Methodology), reproduced exactly, and the one cell comment on
  Scenario Register.

Two things the exporter does on purpose:

* **Ranges follow the data.** In the original, the filters, dropdowns, and color rules stop a
  few rows short of the last row (the Severity dropdown ends at row 501 on a sheet that runs to
  row 599). The exporter stretches them to cover every row, including scenarios you add, and
  makes each filter span every header column.
* **Inconsistent rows are made consistent.** In a few tabs the original has rows that were
  formatted differently from the rest of their column (missing borders, different wrapping),
  left over from earlier edits. Every data cell takes its column's usual style. Row heights,
  header styles, and cell values are reproduced exactly.

The workbook opens on the README & Navigation tab.

If you change the look of a workbook and want future exports to match it, point
`WORKBOOK_PATH` in `config.py` at that workbook and run `python .\capture_template.py` (Mac: `python3 ./capture_template.py`). That
overwrites the template; it needs only the workbook, not the database. On a Mac, write the
path in the usual Mac form inside ordinary quotes, for example
`WORKBOOK_PATH = "/Users/yourname/Documents/20260930_v13_0_Microgrid_Controls_Scenario_Register.xlsx"`
(the file ships with a Windows path, which begins with `r"C:\`). Normal content changes
never require this. If `export_excel.py` reports that it cannot read the template (for
example after a Python upgrade), run `capture_template.py` against the original v13.0
workbook to create a fresh one.

## 7. The migration code (folder `migration\`)

The `migration\` folder holds the code that originally built the database from the v13.0
workbook: `run_all.py`, `extract_tabs.py`, `build_db.py`, `make_db.py`, and `validate.py`.
You do not use it in normal work.

**It cannot damage the master database.** Every script in that folder is switched, before
it does anything else, to read and write only in a folder called `migration_out\`. The
master database at `mms_register.db` is never touched, and `make_db.py` refuses to write
there even if asked.

It is kept because it is useful in two ways:

* **Recovery.** If the master database and all of its backups were ever lost, the code can
  rebuild a database from any workbook that `export_excel.py` produced. This was tested:
  a database rebuilt from the v14.2 workbook matched the master in all 31 tables.  The lossless route is the
  dump: `python tools/dump_db.py --check` rebuilds a database from `fingerprint/mms_register.sql`
  and compares it with the master, and git history holds every earlier version.  The migration
  code is the last resort.
* **Record.** It is the complete, runnable record of how every original workbook column was
  mapped (see also `reference\column_map.csv`), and `migration\build_db.py` defines the schema.

`migration\README_MIGRATION.md` gives the steps. In short: set `WORKBOOK_PATH` in
`config.py` to the workbook, run `python .\migration\run_all.py` (Mac: `python3 ./migration/run_all.py`), check the result with
`python .\check_integrity.py migration_out\mms_register.db` (Mac: `python3 ./check_integrity.py
migration_out/mms_register.db`), and copy it over `mms_register.db` only if you truly mean to
replace the master.

`migration\validate.py` compares a rebuilt database with the workbook it was built from. It
is part of the migration run and is not needed for everyday work.

## 8. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `Database not found: mms_register.db` | The command was run outside the repository folder, or the database file is missing or renamed.  Change into the repository folder (section 2, step 1).  To get the committed database back, run `git restore mms_register.db`.  On a Mac, check the name with `ls`, because Finder can hide the extension. |
| `PermissionError` or `Could not replace the database` | DB Browser for SQLite (or Excel, or another program) has the file open. Close it and run again. Nothing was changed. (A Mac rarely blocks this, but still close DB Browser first, or it keeps showing the old file.) |
| `check_integrity.py` prints `PROBLEM:` | Read the line; it names the table and the scenarios. If you just made a change, restore the backup (`UPDATING_GUIDE.md` section 6) or ask Claude to look. |
| `add_scenarios.py` lists problems and says nothing was changed | Fix the CSV as described and run again. `UPDATING_GUIDE.md` section 3.8 explains each message. |
| A CSV shows odd characters (for example the degree sign) | Save the CSV from Excel as "CSV UTF-8". Plain CSV is also read, but UTF-8 is safest. |
| `export_excel.py` says `No such file ... style_template.pkl` | Run it from inside the repository folder, which contains `templates\`. |
| `export_excel.py` says `Could not read the workbook design template` | Set `WORKBOOK_PATH` in `config.py` to the original v13.0 workbook and run `python .\capture_template.py` (Mac: `python3 ./capture_template.py`) (section 6). |
| A script in `migration\` says `tabs.pkl` is missing | Run `python .\migration\run_all.py` (Mac: `python3 ./migration/run_all.py`), which creates it in `migration_out\`. These scripts are not needed for everyday work. |
| Mac: `command not found: python` | Type `python3` instead of `python` (section "Windows and Mac"). |
| Mac: a script fails with `[Errno 2] No such file or directory` | Terminal is not in the toolkit folder. Repeat step 1 of section 2 (type `cd `, drag the folder in, press Return) and check that `ls` shows `README.md`. |
| `ModuleNotFoundError: No module named 'openpyxl'` | openpyxl is not installed for this Python (section 2, Requirements). If you made a virtual environment on a Mac, run `source venv/bin/activate` first. |
| Mac: `externally-managed-environment` when installing openpyxl | Use the virtual environment commands in section 2, Requirements. |
| Mac: DB Browser will not open ("cannot verify the developer") | Control-click the app in Applications, choose Open, then Open again (section 2). |

## 9. Background and history

* The migration found and fixed many defects in the original workbook; the reasoning
  is in `20260928_MMS_Register_Database_Design_Draft1.md` and
  `20260930_MMS_Register_Database_Design_Addendum_v13_0.md`, delivered separately.
* Release v14.0 added the 13 gearbox scenarios. Their setpoints are marked "TBD,
  pending OEM specification" and tracked as Open Item OI-011.
* Release v14.1 fixed one error in the v14.0 export: the 500 Verification and Test Case
  IDs for MG-SCN-501 to 528 and 539 to 558 (form `VER-MG-SCN-501-CFG-01`) had been decided
  to stay as they were, but v14.0 had changed them. They were stored in the table
  `verification_id_overrides` and exported unchanged. The same release made the exporter
  independent of `tabs.pkl` and added `add_scenarios.py`, `backup_db.py`, and this documentation.
* Release v14.2 standardized those 500 IDs (decision of 2026-10-05). Every Verification ID
  and Test Case ID now follows `VER-MG-<scenario number>-CFG-<nn>` and
  `TC-MG-<scenario number>-CFG-<nn>`, for example `VER-MG-501-CFG-01`. The table
  `verification_id_overrides` is still in the database but is empty; it remains available
  for any future exception. A crosswalk from the old IDs to the new ones is delivered
  separately (`20261005_Verification_ID_Crosswalk_v14_1_to_v14_2.xlsx`) for anyone who
  received a workbook that used the old form.
* Release v14.3 found and fixed one gap in the database: two Standards Crosswalk rows apply to
  every scenario, but the 13 gearbox scenarios had not been linked to them in the table
  `standard_scenario_links`. The links were added, `add_scenarios.py` now adds them for every
  new scenario, and `check_integrity.py` checks for them. No exported workbook changed. The same
  release moved the migration code into the `migration\` folder (writing only to
  `migration_out\`) and let `check_integrity.py` check any database file.
* Release v14.3 (workbook) also corrects a gap found in a closing audit against the man-made
  v13.0 workbook. Every earlier exported workbook (v13.1 to v14.2) had the right data but lacked
  the original's column filters, dropdown lists, conditional formatting, collapsible column groups,
  zoom levels, borders, per-column header colors, and per-row heights, because the design template
  only captured values and a few basic styles. The template and the exporter were rebuilt to
  capture and reproduce all of them. No data changed.
* Toolkit v17 added the Mac instructions to this README (the "Windows and Mac" section and the
  Mac steps in section 2 and in troubleshooting). No script changed. It also removes a stray
  log file (`capture.log`) that had been left in the top folder of v15 and v16.
* Toolkit v18 made all four documents Windows and Mac specific: every command, keyboard shortcut,
  install step, and undo command in `README.md`, `UPDATING_GUIDE.md`, `DATABASE_GUIDE.md`, and
  `migration\README_MIGRATION.md` is now shown for both. No script changed.
* The toolkit entered git on 2026-12-18 as an import of the 2026-10-06 snapshot (commit 39f6fd7).
  Tag `v17` (commit 3d6dfae, 2026-12-18) added the any-of resource rule and the register design
  decisions; AGENTS.md and CLAUDE.md followed (7167509), then the design record in `history\`
  (b70855f).  On 2026-12-21 the database moved into the repository root and became the tracked
  document of truth, with a text dump regenerated at every commit (1e0c40a).  On 2026-12-22 this
  README and the three other guides were brought into line, and the two prefixed tag series
  described in section 1 were adopted.
* Toolkit v19 (2026-12-22) added six register rules to `check_integrity.py`: configuration lists
  in states, transitions, and S2 sentences; an exit from S5 for a successful response; equipment
  names; and no S4 command at involvement 1 or 2.
