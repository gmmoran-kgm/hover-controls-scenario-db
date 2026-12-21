# Microgrid Controls Data Model — Design Review 02
## Logic Pattern + State Definition + Scenario State + State Transition (v0.4)
Date: 2026-09-23  
Source baseline: `20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx`  
Prior model: Backbone v0.3 / Logical Model v0.2

## Purpose
This review refines how reusable logic, global MMS/BMS state definitions, scenario-specific state behavior, and state transitions are represented. The goal is to preserve the engineering intent in v12.7 while eliminating duplicated text and making the state machine queryable, testable, and suitable for implementation in PostgreSQL or Dataverse.

v12.7 remains frozen and unchanged.

## 1. Current-state observations from v12.7
- Logic Pattern Library: **23 reusable logic patterns**.
- State Definitions: **19 global definitions** (`S0`–`S18`).
- State Machine Detail: **5,048 scenario-state rows** across **597 scenarios**; average **8.46 states/scenario**.
- State Transition Matrix: **4,782 transition rows** across **597 scenarios**; average **8.01 transitions/scenario**.
- Base MMS states are primarily `S0`–`S9`.
- `S10`–`S18` are explicitly defined as **BMS substates/overlays** and are used by a subset of scenarios.
- The existing `State Machine Test Case ID` values (e.g. `TR-MMS-001-S0-S1`) are unique across all 4,782 transition rows and are structurally better suited to become stable transition business IDs than to remain merely test-step labels.
- Configuration lists and configuration modifiers are heavily repeated at state and transition level.
- Timer/debounce fields contain references to `TS-###` parameters mixed with prose, so they are relationships to Parameter records rather than simple booleans.

## 2. LogicPattern — retain as reusable design template
### Decision
`LogicPattern` remains a first-class master entity, but it is **not executable logic by itself** and does not automatically create states or transitions.

A pattern expresses reusable control intent:
- entry condition,
- normal response chain,
- fallback/escalation,
- recovery/exit criteria.

The scenario-specific state machine remains authoritative for detailed behavior.

### Recommended fields
- `pattern_id` — PK; preserve `LRP-##`.
- `name`.
- `pattern_family_id` — FK to controlled `LogicPatternFamily`.
- `purpose`.
- `entry_condition`.
- `standard_response_chain`.
- `fallback_escalation`.
- `recovery_exit_criteria`.
- `active_flag`.
- `revision_note`.

### Why
This prevents a dangerous ambiguity: changing a library pattern should not silently alter hundreds of scenario state machines. A logic-pattern change can instead generate an impact report identifying mapped scenarios for review.

## 3. ScenarioLogicPattern — refine relationship semantics
### Decision
Keep the M:N relationship, but explicitly describe the pattern's role in the scenario.

Recommended fields:
- `scenario_id` — PK/FK.
- `pattern_id` — PK/FK.
- `pattern_role_id` — Lead / Supporting / Fallback / Recovery / Advisory.
- `sequence_order` — nullable.
- `applicability_note`.
- `scenario_override_note`.

`is_lead` becomes **derived from `pattern_role_id = Lead`** and should not remain an independently editable Boolean.

### New controlled references
- `LogicPatternFamily`
- `LogicPatternRole`

## 4. StateDefinition — global controlled state catalog
### Decision
Keep **one global StateDefinition table** rather than creating separate state definitions per scenario, configuration, or placement.

State IDs `S0`–`S18` remain stable controlled identifiers.

### Important refinement: state domain
Add `state_domain_id`:
- `MMS_BASE` for the main MMS state framework (`S0`–`S9`).
- `BMS_OVERLAY` for the BMS substate framework (`S10`–`S18`).

This preserves the current state numbering while making clear that BMS states are an overlay/parallel state domain, not a sequential extension of S9.

### Recommended fields
- `state_id` — PK.
- `name`.
- `state_domain_id` — FK.
- `state_class_id` — FK.
- `purpose`.
- `typical_entry_criteria`.
- `typical_evaluation_logic`.
- `typical_actions`.
- `typical_required_inputs`.
- `typical_allowed_interfaces`.
- `typical_exit_criteria`.
- `typical_timeout_fallback`.
- `default_operator_approval_rule`.
- `default_auto_recovery_rule`.
- `implementation_notes`.
- `btm_interpretation`.
- `ftm_interpretation`.

### Authority rule
StateDefinition contains **template/default behavior**. Scenario-specific behavior in `ScenarioState` overrides or specializes it.

## 5. ScenarioState — authoritative scenario-specific state instance
### Decision
Retain `ScenarioState`, but make the scenario/state instance the authoritative unit for scenario-specific state behavior.

Recommended fields:
- `scenario_state_id` — PK, system-generated.
- `scenario_id` — FK.
- `state_id` — FK.
- `state_role_id` — Required / Applicable / Conditional / Overlay.
- `sequence_rank` — nullable; useful only for primary/default path ordering.
- `entry_action_evaluation`.
- `guard_permissive_conditions`.
- `mms_action_output`.
- `verification_feedback`.
- `fallback_skip_logic`.
- `terminal_recovery_note`.
- `human_reset_required`.
- `automatic_recovery_allowed`.
- `open_design_items`.
- `implementation_note`.

### Uniqueness
Default unique rule: `(scenario_id, state_id)`.

Do not permit repeated instances of the same state within one scenario unless a future engineering use case genuinely requires it. If repeated state instances are later needed, add an `instance_no` rather than allowing ambiguous duplicates.

## 6. ScenarioState inputs and resource actions — normalize instead of free-text/booleans
### ScenarioStateSignal
`Primary Inputs` should ultimately be represented through signal relationships:
- `scenario_state_id`
- `signal_id`
- `usage_role_id` (Detection / Guard / Control Input / Verification / Recovery)
- `required_flag`
- `notes`

The existing free-text `primary_inputs` field should be retained during migration and then become a generated summary.

### ScenarioStateResourceAction
Replace Wind/PV/BESS/Genset/PCC/Load command Booleans and broad `Commands / Interfaces` text with rows:
- `scenario_state_id`
- `resource_id`
- `action_type_id` (Observe / Request / Command / Inhibit / Enable / Curtail / Dispatch / Start / Stop / Verify / Shed, etc.)
- `required_flag`
- `action_note`

The legacy command booleans become derived indicators such as "does this state have any Command/Request action for Wind?"

### Operator/HMI
The `Operator / HMI Action?` Boolean should eventually derive from linked `OperatorAction` rows rather than remain independently authoritative.

## 7. State/configuration applicability — inherit by default; store only exceptions
### Current issue
Applicable/suppressed configuration lists are repeated across thousands of ScenarioState rows.

### Decision
A ScenarioState **inherits scenario-level applicability** from `ScenarioConfiguration` by default.

Create `ScenarioStateConfigurationOverride` only when a specific state differs from the scenario-level applicability.

Recommended fields:
- `scenario_state_id`
- `configuration_id`
- `override_type_id` — Include / Exclude / Modify.
- `modifier`.
- `rationale`.

This is preferable to materializing a full ScenarioState × Configuration junction for every inherited case.

## 8. BMS overlay modeling
### Decision
Keep BMS states in `StateDefinition`, but explicitly model the base-state-to-BMS-overlay association.

Add `ScenarioStateOverlay`:
- `base_scenario_state_id` — FK to ScenarioState.
- `overlay_scenario_state_id` — FK to ScenarioState.
- `overlay_role_id`.
- `notes`.

This converts the current `BMS State Overlay` text into a real relationship.

BMS-specific command/interface/confirmation/fallback details remain candidates for `BMSInteraction` and/or state-level signal/resource/action relationships. Avoid duplicating them permanently in ScenarioState once those normalized records exist.

## 9. ScenarioTransition — transition between scenario-state instances
### Major refinement
In v0.2, transitions referenced global `from_state_id` and `to_state_id`.

Change this to:
- `from_scenario_state_id`
- `to_scenario_state_id`

The global state IDs are derived through those state instances.

### Why
This guarantees that:
- both endpoints belong to the scenario's actual state model,
- transition-specific scenario behavior remains connected to the correct scenario-state records,
- future state-instance extensions can be supported without redesigning transitions.

### Transition business ID
Promote the current unique `State Machine Test Case ID` values such as `TR-MMS-001-S0-S1` into a stable:
- `transition_id` — business PK or alternate unique key.

Verification/test cases should later reference the transition rather than define its identity.

### Recommended core fields
- `transition_id`
- `scenario_id` — retained for query convenience/integrity.
- `from_scenario_state_id`
- `to_scenario_state_id`
- `transition_class_id`
- `rank`
- `trigger`
- `guard_conditions`
- `fallback_routing`
- `priority_basis`
- `configuration_independent_note`
- `active_flag`

## 10. Transition timer/debounce logic — normalize to Parameter relationships
### Current issue
`Timer / Debounce Required?` contains mixed prose and references such as:
`Yes - TS-067 ...; TS-069 ...; TS-062 ...`

It is not a Boolean.

### Decision
Add `ScenarioTransitionParameter`:
- `transition_id`
- `parameter_id`
- `parameter_role_id` — Debounce / Persistence / Timeout / Dwell / Delay / Verification Window.
- `sequence_order`
- `condition_note`

Then:
- `timer_debounce_required` becomes derived (`COUNT(ScenarioTransitionParameter) > 0`).
- original source prose is retained in migration staging until validated.

This creates direct change-impact traceability from a `TS-###` parameter to every affected transition.

## 11. Transition configuration and placement — override model
### ScenarioTransitionConfigurationOverride
Like states, a transition inherits scenario-level configuration applicability unless an exception exists.

Fields:
- `transition_id`
- `configuration_id`
- `override_type_id`
- `modifier`
- `rationale`

### ScenarioTransitionPlacementOverride
Move BTM/FTM-specific guard conditions and placement note out of the core transition:
- `transition_id`
- `placement_type_id` — BTM / FTM.
- `guard_conditions`
- `transition_note`.

This avoids dedicated BTM and FTM columns and supports future placement types without schema changes.

## 12. Transition BMS detail
Create optional `ScenarioTransitionBMSDetail` where BMS-specific transition behavior is needed:
- `transition_id`
- `bms_trigger`
- `bms_guard_condition`
- `bms_timeout_note` (transitional; eventually Parameter relationships)
- `bms_fallback_routing`
- `operator_hmi_requirement`
- `notes`.

Longer term, some of this may normalize further into BMSInteraction, OperatorAction, Signal, and Parameter relationships.

## 13. Transition verification fields — move to Verification
`Expected Result` and `Pass / Fail Evidence` describe verification, not transition logic.

Decision:
- migrate them into `VerificationCase` / transition-verification relationship,
- keep source text in staging during migration,
- derive verification coverage from linked verification records.

Similarly, `operator_confirmation_required` and `protection_interlock_required` may initially remain transition flags for migration, but the long-term authoritative records should be linked OperatorAction/interlock requirements.

## 14. TransitionClass — controlled reference
Create `TransitionClass` to eliminate variants such as:
- `Command Execution`
- `Command execution`
- `Fallback / Degraded`
- `Fallback`

Normalize synonyms during migration with an explicit crosswalk; do not silently merge without recording the source value.

## 15. Authoritative vs derived summary
### Authoritative
- LogicPattern definitions.
- ScenarioLogicPattern mappings/roles.
- StateDefinition templates.
- ScenarioState scenario-specific behavior.
- ScenarioStateSignal relationships.
- ScenarioStateResourceAction relationships.
- explicit state/configuration overrides.
- ScenarioStateOverlay relationships.
- ScenarioTransition logic.
- TransitionParameter relationships.
- transition configuration/placement overrides.
- BMS transition detail where required.

### Derived
- lead-pattern Boolean.
- comma-separated logic-pattern lists.
- scenario state-name/title repetition.
- primary-input text summary after signal normalization.
- Wind/PV/BESS/Genset/PCC/Load command booleans.
- applicable/suppressed configuration lists at state/transition level when inherited.
- from/to global state IDs on transitions.
- timer/debounce-required Boolean.
- BTM/FTM dedicated display columns.
- transition verification-status summary.

## 16. Migration checks required
During ETL:
1. Preserve every source row/value in staging.
2. Verify all 5,048 ScenarioState rows map to valid Scenario + StateDefinition records.
3. Verify all 4,782 transition IDs are unique and resolve to valid ScenarioState endpoints.
4. Parse all `TS-###` references in transition timer/debounce text and compare against Parameter master.
5. Compare state-level applicable configurations with ScenarioConfiguration to identify true overrides vs repeated inherited data.
6. Compare transition-level applicable configurations likewise.
7. Convert S10–S18 associations to the BMS overlay domain and validate base-state overlay relationships.
8. Crosswalk transition-class spelling/terminology variants.
9. Validate that generated legacy-style views reproduce the current workbook summaries before retiring duplicated fields.

## 17. Architectural conclusion
The v12.7 state-machine structure is fundamentally sound, but the database model should distinguish:
- **global templates** (`LogicPattern`, `StateDefinition`),
- **scenario-specific executable design** (`ScenarioState`, `ScenarioTransition`),
- **normalized dependencies** (Signal, ResourceAction, Parameter),
- **exceptions/overrides** (configuration, placement),
- **parallel overlay state domains** (BMS),
- **verification evidence** (separate from transition logic).

This model preserves the intent of the current workbook while materially reducing duplicated text and improving change-impact analysis, validation, test traceability, and eventual software implementation.
