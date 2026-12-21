# history

Design record of the superseded ETL pipeline and logical data model, recovered
from the SharePoint folder
`25. Controls\0 - OLD\1 - Database_Development_NOUSE` on 20 December 2026 before
that folder was cleaned.

## Why these files are here

That folder held 10,072 files and 1,027 MB. The NOUSE label described the ETL
pipeline, which is superseded by `2 - Database_Dev_Claud_v2`, but the folder also
held the only record of how the register schema was arrived at. Four virtual
environments, 219 ETL output dumps, a generated 401 MB entity catalog, and
compiled bytecode were deleted, totalling 9,877 files and 1,006.7 MB. What
remains is this.

Of the 467 non-virtual-environment files in that folder, 462 were confirmed
unique to it by content hash against every candidate match elsewhere in the
SharePoint tree.

## What is here

| Path | Content |
|---|---|
| `v0.1` through `v1.0` | The entity relationship diagram progression, each stage in PNG and SVG, with its change list |
| `Design_Review_01` through `Design_Review_05` and later | Scenario configuration and resource, logic state transition, signals interfaces and parameters, BMS alarm placement and operation, and verification |
| `Logical Model v1.0/` | Model rules, derived view specification, physical implementation notes, field data dictionary, relationship catalog, controlled vocabularies, release summary, and the entity relationship diagram in `.dot` and `.mmd` source form |
| `v0.2/..._PostgreSQL_DDL_Draft.sql` | Data definition language drafts |
| `v1.1` through `v1.3` | ETL source and its packaged distributions |
| Field mapping CSVs | Workbook v12.7 field mappings to logical model v0.2 and v1.0 |

## Not here

Two artifacts were left on SharePoint under the standing convention that this
repository holds toolkit code and that the register database and workbook stay
on SharePoint:

- `20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx`, 6.35 MB
- `20260924_Microgrid_Controls_Logical_Model_v1_0_Package.zip`, 10.07 MB

## Status

This folder is a record, not an input. The database has been authoritative since
workbook v14.0 and currently stands at v14.5. The schema described here is v1.0
of the logical model built against workbook v12.7 and does not describe the
current database. See `DATABASE_GUIDE.md` for current structure.
