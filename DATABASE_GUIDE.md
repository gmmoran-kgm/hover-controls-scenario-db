# MMS Controls Scenario Register Database: Complete Guide

This document explains everything the pipeline produces and how to look at it. It
assumes no prior context beyond having this package and the current database. For how to
run the pipeline itself, see `README.md`. For the engineering reasoning behind
specific design decisions and the defects this project found along the way, see
`20260928_MMS_Register_Database_Design_Draft1.md` and
`20260930_MMS_Register_Database_Design_Addendum_v13_0.md`, delivered separately. For how to add scenarios and edit content,
see `UPDATING_GUIDE.md`. The counts in this guide are as of release v14.3 (610 scenarios, 175 signals); the first 597 scenarios
and 167 signals came from the original workbook, and the 13 gearbox scenarios (MG-SCN-598 to 610) and 8 gearbox signals
(SIG-168 to 175) were added directly to the database.

### Windows and Mac

Where a command or step differs, this guide shows both **Windows** and **Mac**. A path written in
running text, such as `out\backups`, uses Windows backslashes; on a Mac it is
`out/backups`. A Mac uses `python3` where Windows uses `python`. Keyboard shortcuts
differ the same way (Ctrl on Windows, Cmd on a Mac). `README.md` has the full explanation and a
side-by-side table of the common commands.

## 1. What this is

The MMS Controls Scenario Register started as a 21-tab Excel workbook. The migration code
(folder `migration\`) read that workbook once and built an equivalent SQLite database: the
same information, reorganized so that facts are stored once and anything that can
be computed from those facts is computed, not retyped. `export_excel.py` can then
read the database back out and produce a workbook that looks like the original but
is generated fresh, with nothing hand-typed drifting out of sync.

The database itself, `mms_register.db`, is the master copy. Sections 2 and 6 to 9 below
describe the other files the migration code produces (in `migration_out\` when you run it;
copies of the schema and the column map are also kept in `reference\`). This guide goes
through each file in the order you would naturally want to look at them.

## 2. `tabs.pkl`: the raw workbook snapshot

A Python pickle file holding every data tab exactly as read from the workbook,
before any transformation: for each of the 14 data tabs, its column headers and
every row of data. This exists so that every later step reads from this file
instead of opening the Excel workbook again, which is why running the pipeline
only touches your `.xlsx` once. You will not normally need to open this file
yourself.

## 3. `mms_register.db`: the database

This is the main product. 31 tables and 7 views, built with SQLite's foreign key
enforcement turned on, meaning the database physically cannot contain a reference
to a scenario, signal, state, or configuration that does not exist, a category of
error the original spreadsheet had no way to prevent.

### 3.1 Reference tables (10 tables)

Stable master data that rarely changes. Each one originally had its own tab in the
workbook and still does, roughly one-to-one.

| Table | Rows | What it holds |
|---|---|---|
| `configurations` | 30 | The 30 installed-resource configurations (which DERs are present, BMS integration, topology rules). Was: Configuration Master. |
| `states` | 19 | The state-machine vocabulary, S0 through S18, with their purpose and typical behavior. Was: State Definitions. |
| `logic_patterns` | 23 | Reusable MMS logic patterns referenced by scenarios. Was: Logic Pattern Library. |
| `timers_setpoints` | 82 | Timers, thresholds, and setpoints. Was: Timers & Setpoints. |
| `recovery_criteria` | 10 | Recovery-family definitions. Was: Recovery Criteria. |
| `arbitration_rules` | 6 | Control-objective priority ranking. Was: Arbitration Rules. |
| `assumptions_open_items` | 70 | Assumptions, open items, and decisions tracked against the register, including OI-009 and OI-010 added in v13.0 and OI-011 (gearbox setpoints) added in v14.0. Was: Assumptions & Open Items. |
| `standards_crosswalk` | 72 | Which standards clauses map to which MMS coverage. Was: Standards Crosswalk. |
| `resource_classes` | 10 | A controlled vocabulary of what a signal physically depends on (Wind/VAWT, Solar PV, BESS, Genset/Fuel, and six site-wide classes with no specific resource dependency). New in the database: the Signal Register never had this as its own column; it was split out of the "Required Resource/Interface" text. |
| `signals` | 175 | One row per signal. Every attribute a signal has lives here and only here, for example Signal Name, Source/Destination System, Hardware/Software Type, and so on. Was: Signal & Interface Register, with three columns moved in from the Scenario Signal Matrix (Signal Role, Required?, and the operating Update Rate) because they turned out to be facts about the signal itself rather than about where it appears, and a new `status` column (Active/Reserved) added in v13.0. |

### 3.2 Scenario tables (9 tables, one row per scenario each)

The old Scenario Register was a single sheet, one scenario per row, 136 columns
wide. Splitting it into topic-grouped tables makes it far easier to work with, because
each one is small enough to actually read, without losing anything.

| Table | What it holds |
|---|---|
| `scenarios` | The core identity of each scenario: title, category, trigger description, likelihood, MMS Involvement Level, and so on. Also three facts pulled in from other tabs because they turn out to be scenario-constant: `transition_rank` (from State Transition Matrix), `signal_basis` (from Scenario Signal Matrix), and `sitewide_signal_configs` (also from Scenario Signal Matrix; see section 5 below). |
| `scenario_logic` | The actual MMS response: detection trigger, initial action, dispatch/protection actions, fallback action, alarm/notification, and so on. |
| `scenario_state_info` | State-machine attributes that are human decisions rather than things derivable from the state machine itself, including three override columns used only by the 20 BMS-applicable scenarios, whose state machine (S10 to S18) does not have a normal S0 to S9 path to compute from. |
| `scenario_resources` | Which DERs (Wind, PV, BESS, Genset) a scenario requires. This table is what drives the computed Applicable Configurations. |
| `scenario_substitution` | What the MMS does when a required resource is missing, unavailable, locked out, or failed. |
| `scenario_hmi` | Alarm and HMI attributes: priority, whether operator action is required, the Alarm ID, latching behavior. |
| `scenario_testing` | Test Case ID, Commissioning Applicable?, State Machine Test Case ID. |
| `scenario_placement` | Behind-the-meter / front-of-the-meter placement attributes, 24 columns covering how a scenario's behavior differs by electrical boundary. |
| `scenario_bms` | BMS-specific attributes, stored only for the 20 scenarios actually applicable to BMS. Every other scenario shares one row in `bms_defaults` instead of repeating identical "not applicable" text 577 times. |

### 3.3 Relationship tables (9 tables)

These replace what used to be large, repetitive matrices. The key idea: a
relationship table stores only the pairing itself and whatever is genuinely
specific to that pairing, everything else about each side of the pairing is
looked up from the tables above, never copied.

| Table | Rows | What it replaces |
|---|---|---|
| `scenario_signals` | 53,314 | The entire informational content of the old 52,057-row Scenario Signal Matrix (plus the 15 links added in v13.0 and 1,242 for the gearbox scenarios) is just this: which signals a scenario uses. Every other column in the old matrix, Signal Name, Hardware/Software Type, Applicable Configurations, and so on, is a lookup or a computation, not a stored fact. |
| `scenario_states` | 5,166 | One row per (scenario, state) actually used, replacing State Machine Detail. Carries `path_position`, the real order states occur in, since that order is not always numeric (an emergency route can visit S7 before S5). |
| `transitions` | 5,316 | One row per allowed state transition, replacing State Transition Matrix. |
| `scenario_patterns` | 1,786 | Which logic patterns a scenario uses, in order, replacing the semicolon-delimited "Logic Pattern IDs" text. |
| `scenario_timers` | 5,572 | Which timers/setpoints a scenario references. |
| `verification_specs` | 610 | One row per scenario of test-specification text. The old Verification Matrix repeated about 19 scenario-constant columns on every one of 11,672 rows; here that text is stored exactly once per scenario. |
| `verification_defaults` | 1 | The shared "not applicable" BMS test text for the scenarios that have no BMS test, the same de-duplication idea as `bms_defaults`. |
| `standard_scenario_links` | 1,729 | Explicit standard-to-scenario links, replacing prose like "MG-SCN-303 through MG-SCN-375" in the Standards Crosswalk. |
| `scenario_sitewide_configs` | 12,020 | Junction form of `scenarios.sitewide_signal_configs` ; see section 5. |
| `verification_id_overrides` | 0 (empty) | A place to store an exact Verification ID and Test Case ID for any row that must differ from the standard pattern. `v_verification_rows` uses a stored ID where one exists and generates the standard ID everywhere else. It held 500 rows (MG-SCN-501 to 528 and 539 to 558, form `VER-MG-SCN-501-CFG-01`) until release v14.2, when those IDs were standardized to the normal form (`VER-MG-501-CFG-01`). The table is kept, empty, in case a future exception is needed. |

### 3.4 New capability

| Table | Rows | What it is for |
|---|---|---|
| `verification_results` | 0 (empty) | Pass/fail, evidence, tester, and date, per scenario and configuration. The workbook never had anywhere to record actual test outcomes; this is new capability, not a migration of existing data. |

## 4. The 7 views: where the computation lives

A view is not a table. It stores no data of its own; instead, it is a saved query
that runs fresh every time you look at it, always reflecting the current contents
of the tables it reads from. This is the mechanism that makes drift structurally
impossible for the values it covers: there is nothing to retype, so there is
nothing that can go stale.

| View | What it computes |
|---|---|
| `v_scenario_configs` | Which of the 30 configurations a scenario applies to: every configuration that has every resource the scenario requires installed, plus the BMS rule for BMS-applicable scenarios. This is the exact computation that 10,168 hand-typed cells got wrong before the database existed. |
| `v_scenarios` | All of `scenarios`, plus `likelihood_tier`, computed from the likelihood score against the methodology's own thresholds. |
| `v_scenario_state_path` | A scenario's Active State Path (the state sequence joined with arrows), its length, and its fallback flag, computed from the actual rows in `scenario_states`, in their real order. Falls back to the three override columns in `scenario_state_info` for the 20 BMS scenarios, whose machine does not have a normal path to compute. |
| `v_signal_configs` | Which configurations a given signal is relevant to within a given scenario. For DER-class signals (Wind, PV, BESS, Genset) this is computed and confirmed 100% reliable. For site-wide-class signals (building, PCC, HMI, weather, scheduling, safety) it reads from `scenario_sitewide_configs` instead ; see section 5. |
| `v_verification_rows` | Generates all 11,880 Verification Matrix rows from the 610 rows in `verification_specs`, one row per (scenario, applicable configuration), with Verification ID, Test Case ID, and Preconditions built from each scenario's template (IDs come from `verification_id_overrides` where a row has one). |
| `v_signal_summary` | The scenario-usage count and list for every signal; this is what the Signal Register's "Applicable Scenario IDs" and "Required Scenario Count" columns were trying to track by hand, and were stale for 129 to 137 of 167 signals by the time the database was built. |
| `v_check_escalation_flag` | Not a value generator but a consistency check. Flags any scenario where the stored "Uses Safety/Protection Escalation?" decision disagrees with what the state machine's own escalation state would imply, so a real disagreement is visible rather than silently overridden. |

## 5. One design detail worth understanding: site-wide signal configurations

Most of a signal's Applicable Configurations can be computed purely from which DER
it depends on. But signals with no specific resource dependency (building/BMS,
PCC/grid, HMI/SCADA, weather, scheduling, safety) turned out not to follow a
simple rule. Checking this carefully: every such signal within a given scenario
agrees on one identical configuration list in 596 of 597 scenarios, and in 23 of
those scenarios that list is narrower than the scenario's own full configuration
list (for example, MG-SCN-032 applies to all 30 configurations overall, but its
site-wide signals are tracked against only 16 of them). That is a genuine,
scenario-specific engineering decision, not something derivable from a general
rule, so it is stored, as `scenarios.sitewide_signal_configs` and the
`scenario_sitewide_configs` junction table, and validated for internal
consistency rather than computed from scratch.

## 6. `mms_register_schema.sql`

The same 31 tables, 7 views, and the seed data for `resource_classes`, with no
scenario data. Running this file against a blank SQLite database builds a working
empty database with no Python involved, which is useful if you ever want to hand the
structure to someone, or start a database for a future version of the register
from a clean slate.

## 7. `column_map.csv`

372 rows, one per column from every source tab, recording exactly what happened
to it. Five possible treatments:

- **stored**: copied into a table as-is.
- **derived**: regenerated by a view; nothing is stored for it directly.
- **moved to scenario/signal level**: the column turned out to be constant at a
  coarser grain than the row it lived in (for example, "Signal Role" was the same
  for every occurrence of a given signal, so it now lives once on that signal
  rather than copied onto every scenario pairing).
- **duplicate (dropped)**: an exact copy of another column.
- **linked**: turned into a proper relationship table instead of delimited text
  in a single cell.

This is the file to check if you are ever wondering where a particular workbook
column ended up.

## 8. `build_notes.json`

Anomalies noticed while building, worth a look if you want the current list
without re-reading the design documents:

- `verification_id_anomalies`: scenarios whose Verification/Test Case IDs do not
  follow the standard `-CFG-NN` pattern (the 500-row MG-SCN-501 to 528 and 539 to 558 group found in the original
  workbook; these were standardized in release v14.2) or whose Preconditions text is not identical
  across every configuration row for that scenario (currently just MG-SCN-596,
  one row with a literal hardcoded "CFG-01" where it should reference its own
  configuration, a small pre-existing inconsistency, not something the pipeline
  changes on its own).
- `unresolved_standard_scope`: the four Standards Crosswalk rows whose scope is
  prose ("All BESS-islanding scenarios" and similar) rather than an explicit
  scenario list. Tracked as Open Item OI-009.

## 9. `validation.json` and the validation table

This is the pipeline's self-check, and the most important file to understand.
`migration\validate.py` regenerates every value the schema treats as derivable and compares
it, cell by cell, against what the workbook actually contains. Each line reads
`match / of / diff`. A `diff` of 0 means every one of that many values regenerated
exactly, with nothing typed by hand.

`validate.py` belongs to the migration run: it compares the database built in `migration_out\`
with the workbook that was read to build it. It is not used on the master database, and it
cannot see anything that is not in that workbook. Use `check_integrity.py` for the master. When
it was run against the v13.0 workbook, every nonzero line was already understood and fell into
one of three categories:

1. **Pre-existing stale cells that the Excel exporter corrects automatically**:
   State Path Length and Uses Fallback State? going stale in a handful of
   scenarios, the title-capitalization cluster on MG-SCN-163/164/165/596, blank
   state names in 22 scenarios in State Transition Matrix, and the Signal
   Register's two hand-maintained summary columns. None of these are decisions;
   they are simply what the database's correct, computed value looks like once
   you stop carrying forward old typed text.
2. **Accepted exceptions, decided on explicitly** - State Transition Matrix's "Rank"
   column, which is inconsistently typed in the source workbook itself (4,341
   rows as text, 441 as numbers) and is standardized to text on export since that
   matches the majority. The 500 non-standard Verification and Test Case IDs
   (MG-SCN-501 to 528 and 539 to 558) differ from the v13.0 workbook on purpose: they were
   standardized to the normal form in release v14.2. If `validate.py` is run against the v13.0
   workbook, "C Verification ID" and "C Test Case ID" will each show 500 differences, and that
   is expected.
3. **Genuine decision columns, not derivations**: the escalation flag check on
   MG-SCN-196 and 212, which is a real engineering decision that happens to
   disagree with what the state machine alone would imply, surfaced for
   visibility rather than silently overridden.  (Resolved on 11 December 2026: the flag
   was set to Yes, and the check now reports no disagreements.)

If you ever run this against a materially changed or newer workbook and see a
`diff` that is not explained by one of the three categories above, that is worth
a closer look before trusting the database over the workbook for that value.

## 10. Opening and exploring the database yourself

You do not need to write SQL to look around. The recommended free tool is
[DB Browser for SQLite](https://sqlitebrowser.org) (not affiliated with the SQLite
project itself, but the standard tool for this; look for "DB Browser for
SQLite," sometimes abbreviated DB4S).

1. **Install it.** Download the installer from the link above and run it. No
   configuration is needed.
   * **Windows:** choose the "Standard installer for 64-bit Windows" option.
   * **Mac:** choose the macOS version (a `.dmg` file), open it, and drag DB Browser for
     SQLite into your Applications folder. The first time you open it, macOS may say it cannot
     verify the developer. Control-click (or right-click) the app in Applications, choose
     **Open**, and then choose **Open** again.
2. **Open the database.** Launch DB Browser for SQLite, then File → Open Database Read Only (safest for just looking around; use plain Open Database only when you mean to edit),
   and select `mms_register.db`.
3. **Browse a table.** Click the "Browse Data" tab near the top. The dropdown in
   the top-left lets you pick any table or view; they appear in the same list.
   Picking `scenarios`, for example, shows you a spreadsheet-like grid of all 610
   scenarios. Click a column header to sort by it; use the filter boxes just below
   the header row to search within a column, the same way you would in Excel.
4. **Look at a view.** Views appear in the same dropdown as tables, marked
   separately in the "DB Schema" tab as View rather than Table. Pick
   `v_scenario_configs`, for instance, and you will see the computed result
   directly: select it and the grid shows exactly what that view currently
   computes, live, not a stored snapshot.
5. **See the schema.** The "Database Structure" tab (sometimes labeled "DB
   Schema") lists every table and view with their columns and types, and lets you
   expand a table to see its foreign key relationships.
6. **Run a custom question.** The "Execute SQL" tab is a text box where you can
   type a question directly. For example, to see every scenario where the MMS
   Involvement Level is 3:

   ```sql
   SELECT scenario_id, scenario_title FROM scenarios WHERE mms_involvement_level = 3;
   ```

   Click the play/run button (or press Ctrl+Enter on Windows, Cmd+Return on a Mac) and the results appear below.
   This does not change anything in the database unless you explicitly write an
   `UPDATE`, `INSERT`, or `DELETE` statement: simple `SELECT` questions like the
   one above are read-only and safe to experiment with freely.
7. **Close without saving changes you did not intend.** DB Browser asks before
   writing any change back to the file, so browsing and querying is non-destructive
   by default; just avoid clicking "Write Changes" (Ctrl+S on Windows, Cmd+S on a Mac) unless you meant to edit data
   through the grid.

For quick one-off questions, this is usually faster than asking me to look
something up, but I am also glad to query the database directly and explain the
result if that is easier for a given question.

## Meaning of the state-level command columns (decided 2026-12-17)

`pcc_switchgear_command`, `load_command` and `operator_hmi_action` in `scenario_states` mean that the
MMS COULD issue that type of command, or raise that operator action, in that state. They do not mean
the MMS always commands. The scenario-level `mms_involvement_level` (1 none, 2 notification only,
3 active command) states the MMS authority for the scenario. Involvement 1 and 2 scenarios therefore
may show Yes in these columns. Do not treat that as an error.

## MMS command authority (decided 2026-12-22)

The MMS sends requests to the DER primary controllers. A request becomes a command when it does not violate
the primary controller's prescribed logic. A rejected request routes to S6 or S7. This applies to every
scenario at involvement 3, including stop and restart-inhibit requests in emergencies. The device
controllers, protection, and fire system keep the primary trip. The register text says "command" for a
request the primary controller is expected to accept. See assumption V16-A05.

## Query-time lists and the "any of" rule (added 2026-12-17)

`scenario_resources.required_any_of` (for example "Wind, PV") means at least one of the listed resources
must be installed. The `required_*` Yes flags still mean every flagged resource must be installed.
`v_scenario_configs` applies both rules. Scenarios using it: MG-SCN-019, 020, 095, 105, 492.

## S6 to S7 escalation edge (decided 2026-12-17)

In 404 scenarios a transition S6 to S7 exists although the scenario has no S7 state row. This is a generic
escalation edge to the global emergency/safe state S7 defined in the `states` table. It is intentional.
Scenarios that need S7-specific detail have a full S7 row.

## BMS substates S10 to S18 are a reference menu (decided 2026-12-17)

Each of the 20 BMS scenarios (MG-SCN-539 to 558) carries all nine BMS substate rows (S10 to S18). The rows
use shared standard text. They are a reference menu of BMS conditions. The `transitions` table alone defines
which substates a scenario actually exercises, so a substate with no transition is not an error.
Open design item: whether to add the generic degradation and loss edges (for example S11 to S12 and S11 to S13)
to every BMS scenario. This needs BMS engineering input and is not yet decided.

## Register rules checked by check_integrity.py (added 2026-12-22)

These six rules were agreed during the December 2026 review. A break in any of them is reported as a PROBLEM.

1. Every state row lists exactly the base configurations (CFG-01 to CFG-15) that `v_scenario_configs` computes.
2. Every transition lists the configurations shared by its from-state and to-state. For the generic S6 to S7
   edge, where S7 has no row, the from-state list applies.
3. The "Applicable configurations" sentence in the S2 guard matches the list in the same row.
4. A scenario that has S5 and S6 has an exit from S5 for a successful response, to S8 or S9. The one exception
   is MG-SCN-527: the inverter always stays offline until vendor service, so S6 is its normal path.
5. The equipment named in the standard S3 and S4 sentences and in `commands_interfaces` matches
   `scenario_resources.controlled_resources`. S6 is not compared, because it may name substitute equipment.
   Scenario-specific wording and entries outside the standard equipment names are not compared.
6. Scenarios at involvement 1 or 2 do not issue a command in their S4 text.

BMS-applicable scenarios (MG-SCN-539 to 558) use their own substates and are outside rules 1 to 4.
