"""
A structural sanity check that works directly against the live database, with no
dependency on a workbook or a tabs.pkl snapshot. Use this after any direct database
edit (adding scenarios by hand or by asking Claude to write the INSERT statements),
since validate.py cannot see or check content that has no corresponding row in the
original reference workbook -- it will run cleanly and report nothing wrong about a
new scenario even if that scenario is missing half its required rows.

This script checks every scenario currently in the database, whatever its origin:
  - Foreign key and overall integrity (same as make_db.py's own check, re-run live)
  - Every scenario has exactly one row in each of the eight 1:1 scenario tables
  - Every scenario has at least one scenario_states row, includes S0, and has a
    row for every state its own transitions reference
  - Every scenario has at least one scenario_signals row
  - Every scenario's computed Applicable Configurations (v_scenario_configs) is
    non-empty -- an empty result usually means scenario_resources requires a
    resource combination no configuration actually has
  - Every scenario has exactly one verification_specs row
  - The escalation-flag consistency check (v_check_escalation_flag) is run and
    any disagreement is reported, the same as validate.py does
  - Signals with no resource_class matching a known entry in resource_classes
    (would indicate a new signal was added with a typo'd or invalid class)
  - Six register rules added 2026-12-22: state, transition, and S2-sentence configuration
    lists agree with v_scenario_configs; S5 has an exit for a successful response; the
    equipment named in state rows matches scenario_resources; and involvement 1 and 2
    scenarios issue no command in S4. See "Register rules" in DATABASE_GUIDE.md

This does not replace validate.py -- that script is still the right tool for
confirming the original migrated content hasn't drifted from v13.0. This script
is the complement: it has no "known good" answer to compare against, so it checks
structural completeness and internal consistency instead, which is what matters
once scenarios can be added that never existed in any workbook at all.

Run with: python check_integrity.py
"""
import re
import sqlite3
import config


def run_checks(db_path=None, verbose=True):
    """Run every check against db_path (default: the live database). Returns the list of
    problem descriptions; an empty list means clean. Used by this script's own command-line
    run and by add_scenarios.py, which checks a work copy before touching the live database."""
    db_path = db_path or config.DB_PATH
    _print = print if verbose else (lambda *a, **k: None)

    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    con.row_factory = sqlite3.Row

    ONE_TO_ONE_TABLES = [
        "scenario_logic", "scenario_state_info", "scenario_resources", "scenario_substitution",
        "scenario_hmi", "scenario_testing", "scenario_placement", "verification_specs",
    ]

    problems = []


    def flag(msg):
        problems.append(msg)
        _print(f"  PROBLEM: {msg}")


    _print("=== Foreign keys and overall integrity ===")
    fk = con.execute("PRAGMA foreign_key_check").fetchall()
    if fk:
        flag(f"{len(fk)} foreign_key_check violations")
        for v in fk[:10]:
            _print("   ", dict(v))
    else:
        _print("  0 violations")
    integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    _print(f"  integrity_check: {integrity}")
    if integrity != "ok":
        flag(f"integrity_check returned {integrity!r}")

    all_scenarios = [r["scenario_id"] for r in con.execute("SELECT scenario_id FROM scenarios ORDER BY rowid")]
    _print(f"\n=== Checking {len(all_scenarios)} scenarios ===")

    _print("\n-- One-to-one tables --")
    for table in ONE_TO_ONE_TABLES:
        counts = dict(con.execute(f"SELECT scenario_id, COUNT(*) c FROM {table} GROUP BY scenario_id").fetchall())
        missing = [s for s in all_scenarios if s not in counts]
        duplicated = [s for s, c in counts.items() if c > 1]
        if missing:
            flag(f"{table}: {len(missing)} scenario(s) with no row: {missing[:5]}{'...' if len(missing) > 5 else ''}")
        if duplicated:
            flag(f"{table}: {len(duplicated)} scenario(s) with more than one row: {duplicated[:5]}")
    if not any("scenario_logic" in p or "verification_specs" in p for p in problems):
        _print("  every scenario has exactly one row in each of the 8 one-to-one tables")

    _print("\n-- State machine completeness --")
    # Two allowances, both confirmed as register-wide conventions rather than defects:
    # (1) BMS-applicable scenarios use the S10-S18 overlay instead of a normal S0-S9 path,
    #     so they have no S0 state by design.
    # (2) Every scenario's transitions table carries a standard S6->S7 escape-hatch edge
    #     even when that scenario's own state list never instantiates S7 -- true of most
    #     of the register, not a sign anything is missing.
    bms_scenarios = {r["scenario_id"] for r in con.execute("SELECT scenario_id FROM scenarios WHERE bms_applicable<>'No'")}
    ALLOWED_DANGLING = {"S7"}
    no_states = []
    no_first_state = []
    dangling_transition_refs = []
    for sid in all_scenarios:
        states = {r["state_id"] for r in con.execute("SELECT state_id FROM scenario_states WHERE scenario_id=?", (sid,))}
        if not states:
            no_states.append(sid)
            continue
        expected_first = "S10" if sid in bms_scenarios else "S0"
        if expected_first not in states:
            no_first_state.append((sid, expected_first))
        referenced = set()
        for r in con.execute("SELECT from_state_id, to_state_id FROM transitions WHERE scenario_id=?", (sid,)):
            referenced.add(r["from_state_id"])
            referenced.add(r["to_state_id"])
        missing_states = (referenced - states) - ALLOWED_DANGLING
        if missing_states:
            dangling_transition_refs.append((sid, sorted(missing_states)))
    if no_states:
        flag(f"{len(no_states)} scenario(s) with no scenario_states rows at all: {no_states[:5]}")
    if no_first_state:
        flag(f"{len(no_first_state)} scenario(s) missing their expected first state (S0, or S10 for BMS-applicable scenarios): {no_first_state[:5]}")
    if dangling_transition_refs:
        flag(f"{len(dangling_transition_refs)} scenario(s) whose transitions reference a state not in scenario_states "
             f"(beyond the normal S7 escape-hatch edge, which every scenario carries and is not itself a problem): {dangling_transition_refs[:5]}")
    if not (no_states or no_first_state or dangling_transition_refs):
        _print("  every scenario has a complete state machine (S0, or S10 for BMS scenarios) with no unexpected dangling transition references")

    _print("\n-- Signal assignment --")
    sig_counts = dict(con.execute("SELECT scenario_id, COUNT(*) c FROM scenario_signals GROUP BY scenario_id").fetchall())
    no_signals = [s for s in all_scenarios if s not in sig_counts]
    if no_signals:
        flag(f"{len(no_signals)} scenario(s) with no signals assigned: {no_signals[:5]}")
    else:
        _print("  every scenario has at least one assigned signal")

    _print("\n-- Computed Applicable Configurations --")
    cfg_counts = dict(con.execute("SELECT scenario_id, COUNT(*) c FROM v_scenario_configs GROUP BY scenario_id").fetchall())
    empty_cfg = [s for s in all_scenarios if cfg_counts.get(s, 0) == 0]
    if empty_cfg:
        flag(f"{len(empty_cfg)} scenario(s) where v_scenario_configs computes ZERO applicable configurations "
             f"(scenario_resources likely requires a resource combination no real configuration has): {empty_cfg[:5]}")
    else:
        _print("  every scenario computes at least one applicable configuration")

    _print("\n-- Standards Crosswalk rows that apply to all scenarios --")
    all_rows = con.execute("SELECT crosswalk_id FROM standards_crosswalk WHERE trim(mms_scenario_id) = 'All'").fetchall()
    gaps = []
    for (cw,) in all_rows:
        n_missing = con.execute(
            "SELECT COUNT(*) FROM scenarios WHERE scenario_id NOT IN (SELECT scenario_id FROM standard_scenario_links WHERE crosswalk_id=?)", (cw,)
        ).fetchone()[0]
        if n_missing:
            gaps.append((cw, n_missing))
    if gaps:
        flag(f"standard_scenario_links is missing scenarios for crosswalk rows whose scope is 'All': {gaps} "
             "(each of these standards applies to every scenario)")
    else:
        _print(f"  all {len(all_rows)} 'All'-scope crosswalk rows are linked to every scenario")

    _print("\n-- Verification ID overrides --")
    has_overrides = con.execute("SELECT 1 FROM sqlite_master WHERE name='verification_id_overrides'").fetchone()
    orphans = [] if not has_overrides else con.execute("""
        SELECT o.scenario_id, o.config_id FROM verification_id_overrides o
        LEFT JOIN v_scenario_configs vc ON vc.scenario_id = o.scenario_id AND vc.config_id = o.config_id
        WHERE vc.scenario_id IS NULL
    """).fetchall()
    if orphans:
        flag(f"{len(orphans)} verification_id_overrides row(s) match no applicable (scenario, configuration) pair: "
             f"{[tuple(r) for r in orphans[:5]]}")
    elif not has_overrides:
        flag("table verification_id_overrides is missing: this database predates the Verification ID fix. "
             "Use the database delivered with package v9 or later.")
    else:
        _print("  every override matches a real verification row")

    _print("\n-- Escalation flag consistency (decision column vs. state machine) --")
    esc = con.execute("SELECT scenario_id FROM v_check_escalation_flag").fetchall()
    if esc:
        ids = [r["scenario_id"] for r in esc]
        _print(f"  {len(ids)} scenario(s) where the stored escalation decision disagrees with the state machine: {ids}")
        _print("  (not necessarily a problem -- this can be a deliberate decision; worth a look if any are new to you)")
    else:
        _print("  no disagreements")

    _print("\n-- Register rules (added 2026-12-22) --")
    n_before = len(problems)

    def cfg_list(text):
        return [x.strip() for x in (text or "").split(",") if x.strip()]

    # Configuration lists are stored for the 15 base configurations only (CFG-01 to CFG-15).
    # BMS-applicable scenarios use their own substates and are left out of these rules.
    base = {}
    for r in con.execute("SELECT scenario_id, config_id FROM v_scenario_configs ORDER BY config_id"):
        if r["scenario_id"] not in bms_scenarios and int(r["config_id"][4:]) <= 15:
            base.setdefault(r["scenario_id"], []).append(r["config_id"])

    # Rule 1: every state row lists exactly the configurations the view computes.
    state_cfg = {}
    bad = set()
    for r in con.execute("SELECT scenario_id, state_id, applicable_configurations a FROM scenario_states"):
        if r["scenario_id"] in base:
            state_cfg[(r["scenario_id"], r["state_id"])] = cfg_list(r["a"])
            if cfg_list(r["a"]) != base[r["scenario_id"]]:
                bad.add(r["scenario_id"])
    if bad:
        flag(f"{len(bad)} scenario(s) with a state row whose applicable_configurations differ from v_scenario_configs: {sorted(bad)[:5]}")

    # Rule 2: a transition lists the configurations shared by its from and to states. When the
    # to-state has no row (the generic S6 to S7 edge), it uses the from-state list.
    bad = set()
    for r in con.execute("SELECT scenario_id s, from_state_id f, to_state_id t, applicable_configurations a FROM transitions"):
        if r["s"] in base and (r["s"], r["f"]) in state_cfg:
            to_list = state_cfg.get((r["s"], r["t"]), state_cfg[(r["s"], r["f"])])
            if cfg_list(r["a"]) != [x for x in state_cfg[(r["s"], r["f"])] if x in to_list]:
                bad.add(r["s"])
    if bad:
        flag(f"{len(bad)} scenario(s) with a transition whose applicable_configurations differ from its states: {sorted(bad)[:5]}")

    # Rule 3: the "Applicable configurations:" sentence in the S2 guard matches the row's own list.
    bad = []
    for r in con.execute("SELECT scenario_id, guard_permissive_conditions g, applicable_configurations a FROM scenario_states WHERE state_id='S2'"):
        m = re.search(r"Applicable configurations: (CFG-\d\d(?:, CFG-\d\d)*)", r["g"] or "")
        if m and cfg_list(m[1]) != cfg_list(r["a"]):
            bad.append(r["scenario_id"])
    if bad:
        flag(f"{len(bad)} scenario(s) whose S2 configuration sentence differs from the row's own list: {bad[:5]}")

    # Rule 4: a scenario with S5 (Verify Response) and S6 (Fallback) needs an exit from S5 for a
    # successful response, to S8 or S9. MG-SCN-527 is the one deliberate exception: the inverter
    # always stays offline until vendor service, so S6 is its normal path.
    NO_SUCCESS_PATH_BY_DESIGN = {"MG-SCN-527"}
    bad = [r["scenario_id"] for r in con.execute("""
        SELECT s.scenario_id FROM scenarios s
        WHERE EXISTS (SELECT 1 FROM scenario_states x WHERE x.scenario_id=s.scenario_id AND x.state_id='S5')
          AND EXISTS (SELECT 1 FROM scenario_states x WHERE x.scenario_id=s.scenario_id AND x.state_id='S6')
          AND NOT EXISTS (SELECT 1 FROM transitions t WHERE t.scenario_id=s.scenario_id
                          AND t.from_state_id='S5' AND t.to_state_id IN ('S8','S9'))
        ORDER BY 1""") if r["scenario_id"] not in NO_SUCCESS_PATH_BY_DESIGN]
    if bad:
        flag(f"{len(bad)} scenario(s) with no transition out of S5 for a successful response: {bad[:5]}")

    # Rule 5: equipment named in the standard S3 and S4 sentences, and in commands_interfaces,
    # matches scenario_resources.controlled_resources. Only plain lists of the standard names are
    # compared; scenario-specific wording is not checked.
    NAMES = {"Wind", "PV", "BESS", "Genset", "PCC/Switchgear", "Building Load", "MMS/HMI"}
    controlled = {r[0]: set(cfg_list(r[1])) for r in con.execute("SELECT scenario_id, controlled_resources FROM scenario_resources")}
    bad = set()
    for r in con.execute("""SELECT x.scenario_id s, state_id, guard_permissive_conditions g, mms_action_output a, commands_interfaces ci,
                                   mms_involvement_level lv FROM scenario_states x JOIN scenarios USING (scenario_id)"""):
        want = controlled[r["s"]]
        if not want <= NAMES:
            continue
        found = []
        if r["state_id"] == "S3":
            found += re.findall(r"may include: (.*?)\. ", r["g"] or "")
        if r["state_id"] == "S4":
            found += re.findall(r"^Send command sequence to (.*?);", r["a"] or "")
            found += re.findall(r"^Send an advisory notification covering (.*?) to the operator HMI", r["a"] or "")
        if r["state_id"] != "S6":   # S6 may name substitute equipment
            found.append(r["ci"])
        for text in found:
            named = set(cfg_list(text))
            if named and named <= NAMES and named != want:
                bad.add(r["s"])
    if bad:
        flag(f"{len(bad)} scenario(s) whose state rows name equipment that differs from controlled_resources: {sorted(bad)[:5]}")

    # Rule 6: involvement 1 and 2 scenarios do not issue commands in S4.
    bad = [r["scenario_id"] for r in con.execute("""
        SELECT x.scenario_id FROM scenario_states x JOIN scenarios s USING (scenario_id)
        WHERE state_id='S4' AND s.mms_involvement_level < 3 AND mms_action_output LIKE 'Send command sequence%'""")]
    if bad:
        flag(f"{len(bad)} scenario(s) at involvement 1 or 2 whose S4 text issues a command: {bad[:5]}")

    if len(problems) == n_before:
        _print("  configuration lists, S5 success path, equipment names, and S4 authority all agree")

    _print("\n-- Signal resource classes --")
    bad_classes = con.execute("""
        SELECT s.signal_id, s.resource_class FROM signals s
        LEFT JOIN resource_classes rc ON rc.resource_class = s.resource_class
        WHERE rc.resource_class IS NULL
    """).fetchall()
    if bad_classes:
        flag(f"{len(bad_classes)} signal(s) with a resource_class not in resource_classes: {[dict(r) for r in bad_classes]}")
    else:
        _print("  every signal's resource_class is a recognized value")

    _print(f"\n{'='*60}")
    if problems:
        _print(f"{len(problems)} PROBLEM(S) FOUND -- see above.")
    else:
        _print(f"Clean: {len(all_scenarios)} scenarios, no structural problems found.")

    con.close()
    return problems


if __name__ == "__main__":
    import sys

    # python check_integrity.py                       checks out\mms_register.db
    # python check_integrity.py path\to\other.db        checks another database file
    run_checks(sys.argv[1] if len(sys.argv) > 1 else None)
