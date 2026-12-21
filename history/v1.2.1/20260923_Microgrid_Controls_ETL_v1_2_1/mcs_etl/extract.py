from __future__ import annotations
from pathlib import Path
from collections import defaultdict
from .util import explicit_ids, expand_ids, write_csv, write_json
from .workbook import WorkbookSource, SourceRow
from .issues import Issues

def _dict_index(rows: list[SourceRow], key: str):
    return {r.values.get(key, ""): r for r in rows if r.values.get(key, "")}

def extract_source_truth(src: WorkbookSource, cfg: dict, output_dir: Path, issues: Issues) -> dict:
    """
    Create a lossless source-truth package FIRST.

    No normalization is allowed in this function. All values are copied verbatim from workbook cells.
    """
    truth = output_dir / "01_source_truth"
    truth.mkdir(parents=True, exist_ok=True)
    scope = cfg.get("scope", {})
    scope_mode = scope.get("mode", "explicit_ids")
    hr = cfg["header_rows"]

    tables = {}
    for sheet, header in hr.items():
        headers, rows = src.rows(sheet, header)
        tables[sheet] = (headers, rows)

    sr_headers, sr_rows = tables["Scenario Register"]
    sr_index = _dict_index(sr_rows, "Scenario ID")

    if scope_mode == "all_scenarios":
        prefix = scope.get("scenario_id_prefix", "MG-SCN-")
        scenario_rows = [r for r in sr_rows if r.values.get("Scenario ID", "").startswith(prefix)]
        scenario_ids = [r.values["Scenario ID"] for r in scenario_rows]
    elif scope_mode == "explicit_ids":
        scenario_ids = list(scope.get("scenario_ids", []))
        missing = [sid for sid in scenario_ids if sid not in sr_index]
        for sid in missing:
            issues.add("ERROR", "MISSING_SCENARIO", f"Configured scenario {sid} is absent from Scenario Register.", "Scenario Register", "", sid)
        scenario_rows = [sr_index[sid] for sid in scenario_ids if sid in sr_index]
    else:
        raise ValueError(f"Unsupported scope mode: {scope_mode}")

    selected = set(scenario_ids)

    # Dependency discovery from literal workbook cells.
    cfg_ids, lrp_ids, sig_ids, ts_ids = set(), set(), set(), set()
    def scan_values(row: SourceRow):
        nonlocal cfg_ids, lrp_ids, sig_ids, ts_ids
        for v in row.values.values():
            cfg_ids |= expand_ids(v, "CFG-", 2)
            lrp_ids |= explicit_ids(v, r"LRP-\d+")
            sig_ids |= explicit_ids(v, r"SIG-\d+")
            ts_ids |= explicit_ids(v, r"TS-\d+")

    for row in scenario_rows:
        scan_values(row)

    scenario_scoped_sheets = ["State Machine Detail", "State Transition Matrix", "Scenario Signal Matrix", "Verification Matrix"]
    scoped_rows = {}
    for sheet in scenario_scoped_sheets:
        headers, rows = tables[sheet]
        keep = [r for r in rows if r.values.get("Scenario ID") in selected]
        scoped_rows[sheet] = keep
        for r in keep:
            scan_values(r)

    std_headers, std_rows = tables["Standards Crosswalk"]
    std_keep = [r for r in std_rows if r.values.get("MMS Scenario ID") in selected]
    for r in std_keep:
        scan_values(r)

    def export_rows(filename, headers, rows):
        payload = []
        for r in rows:
            d = {"__source_sheet": r.sheet, "__source_row": str(r.row_number), **r.values}
            payload.append(d)
        write_csv(truth / filename, payload, ["__source_sheet","__source_row"] + headers)
        return payload

    manifest = {}

    manifest["scenario_register"] = export_rows("01_scenario_register.csv", sr_headers, scenario_rows)

    cm_headers, cm_rows = tables["Configuration Master"]
    cm_keep = [r for r in cm_rows if r.values.get("Config ID") in cfg_ids]
    manifest["configurations"] = export_rows("02_configuration_master.csv", cm_headers, cm_keep)

    lp_headers, lp_rows = tables["Logic Pattern Library"]
    lp_keep = [r for r in lp_rows if r.values.get("Pattern ID") in lrp_ids]
    manifest["logic_patterns"] = export_rows("03_logic_pattern_library.csv", lp_headers, lp_keep)

    for filename, sheet, key in [
        ("04_state_machine_detail.csv","State Machine Detail","state_machine"),
        ("05_state_transition_matrix.csv","State Transition Matrix","transitions"),
        ("07_scenario_signal_matrix.csv","Scenario Signal Matrix","scenario_signals"),
        ("10_verification_matrix.csv","Verification Matrix","verification"),
    ]:
        headers, _ = tables[sheet]
        manifest[key] = export_rows(filename, headers, scoped_rows[sheet])

    sd_headers, sd_rows = tables["State Definitions"]
    manifest["state_definitions"] = export_rows("06_state_definitions.csv", sd_headers, sd_rows)

    sig_headers, sig_rows = tables["Signal & Interface Register"]
    sig_keep = [r for r in sig_rows if r.values.get("Signal ID") in sig_ids]
    manifest["signals"] = export_rows("08_signal_interface_register.csv", sig_headers, sig_keep)

    ts_headers, ts_rows = tables["Timers & Setpoints"]
    ts_keep = [r for r in ts_rows if r.values.get("Param ID") in ts_ids]
    manifest["parameters"] = export_rows("09_timers_setpoints.csv", ts_headers, ts_keep)

    manifest["standards"] = export_rows("11_standards_crosswalk.csv", std_headers, std_keep)

    oi_headers, oi_rows = tables["Assumptions & Open Items"]
    oi_keep = [r for r in oi_rows if r.values.get("Item ID")]
    manifest["open_items_assumptions"] = export_rows("12_assumptions_open_items.csv", oi_headers, oi_keep)

    ar_headers, ar_rows = tables["Arbitration Rules"]
    manifest["arbitration_rules"] = export_rows("13_arbitration_rules.csv", ar_headers, ar_rows)

    rc_headers, rc_rows = tables["Recovery Criteria"]
    manifest["recovery_criteria"] = export_rows("14_recovery_criteria.csv", rc_headers, rc_rows)

    # These tabs have sectioned/multirow layouts, so preserve literal A:H range with source row.
    db = src.raw_range_rows("Design Basis", list("ABCDEFGH"))
    write_csv(truth/"15_design_basis_full.csv", db, ["__source_row"] + list("ABCDEFGH"))
    manifest["design_basis"] = db

    lm = src.raw_range_rows("Likelihood Methodology", list("ABCDEFGH"))
    write_csv(truth/"16_likelihood_methodology_full.csv", lm, ["__source_row"] + list("ABCDEFGH"))
    manifest["likelihood_methodology"] = lm

    deps = {
        "scenario_ids": scenario_ids,
        "configuration_ids": sorted(cfg_ids),
        "logic_pattern_ids": sorted(lrp_ids),
        "signal_ids": sorted(sig_ids),
        "parameter_ids": sorted(ts_ids),
    }
    write_json(truth/"dependency_ids.json", deps)

    scenario_count_key = "all_scenarios" if scope_mode == "all_scenarios" else "pilot_scenarios"
    counts = {
        scenario_count_key: len(scenario_rows),
        "referenced_configurations": len(cm_keep),
        "referenced_logic_patterns": len(lp_keep),
        "source_scenario_states": len(scoped_rows["State Machine Detail"]),
        "source_transitions": len(scoped_rows["State Transition Matrix"]),
        "global_state_definitions": len(sd_rows),
        "scenario_signal_relationships": len(scoped_rows["Scenario Signal Matrix"]),
        "referenced_signals": len(sig_keep),
        "referenced_parameters": len(ts_keep),
        "verification_rows": len(scoped_rows["Verification Matrix"]),
        "standards_crosswalk_rows": len(std_keep),
        "assumptions_open_items_rows": len(oi_keep),
    }
    write_json(truth/"source_counts.json", counts)

    return {"counts": counts, "deps": deps, "tables": manifest}
