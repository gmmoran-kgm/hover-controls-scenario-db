# Microgrid Controls Data Model — Design Review 04
## BMS Interaction + Alarm/HMI + Operator Action + Placement
### v0.6 — 2026-09-23

## Purpose
This review refines the portions of the v12.7 Microgrid Controls Scenario Register that describe:
- BMS interaction and BMS overlay behavior,
- alarms, HMI messages, alarm routing, and historian requirements,
- operator actions and approvals,
- BTM/FTM placement-dependent behavior.

The objective is to preserve all engineering content while removing paired BTM/FTM columns, free-text cross-references, and duplicated BMS/alarm/operator descriptions that should instead be explicit relationships.

## 1. Placement model — key change
The v0.2 model used one wide `ScenarioPlacement` row per scenario with separate BTM and FTM columns. v0.6 normalizes this into one row per Scenario × Placement Type.

### Proposed entities
**PlacementType**
- placement_type_id (PK)
- code: BTM / FTM
- name
- description

**ElectricalBoundary**
- electrical_boundary_id (PK)
- code
- name
- description
- placement_type_id (FK, optional where boundary is generic)

**ScenarioPlacement**
- scenario_id (PK/FK)
- placement_type_id (PK/FK)
- applicable
- applicability_role: Primary / Secondary / Conditional / Not Applicable
- primary_boundary_id (FK)
- impact_description
- state_path_interpretation
- hmi_operating_mode
- response_modifier
- display_required
- building_load_center_logic_required
- non_export_logic_required
- export_limit_logic_required
- bas_load_shed_logic_required
- notes

This removes mirrored columns such as `BTM Building Load Center Impact` / `FTM Utility Interconnection Impact`, `BTM State Path Interpretation` / `FTM State Path Interpretation`, and `BTM Operator Action` / `FTM Operator Action`.

### Design principle
BTM and FTM are data values, not schema columns. Adding a future placement type should require a new `PlacementType` record, not a database redesign.

## 2. BMS interaction model — key change
The v12.7 Scenario Register contains more than twenty BMS-oriented columns. Those columns mix:
- scenario-level BMS applicability,
- BMS dependency,
- requested actions,
- returned confirmation,
- state overlays,
- signals,
- timeout/fallback behavior,
- alarms,
- operator actions.

Those are not all attributes of one object.

### Proposed entities
**ScenarioBMSProfile**
One row per scenario when BMS integration is relevant.
- scenario_id (PK/FK)
- applicable
- role
- dependency_level
- behavior_if_unavailable
- integration_notes
- logic_notes

**BMSInteraction**
Zero-to-many ordered interactions per scenario.
- bms_interaction_id (PK)
- scenario_id (FK)
- sequence_no
- interaction_type
- trigger_or_context
- direction
- request_or_command
- response_expected
- confirmation_required
- timeout_parameter_id (FK, optional)
- fallback_action
- notes

Recommended controlled `direction` values:
- MMS → BMS
- BMS → MMS
- Bidirectional

The model preserves the architecture rule that the MMS is the intermediary: tertiary AI recommendations pass through MMS, and BMS retains authority over building-side execution.

**BMSInteractionSignal**
- bms_interaction_id (PK/FK)
- signal_id (PK/FK)
- signal_role: Trigger / Request / Command / Feedback / Confirmation / Heartbeat / Quality / Fallback input

This replaces `BMS Signals Required` and `BMS Signals Referenced` as authoritative comma-separated text.

**BMSInteractionStateOverlay**
- bms_interaction_id (PK/FK)
- scenario_state_id (FK)
- overlay_state_id (FK to BMS-domain StateDefinition)
- entry_or_exit_role
- notes

This turns values such as `S10 - BMS Not Applicable` into real state relationships.

## 3. Alarm / HMI model — key change
v12.7 already contains a unique Alarm ID for each of the 597 scenarios (`ALM-MMS-001`, etc.). The current data therefore migrates cleanly, but the future schema should permit more than one alarm per scenario.

### Proposed entities
**AlarmDefinition**
- alarm_id (PK)
- priority_id (FK)
- hmi_message
- trigger_condition
- reset_clear_condition
- latching_mode_id (FK)
- shelving_policy_id (FK)
- related_resource_id (FK, optional)
- status_id (FK)
- notes

**ScenarioAlarm**
- scenario_id (PK/FK)
- alarm_id (PK/FK)
- required
- alarm_role
- sequence_or_priority
- notes

This removes the assumption that an alarm must belong to exactly one scenario while preserving the current 1:1 data.

**AlarmSignal**
- alarm_id (PK/FK)
- signal_id (PK/FK)
- signal_role: Trigger / Historian / Display / Reset / Diagnostic

This replaces the free-text `Historian Tags / Signals` field over time.

### Controlled references
Create controlled reference entities for:
- AlarmPriority
- AlarmLatchingMode
- AlarmShelvingPolicy

The current source contains phrases such as `Event only`, `No / event-based`, and `Controlled by alarm philosophy`; these should be normalized while retaining original text in migration staging.

## 4. Operator action model — key change
Operator requirements currently appear in multiple places:
- Scenario Register `Human Approval Required?`
- Scenario Register `Operator Action Required?`
- BTM and FTM operator-action columns
- BMS operator-action columns
- State Definitions `Operator Approval Required?`
- Recovery Criteria `Operator Approval`
- transition-level HMI/operator text.

A single scenario-level Boolean cannot represent all of those correctly.

### Proposed entity
**OperatorAction**
- operator_action_id (PK)
- action_type_id (FK)
- instruction
- approval_required
- acknowledgement_required
- timing_or_deadline
- notes

### Explicit context relations
Use typed junction tables rather than a generic `context_type/context_id` pair so foreign-key integrity is preserved:
- ScenarioOperatorAction
- ScenarioPlacementOperatorAction
- BMSInteractionOperatorAction
- AlarmOperatorAction
- ScenarioStateOperatorAction
- ScenarioTransitionOperatorAction
- RecoveryRuleOperatorAction

This is slightly more verbose than a polymorphic reference but is much safer for an engineering configuration-controlled system.

## 5. HMI operating mode
HMI operating mode is placement-dependent in v12.7. It therefore belongs on `ScenarioPlacement`, not on the base Scenario.

Where a reusable vocabulary emerges, add:
**HMIOperatingMode**
- hmi_mode_id (PK)
- code
- name
- description

`ScenarioPlacement.hmi_mode_id` can then replace free text.

## 6. BMS alarms and operator action
BMS alarm/notification and operator action should not remain text attributes inside `BMSInteraction`.

Use relationships:
- BMSInteraction → AlarmDefinition through `BMSInteractionAlarm`
- BMSInteraction → OperatorAction through `BMSInteractionOperatorAction`

This lets the same interaction be tested, alarmed, and acted upon independently.

## 7. Placement-specific transitions
The v12.7 transition matrix includes placement notes plus BMS trigger/guard/fallback fields.

Recommended treatment:
- generic transition logic stays in `ScenarioTransition`;
- true placement exceptions become `ScenarioTransitionPlacementOverride`;
- BMS-specific transition behavior is represented by `BMSInteraction`, `BMSInteractionStateOverlay`, and transition links rather than another block of transition text.

**ScenarioTransitionPlacementOverride**
- transition_id (PK/FK)
- placement_type_id (PK/FK)
- trigger_override
- guard_override
- action_override
- boundary_id (FK)
- notes

Only create override rows when behavior differs from the base transition.

## 8. What becomes derived
The following should be generated rather than independently maintained wherever possible:
- scenario-level summary of BMS signals,
- scenario-level summary of BMS commands/confirmations,
- scenario-level summary of alarms,
- scenario-level summary of operator actions,
- BTM/FTM display strings,
- `HMI / Alarm Required?` where it can be derived from linked alarms,
- `Operator Action Required?` where it can be derived from linked operator actions.

The original v12.7 values remain in migration staging until parity is verified.

## 9. Migration rules
1. Freeze v12.7 as the migration source.
2. Preserve raw source columns in staging.
3. Convert paired BTM/FTM fields into ScenarioPlacement rows.
4. Create AlarmDefinition records from current `ALM-MMS-###` IDs.
5. Create ScenarioAlarm links for each migrated alarm.
6. Parse BMS blocks into ScenarioBMSProfile plus ordered BMSInteraction records.
7. Resolve signal lists into BMSInteractionSignal / AlarmSignal links where IDs can be verified.
8. Create OperatorAction records only from substantive actions/approvals; do not create records for `Not applicable`.
9. Compare generated flattened views back to v12.7 before deprecating any source column.

## 10. Decisions made in v0.6
- BTM/FTM are values in `PlacementType`, not separate schema columns.
- Placement behavior is Scenario × Placement, not one wide scenario record.
- BMS applicability/profile is separate from individual BMS interactions.
- BMS interactions may be multiple and ordered within a scenario.
- BMS signals are junction-table relationships, not authoritative string lists.
- BMS overlay states are explicit state relationships.
- Alarms are first-class reusable definitions with ScenarioAlarm links.
- Alarm historian/display/trigger signals are explicit relationships.
- Operator actions are first-class records with typed context junctions.
- Generic polymorphic `context_type/context_id` is rejected for the final schema because it weakens referential integrity.
- Placement-specific transition differences use sparse overrides.
- Summary flags/lists become derived where reliable.

## 11. Items intentionally deferred
- Final alarm rationalization philosophy and exact priority taxonomy.
- Exact controlled vocabulary for BMS dependency level.
- Whether HMI mode warrants its own entity or a small controlled enum.
- Final operator-action type taxonomy.
- Detailed alarm shelving/latching rules; these should align with Hover's eventual alarm-management philosophy.
- Verification links for BMS interactions and alarms; handled in the next V&V review.

## Recommendation
Adopt this v0.6 structure as the working logical model. It materially reduces duplication while preserving the controls architecture and creating direct traceability among BMS behavior, signals, overlay states, alarms, operator actions, placement, and transitions.
