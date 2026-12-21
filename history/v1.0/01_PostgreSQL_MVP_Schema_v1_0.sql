
-- Microgrid Controls Physical Pilot Schema v1.0
-- Based on Integrated Logical Model v0.8
-- Platform: PostgreSQL
-- Date: 2026-09-23
-- Notes:
--   * UUID technical PKs + preserved Hover business IDs as UNIQUE keys.
--   * Source workbook remains immutable migration source.
--   * Phase 2 entities are intentionally omitted from the MVP physical schema unless needed for migration.
--   * Requires pgcrypto for gen_random_uuid().

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE SCHEMA IF NOT EXISTS mcs;
CREATE SCHEMA IF NOT EXISTS mcs_stg;

SET search_path TO mcs, public;

-- ============================================================
-- COMMON REFERENCE TABLES
-- ============================================================

CREATE TABLE record_status (
    record_status_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE responsible_party (
    responsible_party_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    party_code text UNIQUE,
    name text NOT NULL,
    party_type text,
    email text,
    active boolean NOT NULL DEFAULT true
);

CREATE TABLE severity_level (
    severity_level_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    ordinal_value integer,
    name text NOT NULL,
    description text
);

CREATE TABLE likelihood_methodology (
    likelihood_methodology_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    methodology_code text NOT NULL UNIQUE,
    name text NOT NULL,
    version text NOT NULL,
    description text,
    effective_date date,
    status_id uuid REFERENCES record_status(record_status_id)
);

CREATE TABLE likelihood_level (
    likelihood_level_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    likelihood_methodology_id uuid NOT NULL REFERENCES likelihood_methodology(likelihood_methodology_id),
    code text NOT NULL,
    ordinal_value integer NOT NULL,
    label text NOT NULL,
    definition text,
    frequency_guidance text,
    UNIQUE (likelihood_methodology_id, code),
    UNIQUE (likelihood_methodology_id, ordinal_value)
);

CREATE TABLE lifecycle_stage (
    lifecycle_stage_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE unit_definition (
    unit_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    symbol text,
    quantity_type text,
    notes text
);

-- ============================================================
-- CORE SCENARIO / CONFIGURATION / RESOURCE
-- ============================================================

CREATE TABLE system_area (
    system_area_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE resource_class (
    resource_class_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE resource (
    resource_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    resource_code text NOT NULL UNIQUE,
    name text NOT NULL,
    resource_class_id uuid REFERENCES resource_class(resource_class_id),
    description text,
    status_id uuid REFERENCES record_status(record_status_id)
);

CREATE TABLE resource_role (
    resource_role_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE resource_requirement_level (
    requirement_level_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE configuration (
    configuration_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    configuration_code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text,
    status_id uuid REFERENCES record_status(record_status_id),
    owner_id uuid REFERENCES responsible_party(responsible_party_id),
    source_row integer,
    source_workbook_version text
);

CREATE TABLE scenario (
    scenario_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scenario_code text NOT NULL UNIQUE,
    title text NOT NULL,
    description text,
    initiating_condition text,
    system_area_id uuid REFERENCES system_area(system_area_id),
    severity_level_id uuid REFERENCES severity_level(severity_level_id),
    likelihood_level_id uuid REFERENCES likelihood_level(likelihood_level_id),
    status_id uuid REFERENCES record_status(record_status_id),
    owner_id uuid REFERENCES responsible_party(responsible_party_id),
    notes text,
    source_row integer,
    source_workbook_version text
);

CREATE TABLE configuration_resource (
    configuration_id uuid NOT NULL REFERENCES configuration(configuration_id) ON DELETE CASCADE,
    resource_id uuid NOT NULL REFERENCES resource(resource_id),
    grid_forming_capability text,
    black_start_capability text,
    capability_notes text,
    PRIMARY KEY (configuration_id, resource_id)
);

CREATE TABLE scenario_configuration (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    configuration_id uuid NOT NULL REFERENCES configuration(configuration_id),
    applicability_type text,
    notes text,
    PRIMARY KEY (scenario_id, configuration_id)
);

CREATE TABLE scenario_resource (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    resource_id uuid NOT NULL REFERENCES resource(resource_id),
    resource_role_id uuid REFERENCES resource_role(resource_role_id),
    requirement_level_id uuid REFERENCES resource_requirement_level(requirement_level_id),
    notes text,
    PRIMARY KEY (scenario_id, resource_id, resource_role_id)
);

-- ============================================================
-- LOGIC PATTERNS / STATES / TRANSITIONS
-- ============================================================

CREATE TABLE logic_pattern (
    logic_pattern_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    logic_pattern_code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text,
    template_logic text,
    status_id uuid REFERENCES record_status(record_status_id)
);

CREATE TABLE scenario_logic_pattern (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    logic_pattern_id uuid NOT NULL REFERENCES logic_pattern(logic_pattern_id),
    notes text,
    PRIMARY KEY (scenario_id, logic_pattern_id)
);

CREATE TABLE state_definition (
    state_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    state_code text NOT NULL UNIQUE,
    state_domain text NOT NULL,
    name text NOT NULL,
    description text,
    operator_approval_default boolean,
    status_id uuid REFERENCES record_status(record_status_id)
);

CREATE TABLE scenario_state (
    scenario_state_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    state_id uuid NOT NULL REFERENCES state_definition(state_id),
    sequence_no integer,
    entry_condition text,
    entry_actions text,
    steady_state_behavior text,
    exit_condition text,
    exit_actions text,
    applicability_notes text,
    UNIQUE (scenario_id, state_id, sequence_no)
);

CREATE TABLE scenario_transition (
    transition_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    transition_code text NOT NULL UNIQUE,
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    from_scenario_state_id uuid NOT NULL REFERENCES scenario_state(scenario_state_id),
    to_scenario_state_id uuid NOT NULL REFERENCES scenario_state(scenario_state_id),
    trigger_condition text,
    guard_condition text,
    action_logic text,
    fallback_logic text,
    transition_priority integer,
    notes text
);

-- ============================================================
-- SIGNALS / INTERFACES / PARAMETERS
-- ============================================================

CREATE TABLE interface_endpoint (
    endpoint_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    endpoint_code text NOT NULL UNIQUE,
    name text NOT NULL,
    endpoint_type text,
    description text
);

CREATE TABLE interface_definition (
    interface_definition_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    interface_code text NOT NULL UNIQUE,
    name text NOT NULL,
    protocol text,
    implementation_class text,
    description text
);

CREATE TABLE signal (
    signal_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    signal_code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text,
    source_endpoint_id uuid REFERENCES interface_endpoint(endpoint_id),
    destination_endpoint_id uuid REFERENCES interface_endpoint(endpoint_id),
    interface_definition_id uuid REFERENCES interface_definition(interface_definition_id),
    data_type text,
    unit_id uuid REFERENCES unit_definition(unit_id),
    nominal_range text,
    update_rate text,
    required_optional text,
    loss_of_signal_behavior text,
    quality_behavior text,
    status_id uuid REFERENCES record_status(record_status_id),
    source_row integer
);

CREATE TABLE scenario_signal (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    signal_id uuid NOT NULL REFERENCES signal(signal_id),
    usage_type text,
    required boolean,
    criticality text,
    failure_response text,
    notes text,
    PRIMARY KEY (scenario_id, signal_id)
);

CREATE TABLE scenario_state_signal (
    scenario_state_id uuid NOT NULL REFERENCES scenario_state(scenario_state_id) ON DELETE CASCADE,
    signal_id uuid NOT NULL REFERENCES signal(signal_id),
    signal_role text NOT NULL,
    notes text,
    PRIMARY KEY (scenario_state_id, signal_id, signal_role)
);

CREATE TABLE parameter (
    parameter_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    parameter_code text NOT NULL UNIQUE,
    name text NOT NULL,
    parameter_type text,
    description text,
    unit_id uuid REFERENCES unit_definition(unit_id),
    default_value_text text,
    min_value_text text,
    max_value_text text,
    set_by_party_id uuid REFERENCES responsible_party(responsible_party_id),
    confirm_at_stage_id uuid REFERENCES lifecycle_stage(lifecycle_stage_id),
    status_id uuid REFERENCES record_status(record_status_id),
    notes text,
    source_row integer
);

CREATE TABLE scenario_parameter (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    parameter_id uuid NOT NULL REFERENCES parameter(parameter_id),
    usage_context text,
    notes text,
    PRIMARY KEY (scenario_id, parameter_id)
);

CREATE TABLE scenario_transition_parameter (
    transition_id uuid NOT NULL REFERENCES scenario_transition(transition_id) ON DELETE CASCADE,
    parameter_id uuid NOT NULL REFERENCES parameter(parameter_id),
    parameter_role text,
    notes text,
    PRIMARY KEY (transition_id, parameter_id)
);

-- ============================================================
-- PLACEMENT / BMS / ALARM / OPERATOR
-- ============================================================

CREATE TABLE placement_type (
    placement_type_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE electrical_boundary (
    electrical_boundary_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    boundary_code text NOT NULL UNIQUE,
    name text NOT NULL,
    placement_type_id uuid REFERENCES placement_type(placement_type_id),
    description text
);

CREATE TABLE scenario_placement (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    placement_type_id uuid NOT NULL REFERENCES placement_type(placement_type_id),
    applicable boolean NOT NULL DEFAULT true,
    applicability_role text,
    primary_boundary_id uuid REFERENCES electrical_boundary(electrical_boundary_id),
    impact_description text,
    state_path_interpretation text,
    hmi_operating_mode text,
    response_modifier text,
    display_required boolean,
    building_load_center_logic_required boolean,
    non_export_logic_required boolean,
    export_limit_logic_required boolean,
    load_shed_logic_required boolean,
    notes text,
    PRIMARY KEY (scenario_id, placement_type_id)
);

CREATE TABLE scenario_bms_profile (
    scenario_id uuid PRIMARY KEY REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    applicable boolean NOT NULL DEFAULT false,
    role text,
    dependency_level text,
    behavior_if_unavailable text,
    integration_notes text,
    logic_notes text
);

CREATE TABLE bms_interaction (
    bms_interaction_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    bms_interaction_code text UNIQUE,
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    sequence_no integer NOT NULL,
    interaction_type text,
    trigger_or_context text,
    direction text,
    request_or_command text,
    response_expected text,
    confirmation_required boolean,
    timeout_parameter_id uuid REFERENCES parameter(parameter_id),
    fallback_action text,
    notes text,
    UNIQUE (scenario_id, sequence_no)
);

CREATE TABLE bms_interaction_signal (
    bms_interaction_id uuid NOT NULL REFERENCES bms_interaction(bms_interaction_id) ON DELETE CASCADE,
    signal_id uuid NOT NULL REFERENCES signal(signal_id),
    signal_role text NOT NULL,
    notes text,
    PRIMARY KEY (bms_interaction_id, signal_id, signal_role)
);

CREATE TABLE alarm_priority (
    alarm_priority_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    ordinal_value integer,
    description text
);

CREATE TABLE alarm_definition (
    alarm_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    alarm_code text NOT NULL UNIQUE,
    priority_id uuid REFERENCES alarm_priority(alarm_priority_id),
    hmi_message text,
    trigger_condition text,
    reset_clear_condition text,
    latching_mode text,
    shelving_policy text,
    related_resource_id uuid REFERENCES resource(resource_id),
    status_id uuid REFERENCES record_status(record_status_id),
    notes text
);

CREATE TABLE scenario_alarm (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    alarm_id uuid NOT NULL REFERENCES alarm_definition(alarm_id),
    required boolean,
    alarm_role text,
    sequence_or_priority integer,
    notes text,
    PRIMARY KEY (scenario_id, alarm_id)
);

CREATE TABLE alarm_signal (
    alarm_id uuid NOT NULL REFERENCES alarm_definition(alarm_id) ON DELETE CASCADE,
    signal_id uuid NOT NULL REFERENCES signal(signal_id),
    signal_role text NOT NULL,
    notes text,
    PRIMARY KEY (alarm_id, signal_id, signal_role)
);

CREATE TABLE operator_action_type (
    operator_action_type_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE operator_action (
    operator_action_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    operator_action_code text UNIQUE,
    operator_action_type_id uuid REFERENCES operator_action_type(operator_action_type_id),
    instruction text NOT NULL,
    approval_required boolean,
    acknowledgement_required boolean,
    timing_or_deadline text,
    notes text
);

CREATE TABLE scenario_operator_action (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    operator_action_id uuid NOT NULL REFERENCES operator_action(operator_action_id),
    notes text,
    PRIMARY KEY (scenario_id, operator_action_id)
);

-- ============================================================
-- REQUIREMENTS / VERIFICATION / STANDARDS
-- ============================================================

CREATE TABLE requirement_type (
    requirement_type_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE requirement (
    requirement_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    requirement_code text NOT NULL UNIQUE,
    requirement_type_id uuid REFERENCES requirement_type(requirement_type_id),
    title text,
    requirement_statement text NOT NULL,
    rationale text,
    source_type text,
    source_reference text,
    parent_requirement_id uuid REFERENCES requirement(requirement_id),
    status_id uuid REFERENCES record_status(record_status_id),
    owner_id uuid REFERENCES responsible_party(responsible_party_id),
    verification_required boolean NOT NULL DEFAULT true,
    notes text
);

CREATE TABLE scenario_requirement (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    requirement_id uuid NOT NULL REFERENCES requirement(requirement_id),
    trace_role text,
    notes text,
    PRIMARY KEY (scenario_id, requirement_id)
);

CREATE TABLE verification_method (
    verification_method_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE verification_case (
    verification_case_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    verification_case_code text NOT NULL UNIQUE,
    title text,
    objective text,
    verification_method_id uuid REFERENCES verification_method(verification_method_id),
    procedure_reference text,
    preconditions text,
    expected_result text,
    pass_fail_criteria text,
    evidence_requirements text,
    owner_id uuid REFERENCES responsible_party(responsible_party_id),
    status_id uuid REFERENCES record_status(record_status_id),
    lifecycle_stage_id uuid REFERENCES lifecycle_stage(lifecycle_stage_id),
    notes text
);

CREATE TABLE requirement_verification (
    requirement_id uuid NOT NULL REFERENCES requirement(requirement_id) ON DELETE CASCADE,
    verification_case_id uuid NOT NULL REFERENCES verification_case(verification_case_id),
    coverage_role text,
    required boolean,
    notes text,
    PRIMARY KEY (requirement_id, verification_case_id)
);

CREATE TABLE scenario_verification (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    verification_case_id uuid NOT NULL REFERENCES verification_case(verification_case_id),
    configuration_id uuid REFERENCES configuration(configuration_id),
    placement_type_id uuid REFERENCES placement_type(placement_type_id),
    required boolean,
    coverage_role text,
    notes text,
    PRIMARY KEY (scenario_id, verification_case_id, configuration_id, placement_type_id)
);

CREATE TABLE scenario_transition_verification (
    transition_id uuid NOT NULL REFERENCES scenario_transition(transition_id) ON DELETE CASCADE,
    verification_case_id uuid NOT NULL REFERENCES verification_case(verification_case_id),
    required boolean,
    notes text,
    PRIMARY KEY (transition_id, verification_case_id)
);

CREATE TABLE standard (
    standard_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    standard_code text NOT NULL UNIQUE,
    organization text,
    designation text NOT NULL,
    title text,
    edition text,
    publication_year integer,
    status_id uuid REFERENCES record_status(record_status_id),
    notes text
);

CREATE TABLE standard_clause (
    standard_clause_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    standard_id uuid NOT NULL REFERENCES standard(standard_id) ON DELETE CASCADE,
    clause_reference text NOT NULL,
    clause_title text,
    requirement_summary text,
    applicability_notes text,
    source_reference text,
    UNIQUE (standard_id, clause_reference)
);

CREATE TABLE requirement_standard (
    requirement_id uuid NOT NULL REFERENCES requirement(requirement_id) ON DELETE CASCADE,
    standard_clause_id uuid NOT NULL REFERENCES standard_clause(standard_clause_id),
    applicability_type text,
    rationale text,
    compliance_status text,
    notes text,
    PRIMARY KEY (requirement_id, standard_clause_id)
);

-- ============================================================
-- DESIGN BASIS / ASSUMPTIONS / OPEN ITEMS / BASELINES
-- ============================================================

CREATE TABLE design_basis_type (
    design_basis_type_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE design_basis_item (
    design_basis_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    design_basis_code text NOT NULL UNIQUE,
    design_basis_type_id uuid REFERENCES design_basis_type(design_basis_type_id),
    title text,
    statement text NOT NULL,
    applicability_scope text,
    source_type text,
    source_reference text,
    rationale text,
    status_id uuid REFERENCES record_status(record_status_id),
    owner_id uuid REFERENCES responsible_party(responsible_party_id),
    effective_date date,
    superseded_date date,
    notes text
);

CREATE TABLE scenario_design_basis (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    design_basis_id uuid NOT NULL REFERENCES design_basis_item(design_basis_id),
    relationship_type text,
    notes text,
    PRIMARY KEY (scenario_id, design_basis_id)
);

CREATE TABLE requirement_design_basis (
    requirement_id uuid NOT NULL REFERENCES requirement(requirement_id) ON DELETE CASCADE,
    design_basis_id uuid NOT NULL REFERENCES design_basis_item(design_basis_id),
    relationship_type text,
    notes text,
    PRIMARY KEY (requirement_id, design_basis_id)
);

CREATE TABLE assumption (
    assumption_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    assumption_code text NOT NULL UNIQUE,
    title text,
    statement text NOT NULL,
    category text,
    rationale text,
    owner_id uuid REFERENCES responsible_party(responsible_party_id),
    status_id uuid REFERENCES record_status(record_status_id),
    date_accepted date,
    review_due_date date,
    source_reference text,
    notes text
);

CREATE TABLE open_item_type (
    open_item_type_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text
);

CREATE TABLE open_item (
    open_item_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    open_item_code text NOT NULL UNIQUE,
    open_item_type_id uuid REFERENCES open_item_type(open_item_type_id),
    title text,
    description text NOT NULL,
    priority text,
    status_id uuid REFERENCES record_status(record_status_id),
    owner_id uuid REFERENCES responsible_party(responsible_party_id),
    date_opened date,
    target_date date,
    resolution text,
    resolution_date date,
    notes text
);

CREATE TABLE scenario_open_item (
    scenario_id uuid NOT NULL REFERENCES scenario(scenario_id) ON DELETE CASCADE,
    open_item_id uuid NOT NULL REFERENCES open_item(open_item_id),
    relationship_type text,
    notes text,
    PRIMARY KEY (scenario_id, open_item_id)
);

CREATE TABLE baseline (
    baseline_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    baseline_code text NOT NULL UNIQUE,
    baseline_name text NOT NULL,
    baseline_version text NOT NULL,
    description text,
    status_id uuid REFERENCES record_status(record_status_id),
    created_at timestamptz NOT NULL DEFAULT now(),
    released_at timestamptz,
    released_by uuid REFERENCES responsible_party(responsible_party_id),
    source_artifact_reference text,
    notes text
);

-- ============================================================
-- USEFUL INDEXES
-- ============================================================

CREATE INDEX idx_scenario_system_area ON scenario(system_area_id);
CREATE INDEX idx_scenario_severity ON scenario(severity_level_id);
CREATE INDEX idx_scenario_likelihood ON scenario(likelihood_level_id);
CREATE INDEX idx_scenario_state_scenario ON scenario_state(scenario_id);
CREATE INDEX idx_transition_scenario ON scenario_transition(scenario_id);
CREATE INDEX idx_signal_source_endpoint ON signal(source_endpoint_id);
CREATE INDEX idx_signal_dest_endpoint ON signal(destination_endpoint_id);
CREATE INDEX idx_bms_interaction_scenario ON bms_interaction(scenario_id);
CREATE INDEX idx_verification_method ON verification_case(verification_method_id);
CREATE INDEX idx_open_item_status ON open_item(status_id);

-- ============================================================
-- BASIC DERIVED VIEWS
-- ============================================================

CREATE OR REPLACE VIEW v_scenario_configuration_summary AS
SELECT
    s.scenario_code,
    s.title,
    string_agg(c.configuration_code, ', ' ORDER BY c.configuration_code) AS applicable_configurations
FROM scenario s
LEFT JOIN scenario_configuration sc ON sc.scenario_id = s.scenario_id
LEFT JOIN configuration c ON c.configuration_id = sc.configuration_id
GROUP BY s.scenario_id, s.scenario_code, s.title;

CREATE OR REPLACE VIEW v_scenario_signal_summary AS
SELECT
    s.scenario_code,
    s.title,
    count(ss.signal_id) AS signal_count,
    string_agg(sig.signal_code, ', ' ORDER BY sig.signal_code) AS signal_codes
FROM scenario s
LEFT JOIN scenario_signal ss ON ss.scenario_id = s.scenario_id
LEFT JOIN signal sig ON sig.signal_id = ss.signal_id
GROUP BY s.scenario_id, s.scenario_code, s.title;

CREATE OR REPLACE VIEW v_requirement_verification_coverage AS
SELECT
    r.requirement_code,
    r.title,
    count(rv.verification_case_id) AS verification_case_count
FROM requirement r
LEFT JOIN requirement_verification rv ON rv.requirement_id = r.requirement_id
GROUP BY r.requirement_id, r.requirement_code, r.title;

-- ============================================================
-- STAGING TABLES
-- ============================================================
SET search_path TO mcs_stg, public;

CREATE TABLE import_batch (
    import_batch_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_workbook text NOT NULL,
    source_version text NOT NULL,
    imported_at timestamptz NOT NULL DEFAULT now(),
    imported_by text,
    notes text
);

-- Generic row-preserving staging table.
-- One row per source Excel row, with all raw columns held as JSONB.
CREATE TABLE source_row (
    staging_row_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    import_batch_id uuid NOT NULL REFERENCES import_batch(import_batch_id) ON DELETE CASCADE,
    source_sheet text NOT NULL,
    source_row_number integer NOT NULL,
    source_business_id text,
    raw_values jsonb NOT NULL,
    row_hash text,
    UNIQUE (import_batch_id, source_sheet, source_row_number)
);

CREATE INDEX idx_stg_source_row_sheet ON source_row(import_batch_id, source_sheet);
CREATE INDEX idx_stg_source_business_id ON source_row(source_business_id);

-- Error/warning queue generated during normalization.
CREATE TABLE migration_issue (
    migration_issue_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    import_batch_id uuid NOT NULL REFERENCES import_batch(import_batch_id) ON DELETE CASCADE,
    source_sheet text,
    source_row_number integer,
    source_business_id text,
    severity text NOT NULL,
    issue_type text NOT NULL,
    issue_message text NOT NULL,
    resolution_status text NOT NULL DEFAULT 'Open',
    resolution_notes text
);
