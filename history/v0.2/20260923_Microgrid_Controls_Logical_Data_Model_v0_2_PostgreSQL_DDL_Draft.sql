-- Microgrid Controls Logical Data Model v0.2
-- Platform-neutral model expressed as PostgreSQL-flavored DDL for review.

CREATE TABLE resource_area (resource_area_id varchar(30) PRIMARY KEY, name text NOT NULL, definition text);
CREATE TABLE scenario_category (category_id varchar(30) PRIMARY KEY, name text NOT NULL, definition text);
CREATE TABLE operating_mode (operating_mode_id varchar(30) PRIMARY KEY, name text NOT NULL, definition text);
CREATE TABLE severity_level (severity_level_id varchar(20) PRIMARY KEY, name text NOT NULL, definition text);
CREATE TABLE likelihood_methodology (methodology_id varchar(20) PRIMARY KEY, name text NOT NULL, version text, assumptions_guidance text);
CREATE TABLE likelihood_level (likelihood_level_id varchar(20) PRIMARY KEY, methodology_id varchar(20) NOT NULL REFERENCES likelihood_methodology(methodology_id), name text NOT NULL, ordinal_value smallint, definition text, frequency_basis text, guidance text);

CREATE TABLE scenario (
  scenario_id varchar(20) PRIMARY KEY,
  title text NOT NULL,
  description_trigger text NOT NULL,
  resource_area_id varchar(30) REFERENCES resource_area(resource_area_id),
  category_id varchar(30) REFERENCES scenario_category(category_id),
  operating_mode_id varchar(30) REFERENCES operating_mode(operating_mode_id),
  likelihood_level_id varchar(20) REFERENCES likelihood_level(likelihood_level_id),
  likelihood_score numeric(6,2),
  severity_level_id varchar(20) REFERENCES severity_level(severity_level_id),
  owner_id varchar(50),
  logic_status_id varchar(30)
);

CREATE TABLE resource (resource_id varchar(30) PRIMARY KEY, name text NOT NULL, resource_class varchar(30), description text);
CREATE TABLE configuration (configuration_id varchar(20) PRIMARY KEY, name text NOT NULL);
CREATE TABLE configuration_resource (configuration_id varchar(20) REFERENCES configuration(configuration_id), resource_id varchar(30) REFERENCES resource(resource_id), installed boolean NOT NULL, role text, PRIMARY KEY(configuration_id,resource_id));
CREATE TABLE scenario_configuration (scenario_id varchar(20) REFERENCES scenario(scenario_id), configuration_id varchar(20) REFERENCES configuration(configuration_id), applicability_basis text, topology_commissioning_check text, response_modifier text, PRIMARY KEY(scenario_id,configuration_id));
CREATE TABLE scenario_resource (scenario_id varchar(20) REFERENCES scenario(scenario_id), resource_id varchar(30) REFERENCES resource(resource_id), requirement_level varchar(20) NOT NULL, role text, missing_response text, unavailable_response text, locked_out_response text, failed_response text, substitute_response text, PRIMARY KEY(scenario_id,resource_id));

CREATE TABLE logic_pattern (pattern_id varchar(20) PRIMARY KEY, name text, pattern_family text, purpose text, entry_condition text, standard_response_chain text, fallback_escalation text, recovery_exit_criteria text);
CREATE TABLE scenario_logic_pattern (scenario_id varchar(20) REFERENCES scenario(scenario_id), pattern_id varchar(20) REFERENCES logic_pattern(pattern_id), is_lead boolean NOT NULL DEFAULT false, sequence_order smallint, PRIMARY KEY(scenario_id,pattern_id));

CREATE TABLE state_definition (state_id varchar(10) PRIMARY KEY, name text, state_type text, description text, entry_definition text, exit_definition text);
CREATE TABLE scenario_state (scenario_state_id bigserial PRIMARY KEY, scenario_id varchar(20) NOT NULL REFERENCES scenario(scenario_id), state_id varchar(10) NOT NULL REFERENCES state_definition(state_id), sequence_rank smallint, entry_action_evaluation text, guard_permissive_conditions text, mms_action_output text, primary_inputs text, commands_interfaces text, verification_feedback text, fallback_skip_logic text, configuration_modifier text, terminal_recovery_note text, human_reset_required boolean, automatic_recovery_allowed boolean, open_design_items text);
CREATE TABLE scenario_transition (transition_id bigserial PRIMARY KEY, scenario_id varchar(20) NOT NULL REFERENCES scenario(scenario_id), rank smallint, from_state_id varchar(10) NOT NULL REFERENCES state_definition(state_id), to_state_id varchar(10) NOT NULL REFERENCES state_definition(state_id), trigger text, guard_conditions text, fallback_routing text, priority_basis text, transition_class text);

CREATE TABLE signal (signal_id varchar(20) PRIMARY KEY, name text NOT NULL, source_system text, destination_system text, signal_category text, direction text, interface_type text, data_type text, units_values text, update_rate text, failure_behavior text, data_quality_requirement text, cybersecurity_access text);
CREATE TABLE scenario_signal (scenario_id varchar(20) REFERENCES scenario(scenario_id), signal_id varchar(20) REFERENCES signal(signal_id), usage_role text, required boolean, criticality text, failure_response text, notes text, PRIMARY KEY(scenario_id,signal_id));

CREATE TABLE parameter (parameter_id varchar(20) PRIMARY KEY, name text NOT NULL, applies_to text, default_value text, adjustable_range text, units text, basis_standard_clause text, scenario_family text, set_by text, confirm_at text, notes text);
CREATE TABLE scenario_parameter (scenario_id varchar(20) REFERENCES scenario(scenario_id), parameter_id varchar(20) REFERENCES parameter(parameter_id), usage text, PRIMARY KEY(scenario_id,parameter_id));

-- Remaining v0.2 entities are specified in the Entities/Relationships CSVs and will be added after design review.
