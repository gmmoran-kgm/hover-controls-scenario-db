# Microgrid Controls Data Model — Design Review 01
## Scenario + Configuration + Resource backbone (v0.3)
Date: 2026-09-23
Source baseline: 20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx

## Purpose
This review converts the first backbone group of the v0.2 logical model into a cleaner relational design before any platform-specific implementation. v12.7 remains frozen and unchanged.

## 1. Scenario
### Keep as first-class entity
`Scenario` remains the central object and stable engineering identifier.

### Recommended fields
- `scenario_id` — PK; preserve MG-SCN-### identifiers.
- `title` — authoritative.
- `description` — authoritative.
- `initiating_condition` — authoritative where separable from description.
- `system_area_id` — FK to `SystemArea` (rename from `ResourceArea` to avoid ambiguity with actual resources).
- `category_id` — FK to `ScenarioCategory`.
- `operating_mode_id` — FK to `OperatingMode`.
- `likelihood_level_id` — FK to `LikelihoodLevel`.
- `severity_level_id` — FK to `SeverityLevel`.
- `owner_id` — FK to `Owner` or future directory identity.
- `logic_status_id` — FK to `Status`.

### Changes from v0.2
1. Rename `ResourceArea` → `SystemArea`. The current field is a classification of the scenario, not a physical resource.
2. Split `description_trigger` into `description` and `initiating_condition` in the future model. During migration, preserve the original source text and only split when the source semantics support it.
3. Treat `likelihood_score` as derived when it is deterministically produced by the likelihood methodology; retain an authoritative override only if engineering judgment explicitly permits one.
4. Do not place configuration lists, resource lists, signal lists, state lists, or logic-pattern lists on `Scenario`; those are relationships.

## 2. ScenarioControlLogic
### Keep, but reduce duplication
A one-to-one `ScenarioControlLogic` record is useful for human-readable scenario-level behavior. However, v0.2 still contains several fields that should eventually become summaries derived from normalized child entities.

### Keep authoritative on ScenarioControlLogic
- `decision_area`
- `response_objective`
- `mms_involvement_level`
- `command_priority`
- `detection_trigger`
- `validation_logic`
- `initial_mms_action`
- `dispatch_control_action`
- `protection_safety_action`
- `primary_controller_command`
- `confirmation_feedback`
- `fallback_action`
- `data_logging_requirement`
- `implementation_notes`

### Convert to derived or transitional fields
- `primary_detection_inputs` → ultimately derived from `ScenarioSignal` rows classified as detection inputs.
- `required_mms_inputs` → derived from `ScenarioSignal`.
- `alarm_notification_summary` → derived from `Alarm`.
- `recovery_criteria_summary` → derived from `RecoveryRule`.
- `human_approval_required` → derived from `OperatorAction` / approval rules.

The source text should be retained through migration for traceability, but these fields should not remain independently editable once normalized child data is authoritative.

## 3. Resource
### Keep as first-class controlled master
`Resource` represents a controllable or observable system resource/type, e.g. Wind, PV, BESS, Genset, Grid/PCC, BMS, Building Load, Switchgear.

### Recommended fields
- `resource_id` — PK.
- `name`.
- `resource_class_id` — controlled FK, not free text.
- `description`.
- `active_flag`.

### New supporting entity
`ResourceClass` should be added so DER / Grid / Building / Controls / Switchgear / External System classifications are controlled rather than free text.

## 4. Configuration
### Keep as first-class entity
A configuration is a valid system topology/capability combination such as one of the 30 existing configurations.

### Keep on Configuration
- `configuration_id`
- `name`
- `use_case` (candidate for future controlled lookup)
- `topology_logic_note`
- `island_capable`
- `black_start_capable`
- `requires_pcc_breaker_control`
- `requires_load_shed_scheme`
- `requires_sync_check`
- `requires_genset_start_logic`
- `requires_renewable_curtailment_logic`
- `island_building_loads_allowed`
- `island_scope`
- `island_resync_authority`
- `btm_ftm_topology_note`
- `validity_notes`

### Move out of Configuration or normalize further
- Wind/PV/BESS/Genset installed booleans → `ConfigurationResource`.
- `preferred_grid_forming_source` → resource-role relationship, not text.
- `black_start_source` → resource-role relationship, not text.
- `grid_forming_capability_confirmed` → capability of configuration-resource pairing, not generic configuration property.
- BMS presence/role/interface/direction/control/failure fields → `ConfigurationBMSProfile` (or resource-specific interface profile), because BMS is a resource with its own configuration-specific characteristics.
- `bas_load_shed_integration_available` → candidate capability record rather than generic configuration column.

## 5. ConfigurationResource
### Recommended semantic rule
A row means the resource is part of the configuration. Therefore `installed` is redundant in the normalized target schema and should be removed after migration validation.

Recommended fields:
- `configuration_id` — PK/FK.
- `resource_id` — PK/FK.
- `role` — preferably controlled or linked to `ResourceRole`.
- `grid_forming_capable` — configuration-specific capability.
- `black_start_capable` — configuration-specific capability.
- `capability_confirmed` — engineering confirmation status.
- `notes`.

This is cleaner than retaining separate Wind/PV/BESS/Genset columns on Configuration.

## 6. ScenarioConfiguration
### Keep as M:N junction
This is a true relationship and should be authoritative.

Recommended fields:
- `scenario_id` — PK/FK.
- `configuration_id` — PK/FK.
- `applicability_basis`.
- `topology_commissioning_check`.
- `response_modifier`.
- `applicability_status` — optional controlled status for future review/approval.

The comma-separated Applicable Configurations field in Excel becomes a generated display value only.

## 7. ScenarioResource
### Keep as M:N junction
This should become the authoritative source for which resources a scenario requires, controls, observes, or can use conditionally.

Recommended fields:
- `scenario_id` — PK/FK.
- `resource_id` — PK/FK.
- `requirement_level_id` — FK to controlled `ResourceRequirementLevel`.
- `role_id` — FK to `ResourceRole` where practical.
- `missing_response`.
- `unavailable_response`.
- `locked_out_response`.
- `failed_response`.
- `notes`.

### Substitution/fallback refinement
The current free-text `substitute_response` is useful during migration but is not ideal as the long-term source of truth. Add `ScenarioResourceFallback` when fallback ordering matters:
- `scenario_id`
- `required_role_id`
- `primary_resource_id`
- `fallback_resource_id`
- `priority_order`
- `eligibility_condition`
- `notes`

This directly supports cases such as BESS → wind → genset grid-forming handover.

## 8. New controlled-reference entities introduced in v0.3
- `SystemArea` — renamed from ResourceArea.
- `ResourceClass` — DER, Grid, Building, Controls, Switchgear, External System, etc.
- `ResourceRole` — Grid Former, Black Start Source, Dispatchable Source, Flexible Load, Measurement Source, etc.
- `ResourceRequirementLevel` — Required, Optional, Conditional, Controlled, Observed, Not Applicable.

These prevent small spelling or terminology differences from becoming distinct database values.

## 9. Cardinality decisions
- Scenario N:1 SystemArea.
- Scenario M:N Configuration via ScenarioConfiguration.
- Configuration M:N Resource via ConfigurationResource.
- Scenario M:N Resource via ScenarioResource.
- ScenarioResource 1:N ScenarioResourceFallback where fallback behavior is defined.
- Configuration 1:0..1 ConfigurationBMSProfile.
- ResourceClass 1:N Resource.

## 10. Authoritative vs derived decisions
### Authoritative
Scenario identity/definition; configuration definitions; resource master; scenario-configuration applicability; configuration-resource membership/capability; scenario-resource requirement/role; fallback ordering.

### Derived
Comma-separated applicable configuration list; installed-resource summary columns; required-resource summary columns; preferred/fallback source display strings; scenario counts; configuration counts; dashboard values.

### Transitional-only source preservation
Original combined scenario description/trigger text; ScenarioControlLogic summary fields that are later replaced by Signal/Alarm/Recovery/OperatorAction relationships; free-text substitution summaries.

## 11. Migration rule
No v12.7 data is deleted during ETL. When a source column is normalized or made derived, its original value is retained in migration staging/audit data until the normalized target has been validated against the source.

## 12. Result
This backbone is suitable for PostgreSQL, Dataverse, SQLite prototype, or structured-file export. No platform-specific decision is required at this stage.
