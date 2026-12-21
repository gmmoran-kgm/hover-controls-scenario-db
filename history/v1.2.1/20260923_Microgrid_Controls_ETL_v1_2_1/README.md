# Microgrid Controls ETL v1.2.1

v1.2 expands the validated ETL architecture from the 30-scenario pilot to the **entire v12.7 Scenario Register**.

The same principles remain in force:

- read the workbook directly;
- preserve source truth before normalization;
- never silently invent missing workbook records;
- preserve exact source semantics;
- derive relationships only from explicit source IDs/ranges;
- fail closed on unexpected source changes;
- retain sheet/row lineage and provenance.

## Full-register audited baseline

For the exact audited v12.7 workbook, v1.2 expects:

- 597 scenarios (`MG-SCN-001` through `MG-SCN-597`, contiguous)
- 30 referenced configurations
- 23 referenced logic patterns
- 5,048 source ScenarioState rows
- 4,782 source transition rows
- 19 global State Definitions
- 52,057 Scenario-Signal relationships
- 157 referenced Signal master records
- 56 referenced Timers/Setpoints
- 11,672 Verification Matrix rows
- 26 Standards Crosswalk rows
- 61 Assumption/Open Item records

The audited workbook SHA-256 is:

`af5ed2b27720b1611417102a2d950f1db81b9ff0c4dfd650e1451821cf479667`

A different source workbook fails before ETL.

## Known full-register source-model condition

The actual v12.7 workbook contains **391** transitions whose target is global state `S7`, while that scenario has no corresponding `S7` row in `State Machine Detail`.

v1.2 verifies the complete pattern:

- 391 gaps;
- 391 unique scenarios;
- all gaps are transition `TO` references;
- all target `S7`.

These are reported as `SOURCE_GAP`, not repaired. No S7 ScenarioState row is fabricated.

If the count or shape changes, v1.2 fails its acceptance gate because that would mean the source differs from the audited baseline.

## First-time setup in this folder

Run once:

```bat
setup_windows.bat
```

You do not need to rerun setup for every ETL execution. Run it again only if the `.venv` is missing/corrupt or dependencies change.

## Run the full 597-scenario ETL

```bat
run_full_windows.bat "C:\path\to\20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx"
```

Example:

```bat
run_full_windows.bat "C:\Users\garre\Hover Energy\Hover - Engineering\25. Controls\Database_Development\20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx"
```

A valid run should end with:

`ETL PASS. Open output\full_register_v1_2\RUN_REPORT.md`

## Key outputs

Start with:

- `output\full_register_v1_2\RUN_REPORT.md`
- `output\full_register_v1_2\03_audit\acceptance_summary.json`
- `output\full_register_v1_2\03_audit\acceptance_checks.csv`
- `output\full_register_v1_2\03_audit\issues.csv`
- `output\full_register_v1_2\03_audit\source_model_state_reference_gaps.csv`

Source-preserved data:

- `output\full_register_v1_2\01_source_truth\`

Normalized data:

- `output\full_register_v1_2\02_normalized\`

## Optional pilot regression

The previously validated 30-scenario scope is retained as a regression configuration.

Run:

```bat
run_pilot_regression_windows.bat "C:\path\to\20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx"
```

This is optional. The main v1.2 task is the full-register run.

## What PASS means

PASS requires that:

- the source workbook hash is correct;
- all required sheets exist;
- all 597 scenario IDs are contiguous from `MG-SCN-001` to `MG-SCN-597`;
- all audited source counts match;
- all explicit CFG/LRP/SIG/TS dependencies resolve;
- the known 391 S7 source gaps match the audited count and shape;
- there are zero ERROR-level ETL issues.

Known `SOURCE_GAP` records are allowed only because they are actual workbook conditions and are preserved without fabrication.

## What to send back for review

After the full run, send:

1. `RUN_REPORT.md`
2. `03_audit\acceptance_summary.json`
3. `03_audit\acceptance_checks.csv`
4. `03_audit\issues.csv`
5. `03_audit\source_model_state_reference_gaps.csv`

If the run fails, send those same files. They should identify the exact failing quality gate.


## v1.2.1 packaging fix

v1.2.1 fixes a stale unit-test path in v1.2.0. The test suite was still looking for the old v1.1.2 pilot config filename even though v1.2 renamed that file to `pilot_30_v1_2_regression.json`.

This change affects only the package self-test. ETL behavior and full-register acceptance logic are unchanged.
