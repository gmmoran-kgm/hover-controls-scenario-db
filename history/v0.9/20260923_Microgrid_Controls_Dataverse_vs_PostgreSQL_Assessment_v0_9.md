# Microgrid Controls Register — Dataverse vs PostgreSQL Implementation Assessment
## Based on Integrated Logical Model v0.8
### 2026-09-23

## Executive summary

Both Dataverse and PostgreSQL can implement the v0.8 logical model well. The deciding factor is not whether either platform can represent the data; both can. The real trade is:

- **Dataverse**: faster path to a polished multi-user business application, native Microsoft identity/security/auditing, Power Apps UI, Power Automate, and straightforward Excel integration; recurring Power Apps licensing and tighter dependence on Microsoft Power Platform.
- **PostgreSQL**: stronger control over the physical schema, lower database license cost, excellent referential integrity and query flexibility, easier programmatic integration, and less vendor lock-in; requires a separate UI/application layer and more engineering/IT ownership.

For Hover's Microgrid Controls Register, Dataverse is likely the lower-friction implementation if Power Apps Premium is already licensed or acceptable to purchase. PostgreSQL is likely the stronger long-term engineering-data platform if Hover wants maximum control, software integration, and independence from Power Platform.

The recommended next action is **not a full build**. Run a narrowly scoped pilot using the same subset of v12.7 data in each candidate platform, then compare usability and administration.

---

## 1. Fit to v0.8 logical model

### Dataverse
Fit: **Strong**

The model is dominated by:
- entities/tables,
- one-to-many relationships,
- many-to-many/junction relationships,
- controlled lookup/reference values,
- business IDs,
- role-based access,
- forms/views,
- workflow and audit requirements.

Those map naturally into Dataverse custom tables and relationships.

Potential concern:
v0.8 contains 91 logical entities/support tables. That is not inherently a problem, but a literal one-table-per-concept implementation would create an unnecessarily large Power Apps model. The Dataverse physical design should consolidate small reference entities into Choice columns where governance does not require separate tables.

Recommended Dataverse physical target:
- roughly **35–50 actual custom tables** for MVP rather than all 64 MVP logical entities as individual tables.

### PostgreSQL
Fit: **Excellent**

The v0.8 model was deliberately designed in relational terms:
- PK/FK relationships,
- junction tables,
- uniqueness constraints,
- sparse overrides,
- views,
- staged ETL,
- baseline/revision structures.

PostgreSQL can implement the logical model almost directly.

Recommended PostgreSQL physical target:
- roughly **50–65 tables for MVP**, because small controlled reference entities can remain real tables at very low cost and with strong FK enforcement.

---

## 2. Referential integrity

### Dataverse
Dataverse provides first-class table relationships and lookup columns. Relationship behavior can control cascading operations. Alternate keys can preserve business identifiers such as `MG-SCN-*`, `SIG-*`, `TS-*`, and `ALM-MMS-*`.

Best use:
- Dataverse internal GUID = technical primary key.
- Existing Hover engineering ID = required alternate/business key.

This preserves platform conventions without abandoning readable engineering identifiers.

### PostgreSQL
PostgreSQL is exceptionally strong here. Primary keys, foreign keys, UNIQUE constraints, CHECK constraints, NOT NULL constraints, and transaction behavior can be defined explicitly.

Recommended pattern:
- use existing Hover IDs as unique business keys;
- use UUID or bigint surrogate PKs where useful;
- enforce all relationship integrity at the database level.

PostgreSQL foreign keys explicitly maintain referential integrity between related tables.

---

## 3. User interface

### Dataverse
Major advantage.

A model-driven Power App can automatically provide:
- entity navigation,
- record forms,
- related-record subgrids,
- filtering and views,
- search,
- controlled lookup fields,
- role-based access,
- editable relationships.

Example Scenario page:
- Summary
- Configurations
- Resources
- Logic Patterns
- States
- Transitions
- Signals
- Parameters
- BMS
- Alarms
- Requirements
- Verification
- Standards
- Open Items

This can be built without developing a conventional web application.

### PostgreSQL
PostgreSQL is a database, not an engineering UI.

A separate layer is required:
- custom web app,
- Streamlit,
- Django/FastAPI + React or similar,
- Retool/Appsmith/NocoDB-like low-code tool,
- or another internal application platform.

This provides more control but creates more development and support work.

---

## 4. Excel coexistence

### Dataverse
Very strong.

Dataverse/model-driven apps support Excel import/export patterns. Microsoft also supports dynamic Excel worksheets from model-driven apps, subject to export limits and permissions.

For Hover, this means we can preserve Excel as:
- review output,
- vendor exchange format,
- analysis surface,
- reporting format.

However, the existing 21-tab v12.7 workbook would still need a custom export/generation process if we want to recreate the workbook's exact structure.

### PostgreSQL
Also strong, but requires us to build the interface.

Options:
- Python-generated XLSX reports;
- Power Query/ODBC connections;
- Power BI;
- CSV exports;
- predefined database views.

PostgreSQL views are especially useful for recreating the current flattened Excel tabs while keeping normalized authoritative data underneath.

---

## 5. Migration from v12.7

### Shared ETL design
Use Python for both platforms.

Pipeline:
1. Read frozen v12.7 workbook.
2. Load raw values into staging structures.
3. Normalize IDs and controlled vocabularies.
4. Split comma-separated relationships.
5. validate references.
6. load master tables.
7. load junction tables.
8. run reconciliation/parity tests.
9. create v12.7 baseline.

### Dataverse-specific loading
Possible mechanisms:
- Excel/CSV import for simple tables;
- Power Query/dataflows;
- Dataverse API for controlled scripted migration.

For this project, scripted API/dataflow loading is preferable to manually importing dozens of tables.

### PostgreSQL-specific loading
Very straightforward:
- Python + SQLAlchemy/psycopg;
- CSV COPY for large junction tables;
- transactional validation and rollback.

PostgreSQL has the simpler migration mechanics for a complex normalized dataset.

---

## 6. Auditing, revision, and baselines

### Dataverse
Major advantage for operational auditing.

Dataverse/Power Platform provides native auditing capabilities. This can reduce the amount of custom object-history infrastructure we need.

However:
- native audit history is not the same as an engineering baseline;
- we would still implement `Baseline` records and probably a release manifest or snapshot strategy.

### PostgreSQL
We design the audit approach ourselves:
- history tables,
- audit triggers,
- event/change log,
- temporal pattern,
- application audit.

More work, but complete control.

Baseline support is easy to model explicitly.

---

## 7. Security

### Dataverse
Strong advantage for corporate deployment.

Benefits:
- Microsoft Entra identity;
- security roles;
- team/user ownership;
- environment governance;
- record/table privileges;
- organizational Microsoft administration.

This is particularly useful if Hover employees already work inside Microsoft 365.

### PostgreSQL
PostgreSQL provides:
- roles and privileges;
- schema permissions;
- row-level security policies.

The database can enforce sophisticated access control, but authentication integration and application authorization must be designed and administered.

For a small engineering team this is very manageable, but it is not as turnkey as Power Platform.

---

## 8. Reporting and dashboards

### Dataverse
Natural stack:
- Power Apps views/forms;
- Power BI;
- Power Automate;
- Excel exports.

Good fit for management and engineering dashboards.

### PostgreSQL
Natural stack:
- SQL views;
- Power BI;
- Grafana;
- Python;
- custom web dashboards;
- Excel/Power Query.

PostgreSQL is more flexible for engineering analytics; Dataverse is easier for integrated Microsoft business reporting.

---

## 9. AI / software / MMS integration

### Dataverse
Good APIs and Power Platform integration.

Useful for:
- Power Automate workflows;
- Copilot/Power Platform ecosystem;
- business-process automation.

Less ideal if the controls development environment eventually needs to consume the register as a software-native engineering specification at high flexibility.

### PostgreSQL
Strong advantage.

Straightforward integration with:
- Python;
- controls-development tools;
- test automation;
- CI/CD;
- YAML/JSON exporters;
- AI agents;
- automated documentation;
- validation scripts;
- simulation/HIL tooling.

This is one of the strongest arguments for PostgreSQL if the register evolves toward executable/specification-driven controls development.

---

## 10. Licensing and direct software cost

### Dataverse / Power Apps
As of September 2026, Microsoft lists Power Apps Premium at **$20/user/month paid yearly**, increasing to **$22/user/month effective January 1, 2027**.

Microsoft currently lists:
- Power Apps Developer Plan: free for development/testing, with three developer environments and 2 GB Dataverse database entitlement;
- Power Apps Premium: $20/user/month annually;
- 250 MB Dataverse database plus 2 GB file entitlement per Premium user;
- Dataverse database capacity add-on: $40/GB/month.

Therefore licensing must be confirmed for Hover before production architecture is finalized.

### PostgreSQL
PostgreSQL itself has **no license fee**, including commercial use.

Costs are:
- hosting or server infrastructure;
- backup/monitoring;
- UI/application development;
- administration.

A local pilot can be run at effectively $0 incremental software cost.

---

## 11. Storage considerations

The current register is primarily structured text and relationships. Even with tens of thousands of junction rows, raw relational storage is modest.

### Dataverse
Likely feasible from a pure data-volume perspective, but:
- Dataverse storage entitlement/cost should be tracked;
- files/evidence should probably not all live directly inside Dataverse;
- SharePoint or another document repository may be preferable for large verification evidence.

### PostgreSQL
Current data volume is trivial for PostgreSQL.
Storage is unlikely to be a meaningful constraint for the register itself.

---

## 12. Maintainability

### Dataverse
Best when:
- organization has Power Platform administrators/makers;
- workflow changes are mostly forms, fields, views, approvals;
- Microsoft ecosystem is strategic.

Risks:
- platform-specific expertise;
- licensing changes;
- low-code solutions can become opaque if governance is weak.

### PostgreSQL
Best when:
- schema/API ownership matters;
- developers or technically capable engineers are available;
- integration with software/testing pipelines is important.

Risks:
- custom UI becomes another software product Hover must maintain;
- security/backups/deployment need explicit ownership.

---

## 13. Expected implementation effort

These are planning estimates, not vendor quotes.

### Dataverse MVP
If implemented by someone comfortable with Power Apps:
- schema/tables/relationships: 1–2 weeks;
- migration tooling and data cleanup: 2–4 weeks;
- model-driven app/forms/views: 2–4 weeks;
- validation, Excel outputs, dashboards: 2–3 weeks.

Indicative total:
**~6–12 person-weeks** for a solid MVP.

### PostgreSQL MVP
- schema/constraints/views: 1–2 weeks;
- migration tooling: 2–4 weeks;
- application/API/UI: 4–8+ weeks;
- validation/exports/security/deployment: 2–4 weeks.

Indicative total:
**~9–18+ person-weeks**, highly dependent on UI ambition.

The database portion is easier in PostgreSQL; the UI is where most extra effort appears.

---

## 14. Recommended pilot

Do not migrate all 597 scenarios first.

Use the same representative pilot slice in either platform:

### Pilot dataset
- 20–30 scenarios;
- 4–6 configurations;
- all relevant resources;
- 5–8 logic patterns;
- all global state definitions;
- approximately 150–250 scenario-state records;
- approximately 150–250 transitions;
- approximately 30–50 signals;
- all parameters referenced by those scenarios;
- BMS-heavy scenarios;
- islanding/black-start scenarios;
- at least one BTM/FTM-differentiated scenario;
- associated verification, standards, and open items.

### Pilot must demonstrate
1. Open Scenario and navigate all related data.
2. Add/edit a configuration relationship.
3. Add a signal to a scenario/state.
4. Change a parameter and identify all affected scenarios/transitions.
5. Follow Scenario → Requirement → Verification.
6. Follow Standard Clause → Requirement → Scenario.
7. Show BMS interaction and alarm/operator relationships.
8. Run orphan/reference validation.
9. Export a recognizable Scenario Register view to Excel.
10. Produce a change/impact report.
11. Demonstrate user access/audit history.
12. Measure administrative burden.

---

## 15. Decision matrix

| Criterion | Dataverse | PostgreSQL |
|---|---|---|
| v0.8 relational fit | Excellent | Excellent |
| Initial UI effort | **Low** | Medium–High |
| Referential-integrity control | Very good | **Excellent** |
| Microsoft 365 integration | **Excellent** | Good |
| Excel coexistence | **Excellent** | Excellent with custom views/export |
| Native audit/security | **Excellent** | Very good, but configure it |
| Custom engineering queries | Very good | **Excellent** |
| Software/HIL/CI integration | Good | **Excellent** |
| Vendor independence | Moderate | **Excellent** |
| Recurring license cost | Higher | **Low** |
| Internal IT/development burden | Lower | Higher |
| Fastest production deployment | **Dataverse** | |
| Maximum long-term flexibility | | **PostgreSQL** |

## 16. Current recommendation

Do not choose solely on database capability; both pass that test.

Use this decision rule:

### Choose Dataverse if:
- Hover confirms Power Apps Premium is already licensed or the cost is acceptable;
- the primary users are engineers working interactively in forms/views;
- rapid multi-user deployment and Microsoft identity/audit integration are priorities;
- Hover prefers low-code administration over owning a custom software application.

### Choose PostgreSQL if:
- Hover wants the register to become a broader engineering-data backbone;
- automated integration with MMS software, HIL/SIL, AI, Python, configuration generation, or CI/CD is strategically important;
- licensing independence and schema control matter;
- Hover is willing to own or commission a lightweight front end.

### Practical recommendation
**Run the pilot first in Dataverse if Hover confirms Premium access.**
It is likely the quickest way to test whether the normalized model improves the engineering workflow.

In parallel, retain the PostgreSQL schema mapping as the portability path. The v0.8 logical model is deliberately platform-neutral, so choosing Dataverse for the first pilot does not strand the architecture.
