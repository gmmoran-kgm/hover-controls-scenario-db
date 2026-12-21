# Microgrid Controls ETL v1.3

v1.3 is the **semantic-normalization release** built on the validated v1.2 full-register ETL.

It keeps the source extraction architecture unchanged and adds first-class relational entities for applicability, resources, placement, BMS, alarms, operator actions, verification, standards, governance, design basis, likelihood, arbitration, and recovery.

## Source workbook
The package is locked to the audited workbook:

`20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx`

SHA-256:

`af5ed2b27720b1611417102a2d950f1db81b9ff0c4dfd650e1451821cf479667`

A different workbook fails before ETL.

## Setup
For a newly unzipped v1.3 folder, run once:

```bat
setup_windows.bat
```

You do not need to rerun setup for repeated ETL executions in the same folder unless `.venv` is removed/corrupted or dependencies change.

## Run full v1.3 ETL

```bat
run_full_windows.bat "C:\path\to\20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx"
```

For the current local project structure, for example:

```bat
run_full_windows.bat "C:\Users\garre\Hover Energy\Hover - Engineering\25. Controls\Database_Development\20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx"
```

## Main output folders

### `01_source_truth`
Lossless source extraction from the workbook. This remains the source-of-truth staging layer.

### `02_normalized`
Contains the v1.2 source-backed normalized tables plus the new v1.3 semantic relational tables.

### `03_audit`
Contains the acceptance gate, source hashes, issues, S7 source gaps, and semantic transition metadata-gap report.

## Important v1.3 outputs
Examples include:

- `scenario_control_logic.csv`
- `scenario_state_configuration.csv`
- `scenario_transition_configuration.csv`
- `scenario_signal_configuration.csv`
- `scenario_signal_relation.csv`
- `resource.csv`
- `configuration_resource.csv`
- `scenario_resource.csv`
- `scenario_state_resource_action.csv`
- `scenario_placement.csv`
- `configuration_bms_profile.csv`
- `scenario_bms_profile.csv`
- `bms_interaction.csv`
- `alarm_definition.csv`
- `operator_action.csv`
- `verification_case.csv`
- `scenario_verification.csv`
- `standard.csv`
- `standard_clause.csv`
- `assumption.csv`
- `open_item.csv`
- `arbitration_rule.csv`
- `recovery_rule.csv`
- `design_basis_item.csv`
- `likelihood_level.csv`

## Expected source baseline
The full-register source baseline remains:

- 597 scenarios
- 30 configurations
- 23 logic patterns
- 5,048 ScenarioState source rows
- 4,782 transitions
- 19 State Definitions
- 52,057 Scenario-Signal relationships
- 157 signals
- 56 parameters
- 11,672 verification rows
- 26 standards crosswalk rows
- 61 assumptions/open items

## Known source-model conditions

### S7
There are 391 transitions to S7 where the scenario has no source ScenarioState S7 row. These remain explicit source gaps and are not repaired.

### Transition metadata
There are 145 source transitions with both `Transition Class` and `Priority Basis` blank. v1.3 writes these to:

`03_audit\semantic_transition_metadata_gaps.csv`

This is treated as an audited source-data condition, not silently backfilled.

### Requirements
`requirement.csv` remains empty by design. Formal requirements should be authored/reviewed explicitly rather than generated automatically from prose.

### Verification executions
`verification_execution.csv` remains empty because the workbook contains verification definitions, not actual execution records.

## Review after the run
Start with:

1. `RUN_REPORT.md`
2. `03_audit\acceptance_summary.json`
3. `03_audit\acceptance_checks.csv`
4. `03_audit\issues.csv`
5. `03_audit\source_model_state_reference_gaps.csv`
6. `03_audit\semantic_transition_metadata_gaps.csv`

A production database load should not proceed when Acceptance is FAIL.
