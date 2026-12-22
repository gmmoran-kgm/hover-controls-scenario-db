# Updating the register: adding scenarios and editing content

This guide explains how to change the MMS Controls Scenario Register now that the
database is the master copy. It covers adding new scenarios and signals, editing
existing content, and undoing a mistake. It assumes you have read the first two
sections of `README.md` (what the toolkit is, and where the current database file
goes).

### Windows and Mac

Commands are shown in both forms: **Windows (PowerShell)** and **Mac (Terminal)**. A Mac uses
`python3` where Windows uses `python`, and forward slashes where Windows uses backslashes. A path
written in running text, such as `out\backups`, uses Windows backslashes; on a Mac it is
`out/backups`. Keyboard shortcuts differ the same way (Ctrl on Windows, Cmd on a Mac).
Open PowerShell or Terminal in the toolkit folder first; `README.md` section 2 shows how.

## 1. Ground rules

1. **The database is the master. Excel is an output.** Content changes are made in
   the database. The Excel workbook is regenerated from it whenever you want a copy.
   Editing a regenerated workbook by hand does not change the database, and the next
   export will overwrite those edits.
2. **Replace `mms_register.db` only on purpose.** The old migration code lives in the
   `migration\` folder and writes only to `migration_out\`, so it cannot overwrite your
   database. The one way to lose work is to copy an older database file over the master by
   hand, so back up first.
3. **Backup, change, check, commit, export.** Every change follows the same routine
   (section 2). The tools make the backup for you when they can; for manual edits you
   run `backup_db.py` first.
4. **Close DB Browser for SQLite before running `add_scenarios.py --apply`.** Windows
   will not let one program replace a database file that another program has open. A Mac
   does not block this, but DB Browser would keep showing the old file, so close it there too.
5. **New content is draft content.** Scenario text copied from a base scenario or
   written quickly is a starting point for engineering review, the same as the rest of
   the register. The dry-run report shows which text was inherited so you know what to
   review.

## 2. The standard routine

**Windows (PowerShell):**

```
python backup_db.py                 (only for manual edits; add_scenarios --apply does its own)
...make the change...
python check_integrity.py           (must end with "Clean")
python tools\dump_db.py             (regenerates the text dump)
git diff fingerprint\               (review: one line per changed row)
git add mms_register.db
git commit -m "register: what changed"
python export_excel.py out\20261006_v14_4_Microgrid_Controls_Scenario_Register.xlsx
```

**Mac (Terminal):**

```
python3 backup_db.py                (only for manual edits; add_scenarios --apply does its own)
...make the change...
python3 check_integrity.py          (must end with "Clean")
python3 tools/dump_db.py            (regenerates the text dump)
git diff fingerprint/               (review: one line per changed row)
git add mms_register.db
git commit -m "register: what changed"
python3 export_excel.py out/20261006_v14_4_Microgrid_Controls_Scenario_Register.xlsx
```

`check_integrity.py` looks at every scenario in the database: foreign keys, one row in
each table that needs exactly one, a complete state machine, at least one signal, a
non-empty computed list of applicable configurations, six register rules (see "Register
rules" in `DATABASE_GUIDE.md`), and a few more checks.  It used to
list `MG-SCN-196` and `MG-SCN-212` under "escalation flag consistency" as two deliberate
decisions; the flag was set to Yes on 11 December 2026, so the section now reports no
disagreements.

Commit after each batch of changes, with the message form `register: what changed`.  The
commit hook regenerates the dump at commit time; running `tools/dump_db.py` first lets you
review the diff before committing.  Pushing is a separate step (`AGENTS.md`).

## 3. Adding new scenarios with `add_scenarios.py`

### 3.1 How it works

You describe what is new in a CSV file that you can edit in Excel. For each new
scenario you also name an existing scenario to use as the **base** (the column
`clone_from`). The script copies everything about the base scenario (the state
machine and transitions, the logic patterns, the signal list, the placement text, the
verification template, and every text field you did not supply) and renumbers it for
the new scenario. Then your own text replaces the matching fields.

Everything that is computed works itself out afterward: the applicable configurations,
the state path and length, the likelihood tier, the verification rows for every
applicable configuration, the Verification IDs, the Dashboard counts. You never type
those.

The script is safe by design:

* By default it is a **dry run**. It builds the new content in a throwaway copy of the
  database, runs the integrity check on that copy, prints a full report, and changes
  nothing.
* Only `--apply` changes your database, and only if the check on the copy came back
  clean. Just before replacing the database it saves a timestamped backup in
  `out\backups\` and adds a line per new scenario to `out\change_log.txt`.
* If anything in your CSV is wrong, it lists every problem at once and changes nothing.

### 3.2 Choosing a base scenario

The new scenario inherits its **resource requirements** (which of Wind, PV, BESS, and
Genset it needs) and its **site-wide configuration list** from the base scenario. So the
base must have the same resource profile as the new scenario.

| New scenario is about | Good base |
|---|---|
| A wind turbine component fault or condition-monitoring event | `MG-SCN-166` (Bearing temperature high) or `MG-SCN-598` (Gearbox oil temperature high) |
| A scheduled wind turbine maintenance event | `MG-SCN-181` (Turbine blade repair scheduled) or `MG-SCN-607` (Gearbox oil change / service due) |
| Something involving other resources | Find a scenario with the same resource profile (query below) |

To list every scenario that requires exactly Wind and nothing else (change the
`'Yes'` and `<>'Yes'` conditions for other combinations), open the database in DB
Browser for SQLite, go to the Execute SQL tab, and run:

```sql
SELECT s.scenario_id, s.scenario_title
FROM scenarios s JOIN scenario_resources r ON r.scenario_id = s.scenario_id
WHERE r.wind_required = 'Yes' AND r.pv_required <> 'Yes'
  AND r.bess_required <> 'Yes' AND r.genset_required <> 'Yes'
  AND s.bms_applicable = 'No'
ORDER BY s.scenario_id;
```

A base cannot be a BMS scenario (MG-SCN-539 to 558); those have a different state
machine and extra tables. The script refuses them and says why.

### 3.3 The columns of `new_scenarios.csv`

The first row of the file must contain these column names (the file
`inputs\new_scenarios.csv` already has them). Column order does not matter. Leave a
cell blank to inherit that field from the base scenario.

| Column | Required | What it is | Where it ends up |
|---|---|---|---|
| `clone_from` | Yes | ID of the base scenario, for example `MG-SCN-166` | (selects what is copied) |
| `title` | Yes | Scenario title. Must not match an existing title. | Scenarios; the S1 state text; the HMI message |
| `trigger` | Yes | Scenario description / trigger | Scenario description |
| `likelihood_score` | Yes | A number from 0 to 100 | Likelihood score (the tier is computed from it) |
| `severity` | Yes | Must be an existing value: Operational, Moderate, High, Critical, or Catastrophic | Potential severity |
| `involvement_level` | Yes | 1, 2, or 3 | MMS involvement level |
| `detection_inputs` | No | Signals or data the MMS watches, as a semicolon-separated phrase | Primary detection inputs; detection trigger; historian tags; verification stimulus |
| `response_objective` | No | What the MMS response is meant to achieve | Typical MMS response objective |
| `decision_area` | No | MMS logic / decision area | MMS logic / decision area |
| `initial_mms_action` | No | First MMS action | Initial MMS action; verification expected response |
| `dispatch_action` | No | Dispatch / control action | Dispatch / control action |
| `protection_action` | No | Protection / safety action | Protection / safety action |
| `alarm_text` | No | Alarm / notification text | Alarm / notification; verification expected alarm |
| `fallback_action` | No | Fallback action | Fallback action |
| `key_timers_text` | No | Text for the Key Timers field. Any `TS-###` in it must exist in Timers & Setpoints. | Key timers; the scenario-to-timer links |
| `alarm_priority` | No | HMI alarm priority, for example `High`, `Moderate`, `Event only` | Alarm priority |
| `extra_signals` | No | Signals to add beyond the base scenario's list, separated by semicolons. Each entry is a signal ID (`SIG-176`) or an exact signal name. | Scenario-to-signal links |

If your CSV contains a column name that is not in this table, the script stops and
lists the allowed names.

### 3.4 Step by step

To watch the tool work before you use it for real, run the two example files as a dry
run. Nothing in your database changes:

```
Windows:  python add_scenarios.py --scenarios inputs\EXAMPLE_new_scenarios.csv --signals inputs\EXAMPLE_new_signals.csv
Mac:      python3 add_scenarios.py --scenarios inputs/EXAMPLE_new_scenarios.csv --signals inputs/EXAMPLE_new_signals.csv
```

Then, for your own scenarios:

1. Open `inputs\EXAMPLE_new_scenarios.csv` in Excel to see two filled-in rows. Copy
   its first (header) row into a new sheet, or start from `inputs\new_scenarios.csv`
   (header only).
2. Fill in one row per new scenario. Save as **CSV UTF-8** (Excel on Windows or Mac:
   File, Save As, file format "CSV UTF-8 (Comma delimited)") to `inputs\new_scenarios.csv`. Plain
   "CSV (Comma delimited)" also works; the script reads both.
3. If the new scenarios need new signals, create them first (section 3.5).
4. Run the dry run:

   ```
   Windows:  python add_scenarios.py
   Mac:      python3 add_scenarios.py
   ```

5. Read the report (section 3.6). If something is wrong, edit the CSV and run the dry
   run again. Nothing has changed yet, so you can repeat this as often as you like.
6. When the report looks right, close DB Browser for SQLite if it is open, then:

   ```
   Windows:  python add_scenarios.py --apply
   Mac:      python3 add_scenarios.py --apply
   ```

7. Run `python check_integrity.py` and then `python export_excel.py out\<new name>.xlsx`
   (Mac: `python3 check_integrity.py` and then `python3 export_excel.py out/<new name>.xlsx`).
8. Empty `inputs\new_scenarios.csv` back to its header row, or move it somewhere else.
   Running `--apply` a second time with the same CSV is refused (the titles already
   exist), but an old CSV left in the folder is an easy way to be confused later.

To use files in other locations: `python add_scenarios.py --scenarios C:\path\my.csv
--signals C:\path\mysignals.csv`. On a Mac: `python3 add_scenarios.py --scenarios /Users/you/my.csv
--signals /Users/you/mysignals.csv`.

### 3.5 Adding new signals first: `new_signals.csv`

If a scenario needs a sensor or data point that is not in the Signal & Interface
Register, add it first. Each row clones an existing signal and overrides what you
supply. The ID is assigned automatically (the next free `SIG-###`).

| Column | Required | What it is |
|---|---|---|
| `clone_from` | Yes | An existing signal ID to copy from, ideally a similar signal (for example another turbine sensor) |
| `signal_name` | Yes | The new signal's name. Must not already exist. |
| `signal_category`, `data_type`, `units_values`, `notes` | No | Descriptive fields |
| `resource_class` | No | Must be an existing class (for example `Wind / VAWT`). Leave blank to inherit. |

Any other column of the `signals` table (see `reference\column_map.csv`) can also be
used as a column name. The resource class matters: it decides which configurations the
signal applies to. A turbine sensor must stay in `Wind / VAWT` so it narrows to
configurations that have a turbine.

You then refer to the new signal in `new_scenarios.csv` by its exact name in
`extra_signals`, so you do not need to know the ID in advance. See
`inputs\EXAMPLE_new_signals.csv` for a working example.

### 3.6 Reading the dry-run report

```
WHAT WOULD BE ADDED
  signal SIG-176  Gearbox oil sample analysis result  [Wind / VAWT]  (cloned from SIG-168)

  MG-SCN-611  Gearbox oil sampling due
      base scenario: MG-SCN-607 (Gearbox oil change / service due)
      applicable configurations: 16 | states: 9 | signals: 80 (+1 beyond the base) | verification rows: 16
      typical_mms_response_objective     [new] Collect the scheduled gearbox oil sample on time...
      dispatch_control_action            [inherited from MG-SCN-607] No immediate dispatch change...
```

* The counts show what the database computed for the new scenario. The number of
  applicable configurations should match what you expect for its resources. A scenario
  needing Wind only should show 16, the same as the turbine scenarios.
* Each narrative field is marked `[new]` (from your CSV) or `[inherited from ...]`.
  Read the inherited ones and ask whether they still make sense for your new scenario.
* A `WARNING` line means inherited text still contains the base scenario's title. For
  example, cloning a bearing scenario and not rewriting the dispatch text can leave the
  word "bearing" in a gearbox scenario. Supply new text for those columns.
* The last lines say whether the integrity check on the new content was clean and
  whether the run was a dry run.

### 3.7 What is copied unchanged from the base scenario

The state machine text (S0 to S9), all transition text, the placement and BTM/FTM text,
the substitution text, the verification template, the logic patterns, the signal list,
the state-level applicable-configuration lists, and any narrative field you leave
blank. For nearly every scenario in this register the state machine and transitions are
identical boilerplate, so this is almost always the right behavior. The state-level and
site-wide configuration lists are engineering decisions that belong to the resource
profile, which is why the base must match.

### 3.8 Common messages and what they mean

| Message | Meaning and fix |
|---|---|
| `clone_from 'MG-SCN-999' is not an existing scenario ID` | Typo or wrong number. |
| `... is a BMS scenario ...` | Choose a non-BMS base. |
| `... does not use the standard TC-MG / SM-MG / ALM-MG ID scheme` | The base has non-standard IDs; choose another. |
| `a scenario titled '...' already exists` | Titles must be unique. Also appears if you run `--apply` twice with the same CSV. |
| `severity '...' is not used anywhere in the register` | Use one of the listed existing values. |
| `extra_signals entry '...' matches no signal ID or signal name` | Check the spelling, or add the signal in `new_signals.csv`. |
| `key_timers_text mentions TS-xxx, which is not in Timers & Setpoints` | The timer ID does not exist. Add it to Timers & Setpoints first, or remove the reference. |
| `unrecognized column(s): ...` | A header is misspelled; the message lists the allowed names. |
| `Could not replace the database: another program has it open` | Close DB Browser for SQLite and run again. Nothing was changed. |

## 4. Editing existing content

### 4.1 Where does the thing I want to change live?

Each column of the old workbook went to a specific place. The file
`reference\column_map.csv` lists every original column with its treatment and target
table. The short version:

| You want to change | Table | Notes |
|---|---|---|
| Scenario title, trigger, likelihood, severity, involvement level, response objective | `scenarios` | |
| Detection trigger, initial action, dispatch, protection, alarm, fallback text | `scenario_logic` | |
| Which resources a scenario requires | `scenario_resources` | Drives applicable configurations; see 4.4 |
| HMI and alarm attributes | `scenario_hmi` | |
| BTM / FTM placement text | `scenario_placement` | |
| What a state or transition says | `scenario_states`, `transitions` | One row per state / transition |
| Which signals a scenario uses | `scenario_signals` | One row per scenario-signal pair |
| A signal's own attributes | `signals` | |
| Verification test text | `verification_specs` | One row per scenario |
| Timers and setpoints | `timers_setpoints` | |
| Assumptions and open items | `assumptions_open_items` | |
| Standards crosswalk | `standards_crosswalk` | |
| Configurations | `configurations` | Changing the list of configurations needs Claude; see section 5 |

### 4.2 How to edit with DB Browser for SQLite

1. Run `python backup_db.py` (Mac: `python3 backup_db.py`).
2. Open `mms_register.db` in DB Browser for SQLite.
3. For a single cell: go to **Browse Data**, pick the table, find the row (use the
   filter boxes under the column headers), double-click the cell, type, press Enter.
4. For anything involving several rows, or to be precise: go to **Execute SQL**, paste
   one of the recipes below, change the IDs and text, and run it (Ctrl+Enter on Windows, Cmd+Return on a Mac).
5. Press **Write Changes** (Ctrl+S on Windows, Cmd+S on a Mac). Nothing is saved to the file until you do.
6. **Close DB Browser** so it releases the file.
7. Run `python check_integrity.py`, then `python export_excel.py` (Mac: `python3 check_integrity.py`,
   then `python3 export_excel.py`).

In SQL, text goes in single quotes. If the text itself contains a single quote,
double it (`it''s`) or avoid the apostrophe.

#### Reading and changing safely: a short SQL primer

If SQL is new to you, three habits keep manual edits safe. (`README.md` has a plain-terms
overview of SQLite and DB Browser if you have not read it.)

1. **Preview, then change.** Before any `UPDATE` or `DELETE`, run a `SELECT` with the same
   `WHERE` and look at the rows it returns. For example, to see the row you are about to
   change:

   ```sql
   SELECT scenario_id, mms_involvement_level FROM scenarios WHERE scenario_id = 'MG-SCN-599';
   ```

   Then make the change with the identical `WHERE`:

   ```sql
   UPDATE scenarios SET mms_involvement_level = 3 WHERE scenario_id = 'MG-SCN-599';
   ```

2. **Check the "rows affected" message.** After you run a statement, DB Browser reports how
   many rows it changed. A single-row change should say 1. If you expected 1 and it says 610,
   you left off the `WHERE` (an `UPDATE` with no `WHERE` changes every scenario). Press
   **Revert Changes** at once; nothing has been saved.
3. **Nothing is saved until Write Changes (Ctrl+S on Windows, Cmd+S on a Mac).** Until then, Revert Changes undoes
   everything you did in the session.

Reading is always safe: a `SELECT` cannot change anything. To find the right ID or table,
filter in **Browse Data** or use the lookup queries in this guide.

### 4.3 Recipes

Change the text of a field:

```sql
UPDATE scenario_logic
SET dispatch_control_action = 'Derate the affected turbine to 50 percent output.'
WHERE scenario_id = 'MG-SCN-598';
```

Change involvement level or likelihood (the tier recomputes by itself):

```sql
UPDATE scenarios SET mms_involvement_level = 3 WHERE scenario_id = 'MG-SCN-599';
UPDATE scenarios SET likelihood_score = 66.5   WHERE scenario_id = 'MG-SCN-599';
```

Rename a scenario. The title is stored in two places, so update both. Everything else
that shows the title (the HMI message and every other tab) follows automatically:

```sql
UPDATE scenarios SET scenario_title = 'Gearbox oil temperature high (warning)'
WHERE scenario_id = 'MG-SCN-598';

UPDATE scenario_states
SET entry_action_mms_evaluation = 'Detect scenario condition: Gearbox oil temperature high (warning). Trigger is derived from the scenario register description and mapped input signals.'
WHERE scenario_id = 'MG-SCN-598' AND state_id = 'S1';
```

Link a signal to a scenario, or remove a link:

```sql
INSERT INTO scenario_signals (scenario_id, signal_id) VALUES ('MG-SCN-599', 'SIG-009');
DELETE FROM scenario_signals WHERE scenario_id = 'MG-SCN-599' AND signal_id = 'SIG-009';
```

If the database answers `UNIQUE constraint failed`, the signal is already linked.

Change a signal's attributes, or retire it:

```sql
UPDATE signals SET failure_behavior = 'Alarm and hold last good value for 10 s, then mark invalid.'
WHERE signal_id = 'SIG-168';
UPDATE signals SET status = 'Reserved' WHERE signal_id = 'SIG-175';
```

Add an open item (use the next free ID; the Dashboard count updates by itself):

```sql
INSERT INTO assumptions_open_items
 (item_id, type, topic_area, item_description, reason_impact, recommended_resolution_decision,
  status, owner, priority, due_date, impacted_tabs, impacted_scenarios, decision_required, source_tab)
VALUES
 ('OI-012', 'Open Item', 'Topic', 'What is open.', 'Why it matters.', 'Proposed resolution.',
  'Open', 'Owner', 'Medium', NULL, 'Timers & Setpoints', 'MG-SCN-598', 'Yes', 'Manual entry');
```

Add a timer or setpoint (for example when the gearbox OEM supplies real limits). The
columns of `timers_setpoints` are `param_id, parameter, applies_to, default_value,
adjustable_range, units, basis_standard_clause, applicable_scenario_family, set_by,
confirm_at, notes`. The next ID is `TS-083`. In DB Browser you can also add a row with
Browse Data, New Record. To make a scenario refer to it, put the ID in that scenario's
Key Timers text and add the link:

```sql
INSERT INTO scenario_timers (scenario_id, param_id, position) VALUES ('MG-SCN-598', 'TS-083', 1);
```

### 4.4 What updates by itself and what does not

| You change | Updates by itself | You must also update |
|---|---|---|
| A scenario's likelihood score | Likelihood tier | Nothing |
| A scenario title | HMI message, all tabs' title columns | The S1 state text (recipe above) |
| Which signals a scenario uses | Signal Register usage counts and lists, signal-matrix rows | Nothing |
| The states in `scenario_states` | Active state path, path length, fallback flag | Transitions, if you add or remove a state |
| Which resources a scenario requires (`scenario_resources`) | The scenario's applicable configurations, verification rows, DER-signal configuration lists | The stored state-level lists (`scenario_states` / `transitions` applicable and suppressed configurations) and the site-wide list (`scenarios.sitewide_signal_configs` plus `scenario_sitewide_configs`). These are stored engineering decisions, not computed. Ask Claude if you change resource requirements. |
| A signal's resource class | Which configurations it applies to | Nothing |

### 4.5 Do not type over derived values

There is nothing to type for computed values such as the applicable configurations, the
state path, or the Verification Matrix rows. They are views, which recompute every time.
If a computed value looks wrong, the cause is in the stored facts underneath it (the
resource flags, the state rows, the signal links), and that is where to fix it.

## 5. What these tools do not cover (ask Claude)

* Adding a new **configuration**, a new **resource class**, or a new **state**.
* Adding or changing **BMS** scenarios.
* **Removing** a scenario. This touches many tables in the right order. (To undo an
  addition you just made, restore the backup instead; see section 6.)
* Changing resource requirements for existing scenarios (see 4.4).
* Any change to table structure, or bulk edits across many scenarios.
* Changing the look of the Excel workbook (colors, layout, the Dashboard chart). That
  uses `capture_template.py` and is described in `README.md`.

## 6. Undoing a change

Every `add_scenarios.py --apply` and every `backup_db.py` run leaves a timestamped
file in `out\backups\`. To go back to one, close DB Browser and any other program that
has the database open, then copy the backup over the live file, for example:

```
Windows:  Copy-Item out\backups\mms_register_20261005_163458_before_add.db mms_register.db -Force
Mac:      cp out/backups/mms_register_20261005_163458_before_add.db mms_register.db
```

Anything changed after that backup was taken is lost, so note the time of the backup
you choose. `out\change_log.txt` shows when each addition was applied.

## 7. Naming exported workbooks

`export_excel.py` writes `out\regenerated_register.xlsx` unless you give a name. A
workbook name that carries the date and version, in the style of the earlier files,
keeps copies apart:

```
Windows:  python export_excel.py out\20261006_v14_4_Microgrid_Controls_Scenario_Register.xlsx
Mac:      python3 export_excel.py out/20261006_v14_4_Microgrid_Controls_Scenario_Register.xlsx
```

Raise the version number each time you issue a workbook to anyone outside the team.

## 8. Quick reference

| I want to | Windows (PowerShell) | Mac (Terminal) |
|---|---|---|
| Check the database is sound | `python check_integrity.py` | `python3 check_integrity.py` |
| Make an Excel copy | `python export_excel.py out\name.xlsx` | `python3 export_excel.py out/name.xlsx` |
| Save a backup before a manual edit | `python backup_db.py` | `python3 backup_db.py` |
| Preview adding scenarios | `python add_scenarios.py` | `python3 add_scenarios.py` |
| Add scenarios for real | `python add_scenarios.py --apply` | `python3 add_scenarios.py --apply` |
| Undo: restore a backup | `Copy-Item out\backups\NAME.db mms_register.db -Force` | `cp out/backups/NAME.db mms_register.db` |
| Browse or edit by hand | Open `mms_register.db` in DB Browser for SQLite | Open `mms_register.db` in DB Browser for SQLite |
