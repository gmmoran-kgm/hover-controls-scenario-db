PRAGMA foreign_keys = ON;

-- Controlled vocabulary for what a signal physically depends on. install_flag ties the four
-- DER classes to the installed-resource columns of `configurations`; site-level classes have none.
CREATE TABLE resource_classes (
  resource_class TEXT PRIMARY KEY,
  install_flag   TEXT CHECK (install_flag IN ('wind','pv','bess','genset'))
);

-- The installed-resource configurations (was: Configuration Master).
CREATE TABLE configurations (
  config_id TEXT PRIMARY KEY,
  config_name TEXT,
  wind_installed TEXT,
  pv_installed TEXT,
  bess_installed TEXT,
  genset_installed TEXT,
  bms_integration_present TEXT,
  grid_forming_resource TEXT,
  islandable_mode_capability TEXT,
  use_case TEXT,
  mms_topology_logic_note TEXT,
  island_capable TEXT,
  black_start_capable TEXT,
  requires_pcc_breaker_control TEXT,
  requires_load_shed_scheme TEXT,
  requires_synchronization_check TEXT,
  requires_genset_start_logic TEXT,
  requires_renewable_curtailment_logic TEXT,
  bas_load_shed_integration_available TEXT,
  island_building_loads_allowed TEXT,
  island_scope TEXT,
  preferred_grid_forming_source TEXT,
  grid_forming_capability_confirmed TEXT,
  black_start_source TEXT,
  island_resync_authority TEXT,
  btm_ftm_topology_note TEXT,
  bms_role_in_scenario_configuration TEXT,
  bms_interface_type TEXT,
  bms_data_direction TEXT,
  bms_control_authority TEXT,
  bms_failure_impact TEXT,
  bms_presence TEXT,
  validity_notes TEXT
);

-- State machine vocabulary S0-S18 (was: State Definitions).
CREATE TABLE states (
  state_id TEXT PRIMARY KEY,
  state_name TEXT,
  state_class TEXT,
  purpose TEXT,
  typical_entry_criteria TEXT,
  mms_evaluation_logic TEXT,
  typical_mms_actions TEXT,
  required_inputs TEXT,
  allowed_commands_interfaces TEXT,
  typical_exit_criteria TEXT,
  timeout_fallback_behavior TEXT,
  operator_approval_required TEXT,
  automatic_recovery_allowed TEXT,
  related_transition_classes TEXT,
  implementation_notes TEXT,
  btm_interpretation TEXT,
  ftm_interpretation TEXT,
  placement_specific_required_inputs TEXT,
  placement_specific_exit_criteria TEXT
);

-- Reusable MMS logic patterns (was: Logic Pattern Library).
CREATE TABLE logic_patterns (
  pattern_id TEXT PRIMARY KEY,
  logic_pattern TEXT,
  pattern_family TEXT,
  purpose TEXT,
  entry_condition TEXT,
  standard_mms_response_chain TEXT,
  fallback_escalation TEXT,
  recovery_exit_criteria TEXT
);

-- Timers, thresholds and setpoints (was: Timers & Setpoints).
CREATE TABLE timers_setpoints (
  param_id TEXT PRIMARY KEY,
  parameter TEXT,
  applies_to TEXT,
  default_value TEXT,
  adjustable_range TEXT,
  units TEXT,
  basis_standard_clause TEXT,
  applicable_scenario_family TEXT,
  set_by TEXT,
  confirm_at TEXT,
  notes TEXT
);

-- Recovery families (was: Recovery Criteria).
CREATE TABLE recovery_criteria (
  recovery_family TEXT PRIMARY KEY,
  applies_to TEXT,
  minimum_recovery_criteria TEXT,
  operator_approval TEXT,
  recommended_data_to_review_before_closure TEXT
);

-- Control-objective priority ranking (was: Arbitration Rules).
CREATE TABLE arbitration_rules (
  priority_rank TEXT PRIMARY KEY,
  control_objective TEXT,
  overrides TEXT,
  typical_mms_behavior TEXT,
  example_scenarios_patterns TEXT
);

-- Assumptions, open items, decisions (was: Assumptions & Open Items).
CREATE TABLE assumptions_open_items (
  item_id TEXT PRIMARY KEY,
  type TEXT,
  topic_area TEXT,
  item_description TEXT,
  reason_impact TEXT,
  recommended_resolution_decision TEXT,
  status TEXT,
  owner TEXT,
  priority TEXT,
  due_date TEXT,
  impacted_tabs TEXT,
  impacted_scenarios TEXT,
  decision_required TEXT,
  source_tab TEXT
);

-- Standard clause -> MMS coverage. Scenario scope text kept for display; explicit links in standard_scenario_links.
CREATE TABLE standards_crosswalk (
  crosswalk_id TEXT PRIMARY KEY,
  standard TEXT,
  clause_section TEXT,
  requirement_topic TEXT,
  applicable_resource TEXT,
  mms_scenario_id TEXT,
  mms_scenario_title TEXT,
  mms_response_coverage TEXT,
  primary_controller_responsibility TEXT,
  mms_responsibility TEXT,
  gap_status TEXT,
  source_basis TEXT,
  notes TEXT
);

-- One row per signal (was: Signal & Interface Register). Signal attributes live ONLY here.
-- required_resource_interface keeps the original mixed text; resource_class is the clean controlled value.
CREATE TABLE signals (
  signal_id TEXT PRIMARY KEY,
  source_tab_basis TEXT,
  source_system TEXT,
  destination_system TEXT,
  signal_name TEXT,
  signal_category TEXT,
  direction TEXT,
  interface_type TEXT,
  data_type TEXT,
  units_values TEXT,
  update_rate TEXT,
  required_for_autonomous_operation TEXT,
  required_for_optimization TEXT,
  required_for_bms_integration TEXT,
  failure_behavior TEXT,
  hmi_alarm_required TEXT,
  notes TEXT,
  signal_family TEXT,
  hardware_software_type TEXT,
  physical_component_required TEXT,
  software_data_stream_required TEXT,
  primary_scenario_families TEXT,
  target_update_rate TEXT,
  data_quality_requirement TEXT,
  cybersecurity_access TEXT,
  design_responsibility TEXT,
  required_resource_interface TEXT,
  resource_class TEXT NOT NULL REFERENCES resource_classes(resource_class),
  signal_role TEXT,
  required_condition TEXT,
  status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active','Reserved')),
  operational_update_rate TEXT
);

-- One row per scenario (was: Scenario Register identity/definition/response columns).
CREATE TABLE scenarios (
  scenario_id TEXT PRIMARY KEY,
  scenario_title TEXT,
  resource_system_area TEXT,
  scenario_category TEXT,
  scenario_description_trigger TEXT,
  operating_mode TEXT,
  likelihood_score REAL,
  potential_severity TEXT,
  primary_detection_inputs TEXT,
  mms_logic_decision_area TEXT,
  typical_mms_response_objective TEXT,
  primary_controller_interface TEXT,
  mms_involvement_level INTEGER CHECK (mms_involvement_level IN (1,2,3)),
  owner TEXT,
  logic_development_status TEXT,
  bms_applicable TEXT,
  transition_rank TEXT,
  signal_basis TEXT,
  sitewide_signal_configs TEXT
);

-- Junction form of scenarios.sitewide_signal_configs, parsed once at load time (same pattern as
-- scenario_patterns / scenario_timers) so v_signal_configs can join it directly instead of parsing text.
CREATE TABLE scenario_sitewide_configs (
  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),
  config_id   TEXT NOT NULL REFERENCES configurations(config_id),
  PRIMARY KEY (scenario_id, config_id)
);

-- Logic/response detail per scenario.
CREATE TABLE scenario_logic (
  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id),
  lead_pattern_id TEXT,
  command_priority TEXT,
  detection_trigger TEXT,
  required_mms_inputs TEXT,
  validation_logic TEXT,
  initial_mms_action TEXT,
  dispatch_control_action TEXT,
  protection_safety_action TEXT,
  primary_controller_command TEXT,
  confirmation_feedback TEXT,
  alarm_notification TEXT,
  fallback_action TEXT,
  recovery_criteria TEXT,
  data_logging_requirement TEXT,
  human_approval_required TEXT,
  implementation_notes TEXT,
  key_timers_setpoints_see_timers_setpoints_tab TEXT
);

-- State-machine attributes that are decisions, not derivations.
CREATE TABLE scenario_state_info (
  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id),
  terminal_state TEXT,
  uses_safety_protection_escalation TEXT,
  primary_fallback_path TEXT,
  s8_re_route_options TEXT,
  s8_behavior_note TEXT,
  configuration_specific_state_modifier TEXT,
  automatic_recovery_allowed TEXT,
  human_reset_required TEXT,
  state_path_override TEXT,
  state_path_length_override TEXT,
  uses_fallback_override TEXT
);

-- Which resources a scenario requires/controls. Drives applicable configurations.
CREATE TABLE scenario_resources (
  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id),
  wind_required TEXT,
  pv_required TEXT,
  bess_required TEXT,
  genset_required TEXT,
  optional_resources TEXT,
  applicability_basis TEXT,
  topology_commissioning_check TEXT,
  required_resources TEXT,
  controlled_resources TEXT,
  required_any_of TEXT
);

-- Resource substitution responses.
CREATE TABLE scenario_substitution (
  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id),
  substitute_response_if_resource_missing TEXT,
  resource_not_installed_response TEXT,
  resource_installed_but_unavailable_response TEXT,
  resource_installed_but_locked_out_response TEXT,
  resource_installed_but_failed_response TEXT
);

-- HMI / alarm attributes.
CREATE TABLE scenario_hmi (
  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id),
  hmi_alarm_required TEXT,
  alarm_priority TEXT,
  operator_action_required TEXT,
  alarm_id TEXT,
  reset_clear_condition TEXT,
  latching TEXT,
  shelving_allowed TEXT,
  historian_tags_signals TEXT,
  related_primary_controller TEXT,
  status TEXT,
  notes TEXT
);

-- Test-case identifiers.
CREATE TABLE scenario_testing (
  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id),
  test_case_id TEXT,
  commissioning_applicable TEXT,
  state_machine_test_case_id TEXT
);

-- BTM / FTM placement attributes.
CREATE TABLE scenario_placement (
  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id),
  placement_applicability TEXT,
  primary_electrical_boundary TEXT,
  btm_building_load_center_impact TEXT,
  ftm_utility_interconnection_impact TEXT,
  non_export_export_mode_relevance TEXT,
  critical_load_load_shed_relevance TEXT,
  btm_ftm_notes TEXT,
  btm_state_path_interpretation TEXT,
  ftm_state_path_interpretation TEXT,
  primary_boundary_for_s8_stability TEXT,
  primary_boundary_for_s9_closeout TEXT,
  btm_hmi_operating_mode TEXT,
  ftm_hmi_operating_mode TEXT,
  btm_operator_action TEXT,
  ftm_operator_action TEXT,
  building_bas_display_required TEXT,
  pcc_utility_display_required TEXT,
  ftm_applicable TEXT,
  btm_primary_boundary TEXT,
  ftm_primary_boundary TEXT,
  building_load_center_logic_required TEXT,
  non_export_logic_required TEXT,
  export_limit_logic_required TEXT,
  bas_load_shed_logic_required TEXT,
  placement_specific_response_modifier TEXT
);

-- BMS attributes. Stored ONLY for the BMS-applicable scenarios; every other scenario takes the
-- single row in bms_defaults (was: repeated identical 'not applicable' boilerplate).
CREATE TABLE scenario_bms (
  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id),
  bms_role TEXT,
  bms_dependency_level TEXT,
  bms_signals_required TEXT,
  bms_command_response_required TEXT,
  bms_confirmation_required_before_action TEXT,
  bms_alarm_notification_required TEXT,
  mms_behavior_if_bms_unavailable TEXT,
  bms_integration_notes TEXT,
  bms_scenario_logic_note TEXT,
  bms_state_overlay TEXT,
  bms_command_confirmation_needed TEXT,
  bms_fallback_path TEXT,
  bms_state_machine_notes TEXT,
  bms_logic_step_required TEXT,
  bms_data_validation TEXT,
  bms_command_request TEXT,
  bms_confirmation_feedback TEXT,
  bms_fallback_action TEXT,
  bms_alarm_notification TEXT,
  bms_signals_referenced TEXT,
  bms_logic_notes TEXT,
  bms_alarm_routing TEXT,
  bms_operator_action TEXT,
  bms_alarm_notes TEXT
);
CREATE TABLE bms_defaults (
  id INTEGER PRIMARY KEY CHECK (id=1),
  bms_role TEXT,
  bms_dependency_level TEXT,
  bms_signals_required TEXT,
  bms_command_response_required TEXT,
  bms_confirmation_required_before_action TEXT,
  bms_alarm_notification_required TEXT,
  mms_behavior_if_bms_unavailable TEXT,
  bms_integration_notes TEXT,
  bms_scenario_logic_note TEXT,
  bms_state_overlay TEXT,
  bms_command_confirmation_needed TEXT,
  bms_fallback_path TEXT,
  bms_state_machine_notes TEXT,
  bms_logic_step_required TEXT,
  bms_data_validation TEXT,
  bms_command_request TEXT,
  bms_confirmation_feedback TEXT,
  bms_fallback_action TEXT,
  bms_alarm_notification TEXT,
  bms_signals_referenced TEXT,
  bms_logic_notes TEXT,
  bms_alarm_routing TEXT,
  bms_operator_action TEXT,
  bms_alarm_notes TEXT
);

-- Which logic patterns a scenario uses, in order (was: semicolon/comma-delimited text).
CREATE TABLE scenario_patterns (
  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),
  pattern_id  TEXT NOT NULL REFERENCES logic_patterns(pattern_id),
  position    INTEGER NOT NULL,
  is_lead     INTEGER NOT NULL CHECK (is_lead IN (0,1)),
  PRIMARY KEY (scenario_id, pattern_id)
);

-- Which timers/setpoints a scenario references (parsed from the Key Timers text; text kept in scenario_logic).
CREATE TABLE scenario_timers (
  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),
  param_id    TEXT NOT NULL REFERENCES timers_setpoints(param_id),
  position    INTEGER NOT NULL,
  PRIMARY KEY (scenario_id, param_id)
);

-- Which signals each scenario uses. This pair is the ENTIRE information content of the old
-- Scenario Signal Matrix; all other columns are looked up (signal or scenario) or computed.
CREATE TABLE scenario_signals (
  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),
  signal_id   TEXT NOT NULL REFERENCES signals(signal_id),
  PRIMARY KEY (scenario_id, signal_id)
);

-- One row per (scenario, state) actually used (was: State Machine Detail). Title, state name and the
-- four DER command flags are looked up; the active state path is computed from these rows, in
-- path_position order (the real state sequence is not always numeric -- e.g. emergency routes go
-- S7 before S5 -- so row order at load time is preserved explicitly rather than inferred from the ID).
CREATE TABLE scenario_states (
  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),
  state_id    TEXT NOT NULL REFERENCES states(state_id),
  path_position INTEGER NOT NULL,
  state_type TEXT,
  entry_action_mms_evaluation TEXT,
  guard_permissive_conditions TEXT,
  mms_action_output TEXT,
  primary_inputs TEXT,
  commands_interfaces TEXT,
  verification_feedback TEXT,
  fallback_skip_logic TEXT,
  applicable_configurations TEXT,
  suppressed_configurations TEXT,
  configuration_specific_modifier TEXT,
  terminal_recovery_note TEXT,
  human_reset_required TEXT,
  automatic_recovery_allowed TEXT,
  open_design_items TEXT,
  pcc_switchgear_command TEXT,
  load_command TEXT,
  operator_hmi_action TEXT,
  state_test_step_id TEXT,
  bms_state_overlay TEXT,
  bms_interface_check TEXT,
  bms_command_request TEXT,
  bms_confirmation_feedback TEXT,
  bms_fallback_skip_logic TEXT,
  bms_notes TEXT,
  PRIMARY KEY (scenario_id, state_id)
);

-- One row per allowed state transition (was: State Transition Matrix). State names/title looked up.
CREATE TABLE transitions (
  scenario_id   TEXT NOT NULL REFERENCES scenarios(scenario_id),
  from_state_id TEXT NOT NULL REFERENCES states(state_id),
  to_state_id   TEXT NOT NULL REFERENCES states(state_id),
  transition_trigger TEXT,
  guard_conditions TEXT,
  fallback_routing TEXT,
  applicable_configurations TEXT,
  configuration_specific_modifier TEXT,
  priority_basis TEXT,
  transition_class TEXT,
  timer_debounce_required TEXT,
  operator_confirmation_required TEXT,
  protection_interlock_required TEXT,
  state_machine_test_case_id TEXT,
  expected_result TEXT,
  pass_fail_evidence TEXT,
  btm_guard_conditions TEXT,
  ftm_guard_conditions TEXT,
  placement_specific_transition_note TEXT,
  bms_transition_trigger TEXT,
  bms_guard_condition TEXT,
  bms_timeout_debounce TEXT,
  bms_fallback_routing TEXT,
  bms_operator_hmi_requirement TEXT,
  bms_transition_notes TEXT,
  PRIMARY KEY (scenario_id, from_state_id, to_state_id)
);

-- One row per scenario of test-specification text (was: columns repeated on every verification row).
-- Per-configuration rows are GENERATED by v_verification_rows.
CREATE TABLE verification_specs (
  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id),
  precondition_template  TEXT,
  bms_precondition_template TEXT,
  inputs_stimulus TEXT,
  expected_mms_response TEXT,
  expected_hmi_alarm TEXT,
  expected_command_feedback TEXT,
  evidence_required TEXT,
  placement_applicability TEXT,
  btm_acceptance_criteria TEXT,
  ftm_acceptance_criteria TEXT,
  building_load_evidence_required TEXT,
  pcc_utility_evidence_required TEXT,
  non_export_export_limit_evidence TEXT,
  bms_expected_result TEXT,
  bms_evidence_required TEXT
);
-- Text used for scenarios with no BMS test (uniform across all non-BMS scenarios).
CREATE TABLE verification_defaults (
  id INTEGER PRIMARY KEY CHECK (id=1),
  bms_test_case_id TEXT,
  bms_precondition TEXT
);

-- Exact Verification ID / Test Case ID for rows whose IDs do not follow the standard pattern
-- VER-MG-<n>-CFG-<nn> (the v13.0 workbook has 500 rows of the form VER-MG-SCN-<n>-CFG-<nn>; emptied in v14.2). v_verification_rows
-- uses these where present and generates the standard ID everywhere else.
CREATE TABLE verification_id_overrides (
  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),
  config_id   TEXT NOT NULL REFERENCES configurations(config_id),
  verification_id TEXT NOT NULL,
  test_case_id    TEXT NOT NULL,
  PRIMARY KEY (scenario_id, config_id)
);

-- Test outcomes: the ONE thing a verification row can legitimately hold that is not derivable.
-- Empty until your team starts recording results; this is what turns the register into a working
-- test tracker rather than just a specification.
CREATE TABLE verification_results (
  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),
  config_id   TEXT NOT NULL REFERENCES configurations(config_id),
  result      TEXT CHECK (result IN ('Not run','Pass','Fail','Blocked')),
  evidence    TEXT,
  tested_by   TEXT,
  tested_on   TEXT,
  notes       TEXT,
  PRIMARY KEY (scenario_id, config_id)
);

-- Explicit standard <-> scenario links (was: prose such as 'All' or 'MG-SCN-303 through MG-SCN-375').
CREATE TABLE standard_scenario_links (
  crosswalk_id TEXT NOT NULL REFERENCES standards_crosswalk(crosswalk_id),
  scenario_id  TEXT NOT NULL REFERENCES scenarios(scenario_id),
  PRIMARY KEY (crosswalk_id, scenario_id)
);


-- Seed: controlled vocabulary
INSERT INTO resource_classes VALUES ('Wind / VAWT','wind');
INSERT INTO resource_classes VALUES ('Solar PV','pv');
INSERT INTO resource_classes VALUES ('BESS','bess');
INSERT INTO resource_classes VALUES ('Genset / Fuel','genset');
INSERT INTO resource_classes VALUES ('Building Load / BMS',NULL);
INSERT INTO resource_classes VALUES ('PCC / Grid / Switchgear',NULL);
INSERT INTO resource_classes VALUES ('HMI / SCADA / Historian',NULL);
INSERT INTO resource_classes VALUES ('Weather / Environmental',NULL);
INSERT INTO resource_classes VALUES ('Safety / Emergency',NULL);
INSERT INTO resource_classes VALUES ('Scheduling / Market / Time',NULL);

-- =====================================================================================
-- VIEWS: every value that used to be hand-copied is recomputed here, so it cannot drift.
-- =====================================================================================

-- Scenario applicable configurations = configs that have EVERY required resource installed
-- (and, for BMS scenarios, BMS integration present). If required_any_of is set, at least one
-- of the listed resources must also be installed.
CREATE VIEW v_scenario_configs AS
SELECT s.scenario_id, c.config_id
FROM scenarios s
JOIN scenario_resources r ON r.scenario_id = s.scenario_id
CROSS JOIN configurations c
WHERE (r.wind_required   <> 'Yes' OR c.wind_installed   = 'Yes')
  AND (r.pv_required     <> 'Yes' OR c.pv_installed     = 'Yes')
  AND (r.bess_required   <> 'Yes' OR c.bess_installed   = 'Yes')
  AND (r.genset_required <> 'Yes' OR c.genset_installed = 'Yes')
  AND (COALESCE(r.required_any_of,'') = ''
       OR (instr(r.required_any_of,'Wind')   > 0 AND c.wind_installed   = 'Yes')
       OR (instr(r.required_any_of,'PV')     > 0 AND c.pv_installed     = 'Yes')
       OR (instr(r.required_any_of,'BESS')   > 0 AND c.bess_installed   = 'Yes')
       OR (instr(r.required_any_of,'Genset') > 0 AND c.genset_installed = 'Yes'))
  AND (s.bms_applicable  =  'No'   OR c.bms_integration_present = 'Yes');

-- Likelihood tier is a pure function of the score (non-overlapping ranges, confirmed
-- against the Likelihood Methodology tab's own thresholds).
CREATE VIEW v_scenarios AS
SELECT s.*,
       CASE WHEN likelihood_score >= 90 THEN 'Very High'
            WHEN likelihood_score >= 70 THEN 'High'
            WHEN likelihood_score >= 40 THEN 'Medium'
            WHEN likelihood_score >= 15 THEN 'Low'
            WHEN likelihood_score >= 3  THEN 'Very Low'
            ELSE 'Extremely Low' END AS likelihood_tier
FROM scenarios s;

-- Main state path (S0-S9), its length and the fallback flag, computed from the state rows
-- actually used, in their real load-time order (path_position). The 20 BMS scenarios have
-- no S0-S9 path (their machine is the S10-S18 overlay, described as branching text); those
-- keep an explicit override. has_escalation_state counts S7 (safety) or S18 (BMS life safety).
CREATE VIEW v_scenario_state_path AS
SELECT s.scenario_id,
       COALESCE(i.state_path_override, m.path)                               AS active_state_path,
       COALESCE(i.state_path_length_override, CAST(m.n AS TEXT))             AS state_path_length,
       COALESCE(i.uses_fallback_override,
                CASE WHEN EXISTS (SELECT 1 FROM scenario_states x WHERE x.scenario_id=s.scenario_id AND x.state_id='S6')
                     THEN 'Yes' ELSE 'No' END)                               AS uses_fallback_state,
       CASE WHEN EXISTS (SELECT 1 FROM scenario_states x WHERE x.scenario_id=s.scenario_id AND x.state_id IN ('S7','S18'))
            THEN 1 ELSE 0 END                                                AS has_escalation_state
FROM scenarios s
JOIN scenario_state_info i ON i.scenario_id = s.scenario_id
LEFT JOIN (SELECT scenario_id, group_concat(state_id, ' → ') AS path, count(*) AS n
           FROM (SELECT scenario_id, state_id FROM scenario_states
                 WHERE CAST(substr(state_id,2) AS INTEGER) <= 9
                 ORDER BY scenario_id, path_position)
           GROUP BY scenario_id) m ON m.scenario_id = s.scenario_id;

-- Applicable configurations PER SIGNAL.
-- DER-class signals (install_flag set): scenario configs narrowed to configs having that
-- resource installed. Confirmed 100% reliable against v13.0.
-- Site-wide-class signals (install_flag NULL -- building, PCC, HMI, weather, scheduling,
-- safety): NOT simply "all scenario configs". This is a genuine scenario-level fact, stored
-- on scenarios.sitewide_signal_configs / scenario_sitewide_configs (see build_db.py),
-- joined back in here so the same view still serves both classes.
CREATE VIEW v_signal_configs AS
SELECT ss.scenario_id, ss.signal_id, vc.config_id
FROM scenario_signals ss
JOIN signals g            ON g.signal_id = ss.signal_id
JOIN resource_classes rc  ON rc.resource_class = g.resource_class
JOIN v_scenario_configs vc ON vc.scenario_id = ss.scenario_id
JOIN configurations c     ON c.config_id = vc.config_id
WHERE (rc.install_flag = 'wind'   AND c.wind_installed   = 'Yes')
   OR (rc.install_flag = 'pv'     AND c.pv_installed     = 'Yes')
   OR (rc.install_flag = 'bess'   AND c.bess_installed   = 'Yes')
   OR (rc.install_flag = 'genset' AND c.genset_installed = 'Yes')
UNION
SELECT ss.scenario_id, ss.signal_id, swc.config_id
FROM scenario_signals ss
JOIN signals g  ON g.signal_id = ss.signal_id
JOIN resource_classes rc ON rc.resource_class = g.resource_class
JOIN scenario_sitewide_configs swc ON swc.scenario_id = ss.scenario_id
WHERE rc.install_flag IS NULL;

-- Verification rows: one per (scenario x applicable config), generated from the spec row.
-- Verification/Test Case IDs normally follow VER-MG-<n>-CFG-<nn> / TC-MG-<n>-CFG-<nn>. Rows listed in
-- verification_id_overrides keep a stored ID instead. That table is currently empty: the 500 rows that
-- once used the form VER-MG-SCN-<n>-CFG-<nn> (MG-SCN-501 to 528 and 539 to 558) were standardized in
-- release v14.2. BMS Test Case IDs were never "-MMS-", so were unaffected by the MMS->MG rename.
CREATE VIEW v_verification_rows AS
SELECT COALESCE(o.verification_id, 'VER-MG-' || substr(s.scenario_id,8) || '-CFG-' || substr(c.config_id,5)) AS verification_id,
       COALESCE(o.test_case_id,    'TC-MG-'  || substr(s.scenario_id,8) || '-CFG-' || substr(c.config_id,5)) AS test_case_id,
       s.scenario_id, s.scenario_title, c.config_name,
       replace(vs.precondition_template,'{CFG}',c.config_id)         AS preconditions,
       CASE WHEN s.bms_applicable <> 'No'
            THEN 'TC-BMS-' || substr(s.scenario_id,8) || '-CFG-' || substr(c.config_id,5)
            ELSE d.bms_test_case_id END                              AS bms_test_case_id,
       COALESCE(replace(vs.bms_precondition_template,'{CFG}',c.config_id), d.bms_precondition) AS bms_precondition,
       vs.*
FROM v_scenario_configs vc
JOIN scenarios s              ON s.scenario_id = vc.scenario_id
JOIN configurations c         ON c.config_id   = vc.config_id
JOIN verification_specs vs    ON vs.scenario_id = vc.scenario_id
LEFT JOIN verification_id_overrides o ON o.scenario_id = vc.scenario_id AND o.config_id = vc.config_id
CROSS JOIN verification_defaults d;

-- Signal summary that used to be typed by hand into the Signal Register.
CREATE VIEW v_signal_summary AS
SELECT g.signal_id,
       count(ss.scenario_id) AS required_scenario_count,
       group_concat(ss.scenario_id, ', ') AS applicable_scenario_ids
FROM signals g LEFT JOIN scenario_signals ss ON ss.signal_id = g.signal_id
GROUP BY g.signal_id;

-- Consistency check for a column that is a DECISION, not something fully derivable: it
-- must not silently disagree with whether the scenario's state path has an escalation state.
CREATE VIEW v_check_escalation_flag AS
SELECT s.scenario_id, i.uses_safety_protection_escalation AS stored_flag, p.has_escalation_state
FROM scenarios s
JOIN scenario_state_info i ON i.scenario_id = s.scenario_id
JOIN v_scenario_state_path p ON p.scenario_id = s.scenario_id
WHERE (i.uses_safety_protection_escalation LIKE 'Yes%') <> (p.has_escalation_state = 1);
