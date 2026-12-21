# Microgrid Controls Logical Data Model v0.2

**Source baseline:** 20260923 v12.7 Microgrid Controls Scenario Register  
**Purpose:** platform-neutral logical schema prior to PostgreSQL/Dataverse selection.

## Key design decisions in v0.2

1. **Scenario remains the central business object**, but the current 136-column Scenario Register is decomposed into focused entities rather than reproduced as one wide table.

2. **Comma-separated ID lists are not authoritative storage.** Applicable configurations, logic patterns, signals, parameters, standards, etc. become junction-table rows.

3. **Resource booleans are normalized.** Wind/PV/BESS/genset presence and requirement flags become ConfigurationResource and ScenarioResource records. This permits future resources without schema changes.

4. **State definitions are separated from scenario-state behavior.** StateDefinition is global; ScenarioState carries scenario-specific entry/actions/guards/fallbacks.

5. **Transitions are first-class objects.** From/to state IDs are foreign keys; configuration-specific modifiers move to ScenarioTransitionConfiguration.

6. **Signals are defined once.** ScenarioSignal and ConfigurationSignal carry applicability/usage; Signal master no longer stores comma-separated applicable scenario/configuration IDs.

7. **Dashboard and summary fields become derived views.** Counts, state-path length, fallback flags, required-scenario counts, and repeated titles should be queried, not independently maintained.

8. **BMS, placement, alarms, operator actions, verification and standards receive explicit structures** so they can grow without widening the Scenario table.

9. **Design Basis and Likelihood Methodology are preserved as controlled reference data.**

10. **Baseline and RecordRevision are included now as governance hooks**, even if object-level revision history is implemented later.


## Deliberate v0.2 choices requiring review

- **BMSInteraction is 1:N**, not 1:1. v12.7 currently behaves mostly like one BMS block per scenario, but allowing multiple interactions avoids a future schema redesign.

- **Alarm is a separate entity.** v12.7 appears close to one alarm block per scenario, but one scenario may reasonably produce multiple alarms/HMI messages.

- **OperatorAction is separated from Alarm.** Operator approvals/actions also occur at state, transition and BMS contexts.

- **Formal Requirement is not yet a required core entity.** The schema leaves room to add Requirement and RequirementVerification later if the register becomes a full requirements-management system.

- **ResourceCapability is deferred.** It may become useful for grid-forming, black-start, curtailment and synchronization capabilities, but v0.2 keeps those largely in Configuration until the data is reviewed.

- **RecoveryRule and ArbitrationRule remain reusable reference/policy entities.** Direct junctions to Scenario/LogicPattern can be added after reviewing whether current examples are authoritative links or explanatory text.


## Entity count

- 44 logical entities/supporting tables
- 30 explicit modeled relationships
- 396 field definitions


## Recommended next checkpoint: entity-by-entity review

Review in this order: **Scenario → Configuration/Resource → LogicPattern → State/Transition → Signal → Parameter → Placement/BMS/Alarm → Verification → Standards/Design Basis/Open Items → governance.** After approval, convert v0.2 into a physical PostgreSQL and/or Dataverse schema and run an ETL dry-run from v12.7.
