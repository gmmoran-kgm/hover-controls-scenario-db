from __future__ import annotations
from pathlib import Path
import csv, hashlib, json
from .util import read_csv, write_csv, write_json
from .issues import Issues
from .semantic_audit import audit_semantic

SOURCE_FILES = {
    "__scenario_count__": "01_scenario_register.csv",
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
    expected = cfg.get("expected_counts", {})
    scope_mode = cfg.get("scope", {}).get("mode", "explicit_ids")
    for metric, filename in SOURCE_FILES.items():
        effective_metric = metric
        if metric == "__scenario_count__":
            effective_metric = "all_scenarios" if scope_mode == "all_scenarios" else "pilot_scenarios"
        actual = _count_csv(truth / filename)
        exp = expected.get(effective_metric)
        if exp is None:
            status = "INFO"
        elif actual == exp:
            status = "PASS"
        else:
            status = "FAIL"
            issues.add("ERROR","SOURCE_COUNT_MISMATCH",
                       f"{effective_metric}: expected {exp}, actual {actual}.", filename)
        checks.append({"check":effective_metric,"expected":exp if exp is not None else "",
                       "actual":actual,"status":status})

    # Source truth file hashes; these make the extraction independently checkable.
    manifests = []
    for p in sorted(truth.glob("*")):
        if p.is_file():
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            manifests.append({"file":p.name,"sha256":h,"bytes":p.stat().st_size})
    write_csv(audit_dir/"source_truth_manifest.csv", manifests, ["file","sha256","bytes"])

    # Verify scenario identity according to configured scope.
    scen = read_csv(truth/"01_scenario_register.csv")
    actual_ids = [r["Scenario ID"] for r in scen]
    scope = cfg.get("scope", {})
    scope_mode = scope.get("mode", "explicit_ids")

    if scope_mode == "explicit_ids":
        expected_ids = list(scope.get("scenario_ids", []))
        ok = actual_ids == expected_ids
        checks.append({"check":"scenario_order_and_identity","expected":len(expected_ids),
                       "actual":len(actual_ids),"status":"PASS" if ok else "FAIL"})
        if not ok:
            issues.add("ERROR","SCENARIO_IDENTITY_MISMATCH",
                       "Extracted Scenario IDs/order do not exactly match configured explicit scope.")
    elif scope_mode == "all_scenarios":
        prefix = scope.get("scenario_id_prefix","MG-SCN-")
        numeric = []
        malformed = []
        for sid in actual_ids:
            try:
                numeric.append(int(sid[len(prefix):]))
            except Exception:
                malformed.append(sid)
        contiguous = numeric == list(range(numeric[0], numeric[-1]+1)) if numeric else False
        ok = (
            not malformed
            and actual_ids
            and actual_ids[0] == scope.get("expected_first_id")
            and actual_ids[-1] == scope.get("expected_last_id")
            and (contiguous if scope.get("require_contiguous_numeric_sequence",False) else True)
        )
        checks.append({"check":"full_scenario_sequence_identity",
                       "expected":f"{scope.get('expected_first_id')}..{scope.get('expected_last_id')}",
                       "actual":f"{actual_ids[0] if actual_ids else ''}..{actual_ids[-1] if actual_ids else ''}; count={len(actual_ids)}",
                       "status":"PASS" if ok else "FAIL"})
        if not ok:
            issues.add("ERROR","FULL_SCENARIO_SEQUENCE_MISMATCH",
                       f"Scenario sequence is malformed, noncontiguous, or outside expected endpoints. Malformed={malformed[:10]}")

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

    expected_gap_count = cfg.get("expected_counts", {}).get("source_model_state_reference_gaps")
    gap_count_status = "PASS" if expected_gap_count is None or len(gaps) == expected_gap_count else "FAIL"
    checks.append({"check":"source_model_state_reference_gap_count",
                   "expected":expected_gap_count if expected_gap_count is not None else "not fixed",
                   "actual":len(gaps),"status":gap_count_status})
    if gap_count_status == "FAIL":
        issues.add("ERROR","SOURCE_GAP_COUNT_CHANGED",
                   f"Expected {expected_gap_count} source-model state-reference gaps, found {len(gaps)}.")

    shape = cfg.get("expected_source_gap_shape", {})
    if shape:
        expected_state = shape.get("state_id")
        expected_role = shape.get("role")
        expected_unique = shape.get("unique_scenarios")
        shape_ok = (
            all(g["state_id"] == expected_state and g["role"] == expected_role for g in gaps)
            and len({g["scenario_id"] for g in gaps}) == expected_unique
        )
        checks.append({"check":"source_model_state_reference_gap_shape",
                       "expected":f"{expected_unique} unique scenarios; role={expected_role}; state={expected_state}",
                       "actual":f"{len({g['scenario_id'] for g in gaps})} unique scenarios",
                       "status":"PASS" if shape_ok else "FAIL"})
        if not shape_ok:
            issues.add("ERROR","SOURCE_GAP_SHAPE_CHANGED",
                       "State-reference gap population no longer matches the audited v12.7 pattern.")

    checks.append({"check":"source_model_state_reference_gaps_are_explicit",
                   "expected":"preserved, not repaired","actual":len(gaps),"status":"PASS"})
    for g in gaps:
        issues.add("SOURCE_GAP","TRANSITION_STATE_REFERENCE_GAP",
                   f"{g['scenario_id']} transition {g['state_machine_test_case_id']} references {g['state_id']} as {g['role']} but no ScenarioState source row exists.",
                   "State Transition Matrix",g["transition_source_row"],g["state_machine_test_case_id"])

    semantic_checks=audit_semantic(output_dir,cfg,issues)
    checks.extend(semantic_checks)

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
