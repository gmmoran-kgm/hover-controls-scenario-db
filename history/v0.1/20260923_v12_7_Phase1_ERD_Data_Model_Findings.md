# Microgrid Controls Scenario Register v12.7 — Phase 1 ERD/Data-Model Findings

## Source baseline

Source workbook: `20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx`. The source workbook was treated as read-only.

## Workbook structure

- 21 worksheets total.
- Scenario Register: 597 scenario records and 136 used columns through EG (126 populated field headers plus spacer/format columns).
- Scenario Signal Matrix: 52,057 relationship rows.
- Verification Matrix: 11,672 verification/configuration rows.
- State Machine Detail: 5,048 scenario-state rows.
- State Transition Matrix: 4,782 transition rows.
- Signal & Interface Register: 167 signal/interface records.

## Recommended treatment by worksheet

| Worksheet | Recommended treatment |
|---|---|
| README & Navigation | Retain documentation/metadata, not core relational data |
| Dashboard | Recreate as derived view |
| Design Basis | Normalize into entities/relationships/reference data |
| Main Details -> | Eliminate as navigation-only |
| Scenario Register | Normalize into entities/relationships/reference data |
| Supporting Info -> | Eliminate as navigation-only |
| Configuration Master | Normalize into entities/relationships/reference data |
| Logic Pattern Library | Normalize into entities/relationships/reference data |
| State Machine Detail | Normalize into entities/relationships/reference data |
| State Transition Matrix | Normalize into entities/relationships/reference data |
| State Definitions | Normalize into entities/relationships/reference data |
| Scenario Signal Matrix | Normalize into entities/relationships/reference data |
| Signal & Interface Register | Normalize into entities/relationships/reference data |
| Verification Matrix | Normalize into entities/relationships/reference data |
| Timers & Setpoints | Normalize into entities/relationships/reference data |
| Reference Info -> | Eliminate as navigation-only |
| Arbitration Rules | Normalize into entities/relationships/reference data |
| Recovery Criteria | Normalize into entities/relationships/reference data |
| Assumptions & Open Items | Normalize into entities/relationships/reference data |
| Likelihood Methodology | Normalize into entities/relationships/reference data |
| Standards Crosswalk | Normalize into entities/relationships/reference data |

## Principal modeling conclusions

1. **Scenario is the central entity, but not the only entity.** The current wide Scenario Register contains scenario attributes, many-to-many relationships, state-machine detail, resource applicability, placement logic, BMS interaction, alarm/operator behavior, and verification references. These should not remain one physical table in the future model.
2. **The Scenario Signal Matrix is already a relational junction table.** Its large row count is a strong indicator that scenario-to-signal usage belongs in `ScenarioSignal`, with signal definitions maintained once in `Signal`.
3. **State Machine Detail and State Transition Matrix are first-class relational structures.** They should become `ScenarioState` and `ScenarioTransition` rather than flattened Scenario columns.
4. **Configuration applicability and resource requirements should be normalized.** Comma/semicolon-delimited lists and repeated Yes/No resource columns should migrate toward `ScenarioConfiguration`, `ScenarioResource`, and `ConfigurationResource` relationships.
5. **Dashboard values are derived.** They should be recreated as database/application views and never independently edited.
6. **Design Basis and Likelihood Methodology are substantive data.** They are retained as controlled reference entities (`DesignBasisItem`, `LikelihoodMethodology`, `LikelihoodLevel`).
7. **Navigation-only worksheets disappear as data objects.** `Main Details ->`, `Supporting Info ->`, and `Reference Info ->` become application navigation, not stored records.
8. **README content should be preserved as system documentation/metadata.** Its workbook-navigation mechanics do not need migration.
9. **Requirements are intentionally not forced into v0.1.** The schema should reserve a future `Requirement` entity so scenario behavior can later be separated from formal “shall” requirements and linked to verification.

## Phase 2 decisions to review before physical implementation

- Confirm whether `Resource / System Area` is a controlled lookup, a true Resource relationship, or a higher-level functional-area taxonomy.
- Separate authoritative state/transition data from scenario-register state summaries that can be derived.
- Decide whether BMS, alarm/HMI, and operator-action fields become independent child records or remain grouped one-to-one extensions of Scenario.
- Normalize configuration capability statements into structured capability fields/relationships where they are currently long-form text.
- Define baseline/revision strategy: database release baseline plus record-level change history.
- Decide whether formal `Requirement` and `VerificationRequirement` entities are introduced in the first production schema or deferred.

## Deliverables

- Workbook inventory CSV
- Complete field/data dictionary and initial model mapping CSV
- Conceptual ERD v0.1 in DOT and Mermaid source formats
- Rendered conceptual ERD SVG/PNG (generated from DOT)
