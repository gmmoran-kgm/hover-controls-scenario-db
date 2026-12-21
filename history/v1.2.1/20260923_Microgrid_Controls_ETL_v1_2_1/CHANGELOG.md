# Changelog

## 1.2.1
- Fixed stale regression-test reference to the retired `pilot_30_v1_1_2.json` config filename.
- Regression test now checks both the active full-register config and the retained 30-scenario regression config for SHA-256 enforcement.
- Improved setup messaging around package self-tests.
- No ETL extraction, normalization, audit, or acceptance logic changed from v1.2.0.

## 1.2.0
- Expanded ETL scope from explicit 30-scenario pilot to all 597 v12.7 scenarios.
- Added generic scenario-scope configuration (`explicit_ids` or `all_scenarios`).
- Added exact full-register acceptance counts.
- Added contiguous `MG-SCN-001` through `MG-SCN-597` identity check.
- Added audited source-gap count and shape checks.
- Full v12.7 source gap baseline: 391 scenario transition targets to S7 with no scenario-specific S7 State Machine Detail row.
- Retained SHA-256 enforcement and source-model gap reporting.
