# Microgrid Controls Logical Model v1.0

This package freezes the production logical information model developed from the v12.7 Microgrid Controls Scenario Register and validated through ETL v1.3.

## Files

- `Logical_Model_v1_0_Release_Summary.md` — release status and frozen architecture decisions.
- `Logical_Model_v1_0_Entity_Catalog.csv` — entity purpose, grain, keys, status, and production disposition.
- `Logical_Model_v1_0_Relationship_Catalog.csv` — relationships, cardinality, optionality, and semantic rules.
- `Logical_Model_v1_0_Field_Data_Dictionary.csv` — field-level logical types, roles, FK targets, nullability observations, and production disposition.
- `Logical_Model_v1_0_Controlled_Vocabularies.csv` — observed/allowed controlled vocabulary values and closure rules.
- `Logical_Model_v1_0_Model_Rules.md` — authoritative modeling rules.
- `Logical_Model_v1_0_Derived_View_Specification.md` — workbook/report views that should be generated from the relational model.
- `Logical_Model_v1_0_Physical_Implementation_Notes.md` — platform-neutral, PostgreSQL, and Dataverse implementation guidance.
- `Logical_Model_v1_0_ERD.png` / `.svg` / `.dot` / `.mmd` — editable/rendered logical ERD.
- `Logical_Model_v1_0_Validation_Summary.json` — package consistency and source-run validation summary.

## Status terminology

- `AUTHORITATIVE` — production logical entity populated by v1.3.
- `DEFINED_EMPTY` — production logical entity defined now but intentionally unpopulated.
- `DEFINED_NOT_MATERIALIZED` — part of the frozen logical target, to be materialized during physical implementation.
- `CONCEPTUAL` — logical concept whose physical mechanism is platform-dependent.
- `LINEAGE_ONLY` — retained for source/audit comparison, not a production authority.
- `COMPATIBILITY_ONLY` — retained for compatibility/round-trip only; another entity is authoritative.

## Next stage

Use this package as the source contract for the physical database design. Do not derive the production schema directly from the workbook or from the v1.3 CSV filenames without applying the dispositions and rules in this package.
