# Microgrid Controls Pilot — ETL / Migration Specification
## v1.0 — Source baseline v12.7

## 1. Purpose
This package defines a platform-neutral pilot migration from the frozen Excel v12.7 register into the Integrated Logical Model v0.8. It is intentionally suitable for either Dataverse or PostgreSQL.

## 2. Pilot size
- Scenarios: **30**
- Configurations: **6**
- Referenced logic patterns: **21**
- Scenario-state records: **258**
- State-transition records: **212**
- Global state definitions: **19**
- Scenario-signal relationships: **2314**
- Referenced signal definitions: **150**
- Referenced TS parameters: **49**
- Verification rows retained: **130**
- Standards-crosswalk rows: **4**

## 3. Extraction rules
1. Source workbook is immutable.
2. Scenario selection is fixed by `00_Pilot_Selection_and_Rationale.csv`.
3. Six representative configurations are used for UI/testing; scenario applicability data is not rewritten to falsely exclude other source configurations.
4. All state/state-transition rows for pilot scenarios are extracted.
5. All Scenario Signal Matrix rows for pilot scenarios are extracted.
6. Signal master is restricted to signals referenced by those relationships or explicit `SIG-*` references in pilot scenario/state/transition text.
7. TS parameters are restricted to `TS-*` references found in pilot scenario/state/transition data.
8. Verification rows are restricted to the six pilot configurations where possible; at least one source verification record is retained per pilot scenario.
9. Standards rows are included when `MMS Scenario ID` is in the pilot.
10. Open items include explicit pilot references plus global topics that directly affect grid-forming, black start, BMS, load shed, primary-controller interfaces, utility interconnection, emergency interfaces, or auto-recovery.

## 4. Load order
Recommended load order:
1. Reference vocabularies (Status, Severity, Likelihood, ResourceClass, roles, units, lifecycle stages).
2. Design Basis / Standards / Standard Clauses.
3. Resource and Configuration masters.
4. ConfigurationResource.
5. LogicPattern and StateDefinition.
6. Signal / InterfaceEndpoint / InterfaceDefinition.
7. Parameter.
8. Scenario.
9. ScenarioConfiguration / ScenarioResource / ScenarioLogicPattern.
10. ScenarioState and ScenarioStateSignal/ResourceAction.
11. ScenarioTransition and ScenarioTransitionParameter.
12. ScenarioSignal.
13. Placement/BMS/Alarm/Operator records.
14. Requirement and traceability links.
15. VerificationCase and coverage links.
16. OpenItem / Assumption.
17. Baseline record for v12.7 pilot.

## 5. Transformation rules by source
### Scenario Register
- `Scenario ID` → Scenario business key; preserve exactly.
- Title/category/description/mode/severity/likelihood → Scenario fields/lookups.
- `Logic Pattern IDs` and `Lead Pattern ID` → ScenarioLogicPattern rows; Lead flag on relationship.
- `Applicable Configurations` → split all `CFG-*` IDs into ScenarioConfiguration.
- Wind/PV/BESS/Genset required flags + required/controlled resources → ScenarioResource rows; retain raw fields in staging during reconciliation.
- Placement paired BTM/FTM columns → one ScenarioPlacement row per applicable PlacementType.
- BMS block → ScenarioBMSProfile + ordered BMSInteraction records; do not flatten into one target row.
- Alarm columns → AlarmDefinition + ScenarioAlarm; preserve `ALM-MMS-*`.
- Operator-action flags/text → OperatorAction relationships.
- HMI/summary flags become derived after parity is demonstrated.

### Configuration Master
- `Config ID` preserved as business key.
- Wind/PV/BESS/Genset columns become ConfigurationResource rows.
- BMS presence/profile columns become configuration/BMS profile attributes.
- Grid-forming/black-start capability belongs on configuration-resource capability where resource-specific.

### State Machine Detail
- `(Scenario ID, State ID)` creates ScenarioState.
- Global State ID references StateDefinition.
- Resource command booleans become ScenarioStateResourceAction rows.
- BMS overlay becomes explicit overlay relationship.
- Config lists are treated as inherited/exception data; do not duplicate unless behavior differs from ScenarioConfiguration.

### State Transition Matrix
- `State Machine Test Case ID` / `TR-MMS-*` is preserved as transition business ID.
- From/To state IDs resolve to ScenarioState instances.
- `Timer / Debounce Required?` is parsed for `TS-*` IDs into ScenarioTransitionParameter.
- Expected Result / Pass-Fail Evidence migrate to verification coverage, not core transition behavior.
- BTM/FTM-specific guard/action content becomes sparse placement overrides only if it differs materially from base behavior.

### Scenario Signal Matrix
- Each source row becomes ScenarioSignal (or richer junction fields).
- Never regenerate the relationship solely from text if a source matrix row exists.

### Signal & Interface Register
- Stable Signal ID retained.
- Source/destination systems normalize into InterfaceEndpoint.
- Interface type/protocol normalize into InterfaceDefinition.
- Keep logical Signal separate from site-specific physical tag implementation.

### Timers & Setpoints
- `TS-*` IDs preserved.
- Units normalize to UnitDefinition.
- `Set By` and `Confirm At` normalize to ResponsibleParty and LifecycleStage where practical.
- Composite threshold/time values may remain one Parameter in MVP; ParameterComponent is Phase 2.

### Verification Matrix
- Source verification row initially creates a VerificationCase candidate tied to scenario/configuration context.
- During normalization, identical reusable case definitions may be consolidated only after review.
- Do not fabricate execution history from planned verification rows. VerificationExecution is future actual evidence.

### Standards Crosswalk
- Split Standard from Clause.
- Store concise engineering summary and source reference; do not reproduce protected standard text unnecessarily.
- Current scenario link is preserved; requirements can be introduced during reviewed requirement extraction.

### Assumptions & Open Items
- Accepted premises → Assumption.
- Unresolved questions/actions/TBDs → OpenItem.
- Do not automatically convert a closed item into a Decision unless the resolution/rationale is reviewable.

## 6. Data-quality gates
Before pilot acceptance:
- 100% of 30 pilot Scenario IDs load uniquely.
- 100% of six pilot Config IDs load uniquely.
- No orphan LRP, State, Signal, TS, Config, or Standard references.
- Scenario-state count matches source extract.
- Transition count matches source extract.
- Scenario-signal pair count matches source extract.
- Alarm IDs remain unique.
- All business IDs round-trip unchanged.
- Generated flattened Scenario Register view reproduces source values for the fields designated as authoritative or derived-equivalent.
- Any normalization discrepancy is logged; it is not silently corrected.

## 7. Pilot acceptance tests
1. Navigate Scenario → configurations/resources/logic/states/transitions/signals.
2. Parameter impact query returns all pilot transitions that reference the parameter.
3. Standard → clause → scenario/requirement trace works.
4. BMS scenario shows BMS interaction, signal, fallback, alarm, and operator context.
5. Black-start scenario shows state/transition path and configuration applicability.
6. Attempt to create an orphan signal/configuration relationship is rejected.
7. Export a recognizable flattened Scenario Register view to Excel/CSV.
8. Compare row/relationship counts to this manifest.
9. Demonstrate audit/change history for one edited Scenario and one parameter.
10. Re-run ETL idempotently without duplicate records.

## 8. Platform-specific notes
### Dataverse
- Use Dataverse GUIDs as technical keys and Hover IDs as alternate keys.
- Use custom tables for core entities/junctions; use Choices only for small stable vocabularies.
- Import via scripted API/dataflow rather than manual Excel imports for repeatability.

### PostgreSQL
- Use explicit PK/FK/UNIQUE/CHECK constraints.
- Load staging tables first, then normalized tables in transactions.
- Use SQL views to recreate flat Excel tabs.
- Maintain migration scripts in Python/SQL so the full 597-scenario migration can reuse the exact process.

## 9. Next build step
Build a pilot physical schema in the selected platform, load this package, and implement one Scenario Detail user experience plus the flattened Scenario Register export before expanding scope.
