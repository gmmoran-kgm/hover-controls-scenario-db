from __future__ import annotations
from pathlib import Path
import csv, hashlib, json
from .util import read_csv, write_csv, write_json
from .issues import Issues

SOURCE_FILES = {
    "pilot_scenarios": "01_scenario_register.csv",
    "referenced_configurations": "02_configuration_master.csv",
    "referenced_logic_patterns": "03_logic_pattern_library.csv",
    "source_scenario_states": "04_state_machine_detail.csv",
    "source_transitions": "05_state_transition_matrix.csv",
    "global_state_definitions": "06_state_definitions.csv",
    "scenario_signal_relationships": "07_scenario_signal_matrix.csv",
    "referenced_signals": "08_signal_interface_register.csv",
    "referenced_parameters": "09_timers_setpoints.csv",
    "verification_rows": "10_verification_matrix.csv",
    "standards_crosswalk_rows": "11_standards_crosswalk.csv",
    "assumptions_open_items_rows": "12_assumptions_open_items.csv",
}

def _count_csv(path: Path) -> int:
    # Count logical CSV records, not physical text lines; source cells may contain embedded newlines.
    with path.open(encoding="utf-8-sig", newline="") as f:
        return max(0, sum(1 for _ in csv.reader(f)) - 1)

def audit(output_dir: Path, cfg: dict, source_counts: dict, issues: Issues) -> dict:
    truth = output_dir / "01_source_truth"
    audit_dir = output_dir / "03_audit"
    audit_dir.mkdir(parents=True, exist_ok=True)

    checks = []

    # Expected counts are minimums / known v12.7 pilot baselines.
    expected = cfg.get("expected_minimums", {})
    for metric, filename in SOURCE_FILES.items():
        actual = _count_csv(truth / filename)
        exp = expected.get(metric)
        if exp is None:
            status = "INFO"
        elif actual == exp:
            status = "PASS"
        else:
            status = "FAIL"
            issues.add("ERROR","SOURCE_COUNT_MISMATCH",
                       f"{metric}: expected {exp}, actual {actual}.", filename)
        checks.append({"check":metric,"expected":exp if exp is not None else "",
                       "actual":actual,"status":status})

    # Source truth file hashes; these make the extraction independently checkable.
    manifests = []
    for p in sorted(truth.glob("*")):
        if p.is_file():
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            manifests.append({"file":p.name,"sha256":h,"bytes":p.stat().st_size})
    write_csv(audit_dir/"source_truth_manifest.csv", manifests, ["file","sha256","bytes"])

    # Verify exact scenario ID set.
    scen = read_csv(truth/"01_scenario_register.csv")
    actual_ids = [r["Scenario ID"] for r in scen]
    expected_ids = cfg["pilot_scenario_ids"]
    if actual_ids == expected_ids:
        checks.append({"check":"pilot_scenario_order_and_identity","expected":len(expected_ids),
                       "actual":len(actual_ids),"status":"PASS"})
    else:
        checks.append({"check":"pilot_scenario_order_and_identity","expected":len(expected_ids),
                       "actual":len(actual_ids),"status":"FAIL"})
        issues.add("ERROR","PILOT_IDENTITY_MISMATCH",
                   "Extracted pilot Scenario IDs/order do not exactly match config.")

    # Explicit reference integrity.
    cfg_ids={r["Config ID"] for r in read_csv(truth/"02_configuration_master.csv")}
    lrp_ids={r["Pattern ID"] for r in read_csv(truth/"03_logic_pattern_library.csv")}
    sig_ids={r["Signal ID"] for r in read_csv(truth/"08_signal_interface_register.csv")}
    ts_ids={r["Param ID"] for r in read_csv(truth/"09_timers_setpoints.csv")}
    deps=json.loads((truth/"dependency_ids.json").read_text(encoding="utf-8"))
    ref_checks = [
        ("configuration_ids",set(deps["configuration_ids"]),cfg_ids),
        ("logic_pattern_ids",set(deps["logic_pattern_ids"]),lrp_ids),
        ("signal_ids",set(deps["signal_ids"]),sig_ids),
        ("parameter_ids",set(deps["parameter_ids"]),ts_ids),
    ]
    for name, expected_set, actual_set in ref_checks:
        missing=sorted(expected_set-actual_set)
        extra=sorted(actual_set-expected_set)
        status="PASS" if not missing and not extra else "FAIL"
        checks.append({"check":f"explicit_reference_resolution:{name}",
                       "expected":len(expected_set),"actual":len(actual_set),"status":status})
        if missing:
            issues.add("ERROR","UNRESOLVED_EXPLICIT_REFERENCE",
                       f"{name} missing from extracted master: {', '.join(missing)}")
        if extra:
            issues.add("ERROR","UNEXPECTED_MASTER_RECORD",
                       f"{name} contains records outside discovered dependency set: {', '.join(extra)}")

    # S7/source-model gap audit: no invention is allowed.
    states=read_csv(truth/"04_state_machine_detail.csv")
    transitions=read_csv(truth/"05_state_transition_matrix.csv")
    state_pairs={(r["Scenario ID"],r["State ID"]) for r in states}
    gaps=[]
    for r in transitions:
        for role, state in [("FROM",r["From State ID"]),("TO",r["To State ID"])]:
            if (r["Scenario ID"],state) not in state_pairs:
                gaps.append({
                    "scenario_id":r["Scenario ID"],
                    "transition_source_row":r["__source_row"],
                    "state_machine_test_case_id":r["State Machine Test Case ID"],
                    "role":role,"state_id":state,
                    "finding":"Transition references global state without ScenarioState source row"
                })
    write_csv(audit_dir/"source_model_state_reference_gaps.csv", gaps)
    checks.append({"check":"source_model_state_reference_gaps_are_explicit",
                   "expected":"preserved, not repaired","actual":len(gaps),"status":"PASS"})
    for g in gaps:
        issues.add("SOURCE_GAP","TRANSITION_STATE_REFERENCE_GAP",
                   f"{g['scenario_id']} transition {g['state_machine_test_case_id']} references {g['state_id']} as {g['role']} but no ScenarioState source row exists.",
                   "State Transition Matrix",g["transition_source_row"],g["state_machine_test_case_id"])

    write_csv(audit_dir/"acceptance_checks.csv", checks, ["check","expected","actual","status"])

    fail_count=sum(1 for c in checks if c["status"]=="FAIL")
    result={
        "acceptance_status":"PASS" if fail_count==0 and issues.error_count()==0 else "FAIL",
        "failed_checks":fail_count,
        "error_issues":issues.error_count(),
        "source_model_gaps":len(gaps),
        "checks":checks
    }
    write_json(audit_dir/"acceptance_summary.json", result)
    return result
