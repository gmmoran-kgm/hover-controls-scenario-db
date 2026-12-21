# ETL v1.1 Design Notes

## Source/derived boundary

Every normalized record uses a provenance label.

- `SOURCE`: one-to-one with an actual workbook row.
- `DERIVED_EXPLICIT_ID`: generated relationship from an explicit source ID/range.
- No implicit semantic matching is performed.

## Technical keys

Technical UUIDs are deterministic UUIDv5 values derived from workbook SHA-256 + source sheet + row.

This gives stable identity for repeated runs against the identical workbook while avoiding claims that generated keys are Hover business identifiers.

## Source-model gaps

A missing scenario-specific state that is referenced by a transition is a workbook/source-model condition.

The ETL reports this as `SOURCE_GAP`.

It does not add a source record.

## Acceptance criteria

The pilot's hard expected counts are intentionally specific to the audited v12.7 workbook.

If the workbook changes, a FAIL is expected until the config is deliberately updated.

This prevents unnoticed workbook revisions from flowing into the database.
