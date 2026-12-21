from __future__ import annotations
from pathlib import Path
from collections import defaultdict
from .util import read_csv, write_csv, explicit_ids, expand_ids, stable_uuid, norm_token
from .issues import Issues


def _load(truth: Path, name: str) -> list[dict]:
    return read_csv(truth / name)


def _yes(value: str) -> bool:
    return (value or "").strip().lower() == "yes"


def _substantive(value: str) -> bool:
    v=(value or "").strip()
    if not v:
        return False
    return v.lower() not in {
        "no", "not applicable", "none", "none.", "n/a",
        "scenario does not require bms state detail.",
        "scenario does not require bms transition logic.",
        "not applicable. skip bms-specific state logic.",
        "no bms operator/hmi action required.",
    }


def _patch_zero_loss_fields(norm: Path, state_defs: list[dict], signals: list[dict]) -> None:
    """Patch the three field-coverage omissions identified in the v1.2 audit."""
    state_by_row={r["__source_row"]:r for r in state_defs}
    state_norm=read_csv(norm/"state_definition.csv")
    for r in state_norm:
        s=state_by_row[r["__source_row"]]
        r["required_inputs_raw"]=s["Required Inputs"]
        r["allowed_commands_interfaces_raw"]=s["Allowed Commands / Interfaces"]
        r["related_transition_classes_raw"]=s["Related Transition Classes"]
        r["implementation_notes"]=s["Implementation Notes"]
        r["placement_specific_required_inputs_raw"]=s["Placement-Specific Required Inputs"]
        r["placement_specific_exit_criteria_raw"]=s["Placement-Specific Exit Criteria"]
    write_csv(norm/"state_definition.csv", state_norm)

    sig_by_row={r["__source_row"]:r for r in signals}
    sig_norm=read_csv(norm/"signal.csv")
    for r in sig_norm:
        s=sig_by_row[r["__source_row"]]
        r["source_tab_basis"]=s["Source Tab / Basis"]
        r["required_for_autonomous_operation"]=s["Required for Autonomous Operation?"]
        r["required_for_optimization"]=s["Required for Optimization?"]
        r["required_for_bms_integration"]=s["Required for BMS Integration?"]
        r["hmi_alarm_required"]=s["HMI / Alarm Required?"]
        r["physical_component_required"]=s["Physical Component Required?"]
        r["software_data_stream_required"]=s["Software Data Stream Required?"]
        r["target_update_rate"]=s["Target Update Rate"]
        # The fields below are source summaries; preserved here for losslessness but should be derived in final views.
        r["applicable_scenario_ids_raw"]=s["Applicable Scenario IDs"]
        r["applicable_configuration_ids_raw"]=s["Applicable Configuration IDs"]
        r["required_scenario_count_raw"]=s["Required Scenario Count"]
        r["primary_scenario_families_raw"]=s["Primary Scenario Families"]
    write_csv(norm/"signal.csv", sig_norm)


def semantic_normalize(output_dir: Path, workbook_sha: str, issues: Issues) -> dict:
    truth=output_dir/"01_source_truth"
    norm=output_dir/"02_normalized"

    scenarios=_load(truth,"01_scenario_register.csv")
    configs=_load(truth,"02_configuration_master.csv")
    states=_load(truth,"04_state_machine_detail.csv")
    transitions=_load(truth,"05_state_transition_matrix.csv")
    state_defs=_load(truth,"06_state_definitions.csv")
    scenario_signals=_load(truth,"07_scenario_signal_matrix.csv")
    signals=_load(truth,"08_signal_interface_register.csv")
    verification=_load(truth,"10_verification_matrix.csv")
    standards=_load(truth,"11_standards_crosswalk.csv")
    items=_load(truth,"12_assumptions_open_items.csv")
    arbitration=_load(truth,"13_arbitration_rules.csv")
    recovery=_load(truth,"14_recovery_criteria.csv")
    design_basis=_load(truth,"15_design_basis_full.csv")
    likelihood=_load(truth,"16_likelihood_methodology_full.csv")

    _patch_zero_loss_fields(norm,state_defs,signals)

    # ------------------------------------------------------------------
    # Scenario-specific control logic. This preserves the authoritative
    # scenario-level prose while later views can replace redundant summaries.
    # ------------------------------------------------------------------
    control_fields=[
        ("Primary Detection Inputs","primary_detection_inputs"),
        ("MMS Logic / Decision Area","mms_logic_decision_area"),
        ("Typical MMS Response Objective","response_objective"),
        ("Primary Controller Interface","primary_controller_interface"),
        ("MMS Involvement Level\n1 = Primary controller only, no MMS.  2 = Primary controller, MMS notified/monitors/passive.  3 = MMS must take action.","mms_involvement_level"),
        ("Command Priority","command_priority"),("Detection Trigger","detection_trigger"),
        ("Required MMS Inputs","required_mms_inputs"),("Validation Logic","validation_logic"),
        ("Initial MMS Action","initial_mms_action"),("Dispatch / Control Action","dispatch_control_action"),
        ("Protection / Safety Action","protection_safety_action"),("Primary Controller Command","primary_controller_command"),
        ("Confirmation Feedback","confirmation_feedback"),("Alarm / Notification","alarm_notification"),
        ("Fallback Action","fallback_action"),("Recovery Criteria","recovery_criteria"),
        ("Data Logging Requirement","data_logging_requirement"),("Human Approval Required?","human_approval_required"),
        ("Implementation Notes","implementation_notes"),("Configuration-Specific State Modifier","configuration_state_modifier"),
        ("Automatic Recovery Allowed","automatic_recovery_allowed"),("Human Reset Required","human_reset_required"),
        ("Logic Development Status","logic_development_status"),
    ]
    scenario_control_logic=[]
    for r in scenarios:
        rec={"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
             "scenario_code":r["Scenario ID"]}
        rec.update({dst:r[src] for src,dst in control_fields})
        scenario_control_logic.append(rec)
    write_csv(norm/"scenario_control_logic.csv",scenario_control_logic)

    # Source state-path summaries retained for parity. Final reporting should derive these from State/Transition data.
    summary_fields=[
        ("Active State Path","active_state_path_raw"),("Terminal State","terminal_state_raw"),
        ("State Path Length","state_path_length_raw"),("Uses Fallback State?","uses_fallback_state_raw"),
        ("Uses Safety / Protection Escalation?","uses_safety_escalation_raw"),("Primary Fallback Path","primary_fallback_path_raw"),
        ("S8 Re-Route Options","s8_reroute_options_raw"),("S8 Behavior Note","s8_behavior_note_raw"),
    ]
    scenario_state_summary=[]
    for r in scenarios:
        rec={"__provenance":"SOURCE_SUMMARY_FOR_ROUNDTRIP","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
             "scenario_code":r["Scenario ID"]}
        rec.update({dst:r[src] for src,dst in summary_fields})
        scenario_state_summary.append(rec)
    write_csv(norm/"scenario_state_summary_source.csv",scenario_state_summary)

    scenario_test_traceability=[{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "scenario_code":r["Scenario ID"],"test_case_id_raw":r["Test Case ID"],
        "commissioning_applicable_raw":r["Commissioning Applicable?"],
        "state_machine_test_case_id_raw":r["State Machine Test Case ID"]
    } for r in scenarios]
    write_csv(norm/"scenario_test_traceability.csv",scenario_test_traceability)

    # ------------------------------------------------------------------
    # Applicability junctions
    # ------------------------------------------------------------------
    state_uid_by_row={r["__source_row"]:r["scenario_state_uid"] for r in read_csv(norm/"scenario_state.csv")}
    transition_norm=read_csv(norm/"scenario_transition.csv")
    transition_uid_by_row={r["__source_row"]:r["transition_uid"] for r in transition_norm}
    for r in transition_norm:
        sid=r["state_machine_test_case_id"]
        if sid.startswith("TR-MMS-"):
            fam="TR_MMS"
        elif sid.startswith("TC-STM-"):
            fam="TC_STM"
        elif sid.startswith("TR-MG-SCN-"):
            fam="TR_MG_SCN"
        else:
            fam="OTHER"
        r["source_identifier_family"]=fam
    write_csv(norm/"scenario_transition.csv",transition_norm)

    state_cfg=[]
    for r in states:
        uid=state_uid_by_row[r["__source_row"]]
        applicable=expand_ids(r["Applicable Configurations"],"CFG-",2)
        suppressed=expand_ids(r["Suppressed Configurations"],"CFG-",2)
        overlap=applicable & suppressed
        if overlap:
            issues.add("ERROR","STATE_CONFIG_APPLICABILITY_CONFLICT",
                       f"State row has configurations both applicable and suppressed: {sorted(overlap)}",
                       r["__source_sheet"],r["__source_row"],f"{r['Scenario ID']}:{r['State ID']}")
        for cid in sorted(applicable):
            state_cfg.append({"__provenance":"DERIVED_EXPLICIT_ID","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                              "scenario_state_uid":uid,"scenario_code":r["Scenario ID"],"state_code":r["State ID"],
                              "configuration_code":cid,"applicability_status":"APPLICABLE"})
        for cid in sorted(suppressed):
            state_cfg.append({"__provenance":"DERIVED_EXPLICIT_ID","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                              "scenario_state_uid":uid,"scenario_code":r["Scenario ID"],"state_code":r["State ID"],
                              "configuration_code":cid,"applicability_status":"SUPPRESSED"})
    write_csv(norm/"scenario_state_configuration.csv",state_cfg)

    transition_cfg=[]
    for r in transitions:
        uid=transition_uid_by_row[r["__source_row"]]
        for cid in sorted(expand_ids(r["Applicable Configurations"],"CFG-",2)):
            transition_cfg.append({"__provenance":"DERIVED_EXPLICIT_ID","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                   "transition_uid":uid,"scenario_code":r["Scenario ID"],"configuration_code":cid})
    write_csv(norm/"scenario_transition_configuration.csv",transition_cfg)

    signal_cfg=[]
    for r in scenario_signals:
        for cid in sorted(expand_ids(r["Applicable Configurations"],"CFG-",2)):
            signal_cfg.append({"__provenance":"DERIVED_EXPLICIT_ID","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                               "scenario_code":r["Scenario ID"],"signal_code":r["Signal ID"],"configuration_code":cid})
    write_csv(norm/"scenario_signal_configuration.csv",signal_cfg)

    signal_master_by_id={r["Signal ID"]:r for r in signals}
    scenario_signal_relation=[]
    for r in scenario_signals:
        master=signal_master_by_id[r["Signal ID"]]
        override=r["Required Resource / Interface"] if r["Required Resource / Interface"] != master["Required Resource / Interface"] else ""
        scenario_signal_relation.append({
            "__provenance":"SOURCE_RELATION","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
            "scenario_code":r["Scenario ID"],"signal_code":r["Signal ID"],"signal_role":r["Signal Role"],
            "required_raw":r["Required?"],"scenario_update_rate":r["Update Rate"],
            "required_resource_interface_override":override,"hmi_alarm_required":r["HMI / Alarm Required?"],
            "scenario_basis":r["Scenario Basis"]
        })
    write_csv(norm/"scenario_signal_relation.csv",scenario_signal_relation)

    # ------------------------------------------------------------------
    # Resource model. Resource seeds come directly from named source columns.
    # ------------------------------------------------------------------
    resource_defs=[
        ("WIND","Wind","Wind Installed","Wind Required","Wind Command?"),
        ("PV","PV","PV Installed","PV Required","PV Command?"),
        ("BESS","BESS","BESS Installed","BESS Required","BESS Command?"),
        ("GENSET","Genset","Genset Installed","Genset Required","Genset Command?"),
        ("PCC_SWITCHGEAR","PCC / Switchgear","", "", "PCC / Switchgear Command?"),
        ("LOAD","Building / Site Load","", "", "Load Command?"),
    ]
    resources=[{"__provenance":"MODEL_SEED_FROM_SOURCE_COLUMNS","resource_code":code,"name":name,
                "resource_class":"DER" if code in {"WIND","PV","BESS","GENSET"} else ("ELECTRICAL_BOUNDARY" if code=="PCC_SWITCHGEAR" else "LOAD"),
                "source_basis":"Explicit named resource/command columns in v12.7"}
               for code,name,_,_,_ in resource_defs]
    write_csv(norm/"resource.csv",resources)

    cfg_resource=[]
    for r in configs:
        for code,name,installed_col,_,_ in resource_defs[:4]:
            if _yes(r[installed_col]):
                cfg_resource.append({
                    "__provenance":"SOURCE_FLAG","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                    "configuration_code":r["Config ID"],"resource_code":code,
                    "installed":"Yes","grid_forming_resource_raw":r["Grid-Forming Resource"],
                    "black_start_source_raw":r["Black-Start Source"],
                    "grid_forming_capability_confirmed_raw":r["Grid-Forming Capability Confirmed?"]
                })
    write_csv(norm/"configuration_resource.csv",cfg_resource)

    scenario_resource=[]
    for r in scenarios:
        for code,name,_,req_col,_ in resource_defs[:4]:
            if _yes(r[req_col]):
                scenario_resource.append({"__provenance":"SOURCE_FLAG","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                          "scenario_code":r["Scenario ID"],"resource_code":code,
                                          "requirement_level":"REQUIRED","source_field":req_col})
    write_csv(norm/"scenario_resource.csv",scenario_resource)

    resource_policy=[]
    policy_fields=[
        ("Optional Resources","optional_resources_raw"),("Applicability Basis","applicability_basis"),
        ("Topology Commissioning Check","topology_commissioning_check"),("Required Resources","required_resources_raw"),
        ("Controlled Resources","controlled_resources_raw"),("Substitute Response if Resource Missing","substitute_response_if_missing"),
        ("Resource Not Installed Response","not_installed_response"),("Resource Installed but Unavailable Response","unavailable_response"),
        ("Resource Installed but Locked Out Response","locked_out_response"),("Resource Installed but Failed Response","failed_response"),
        ("Related Primary Controller","related_primary_controller_raw"),
    ]
    for r in scenarios:
        rec={"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],"scenario_code":r["Scenario ID"]}
        rec.update({dst:r[src] for src,dst in policy_fields})
        resource_policy.append(rec)
    write_csv(norm/"scenario_resource_policy.csv",resource_policy)

    state_resource_actions=[]
    for r in states:
        uid=state_uid_by_row[r["__source_row"]]
        for code,name,_,_,cmd_col in resource_defs:
            raw=(r[cmd_col] or "").strip()
            if raw and raw.lower() != "no":
                state_resource_actions.append({"__provenance":"SOURCE_FLAG","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                               "scenario_state_uid":uid,"scenario_code":r["Scenario ID"],"state_code":r["State ID"],
                                               "resource_code":code,"action_type":"COMMAND","applicability_qualifier_raw":raw,
                                               "source_field":cmd_col})
    write_csv(norm/"scenario_state_resource_action.csv",state_resource_actions)

    state_operator_requirement=[{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "scenario_state_uid":state_uid_by_row[r["__source_row"]],"scenario_code":r["Scenario ID"],
        "state_code":r["State ID"],"operator_hmi_action_required_raw":r["Operator / HMI Action?"]
    } for r in states]
    write_csv(norm/"scenario_state_operator_requirement.csv",state_operator_requirement)

    # ------------------------------------------------------------------
    # Configuration capability and BMS profiles
    # ------------------------------------------------------------------
    config_capability=[]
    config_cap_fields=[
        ("Islandable / Mode Capability","islandable_mode_capability"),("Use Case","use_case"),
        ("MMS Topology Logic Note","mms_topology_logic_note"),("Requires PCC Breaker Control?","requires_pcc_breaker_control"),
        ("Requires Load Shed Scheme?","requires_load_shed_scheme"),("Requires Synchronization Check?","requires_sync_check"),
        ("Requires Genset Start Logic?","requires_genset_start_logic"),("Requires Renewable Curtailment Logic?","requires_renewable_curtailment_logic"),
        ("BAS / Load Shed Integration Available?","bas_load_shed_integration_available"),("Island Building Loads Allowed?","island_building_loads_allowed"),
        ("Island Resync Authority","island_resync_authority"),("BTM / FTM Topology Note","btm_ftm_topology_note"),
    ]
    config_bms=[]
    config_bms_fields=[
        ("BMS Integration Present?","bms_integration_present"),("BMS Role in Scenario Configuration","bms_role"),
        ("BMS Interface Type","bms_interface_type"),("BMS Data Direction","bms_data_direction"),
        ("BMS Control Authority","bms_control_authority"),("BMS Failure Impact","bms_failure_impact"),("BMS Presence","bms_presence_raw"),
    ]
    for r in configs:
        base={"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],"configuration_code":r["Config ID"]}
        cap=dict(base); cap.update({dst:r[src] for src,dst in config_cap_fields}); config_capability.append(cap)
        bp=dict(base); bp.update({dst:r[src] for src,dst in config_bms_fields}); config_bms.append(bp)
    write_csv(norm/"configuration_capability.csv",config_capability)
    write_csv(norm/"configuration_bms_profile.csv",config_bms)

    # ------------------------------------------------------------------
    # Placement model: one BTM and one FTM semantic record per scenario.
    # Rows are derived from explicit BTM/FTM named source columns, not inferred topology.
    # ------------------------------------------------------------------
    placement=[]
    for r in scenarios:
        common={
            "__provenance":"DERIVED_FROM_EXPLICIT_PLACEMENT_COLUMNS","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
            "scenario_code":r["Scenario ID"],"placement_applicability_raw":r["Placement Applicability"],
            "primary_electrical_boundary_raw":r["Primary Electrical Boundary"],
            "non_export_export_relevance":r["Non-Export / Export Mode Relevance"],
            "critical_load_load_shed_relevance":r["Critical Load / Load Shed Relevance"],
            "pcc_utility_display_required":r["PCC / Utility Display Required?"],
            "btm_ftm_notes":r["BTM / FTM Notes"],"placement_response_modifier":r["Placement-Specific Response Modifier"],
        }
        b=dict(common); b.update({
            "placement_type":"BTM","applicability_status_raw":"Applicable per placement basis",
            "impact":r["BTM Building Load Center Impact"],"state_path_interpretation":r["BTM State Path Interpretation"],
            "hmi_operating_mode":r["BTM HMI Operating Mode"],"operator_action":r["BTM Operator Action"],
            "primary_boundary":r["BTM Primary Boundary"],"building_bas_display_required":r["Building / BAS Display Required?"],
            "building_load_center_logic_required":r["Building Load-Center Logic Required?"],
            "non_export_logic_required":r["Non-Export Logic Required?"],"export_limit_logic_required":r["Export-Limit Logic Required?"],
            "bas_load_shed_logic_required":r["BAS / Load Shed Logic Required?"],
            "s8_stability_boundary":r["Primary Boundary for S8 Stability"],"s9_closeout_boundary":r["Primary Boundary for S9 Closeout"],
        }); placement.append(b)
        f=dict(common); f.update({
            "placement_type":"FTM","applicability_status_raw":r["FTM Applicable?"],
            "impact":r["FTM / Utility Interconnection Impact"],"state_path_interpretation":r["FTM State Path Interpretation"],
            "hmi_operating_mode":r["FTM HMI Operating Mode"],"operator_action":r["FTM Operator Action"],
            "primary_boundary":r["FTM Primary Boundary"],"building_bas_display_required":"",
            "building_load_center_logic_required":"","non_export_logic_required":r["Non-Export Logic Required?"],
            "export_limit_logic_required":r["Export-Limit Logic Required?"],"bas_load_shed_logic_required":"",
            "s8_stability_boundary":r["Primary Boundary for S8 Stability"],"s9_closeout_boundary":r["Primary Boundary for S9 Closeout"],
        }); placement.append(f)
    write_csv(norm/"scenario_placement.csv",placement)

    # ------------------------------------------------------------------
    # BMS semantic model
    # ------------------------------------------------------------------
    scenario_bms=[]
    bms_profile_fields=[
        ("BMS Applicable?","bms_applicable"),("BMS Role","bms_role"),("BMS Dependency Level","dependency_level"),
        ("BMS Signals Required","signals_required_raw"),("BMS Command / Response Required?","command_response_required"),
        ("BMS Confirmation Required Before Action?","confirmation_required_before_action"),("BMS Alarm / Notification Required?","alarm_notification_required"),
        ("MMS Behavior if BMS Unavailable","mms_behavior_if_unavailable"),("BMS Integration Notes","integration_notes"),
        ("BMS Scenario Logic Note","scenario_logic_note"),("BMS State Overlay","state_overlay_raw"),
        ("BMS Command / Confirmation Needed?","command_confirmation_needed"),("BMS Fallback Path","fallback_path"),
        ("BMS State Machine Notes","state_machine_notes"),("BMS Logic Step Required?","logic_step_required"),
        ("BMS Data Validation","data_validation"),("BMS Signals Referenced","signals_referenced_raw"),
        ("BMS Logic Notes","logic_notes_raw"),("BMS Alarm Routing","alarm_routing"),("BMS Alarm Notes","alarm_notes"),
    ]
    bms_interactions=[]
    bms_interaction_signals=[]
    bms_interaction_by_scenario={}
    for r in scenarios:
        base={"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],"scenario_code":r["Scenario ID"]}
        prof=dict(base); prof.update({dst:r[src] for src,dst in bms_profile_fields}); scenario_bms.append(prof)
        if _yes(r["BMS Applicable?"]):
            uid=stable_uuid(workbook_sha,"BMS_INTERACTION",r["Scenario ID"])
            bms_interaction_by_scenario[r["Scenario ID"]]=uid
            bms_interactions.append({
                "__provenance":"SOURCE_AGGREGATE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                "bms_interaction_uid":uid,"scenario_code":r["Scenario ID"],"sequence_no":"1",
                "data_validation":r["BMS Data Validation"],"command_request":r["BMS Command / Request"],
                "confirmation_feedback":r["BMS Confirmation Feedback"],"fallback_action":r["BMS Fallback Action"],
                "alarm_notification":r["BMS Alarm / Notification"],"operator_action":r["BMS Operator Action"],
                "logic_notes":r["BMS Logic Notes"]
            })
            sigs=explicit_ids(r["BMS Signals Required"],r"SIG-\d+") | explicit_ids(r["BMS Signals Referenced"],r"SIG-\d+")
            for sig in sorted(sigs):
                bms_interaction_signals.append({"__provenance":"DERIVED_EXPLICIT_ID","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                                "bms_interaction_uid":uid,"scenario_code":r["Scenario ID"],"signal_code":sig,
                                                "role":"BMS_SIGNAL"})
    write_csv(norm/"scenario_bms_profile.csv",scenario_bms)
    write_csv(norm/"bms_interaction.csv",bms_interactions)
    write_csv(norm/"bms_interaction_signal.csv",bms_interaction_signals)

    state_overlays=[]
    state_bms_context=[]
    for r in states:
        uid=state_uid_by_row[r["__source_row"]]
        if (r["BMS State Overlay"] or "").strip() not in {"","S10 - BMS Not Applicable"}:
            state_overlays.append({"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                   "scenario_state_uid":uid,"scenario_code":r["Scenario ID"],"state_code":r["State ID"],
                                   "overlay_raw":r["BMS State Overlay"]})
        if any(_substantive(r[x]) for x in ["BMS Interface Check","BMS Command / Request","BMS Confirmation / Feedback","BMS Fallback / Skip Logic","BMS Notes"]):
            state_bms_context.append({"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                      "scenario_state_uid":uid,"scenario_code":r["Scenario ID"],"state_code":r["State ID"],
                                      "interface_check":r["BMS Interface Check"],"command_request":r["BMS Command / Request"],
                                      "confirmation_feedback":r["BMS Confirmation / Feedback"],"fallback_skip_logic":r["BMS Fallback / Skip Logic"],
                                      "notes":r["BMS Notes"]})
    write_csv(norm/"scenario_state_overlay.csv",state_overlays)
    write_csv(norm/"scenario_state_bms_context.csv",state_bms_context)

    transition_bms=[]
    for r in transitions:
        if any(_substantive(r[x]) for x in ["BMS Transition Trigger","BMS Guard Condition","BMS Timeout / Debounce","BMS Fallback Routing","BMS Operator / HMI Requirement","BMS Transition Notes"]):
            transition_bms.append({"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                   "transition_uid":transition_uid_by_row[r["__source_row"]],"scenario_code":r["Scenario ID"],
                                   "transition_trigger":r["BMS Transition Trigger"],"guard_condition":r["BMS Guard Condition"],
                                   "timeout_debounce":r["BMS Timeout / Debounce"],"fallback_routing":r["BMS Fallback Routing"],
                                   "operator_hmi_requirement":r["BMS Operator / HMI Requirement"],"notes":r["BMS Transition Notes"]})
    write_csv(norm/"scenario_transition_bms_context.csv",transition_bms)

    # ------------------------------------------------------------------
    # Alarm and operator models
    # ------------------------------------------------------------------
    alarm_defs=[]; scenario_alarm=[]; alarm_signal=[]
    for r in scenarios:
        aid=r["Alarm ID"]
        if aid:
            alarm_defs.append({"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                               "alarm_code":aid,"priority_raw":r["Alarm Priority"],"hmi_message":r["HMI Message"],
                               "trigger_condition":r["Trigger Condition"],"reset_clear_condition":r["Reset / Clear Condition"],
                               "latching_raw":r["Latching?"],"shelving_allowed_raw":r["Shelving Allowed?"],
                               "hmi_alarm_required_raw":r["HMI / Alarm Required?"],
                               "historian_tags_signals_raw":r["Historian Tags / Signals"]})
            scenario_alarm.append({"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                   "scenario_code":r["Scenario ID"],"alarm_code":aid})
            for sig in sorted(explicit_ids(r["Historian Tags / Signals"],r"SIG-\d+")):
                alarm_signal.append({"__provenance":"DERIVED_EXPLICIT_ID","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                     "alarm_code":aid,"signal_code":sig,"role":"HISTORIAN_OR_ALARM_SIGNAL"})
    write_csv(norm/"alarm_definition.csv",alarm_defs)
    write_csv(norm/"scenario_alarm.csv",scenario_alarm)
    write_csv(norm/"alarm_signal.csv",alarm_signal)

    operator_actions=[]; scenario_operator=[]; placement_operator=[]; bms_operator=[]
    for r in scenarios:
        # Requirement status is preserved separately even when no narrative action exists.
        scenario_operator.append({"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                  "scenario_code":r["Scenario ID"],"operator_action_required_raw":r["Operator Action Required?"]})
        for placement_type,field in [("BTM","BTM Operator Action"),("FTM","FTM Operator Action")]:
            if _substantive(r[field]):
                uid=stable_uuid(workbook_sha,"OPERATOR_ACTION",r["Scenario ID"],placement_type)
                operator_actions.append({"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                         "operator_action_uid":uid,"action_text":r[field],"context_family":"PLACEMENT"})
                placement_operator.append({"__provenance":"DERIVED_TYPED_LINK","scenario_code":r["Scenario ID"],
                                           "placement_type":placement_type,"operator_action_uid":uid})
        if _substantive(r["BMS Operator Action"]):
            uid=stable_uuid(workbook_sha,"OPERATOR_ACTION",r["Scenario ID"],"BMS")
            operator_actions.append({"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                                     "operator_action_uid":uid,"action_text":r["BMS Operator Action"],"context_family":"BMS"})
            if r["Scenario ID"] in bms_interaction_by_scenario:
                bms_operator.append({"__provenance":"DERIVED_TYPED_LINK","scenario_code":r["Scenario ID"],
                                     "bms_interaction_uid":bms_interaction_by_scenario[r["Scenario ID"]],"operator_action_uid":uid})
    write_csv(norm/"operator_action.csv",operator_actions)
    write_csv(norm/"scenario_operator_requirement.csv",scenario_operator)
    write_csv(norm/"scenario_placement_operator_action.csv",placement_operator)
    write_csv(norm/"bms_interaction_operator_action.csv",bms_operator)

    # ------------------------------------------------------------------
    # Verification model. Definitions are separated from typed context.
    # Actual executions are intentionally empty.
    # ------------------------------------------------------------------
    cfg_name_to_code={r["Config Name"]:r["Config ID"] for r in configs}
    verification_cases=[]; scenario_verification=[]; verification_bms=[]
    for r in verification:
        vid=r["Verification ID"]
        verification_cases.append({
            "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
            "verification_code":vid,"test_case_id":r["Test Case ID"],"commissioning_applicable":r["Commissioning Applicable?"],
            "preconditions":r["Preconditions"],"inputs_stimulus":r["Inputs / Stimulus"],
            "expected_mms_response":r["Expected MMS Response"],"expected_hmi_alarm":r["Expected HMI / Alarm"],
            "expected_command_feedback":r["Expected Command Feedback"],"evidence_required":r["Evidence Required"],"owner":r["Owner"]
        })
        cfg_code=cfg_name_to_code.get(r["Configuration Name"],"")
        if not cfg_code:
            issues.add("ERROR","VERIFICATION_CONFIG_UNRESOLVED",f"Configuration Name not found: {r['Configuration Name']}",
                       r["__source_sheet"],r["__source_row"],vid)
        scenario_verification.append({
            "__provenance":"SOURCE_CONTEXT","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
            "verification_code":vid,"scenario_code":r["Scenario ID"],"configuration_code":cfg_code,
            "placement_applicability_raw":r["Placement Applicability"],"btm_acceptance_criteria":r["BTM Acceptance Criteria"],
            "ftm_acceptance_criteria":r["FTM Acceptance Criteria"],"building_load_evidence_required":r["Building Load Evidence Required"],
            "pcc_utility_evidence_required":r["PCC / Utility Evidence Required"],
            "non_export_export_limit_evidence":r["Non-Export / Export-Limit Evidence"]
        })
        if (r["BMS Test Required?"] or "").strip().lower() not in {"","no","not applicable"}:
            verification_bms.append({
                "__provenance":"SOURCE_CONTEXT","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
                "verification_code":vid,"bms_test_required_raw":r["BMS Test Required?"],"bms_test_case_id":r["BMS Test Case ID"],
                "bms_precondition":r["BMS Precondition"],"bms_expected_result":r["BMS Expected Result"],
                "bms_evidence_required":r["BMS Evidence Required"]
            })
    write_csv(norm/"verification_case.csv",verification_cases)
    write_csv(norm/"scenario_verification.csv",scenario_verification)
    write_csv(norm/"verification_bms_context.csv",verification_bms)
    write_csv(norm/"verification_execution.csv",[],[
        "__provenance","verification_execution_uid","verification_code","execution_timestamp","result_status","evidence_reference","executed_by"
    ])

    # ------------------------------------------------------------------
    # Standards / clauses
    # ------------------------------------------------------------------
    standard_names=[]
    seen=set()
    for r in standards:
        if r["Standard"] not in seen:
            seen.add(r["Standard"]); standard_names.append(r["Standard"])
    standard_rows=[{"__provenance":"SOURCE_DISTINCT","standard_code":f"STDMASTER-{i:03d}","name":name}
                   for i,name in enumerate(standard_names,1)]
    standard_code={r["name"]:r["standard_code"] for r in standard_rows}
    write_csv(norm/"standard.csv",standard_rows)

    clause_rows=[]; clause_key={}
    for r in standards:
        key=(r["Standard"],r["Clause / Section"])
        if key not in clause_key:
            uid=stable_uuid(workbook_sha,"STANDARD_CLAUSE",*key)
            clause_key[key]=uid
            clause_rows.append({"__provenance":"SOURCE_DISTINCT","standard_clause_uid":uid,
                                "standard_code":standard_code[r["Standard"]],"clause_section":r["Clause / Section"]})
    write_csv(norm/"standard_clause.csv",clause_rows)

    scenario_standard=[]
    for r in standards:
        scenario_standard.append({
            "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
            "crosswalk_code":r["Crosswalk ID"],"scenario_code":r["MMS Scenario ID"],
            "standard_clause_uid":clause_key[(r["Standard"],r["Clause / Section"])],
            "requirement_topic":r["Requirement Topic"],"applicable_resource_raw":r["Applicable Resource"],
            "mms_response_coverage":r["MMS Response / Coverage"],"primary_controller_responsibility":r["Primary Controller Responsibility"],
            "mms_responsibility":r["MMS Responsibility"],"gap_status":r["Gap Status"],"source_basis":r["Source / Basis"],"notes":r["Notes"]
        })
    write_csv(norm/"scenario_standard_clause.csv",scenario_standard)

    # ------------------------------------------------------------------
    # Governance: explicit source Type controls split. No Decision rows are fabricated.
    # ------------------------------------------------------------------
    assumption=[]; open_item=[]
    common_item_fields=[
        ("Item ID","item_code"),("Topic / Area","topic_area"),("Item Description","item_description"),
        ("Reason / Impact","reason_impact"),("Recommended Resolution / Decision","recommended_resolution_decision"),
        ("Status","status"),("Owner","owner"),("Priority","priority"),("Due Date","due_date"),
        ("Impacted Tabs","impacted_tabs_raw"),("Impacted Scenarios","impacted_scenarios_raw"),
        ("Decision Required?","decision_required_raw"),("Source Tab","source_tab")
    ]
    for r in items:
        rec={"__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"]}
        rec.update({dst:r[src] for src,dst in common_item_fields})
        if r["Type"]=="Assumption": assumption.append(rec)
        elif r["Type"]=="Open Item": open_item.append(rec)
        else:
            issues.add("ERROR","UNKNOWN_GOVERNANCE_ITEM_TYPE",f"Unknown Type: {r['Type']}",r["__source_sheet"],r["__source_row"],r["Item ID"])
    write_csv(norm/"assumption.csv",assumption)
    write_csv(norm/"open_item.csv",open_item)
    write_csv(norm/"decision.csv",[],[
        "__provenance","decision_code","title","decision_statement","status","approved_by","approval_date","source_reference"
    ])

    # ------------------------------------------------------------------
    # Arbitration / Recovery
    # ------------------------------------------------------------------
    arbitration_rows=[{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "priority_rank":r["Priority Rank"],"control_objective":r["Control Objective"],"overrides_raw":r["Overrides"],
        "typical_mms_behavior":r["Typical MMS Behavior"],"example_scenarios_patterns_raw":r["Example Scenarios / Patterns"]
    } for r in arbitration]
    write_csv(norm/"arbitration_rule.csv",arbitration_rows)

    recovery_rows=[{
        "__provenance":"SOURCE","__source_sheet":r["__source_sheet"],"__source_row":r["__source_row"],
        "recovery_family":r["Recovery Family"],"applies_to_raw":r["Applies To"],"minimum_recovery_criteria":r["Minimum Recovery Criteria"],
        "operator_approval_raw":r["Operator Approval"],"recommended_data_before_closure":r["Recommended Data to Review Before Closure"]
    } for r in recovery]
    write_csv(norm/"recovery_rule.csv",recovery_rows)

    # ------------------------------------------------------------------
    # Design Basis: section-aware parsing of the explicit source rows.
    # ------------------------------------------------------------------
    db_items=[]
    section=""
    for r in design_basis:
        rn=int(r["__source_row"])
        if rn==1:
            continue
        if rn==3:
            section="PLACEMENT_AND_COMMON_BASIS"; continue
        if rn==21:
            section="BMS_MMS_CONTROL_HIERARCHY"; continue
        if rn==22:
            continue
        uid=stable_uuid(workbook_sha,"DESIGN_BASIS",r["__source_row"])
        if section=="PLACEMENT_AND_COMMON_BASIS":
            db_items.append({"__provenance":"SOURCE","__source_row":r["__source_row"],"design_basis_uid":uid,"section":section,
                             "topic_or_layer":r["A"],"btm_basis_or_primary_role":r["B"],"ftm_basis_or_bms_interaction":r["C"],
                             "common_requirement_or_control_rule":r["D"],"affected_workbook_areas":r["E"],"implementation_notes":r["F"]})
        elif section=="BMS_MMS_CONTROL_HIERARCHY":
            db_items.append({"__provenance":"SOURCE","__source_row":r["__source_row"],"design_basis_uid":uid,"section":section,
                             "topic_or_layer":r["A"],"btm_basis_or_primary_role":r["B"],"ftm_basis_or_bms_interaction":r["C"],
                             "common_requirement_or_control_rule":r["D"],"affected_workbook_areas":"","implementation_notes":""})
    write_csv(norm/"design_basis_item.csv",db_items)

    # ------------------------------------------------------------------
    # Likelihood methodology: explicit section parsing.
    # ------------------------------------------------------------------
    likelihood_assumptions=[]; likelihood_levels=[]; likelihood_factors=[]; likelihood_families=[]; likelihood_refs=[]
    for r in likelihood:
        rn=int(r["__source_row"])
        if 4 <= rn <= 8:
            likelihood_assumptions.append({"__provenance":"SOURCE","__source_row":r["__source_row"],"key_assumption":r["A"],"description":r["B"]})
        elif 12 <= rn <= 17:
            likelihood_levels.append({"__provenance":"SOURCE","__source_row":r["__source_row"],"likelihood_level":r["A"],
                                      "score_range":r["B"],"event_rate_per_site_year":r["C"],"annual_probability":r["D"],
                                      "expected_recurrence":r["E"],"plain_english_meaning":r["F"]})
        elif 21 <= rn <= 28:
            likelihood_factors.append({"__provenance":"SOURCE","__source_row":r["__source_row"],"scoring_factor":r["A"],
                                       "how_considered":r["B"],"typical_effect":r["C"],"reference_item":r["E"],"reference_value":r["F"]})
        elif 32 <= rn <= 41:
            likelihood_families.append({"__provenance":"SOURCE","__source_row":r["__source_row"],"scenario_source_family":r["A"],
                                        "examples":r["B"],"why_mms_logic_needed":r["C"],"next_step_output":r["E"],"purpose":r["F"]})
        elif 45 <= rn <= 48:
            likelihood_refs.append({"__provenance":"SOURCE","__source_row":r["__source_row"],"reference_formula":r["A"],
                                    "interpretation":r["B"],"caveat":r["E"],"detail":r["F"]})
    write_csv(norm/"likelihood_methodology_assumption.csv",likelihood_assumptions)
    write_csv(norm/"likelihood_level.csv",likelihood_levels)
    write_csv(norm/"likelihood_scoring_factor.csv",likelihood_factors)
    write_csv(norm/"likelihood_scenario_family.csv",likelihood_families)
    write_csv(norm/"likelihood_reference.csv",likelihood_refs)

    # Requirement extraction remains deliberately empty; source requirements are not silently invented from prose.

    return {
        "scenario_control_logic":len(scenario_control_logic),
        "scenario_state_summary_source":len(scenario_state_summary),
        "scenario_test_traceability":len(scenario_test_traceability),
        "scenario_state_configuration":len(state_cfg),
        "scenario_transition_configuration":len(transition_cfg),
        "scenario_signal_configuration":len(signal_cfg),
        "scenario_signal_relation":len(scenario_signal_relation),
        "resource":len(resources),"configuration_resource":len(cfg_resource),"scenario_resource":len(scenario_resource),
        "scenario_resource_policy":len(resource_policy),"scenario_state_resource_action":len(state_resource_actions),
        "scenario_state_operator_requirement":len(state_operator_requirement),
        "configuration_capability":len(config_capability),"configuration_bms_profile":len(config_bms),
        "scenario_placement":len(placement),"scenario_bms_profile":len(scenario_bms),"bms_interaction":len(bms_interactions),
        "bms_interaction_signal":len(bms_interaction_signals),"scenario_state_overlay":len(state_overlays),
        "scenario_state_bms_context":len(state_bms_context),"scenario_transition_bms_context":len(transition_bms),
        "alarm_definition":len(alarm_defs),"scenario_alarm":len(scenario_alarm),"alarm_signal":len(alarm_signal),
        "operator_action":len(operator_actions),"scenario_operator_requirement":len(scenario_operator),
        "scenario_placement_operator_action":len(placement_operator),"bms_interaction_operator_action":len(bms_operator),
        "verification_case":len(verification_cases),"scenario_verification":len(scenario_verification),
        "verification_bms_context":len(verification_bms),"verification_execution":0,
        "standard":len(standard_rows),"standard_clause":len(clause_rows),"scenario_standard_clause":len(scenario_standard),
        "assumption":len(assumption),"open_item":len(open_item),"decision":0,
        "arbitration_rule":len(arbitration_rows),"recovery_rule":len(recovery_rows),"design_basis_item":len(db_items),
        "likelihood_methodology_assumption":len(likelihood_assumptions),"likelihood_level":len(likelihood_levels),
        "likelihood_scoring_factor":len(likelihood_factors),"likelihood_scenario_family":len(likelihood_families),
        "likelihood_reference":len(likelihood_refs),
    }
