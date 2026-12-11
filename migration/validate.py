"""
Step 4 of 4. The database's whole claim to correctness rests on this script: for
every value the schema treats as derivable (looked up or computed, rather than
stored), it regenerates that value from the database and compares it, cell for
cell, against what the source workbook actually contains. Prints a table of
match/of/diff counts and writes the same thing to validation.json.

A diff here means one of two things: either a genuine defect in the workbook (the
kind this whole migration exists to catch), or a wrong assumption in the database
design. Which one it is has to be checked by hand -- this script finds the
disagreements, it does not diagnose them. The project's design documents list
which known diffs are which, as of the version they were written against.

Run on its own with: python validate.py
(run_all.py calls this automatically as the last step)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # the main toolkit folder
import config

config.use_migration_output()  # everything below reads and writes migration_out\, never out\
import json
import re
from collections import defaultdict, Counter

import config
from mapping import data, first, slug

if "Configuration Master" not in data:
    raise SystemExit(
        "validate.py compares the database against the original workbook snapshot (out/tabs.pkl), "
        "which does not exist.\nIt is only meaningful for the original migrated content. "
        "Use check_integrity.py to check the current database instead."
    )
import sqlite3

con = sqlite3.connect(config.DB_PATH)
con.row_factory = sqlite3.Row


def T(tab):
    return data[tab]["headers"], data[tab]["rows"]


def q(sql, *args):
    return con.execute(sql, args).fetchall()


results = {}

# ---------- A. Scenario Register derived / duplicate columns
SRH, SRR = T("Scenario Register")
ix = {first(h): i for i, h in enumerate(SRH) if h}
sr_by_id = {r[0]: r for r in SRR}

cfg_by_scenario = defaultdict(list)
for r in q("select scenario_id,config_id from v_scenario_configs order by scenario_id,config_id"):
    cfg_by_scenario[r[0]].append(r[1])
bad = [s for s, r in sr_by_id.items() if cfg_by_scenario[s] != [x.strip() for x in r[ix["Applicable Configurations"]].split(",")]]
results["A1 Applicable Configurations"] = (len(sr_by_id) - len(bad), len(sr_by_id), bad[:5])

tier_by_scenario = dict((r[0], r[1]) for r in q("select scenario_id,likelihood_tier from v_scenarios"))
bad = [s for s, r in sr_by_id.items() if tier_by_scenario[s] != r[ix["Likelihood Tier"]]]
results["A2 Likelihood Tier"] = (len(sr_by_id) - len(bad), len(sr_by_id), bad[:5])

state_path_by_scenario = {r[0]: r for r in q("select * from v_scenario_state_path")}
bad_path, bad_len, bad_fallback = [], [], []
for s, r in sr_by_id.items():
    sp = state_path_by_scenario[s]
    if sp["active_state_path"] != r[ix["Active State Path"]]:
        bad_path.append(s)
    if str(sp["state_path_length"]) != str(r[ix["State Path Length"]]):
        bad_len.append(s)
    if sp["uses_fallback_state"] != r[ix["Uses Fallback State?"]]:
        bad_fallback.append(s)
results["A3a Active State Path"] = (597 - len(bad_path), 597, bad_path[:20])
results["A3b State Path Length"] = (597 - len(bad_len), 597, bad_len)
results["A3c Uses Fallback State?"] = (597 - len(bad_fallback), 597, bad_fallback)

bad = [s for s, r in sr_by_id.items() if r[ix["HMI Message"]] != f"{s}: {r[ix['Scenario Title']]}"]
results["A4 HMI Message"] = (597 - len(bad), 597, bad)

escalation_mismatches = [r[0] for r in q("select scenario_id from v_check_escalation_flag")]
results["A5 Escalation flag vs S7 (decision column)"] = (597 - len(escalation_mismatches), 597, escalation_mismatches)

dup_trigger_matches = sum(1 for r in SRR if r[ix["Trigger Condition"]] == r[ix["Detection Trigger"]])
results["A6 Trigger Condition == Detection Trigger"] = (dup_trigger_matches, 597, [])

# ---------- B. Scenario Signal Matrix: regenerate every row
SH, SSMR = T("Scenario Signal Matrix")


def ssm(r, c):
    return r[SH.index(c)]


signals_by_id = {r["signal_id"]: r for r in q("select * from signals")}
scenarios_by_id = {r["scenario_id"]: r for r in q("select * from scenarios")}
signal_configs = defaultdict(list)
for r in q("select scenario_id,signal_id,config_id from v_signal_configs order by scenario_id,signal_id,config_id"):
    signal_configs[(r[0], r[1])].append(r[2])

# Each entry: workbook column -> (which table to look up, which column in it)
LOOKUP_MAP = {
    "Scenario Title": ("scn", "scenario_title"),
    "Scenario Group": ("scn", "resource_system_area"),
    "Scenario Category": ("scn", "scenario_category"),
    "Scenario Basis": ("scn", "signal_basis"),
    "Signal Name": ("sig", "signal_name"),
    "Signal Role": ("sig", "signal_role"),
    "Required?": ("sig", "required_condition"),
    "Required Resource / Interface": ("sig", "resource_class"),
    "Source System": ("sig", "source_system"),
    "Destination System": ("sig", "destination_system"),
    "Hardware / Software Type": ("sig", "hardware_software_type"),
    "Interface Type": ("sig", "interface_type"),
    "Update Rate": ("sig", "operational_update_rate"),
    "Failure Behavior": ("sig", "failure_behavior"),
    "HMI / Alarm Required?": ("sig", "hmi_alarm_required"),
}
bad_counts = Counter()
examples = {}
n_rows = len(SSMR)
for r in SSMR:
    sid, sgid = ssm(r, "Scenario ID"), ssm(r, "Signal ID")
    for col, (src, key) in LOOKUP_MAP.items():
        expected = (scenarios_by_id[sid] if src == "scn" else signals_by_id[sgid])[key]
        if expected != ssm(r, col):
            bad_counts[col] += 1
            examples.setdefault(col, (sid, sgid))
    if signal_configs[(sid, sgid)] != [x.strip() for x in ssm(r, "Applicable Configurations").split(",")]:
        bad_counts["Applicable Configurations"] += 1
        examples.setdefault("Applicable Configurations", (sid, sgid))
results["B0 SSM rows regenerated (pairs)"] = (len(q("select 1 from scenario_signals")), n_rows, [])
for col in list(LOOKUP_MAP) + ["Applicable Configurations"]:
    results[f"B {col}"] = (n_rows - bad_counts[col], n_rows, [examples[col]] if col in examples else [])

# ---------- C. Verification Matrix: regenerate every row
VH, VMR = T("Verification Matrix")
cur = con.execute(
    "select v.*, t.commissioning_applicable as _comm, s.owner as _owner, s.bms_applicable as _bms "
    "from v_verification_rows v "
    "join scenario_testing t on t.scenario_id=v.scenario_id "
    "join scenarios s on s.scenario_id=v.scenario_id"
)
colnames = [d[0] for d in cur.description]
db_rows_by_key = {}
for row in cur.fetchall():
    d = dict(zip(colnames, row))
    db_rows_by_key[(d["scenario_id"], d["config_name"])] = d

COLUMN_ALIASES = {
    "Verification ID": "verification_id",
    "Test Case ID": "test_case_id",
    "Scenario Title": "scenario_title",
    "Preconditions": "preconditions",
    "Commissioning Applicable?": "_comm",
    "Owner": "_owner",
    "BMS Test Required?": "_bms",
    "BMS Test Case ID": "bms_test_case_id",
    "BMS Precondition": "bms_precondition",
}
bad_counts = Counter()
examples = {}
missing = 0
for r in VMR:
    key = (r[VH.index("Scenario ID")], r[VH.index("Configuration Name")])
    d = db_rows_by_key.get(key)
    if d is None:
        missing += 1
        continue
    for h in VH:
        if h in ("Configuration Name", "Scenario ID"):
            continue
        col = COLUMN_ALIASES.get(h, slug(h))
        if str(d[col]) != str(r[VH.index(h)]):
            bad_counts[h] += 1
            examples.setdefault(h, key)
results["C0 VM rows regenerated (scenario x config)"] = (len(db_rows_by_key) - missing, len(VMR), [])
for h in VH:
    if h in ("Configuration Name", "Scenario ID"):
        continue
    results[f"C {h}"] = (len(VMR) - bad_counts[h], len(VMR), [examples[h]] if h in examples else [])

# ---------- D/E. State tabs' derived columns
SMH, SMR = T("State Machine Detail")
state_names = {r["state_id"]: r["state_name"] for r in q("select * from states")}
resources_by_scenario = {r["scenario_id"]: r for r in q("select * from scenario_resources")}
bad_title = bad_name = bad_flags = 0
title_mismatches = Counter()
for r in SMR:
    sid = r[SMH.index("Scenario ID")]
    if r[SMH.index("Scenario Title")] != scenarios_by_id[sid]["scenario_title"]:
        bad_title += 1
        title_mismatches[sid] += 1
    if r[SMH.index("State Name")] != state_names[r[SMH.index("State ID")]]:
        bad_name += 1
    for col, key in [
        ("Wind Command?", "wind_required"), ("PV Command?", "pv_required"),
        ("BESS Command?", "bess_required"), ("Genset Command?", "genset_required"),
    ]:
        if r[SMH.index(col)] != resources_by_scenario[sid][key]:
            bad_flags += 1
results["D1 SMD Scenario Title"] = (len(SMR) - bad_title, len(SMR), sorted(title_mismatches))
results["D2 SMD State Name"] = (len(SMR) - bad_name, len(SMR), [])
results["D3 SMD DER command flags"] = (len(SMR) * 4 - bad_flags, len(SMR) * 4, [])

STH, STR = T("State Transition Matrix")
bad_title = bad_from = bad_to = 0
title_mismatches = Counter()
name_mismatches = set()
for r in STR:
    sid = r[STH.index("Scenario ID")]
    if r[STH.index("Scenario Title")] != scenarios_by_id[sid]["scenario_title"]:
        bad_title += 1
        title_mismatches[sid] += 1
    if r[STH.index("From State")] != state_names[r[STH.index("From State ID")]]:
        bad_from += 1
        name_mismatches.add(sid)
    if r[STH.index("To State")] != state_names[r[STH.index("To State ID")]]:
        bad_to += 1
        name_mismatches.add(sid)
results["E1 STM Scenario Title"] = (len(STR) - bad_title, len(STR), sorted(title_mismatches))
results["E2 STM From State name"] = (len(STR) - bad_from, len(STR), sorted(name_mismatches))
results["E3 STM To State name"] = (len(STR) - bad_to, len(STR), [])

# ---------- F. Signal Register summaries
IH, IR = T("Signal & Interface Register")


def expand_scenario_ranges(text):
    out = set()
    for tok in re.split(r",\s*", str(text or "")):
        m = re.match(r"MG-SCN-(\d{3})\s*[\u2013-]\s*MG-SCN-(\d{3})$", tok.strip())
        if m:
            out |= {f"MG-SCN-{i:03d}" for i in range(int(m.group(1)), int(m.group(2)) + 1)}
        elif re.match(r"MG-SCN-\d{3}$", tok.strip()):
            out.add(tok.strip())
    return out


summary_by_signal = {r["signal_id"]: r for r in q("select * from v_signal_summary")}
bad_scenarios_list = bad_count = 0
bad_signals = []
for r in IR:
    sid = r[IH.index("Signal ID")]
    actual = set((summary_by_signal[sid]["applicable_scenario_ids"] or "").split(", ")) - {""}
    if expand_scenario_ranges(r[IH.index("Applicable Scenario IDs")]) != actual:
        bad_scenarios_list += 1
        bad_signals.append(sid)
    try:
        stored_count = int(r[IH.index("Required Scenario Count")])
    except (TypeError, ValueError):
        stored_count = None
    if stored_count != summary_by_signal[sid]["required_scenario_count"]:
        bad_count += 1
results["F1 SIR Applicable Scenario IDs"] = (len(IR) - bad_scenarios_list, len(IR), bad_signals[:6])


def expand_config_ranges(text):
    out = set()
    for tok in re.split(r",\s*", str(text or "")):
        m = re.match(r"CFG-(\d{2})\s*[\u2013-]\s*CFG-(\d{2})$", tok.strip())
        if m:
            out |= {f"CFG-{i:02d}" for i in range(int(m.group(1)), int(m.group(2)) + 1)}
        elif re.match(r"CFG-\d{2}$", tok.strip()):
            out.add(tok.strip())
    return out


config_ids_by_signal = defaultdict(set)
for r in q("select distinct signal_id, config_id from v_signal_configs"):
    config_ids_by_signal[r["signal_id"]].add(r["config_id"])
bad_config_list = 0
bad_config_signals = []
for r in IR:
    sid = r[IH.index("Signal ID")]
    if expand_config_ranges(r[IH.index("Applicable Configuration IDs")]) != config_ids_by_signal[sid]:
        bad_config_list += 1
        bad_config_signals.append(sid)
results["F1b SIR Applicable Configuration IDs"] = (len(IR) - bad_config_list, len(IR), bad_config_signals[:6])

results["F2 SIR Required Scenario Count"] = (len(IR) - bad_count, len(IR), [])
unused_signals = [r["signal_id"] for r in q("select signal_id from v_signal_summary where required_scenario_count=0")]
results["F3 Signals used by no scenario (info)"] = (len(unused_signals), len(IR), unused_signals)


json.dump(
    {k: {"ok": v[0], "of": v[1], "examples": v[2]} for k, v in results.items()},
    open(config.VALIDATION_PATH, "w", encoding="utf-8"),
    indent=1,
)

print(f"{'check':50s} {'match':>8s} {'of':>7s}  {'diff':>6s}")
for k, (ok, of, examples) in results.items():
    diff = of - ok
    print(f"{k:50s} {ok:>8d} {of:>7d}  {diff:>6d}   {str(examples[:4])[:70] if diff else ''}")
