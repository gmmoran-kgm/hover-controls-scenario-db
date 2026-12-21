# Changelog

## v1.1.0

- Reads the v12.7 workbook directly; no dependency on prior pilot CSVs.
- Pins the audited v12.7 workbook SHA-256 in the pilot configuration.
- Extracts all 30 configurations referenced by the 30 pilot scenarios.
- Extracts all 505 Verification Matrix rows for the pilot scenarios.
- Extracts 151 referenced signals, including SIG-162.
- Preserves all 61 Assumptions/Open Items rows.
- Preserves complete Design Basis and Likelihood Methodology A:H source ranges.
- Does not create inferred S7 ScenarioState source records.
- Preserves `State Machine Test Case ID` exactly as a source field.
- Generates deterministic technical transition UUIDs from workbook hash + source sheet + source row.
- Treats transition-to-missing-ScenarioState conditions as explicit source-model gaps.
- Fails closed on source count/reference mismatches or workbook SHA mismatch.
