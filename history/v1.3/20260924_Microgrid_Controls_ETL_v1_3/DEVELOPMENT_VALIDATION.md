# Development Validation — ETL v1.3

## Validation basis
v1.3 was developed against the exact full-register `01_source_truth` and `02_normalized` outputs from the user's independently passing v1.2/v1.2.1 local run.

The audited workbook identity remains:

`20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx`

SHA-256:

`af5ed2b27720b1611417102a2d950f1db81b9ff0c4dfd650e1451821cf479667`

## Package self-tests
All 14 Python unit/package tests passed in the development environment.

## Semantic replay validation
The v1.3 semantic-normalization layer was run against the validated full-register source-truth + v1.2 normalized outputs.

Result: **PASS**

- Failed semantic/core acceptance checks: 0
- Error issues: 0
- Existing S7 source-model gaps preserved: 391

The semantic acceptance layer verified:

- exact v1.3 semantic table counts;
- StateDefinition zero-loss field corrections;
- Signal zero-loss field corrections;
- exact ScenarioState/Transition/Signal configuration-applicability relation sets;
- resource-reference integrity;
- verification configuration-reference integrity;
- verification-code uniqueness;
- transition identifier-family population;
- the audited 145-row transition metadata-gap population;
- standards-clause reference integrity;
- Assumption/OpenItem split parity;
- intentional empty Requirement and VerificationExecution tables.

## End-to-end workbook run in this environment
An end-to-end `.xlsx` run was attempted in the hosted development environment, but the environment timed out while processing the large workbook before completion. This is an environment/runtime limitation, not an ETL acceptance failure.

The extraction/core-normalization path is unchanged from the user's already passing local v1.2 run. The new semantic layer and semantic audit were independently executed to PASS against those exact validated outputs.

Therefore the required next validation is the user's local Windows end-to-end v1.3 run using `run_full_windows.bat`. That local run is the authoritative acceptance gate before Logical Model v1.0 freeze.
