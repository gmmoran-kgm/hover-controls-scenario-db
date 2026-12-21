# Microgrid Controls Logical Model v1.0 — Model Rules

## 1. Authority and lineage

1. The frozen v12.7 workbook remains the migration source baseline for this release.
2. `01_source_truth` remains the lossless migration/audit layer. It is not the production logical model.
3. Logical Model v1.0 identifies authoritative production entities separately from lineage-only and compatibility tables.
4. Source lineage fields (`__provenance`, `__source_sheet`, `__source_row`) are retained through migration and should remain queryable after database load.
5. No source discrepancy may be silently repaired during migration. Corrections require an engineering-source change or an explicit governed decision.

## 2. Identifiers

1. Engineering identifiers such as `MG-SCN-xxx`, `CFG-xx`, `LRP-xx`, `SIG-xxx`, and `TS-xxx` remain stable business identifiers.
2. Technical UUIDs are used where source rows do not have a stable, semantically appropriate key, particularly scenario-state and transition instances.
3. `State Machine Test Case ID` is preserved exactly as source data. It is **not** the technical transition primary key.
4. Source transition identifier families (`TR-MMS`, `TC-STM`, `TR-MG-SCN`) are preserved and classified; they are not rewritten into a synthetic common naming format.

## 3. Scenario / state / transition semantics

1. `Scenario` is distinct from `Requirement`.
2. `StateDefinition` is the global state vocabulary.
3. `ScenarioState` is a scenario-specific specialization of a `StateDefinition`.
4. A transition always references global FROM and TO state definitions.
5. A transition may additionally reference scenario-specific state instances.
6. `to_scenario_state_uid` is nullable by design when `target_resolution = GLOBAL_STATE_ONLY`.
7. The validated v12.7 population includes 391 transitions to global S7 without scenario-specific S7 rows. Logical Model v1.0 explicitly permits this condition; migration must not fabricate ScenarioState rows.
8. Configuration applicability for states and transitions is authoritative in typed junctions, not comma-separated source strings.
9. The 145 legacy `TC-STM-*` transitions with missing later-added metadata remain valid nullable legacy records unless Hover updates the engineering source.

## 4. Configuration and resources

1. `Configuration` describes a realizable microgrid topology/configuration.
2. Resource presence is modeled through `ConfigurationResource`; row existence does not by itself imply `installed = true` unless the record says so.
3. Grid-forming and black-start capability may be configuration specific.
4. `ScenarioResource` expresses scenario resource need; `ScenarioResourcePolicy` expresses missing/unavailable/failed-resource behavior.
5. Resource actions within a state are modeled as `ScenarioStateResourceAction`, not as independent boolean columns in the production model.
6. Resource classes, requirement levels, and action types use controlled vocabularies.

## 5. Signals and parameters

1. `Signal` is the canonical logical point/channel definition.
2. `ScenarioSignalRelation` is the authoritative scenario-to-signal relationship.
3. Canonical source/destination/interface/failure metadata belongs on `Signal`.
4. Scenario-specific signal role, required status, update-rate override, HMI/alarm need, basis, and resource-interface override belong on `ScenarioSignalRelation`.
5. `ScenarioSignalConfiguration` is authoritative for configuration applicability.
6. `scenario_signal.csv` is compatibility/round-trip data only; production queries must use `scenario_signal_relation`.
7. `Parameter` is the canonical timer/setpoint definition.
8. Scenario and transition parameter use is represented by explicit junction records.

## 6. Placement, BMS, alarms, and operator actions

1. Placement is first-class and currently uses controlled `BTM` and `FTM` types.
2. Placement-specific operator actions are linked to `OperatorAction`.
3. BMS retains authority over building-side controls; the MMS is the intermediary for tertiary/controller recommendations.
4. BMS scenario behavior is separated into configuration profile, scenario profile, ordered BMS interactions, state context, and transition context.
5. Alarm definitions are first-class and linked to scenarios; alarm-to-signal linkage is defined but remains unpopulated until explicit engineering linkage exists.
6. Operator actions are first-class objects and are linked through typed junctions rather than a generic polymorphic context ID.

## 7. Verification

1. `VerificationCase` defines what should be tested.
2. `ScenarioVerification` carries scenario/configuration/placement acceptance context.
3. `VerificationExecution` records actual executions, results, evidence, timestamp, and executor.
4. `VerificationExecution` remains empty until a real test has been executed; migration must not fabricate execution records.
5. BMS-specific verification context is separated from the general case.
6. Verification is traceability to design objects, not a substitute for the design objects themselves.

## 8. Requirements, standards, and governance

1. Formal `Requirement` records must be created through engineering review; they are not autogenerated from scenario prose.
2. The Requirement entity is defined in v1.0 but intentionally unpopulated.
3. Standards are represented as `Standard` and `StandardClause`; the database stores references and concise engineering summaries, not copyrighted standard text.
4. Assumptions, Open Items, and Decisions are distinct governance objects.
5. Decision remains empty until an approved decision is entered.
6. Design Basis, Arbitration Rules, Recovery Rules, and Likelihood Methodology are first-class engineering information.
7. Requirement-to-scenario, requirement-to-verification, design-basis-to-requirement, and decision-resolution links are part of the logical model even when currently unpopulated.

## 9. Derived data

1. Repeated scenario titles, state names, signal names, and configuration names should be generated from canonical masters in production views.
2. Scenario state-path summaries, counts, applicability counts, and primary family summaries are derived values unless explicitly designated otherwise.
3. Source-shaped lineage tables may retain repeated text for audit, but they are not independently editable production sources.
4. Generated Excel/report views must not become independent authorities.

## 10. Baselines and revision governance

1. Current working data and released engineering baselines are separate concepts.
2. A future physical implementation must support immutable baseline manifests identifying object/revision membership.
3. Platform-native audit history does not replace an engineering baseline/release record.
4. Object revision mechanics may be implemented differently in PostgreSQL and Dataverse, but the logical meaning is platform neutral.

## 11. Nullability and legacy source conditions

1. A nullable field is not equivalent to “unknown”; reason/context should be retained where important.
2. Validated legacy/source gaps remain nullable and explicitly reportable.
3. Physical schemas should use surrogate keys when a logical uniqueness constraint contains nullable context fields; do not rely on nullable composite PK behavior.
