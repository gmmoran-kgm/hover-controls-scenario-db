from __future__ import annotations
from pathlib import Path
from collections import defaultdict, Counter
from .util import read_csv, write_csv, explicit_ids, expand_ids, norm_token, stable_uuid
from .issues import Issues

def _load(truth: Path, name: str) -> list[dict]:
    return read_csv(truth / name)

def normalize(output_dir: Path, workbook_sha: str, issues: Issues) -> dict:
    """
    Normalize only where the mapping is explicit.

    RULE: this function must never fabricate a source record.
    Derived records have `__provenance = DERIVED`.
    Source-derived keys are explicitly marked.
    """
    truth = output_dir / "01_source_truth"
    norm = output_dir / "02_normalized"
    norm.mkdir(parents=True, exist_ok=True)

    scenarios = _load(truth, "01_scenario_register.csv")
    configs = _load(truth, "02_configuration_master.csv")
    patterns = _load(truth, "03_logic_pattern_library.csv")
    state_rows = _load(truth, "04_state_machine_detail.csv")
    transitions = _load(truth, "05_state_transition_matrix.csv")
    state_defs = _load(truth, "06_state_definitions.csv")
    scenario_signals = _load(truth, "07_scenario_signal_matrix.csv")
    signals = _load(truth, "08_signal_interface_register.csv")
    params = _load(truth, "09_timers_setpoints.csv")
    verification = _load(truth, "10_verification_matrix.csv")
    standards = _load(truth, "11_standards_crosswalk.csv")
    oi = _load(truth, "12_assumptions_open_items.csv")

    # Core source-backed masters
    scenario_core = [{
        "__provenance":"SOURCE",
        "__source_sheet":r["__source_sheet"], "__source_row":r["__source_row"],
        "scenario_code":r["Scenario ID"],
        "title":r["Scenario Title"],
        "system_area":r["Resource / System Area"],
        "category":r["Scenario Category"],
        "description_trigger_raw":r["Scenario Description / Trigger"],
        "operating_mode":r["Operating Mode"],
        "likelihood_tier":r["Likelihood Tier"],
        "likelihood_score":r["Likelihood Score"],
        "severity":r["Potential Severity"],
        "status":r["Status"],
        "owner":r["Owner"],
        "notes":r["Notes"],
    } for r in scenarios]
    write_csv(norm/"scenario.csv", scenario_core)

    config_core = [{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "configuration_code":r["Config ID"],"name":r["Config Name"],
        "island_capable":r["Island Capable"],"black_start_capable":r["Black Start Capable"],
        "preferred_grid_forming_source":r["Preferred Grid-Forming Source"],
        "black_start_source":r["Black-Start Source"],"island_scope":r["Island Scope"],
        "validity_notes":r["Validity Notes"]
    } for r in configs]
    write_csv(norm/"configuration.csv", config_core)

    logic_pattern = [{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "logic_pattern_code":r["Pattern ID"],"name":r["Logic Pattern"],"family":r["Pattern Family"],
        "purpose":r["Purpose"],"entry_condition":r["Entry Condition"],
        "standard_response_chain":r["Standard MMS Response Chain"],
        "fallback_escalation":r["Fallback / Escalation"],"recovery_exit":r["Recovery / Exit Criteria"]
    } for r in patterns]
    write_csv(norm/"logic_pattern.csv", logic_pattern)

    state_definition = [{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "state_code":r["State ID"],"name":r["State Name"],"state_class":r["State Class"],
        "purpose":r["Purpose"],"typical_entry_criteria":r["Typical Entry Criteria"],
        "logic":r["MMS Evaluation / Logic"],"typical_actions":r["Typical MMS Actions"],
        "typical_exit_criteria":r["Typical Exit Criteria"],"timeout_fallback":r["Timeout / Fallback Behavior"],
        "operator_approval_required":r["Operator Approval Required?"],
        "automatic_recovery_allowed":r["Automatic Recovery Allowed?"],
        "btm_interpretation":r["BTM Interpretation"],"ftm_interpretation":r["FTM Interpretation"]
    } for r in state_defs]
    write_csv(norm/"state_definition.csv", state_definition)

    # ScenarioState: SOURCE rows only. Do NOT invent missing S7 records.
    scenario_state = []
    state_key_by_pair = defaultdict(list)
    for r in state_rows:
        technical = stable_uuid(workbook_sha, r["__source_sheet"], r["__source_row"])
        rec = {
            "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
            "scenario_state_uid":technical,"scenario_code":r["Scenario ID"],"state_code":r["State ID"],
            "state_name_source":r["State Name"],"state_type":r["State Type"],
            "entry_action_evaluation":r["Entry Action / MMS Evaluation"],
            "guard_permissive_conditions":r["Guard / Permissive Conditions"],
            "mms_action_output":r["MMS Action / Output"],"primary_inputs_raw":r["Primary Inputs"],
            "commands_interfaces_raw":r["Commands / Interfaces"],"verification_feedback_raw":r["Verification Feedback"],
            "fallback_skip_logic":r["Fallback / Skip Logic"],"applicable_configurations_raw":r["Applicable Configurations"],
            "suppressed_configurations_raw":r["Suppressed Configurations"],
            "configuration_specific_modifier":r["Configuration-Specific Modifier"],
            "terminal_recovery_note":r["Terminal / Recovery Note"],"human_reset_required":r["Human Reset Required"],
            "automatic_recovery_allowed":r["Automatic Recovery Allowed"],"open_design_items":r["Open Design Items"],
            "state_test_step_id":r["State Test Step ID"],"bms_state_overlay":r["BMS State Overlay"]
        }
        scenario_state.append(rec)
        state_key_by_pair[(r["Scenario ID"],r["State ID"])].append(technical)
    write_csv(norm/"scenario_state.csv", scenario_state)

    # Transitions: preserve source semantics. Internal UID is technical only.
    transition_out = []
    transition_param = []
    for r in transitions:
        uid = stable_uuid(workbook_sha, r["__source_sheet"], r["__source_row"])
        from_matches = state_key_by_pair.get((r["Scenario ID"],r["From State ID"]), [])
        to_matches = state_key_by_pair.get((r["Scenario ID"],r["To State ID"]), [])
        if len(from_matches) > 1 or len(to_matches) > 1:
            issues.add("WARNING","MULTIPLE_SCENARIO_STATE_MATCHES",
                       "Transition resolves to multiple scenario-state rows; source state code is preserved and technical scenario-state UID is left blank.",
                       r["__source_sheet"],r["__source_row"],r["State Machine Test Case ID"])
        from_uid = from_matches[0] if len(from_matches)==1 else ""
        to_uid = to_matches[0] if len(to_matches)==1 else ""
        target_resolution = "SCENARIO_STATE" if to_uid else "GLOBAL_STATE_ONLY"
        # Important: if to_uid is blank, the source-model gap is preserved, not repaired.
        # The audit phase reports the gap once; normalization does not fabricate a row.
        transition_out.append({
            "__provenance":"SOURCE",
            "__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
            "transition_uid":uid,
            "scenario_code":r["Scenario ID"],
            "source_rank":r["Rank"],
            "state_machine_test_case_id":r["State Machine Test Case ID"],
            "from_state_code":r["From State ID"],"from_scenario_state_uid":from_uid,
            "to_state_code":r["To State ID"],"to_scenario_state_uid":to_uid,
            "target_resolution":target_resolution,
            "transition_trigger":r["Transition Trigger"],"guard_conditions":r["Guard Conditions"],
            "fallback_routing":r["Fallback Routing"],"applicable_configurations_raw":r["Applicable Configurations"],
            "configuration_specific_modifier":r["Configuration-Specific Modifier"],
            "priority_basis":r["Priority Basis"],"transition_class":r["Transition Class"],
            "timer_debounce_raw":r["Timer / Debounce Required?"],
            "operator_confirmation_required":r["Operator Confirmation Required?"],
            "protection_interlock_required":r["Protection Interlock Required?"],
            "expected_result":r["Expected Result"],"pass_fail_evidence":r["Pass / Fail Evidence"],
            "btm_guard_conditions":r["BTM Guard Conditions"],"ftm_guard_conditions":r["FTM Guard Conditions"],
            "placement_note":r["Placement-Specific Transition Note"],
            "bms_transition_trigger":r["BMS Transition Trigger"],"bms_guard_condition":r["BMS Guard Condition"],
            "bms_timeout_debounce":r["BMS Timeout / Debounce"],"bms_fallback_routing":r["BMS Fallback Routing"],
            "bms_operator_hmi_requirement":r["BMS Operator / HMI Requirement"],"bms_transition_notes":r["BMS Transition Notes"]
        })
        tids = explicit_ids(r["Timer / Debounce Required?"], r"TS-\d+") | explicit_ids(r["BMS Timeout / Debounce"], r"TS-\d+")
        for pid in sorted(tids):
            transition_param.append({
                "__provenance":"DERIVED_EXPLICIT_ID",
                "__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                "transition_uid":uid,"parameter_code":pid,"role":"TIMER_OR_DEBOUNCE"
            })
    write_csv(norm/"scenario_transition.csv", transition_out)
    write_csv(norm/"scenario_transition_parameter.csv", transition_param)

    # Explicit source-backed relationship tables.
    sc_cfg = []
    sc_lp = []
    sc_param = []
    for r in scenarios:
        for cid in sorted(expand_ids(r["Applicable Configurations"], "CFG-", 2)):
            sc_cfg.append({"__provenance":"DERIVED_EXPLICIT_ID","__source_sheet":r["__source_sheet"],
                           "__source_row":r["__source_row"],"scenario_code":r["Scenario ID"],
                           "configuration_code":cid,"source_field":"Applicable Configurations"})
        for pid in sorted(explicit_ids(r["Logic Pattern IDs"], r"LRP-\d+")):
            sc_lp.append({"__provenance":"DERIVED_EXPLICIT_ID","__source_sheet":r["__source_sheet"],
                          "__source_row":r["__source_row"],"scenario_code":r["Scenario ID"],
                          "logic_pattern_code":pid,"is_lead":str(pid==r["Lead Pattern ID"]).upper()})
        for pid in sorted(explicit_ids(r["Key Timers & Setpoints (see Timers & Setpoints tab)"], r"TS-\d+")):
            sc_param.append({"__provenance":"DERIVED_EXPLICIT_ID","__source_sheet":r["__source_sheet"],
                             "__source_row":r["__source_row"],"scenario_code":r["Scenario ID"],
                             "parameter_code":pid,"source_field":"Key Timers & Setpoints"})
    write_csv(norm/"scenario_configuration.csv", sc_cfg)
    write_csv(norm/"scenario_logic_pattern.csv", sc_lp)
    write_csv(norm/"scenario_parameter.csv", sc_param)

    sig_master = [{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "signal_code":r["Signal ID"],"signal_name":r["Signal Name"],"source_system":r["Source System"],
        "destination_system":r["Destination System"],"signal_category":r["Signal Category"],
        "direction":r["Direction"],"interface_type":r["Interface Type"],"data_type":r["Data Type"],
        "units_values":r["Units / Values"],"update_rate":r["Update Rate"],
        "failure_behavior":r["Failure Behavior"],"signal_family":r["Signal Family"],
        "hardware_software_type":r["Hardware / Software Type"],"data_quality_requirement":r["Data Quality Requirement"],
        "cybersecurity_access":r["Cybersecurity / Access"],"design_responsibility":r["Design Responsibility"],
        "required_resource_interface":r["Required Resource / Interface"],"notes":r["Notes"]
    } for r in signals]
    write_csv(norm/"signal.csv", sig_master)

    sc_signal = [{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "scenario_code":r["Scenario ID"],"signal_code":r["Signal ID"],"signal_role":r["Signal Role"],
        "required_raw":r["Required?"],"applicable_configurations_raw":r["Applicable Configurations"],
        "required_resource_interface":r["Required Resource / Interface"],"source_system":r["Source System"],
        "destination_system":r["Destination System"],"hardware_software_type":r["Hardware / Software Type"],
        "interface_type":r["Interface Type"],"update_rate":r["Update Rate"],
        "failure_behavior":r["Failure Behavior"],"hmi_alarm_required":r["HMI / Alarm Required?"],
        "scenario_basis":r["Scenario Basis"]
    } for r in scenario_signals]
    write_csv(norm/"scenario_signal.csv", sc_signal)

    parameter = [{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "parameter_code":r["Param ID"],"name":r["Parameter"],"applies_to":r["Applies To"],
        "default_value":r["Default Value"],"adjustable_range":r["Adjustable Range"],"units":r["Units"],
        "basis_standard_clause":r["Basis / Standard Clause"],"applicable_scenario_family":r["Applicable Scenario Family"],
        "set_by":r["Set By"],"confirm_at":r["Confirm At"],"notes":r["Notes"]
    } for r in params]
    write_csv(norm/"parameter.csv", parameter)

    # Verification: preserve every source row and use source ID exactly.
    verification_case = [{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "verification_id":r["Verification ID"],"test_case_id":r["Test Case ID"],
        "scenario_code":r["Scenario ID"],"scenario_title":r["Scenario Title"],
        "configuration_name":r["Configuration Name"],"commissioning_applicable":r["Commissioning Applicable?"],
        "preconditions":r["Preconditions"],"inputs_stimulus":r["Inputs / Stimulus"],
        "expected_mms_response":r["Expected MMS Response"],"expected_hmi_alarm":r["Expected HMI / Alarm"],
        "expected_command_feedback":r["Expected Command Feedback"],"evidence_required":r["Evidence Required"],
        "owner":r["Owner"],"placement_applicability":r["Placement Applicability"],
        "btm_acceptance_criteria":r["BTM Acceptance Criteria"],"ftm_acceptance_criteria":r["FTM Acceptance Criteria"],
        "building_load_evidence_required":r["Building Load Evidence Required"],
        "pcc_utility_evidence_required":r["PCC / Utility Evidence Required"],
        "non_export_export_limit_evidence":r["Non-Export / Export-Limit Evidence"],
        "bms_test_required":r["BMS Test Required?"],"bms_test_case_id":r["BMS Test Case ID"],
        "bms_precondition":r["BMS Precondition"],"bms_expected_result":r["BMS Expected Result"],
        "bms_evidence_required":r["BMS Evidence Required"]
    } for r in verification]
    write_csv(norm/"verification_source.csv", verification_case)

    standard = [{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "crosswalk_id":r["Crosswalk ID"],"standard":r["Standard"],"clause_section":r["Clause / Section"],
        "requirement_topic":r["Requirement Topic"],"applicable_resource":r["Applicable Resource"],
        "scenario_code":r["MMS Scenario ID"],"scenario_title":r["MMS Scenario Title"],
        "mms_response_coverage":r["MMS Response / Coverage"],
        "primary_controller_responsibility":r["Primary Controller Responsibility"],
        "mms_responsibility":r["MMS Responsibility"],"gap_status":r["Gap Status"],
        "source_basis":r["Source / Basis"],"notes":r["Notes"]
    } for r in standards]
    write_csv(norm/"standards_crosswalk_source.csv", standard)

    # Do not guess whether "Type" is Assumption vs Open Item beyond copying the source.
    oi_out = [{"__provenance":"SOURCE", **r} for r in oi]
    write_csv(norm/"assumptions_open_items_source.csv", oi_out)

    # Formal Requirement extraction deliberately empty.
    write_csv(norm/"requirement.csv", [], [
        "__provenance","requirement_code","requirement_type","title","requirement_statement",
        "rationale","source_type","source_reference"
    ])
    issues.add("INFO","FORMAL_REQUIREMENT_EXTRACTION_NOT_AUTOMATED",
               "No formal Requirement records were generated from prose. This requires engineering review.")

    return {
        "scenario": len(scenario_core),
        "configuration": len(config_core),
        "logic_pattern": len(logic_pattern),
        "scenario_state_source": len(scenario_state),
        "transition_source": len(transition_out),
        "scenario_configuration": len(sc_cfg),
        "scenario_signal": len(sc_signal),
        "signal": len(sig_master),
        "parameter": len(parameter),
        "verification_source": len(verification_case),
        "standards_source": len(standard),
        "open_items_assumptions_source": len(oi_out),
        "source_model_gap_count": sum(1 for x in issues.items if x.severity=="SOURCE_GAP"),
    }
