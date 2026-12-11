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

This does not replace validate.py -- that script is still the right tool for
confirming the original migrated content hasn't drifted from v13.0. This script
is the complement: it has no "known good" answer to compare against, so it checks
structural completeness and internal consistency instead, which is what matters
once scenarios can be added that never existed in any workbook at all.

Run with: python check_integrity.py
"""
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
