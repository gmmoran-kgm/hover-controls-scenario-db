# Microgrid Controls — Integrated Logical Data Model
## v0.8 — 2026-09-23

## 1. Status
This document consolidates Design Reviews 01–05 into a single platform-neutral logical model.

It is intended to be the working source for:
- PostgreSQL physical-schema design,
- Microsoft Dataverse table/relationship design,
- ETL/migration design from Excel v12.7,
- future application/UI design,
- generated Excel/report/dashboard views.

The v12.7 Excel workbook remains the frozen migration source and is not modified by this model.

## 2. Core modeling principles

1. **Authoritative data is stored once.**
2. **Many-to-many relationships use junction tables, not comma-separated strings.**
3. **Derived summaries, matrices, counts, and display lists are generated views.**
4. **Global reusable definitions are separated from scenario-specific behavior.**
5. **Configuration/placement inheritance is the default; overrides are sparse.**
6. **Signals and parameters have stable canonical definitions.**
7. **BMS, alarms, operator actions, and verification are first-class objects.**
8. **Requirements are distinct from scenarios.**
9. **Verification definitions are distinct from verification executions.**
10. **Released baselines are distinct from the live/current database state.**
11. **Raw v12.7 source values remain in migration staging until parity is validated.**
12. **The model remains platform-neutral until the physical implementation is selected.**

## 3. Domain architecture

### A. Core scenario/configuration/resource
Scenario is the center of the operational model. Configuration and Resource describe the allowed system architecture and the resources participating in a scenario.

Primary entities:
- Scenario
- SystemArea
- Configuration
- Resource
- ConfigurationResource
- ScenarioConfiguration
- ScenarioResource

### B. Reusable logic and state machine
Reusable patterns are references/templates. Actual scenario behavior is carried by scenario-specific states and transitions.

Primary entities:
- LogicPattern
- ScenarioLogicPattern
- StateDefinition
- ScenarioState
- ScenarioStateSignal
- ScenarioStateResourceAction
- ScenarioTransition
- ScenarioTransitionParameter

### C. Signals, interfaces, and parameters
Signal defines the logical point; InterfaceEndpoint/InterfaceDefinition define where/how it moves. Parameter defines timers, thresholds, setpoints, deadbands, and similar controls data.

Primary entities:
- Signal
- InterfaceEndpoint
- InterfaceDefinition
- ScenarioSignal
- Parameter
- UnitDefinition
- ScenarioParameter

### D. Placement, BMS, alarm, operator
BTM and FTM are placement values, not separate schema columns. BMS interactions, alarms, and operator actions are explicit traceable records.

Primary entities:
- PlacementType
- ElectricalBoundary
- ScenarioPlacement
- ScenarioBMSProfile
- BMSInteraction
- BMSInteractionSignal
- AlarmDefinition
- ScenarioAlarm
- AlarmSignal
- OperatorAction
- ScenarioOperatorAction

### E. Requirements, verification, standards
Requirements state system obligations; scenarios provide operating context; verification demonstrates satisfaction.

Primary entities:
- Requirement
- ScenarioRequirement
- VerificationCase
- VerificationMethod
- RequirementVerification
- ScenarioTransitionVerification
- Standard
- StandardClause
- RequirementStandard

### F. Design basis and governance
Design-basis items capture governing architecture, assumptions, constraints, and philosophies. Assumptions and unresolved open items have distinct lifecycles.

Primary entities:
- DesignBasisItem
- DesignBasisType
- ScenarioDesignBasis
- RequirementDesignBasis
- Assumption
- OpenItem
- OpenItemType
- LikelihoodMethodology
- LikelihoodLevel
- Baseline

## 4. Recommended V-model traceability

```text
Design Basis / Standard Clause
            ↓
        Requirement
            ↓
 Scenario / Logic Pattern
            ↓
 State / Transition
            ↓
 Signal / Parameter / BMS / Alarm
            ↓
      Verification Case
            ↓
   Verification Execution
            ↓
    Evidence / Issue / Result
```

Not every path must traverse every object. The point is that each object can be linked explicitly where traceability is meaningful.

## 5. MVP implementation boundary

The MVP should be capable of reproducing the engineering content and major views of v12.7 while improving referential integrity.

MVP includes:
- core scenario/configuration/resource entities,
- logic patterns, global state definitions, scenario states, transitions,
- signals/interfaces and timers/setpoints,
- scenario/configuration/signal/parameter junctions,
- BMS profile/interactions,
- placement types and scenario placement,
- alarm definitions and scenario/alarm/signal links,
- operator action at scenario level,
- requirements and requirement traceability,
- verification cases and key coverage links,
- standards and clauses,
- design basis,
- assumptions/open items,
- common controlled vocabularies,
- likelihood methodology,
- baseline record for the imported v12.7 source.

The MVP deliberately does **not** need every possible fine-grained link on Day 1.

## 6. Phase 2 candidates

Defer until the MVP is stable:
- configuration-specific signal overrides,
- physical SignalImplementation/site tag mapping,
- compound ParameterComponent structures,
- detailed state-specific parameters,
- resource-fallback sequencing if migration shows it is not yet consistently structured,
- placement-specific transition overrides,
- detailed BMS overlay interaction links,
- advanced alarm latching/shelving philosophy,
- operator action links at every state/transition/alarm/BMS context,
- verification executions/evidence repository,
- fine-grained signal/parameter/alarm/BMS verification links,
- formal Decision records,
- object-level revision/baseline manifests where the selected platform provides native audit history.

## 7. Physical implementation constraints

### PostgreSQL
- strong fit for junction tables, referential integrity, views, constraints, audit extensions, and API/UI flexibility;
- object revision and baseline manifest can be implemented explicitly;
- ETL is straightforward with Python.

### Dataverse
- strong fit for tables, relationships, model-driven forms, security, auditing, Power Apps, Power Automate, and Power BI;
- native auditing may reduce the need for custom ObjectRevision tables;
- licensing and storage/relationship limits must be confirmed before physical design.

The logical model intentionally avoids features that require either platform.

## 8. Migration strategy

### Stage 0 — Freeze
Treat `20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx` as the immutable source artifact.

### Stage 1 — Staging
Load each Excel tab/record into staging tables with:
- source_sheet,
- source_row,
- raw source values,
- source workbook version,
- import timestamp.

### Stage 2 — Normalize
Transform into controlled entities and junctions:
- split ID lists,
- resolve references,
- normalize controlled vocabularies,
- generate stable IDs where needed,
- preserve unresolved values for review.

### Stage 3 — Validate
Run:
- orphan-reference checks,
- uniqueness checks,
- controlled-vocabulary checks,
- relationship-count checks,
- flattened-view parity checks against Excel,
- verification/configuration/signal count reconciliation.

### Stage 4 — Baseline
Create the first migrated baseline representing v12.7.

### Stage 5 — Application
Build UI/forms/views only after the migrated data model is validated.

## 9. Derived views to recreate Excel behavior

Recommended views:
- Scenario Register View
- Configuration Master View
- Scenario Signal Matrix View
- State Machine Detail View
- State Transition Matrix View
- Verification Matrix View
- Timers & Setpoints View
- Standards Crosswalk View
- Assumptions & Open Items View
- Dashboard / coverage metrics
- Scenario Detail composite view

The goal is that users can still obtain familiar Excel-style outputs without storing duplicate data.

## 10. Architecture checkpoint

v0.8 is complete enough to proceed to a physical-platform comparison.

The next recommended work product is a **Dataverse vs PostgreSQL Implementation Assessment** based directly on this model, including:
- table/relationship mapping,
- licensing/cost assumptions,
- security/audit model,
- ETL path,
- UI approach,
- reporting/export approach,
- maintainability,
- expected implementation effort,
- recommended pilot scope.
