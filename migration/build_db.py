"""
Step 2 of 4. Reads the pickled tab data (via mapping.py) and builds, in memory:
  DDL     - list of CREATE TABLE statements
  LOAD    - {table_name: (column_names, rows)} ready to INSERT
  COLMAP  - one row per source column, recording what happened to it

make_db.py then turns DDL + LOAD into an actual SQLite file, and writes COLMAP out
as column_map.csv.

Run on its own with: python build_db.py
(run_all.py calls this automatically as its second step; it does not write a
database file itself, only prints a summary of what it built)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # the main toolkit folder
import config

config.use_migration_output()  # everything below reads and writes migration_out\, never out\
import re
import os
import json
from collections import defaultdict, OrderedDict

from mapping import *  # noqa: F401,F403  (data, slug, first, SR_GROUPS, SR_* , SSM_*, SIR_DERIVED, etc.)
import config

if "Configuration Master" not in data:
    raise SystemExit("build_db.py needs out/tabs.pkl from extract_tabs.py (run run_all.py). It is only used for the one-time workbook migration.")

os.makedirs(config.OUTPUT_DIR, exist_ok=True)


def T(tab):
    return data[tab]["headers"], data[tab]["rows"]


# ------------------------------------------------------------------ small helpers
def uniq_slugs(headers):
    """slug() each header, disambiguating any repeats with a numeric suffix."""
    seen = {}
    out = []
    for h in headers:
        s = slug(h)
        n = seen.get(s, 0)
        seen[s] = n + 1
        out.append(s if n == 0 else f"{s}_{n + 1}")
    return out


SQLTYPE = {
    "likelihood_score": "REAL",
    "mms_involvement_level": "INTEGER CHECK (mms_involvement_level IN (1,2,3))",
}


def col_ddl(name):
    return f"  {name} {SQLTYPE.get(name, 'TEXT')}"


DDL = []  # schema statements, in creation order
LOAD = {}  # table_name -> (column_names, rows)
COLMAP = []  # (source_tab, source_column, treatment, target, note) for column_map.csv


def add_map(tab, col, treat, target, note=""):
    COLMAP.append((tab, str(col).split("\n")[0], treat, target, note))


# ------------------------------------------------------------------ resource classes
# Controlled vocabulary for what a signal physically depends on. install_flag ties
# the four DER classes to the installed-resource columns of `configurations`;
# site-level classes (building, PCC, HMI, weather, scheduling, safety) have none.
RC = [
    ("Wind / VAWT", "wind"), ("Solar PV", "pv"), ("BESS", "bess"), ("Genset / Fuel", "genset"),
    ("Building Load / BMS", None), ("PCC / Grid / Switchgear", None), ("HMI / SCADA / Historian", None),
    ("Weather / Environmental", None), ("Safety / Emergency", None), ("Scheduling / Market / Time", None),
]
DDL.append(
    """-- Controlled vocabulary for what a signal physically depends on. install_flag ties the four
-- DER classes to the installed-resource columns of `configurations`; site-level classes have none.
CREATE TABLE resource_classes (
  resource_class TEXT PRIMARY KEY,
  install_flag   TEXT CHECK (install_flag IN ('wind','pv','bess','genset'))
);"""
)
LOAD["resource_classes"] = (["resource_class", "install_flag"], [list(x) for x in RC])


def resource_class_of(required_resource_interface_text):
    """Map a Signal & Interface Register 'Required Resource / Interface' value, which mixes
    clean category labels with a handful of long free-text procurement notes for BMS-fault
    signals, onto one of the ten controlled resource_classes above."""
    labels = {x[0] for x in RC}
    v = required_resource_interface_text
    if v in labels:
        return v
    if str(v).startswith(("BESS", "BMS with")):
        return "BESS"
    if str(v).startswith("Gas detector"):
        return "Genset / Fuel"
    raise ValueError(f"Unrecognized Required Resource / Interface value: {v!r}")


DER_CLASSES = {"Wind / VAWT", "Solar PV", "BESS", "Genset / Fuel"}

# ------------------------------------------------------------------ generic master tables
def master(table, tab, pk_header, doc=""):
    """Build a straightforward one-row-per-source-row reference table."""
    H, R = T(tab)
    keep = [(i, h) for i, h in enumerate(H) if h]
    names = uniq_slugs([h for _, h in keep])
    pk = names[[h for _, h in keep].index(pk_header)]
    lines = [f"  {n} {'TEXT PRIMARY KEY' if n == pk else 'TEXT'}" for n in names]
    DDL.append(f"-- {doc}\nCREATE TABLE {table} (\n" + ",\n".join(lines) + "\n);")
    rows = [[r[i] for i, _ in keep] for r in R]
    LOAD[table] = (names, rows)
    for (i, h), n in zip(keep, names):
        add_map(tab, h, "stored", f"{table}.{n}")
    return names


master("configurations", "Configuration Master", "Config ID",
       doc="The installed-resource configurations (was: Configuration Master).")
master("states", "State Definitions", "State ID",
       doc="State machine vocabulary S0-S18 (was: State Definitions).")
master("logic_patterns", "Logic Pattern Library", "Pattern ID",
       doc="Reusable MMS logic patterns (was: Logic Pattern Library).")
master("timers_setpoints", "Timers & Setpoints", "Param ID",
       doc="Timers, thresholds and setpoints (was: Timers & Setpoints).")
master("recovery_criteria", "Recovery Criteria", "Recovery Family",
       doc="Recovery families (was: Recovery Criteria).")
master("arbitration_rules", "Arbitration Rules", "Priority Rank",
       doc="Control-objective priority ranking (was: Arbitration Rules).")
master("assumptions_open_items", "Assumptions & Open Items", "Item ID",
       doc="Assumptions, open items, decisions (was: Assumptions & Open Items).")
master("standards_crosswalk", "Standards Crosswalk", "Crosswalk ID",
       doc="Standard clause -> MMS coverage. Scenario scope text kept for display; explicit links in standard_scenario_links.")

# ------------------------------------------------------------------ signals
# One row per signal (was: Signal & Interface Register). This is the only place a
# signal's own attributes are stored. Three fields are pulled UP from the Scenario
# Signal Matrix because they turn out to be signal-level facts with no column of
# their own in the Signal Register: Signal Role, Required?, and the real operating
# Update Rate (as opposed to the Signal Register's own mostly-TBD "Update Rate"
# column, or "Target Update Rate", which is the specification goal -- neither of
# those is the same fact as what the matrix actually tracks day to day).
SIRH, SIRR = T("Signal & Interface Register")
SIR_STATUS_COL = "Status" if "Status" in SIRH else None  # present from v13.0 onward
sir_derived_cols = list(SIR_DERIVED) + ([SIR_STATUS_COL] if SIR_STATUS_COL else [])
keep = [(i, h) for i, h in enumerate(SIRH) if h and h not in sir_derived_cols]
names = uniq_slugs([h for _, h in keep])

lines = [f"  {n} {'TEXT PRIMARY KEY' if n == 'signal_id' else 'TEXT'}" for n in names]
lines.append("  resource_class TEXT NOT NULL REFERENCES resource_classes(resource_class)")
lines.append("  signal_role TEXT")
lines.append("  required_condition TEXT")
lines.append(
    "  status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active','Reserved'))"
)
lines.append(
    "  operational_update_rate TEXT"
    # constant per signal in the Scenario Signal Matrix; the fact actually in use
    # day to day, distinct from Signal Register's "Update Rate" (mostly TBD; see
    # Open Item OI-010) and "Target Update Rate" (the specification goal)
)
DDL.append(
    "-- One row per signal (was: Signal & Interface Register). Signal attributes live ONLY here.\n"
    "-- required_resource_interface keeps the original mixed text; resource_class is the clean controlled value.\n"
    "CREATE TABLE signals (\n" + ",\n".join(lines) + "\n);"
)

req_resource_col = [i for i, h in keep if h == "Required Resource / Interface"][0]
SSMH, SSMR = T("Scenario Signal Matrix")
signal_role_of = {}
signal_required_of = {}
signal_update_rate_of = {}
for r in SSMR:
    sid = r[SSMH.index("Signal ID")]
    signal_role_of.setdefault(sid, r[SSMH.index("Signal Role")])
    signal_required_of.setdefault(sid, r[SSMH.index("Required?")])
    signal_update_rate_of.setdefault(sid, r[SSMH.index("Update Rate")])

signal_id_col = [i for i, h in keep if h == "Signal ID"][0]
status_col = SIRH.index(SIR_STATUS_COL) if SIR_STATUS_COL else None

rows = [
    [r[i] for i, _ in keep]
    + [
        resource_class_of(r[req_resource_col]),
        signal_role_of.get(r[signal_id_col]),
        signal_required_of.get(r[signal_id_col]),
        r[status_col] if status_col is not None else "Active",
        signal_update_rate_of.get(r[signal_id_col]),
    ]
    for r in SIRR
]
LOAD["signals"] = (
    names + ["resource_class", "signal_role", "required_condition", "status", "operational_update_rate"],
    rows,
)
for (i, h), n in zip(keep, names):
    add_map("Signal & Interface Register", h, "stored", f"signals.{n}")
for h in SIR_DERIVED:
    add_map(
        "Signal & Interface Register", h, "derived", "view v_signal_summary",
        "hand-maintained summary of scenario_signals; goes stale whenever a scenario-signal link is added or removed",
    )
add_map(
    "Signal & Interface Register", "(new)", "new", "signals.resource_class",
    "controlled class split from the mixed Required Resource / Interface text",
)
if SIR_STATUS_COL:
    add_map(
        "Signal & Interface Register", SIR_STATUS_COL, "stored", "signals.status",
        "Active/Reserved",
    )
add_map(
    "Scenario Signal Matrix", "Signal Role", "moved to signal level", "signals.signal_role",
    "constant per signal; not present in the Signal Register, so stored here",
)
add_map(
    "Scenario Signal Matrix", "Required?", "moved to signal level", "signals.required_condition",
    "constant per signal; not present in the Signal Register, so stored here",
)
add_map(
    "Scenario Signal Matrix", "Update Rate", "moved to signal level", "signals.operational_update_rate",
    "constant per signal; do not validate against Signal Register's 'Update Rate' or 'Target Update Rate' columns, they answer different questions",
)

# ------------------------------------------------------------------ scenarios + grouped tables
SRH_full, SRR = T("Scenario Register")
sr_ix = {first(h): i for i, h in enumerate(SRH_full) if h}
STMH, STMR = T("State Transition Matrix")
rank_of = {}
for r in STMR:
    rank_of.setdefault(r[STMH.index("Scenario ID")], r[STMH.index("Rank")])


def sr_table(table, doc, extra_cols=()):
    cols = SR_GROUPS[table]
    names = uniq_slugs(cols)
    lines = []
    for n in names:
        if table == "scenarios" and n == "scenario_id":
            lines.append("  scenario_id TEXT PRIMARY KEY")
        else:
            lines.append(col_ddl(n))
    if table != "scenarios":
        lines.insert(0, "  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id)")
    for c in extra_cols:
        lines.append(c)
    DDL.append(f"-- {doc}\nCREATE TABLE {table} (\n" + ",\n".join(lines) + "\n);")
    return cols, names


# --- scenarios: the core table, plus three facts pulled up from other tabs because
# they are constant per scenario even though their source tab is at a finer grain:
#   transition_rank          <- State Transition Matrix's "Rank" column
#   signal_basis              <- Scenario Signal Matrix's "Scenario Basis" column
#   sitewide_signal_configs    <- Scenario Signal Matrix's "Applicable Configurations",
#                                  for site-wide (non-DER) signals only (see below)
cols, names = sr_table(
    "scenarios",
    "One row per scenario (was: Scenario Register identity/definition/response columns).",
    extra_cols=["  transition_rank TEXT", "  signal_basis TEXT", "  sitewide_signal_configs TEXT"],
)
scenario_basis_of = {}
for r in SSMR:
    scenario_basis_of.setdefault(r[SSMH.index("Scenario ID")], r[SSMH.index("Scenario Basis")])

# Site-wide (non-DER-class) signals' Applicable Configurations is a genuine scenario-level
# fact, not something computable from install flags: every non-DER signal in a scenario
# agrees on one identical configuration list, and that list is not reliably equal to the
# scenario's own "Applicable Configurations" field (it can be narrower -- e.g. a scenario
# applicable to all 30 configurations overall, but tracking its site-wide signals against
# only 16 of them). Stored and validated for internal consistency, not computed.
sig_class_text_of = {}
for r in SIRR:
    sig_class_text_of[r[SIRH.index("Signal ID")]] = r[SIRH.index("Required Resource / Interface")]


def normalized_class(required_resource_interface_text):
    v = required_resource_interface_text
    if v in DER_CLASSES:
        return v
    if str(v).startswith(("BESS", "BMS with")):
        return "BESS"
    if str(v).startswith("Gas detector"):
        return "Genset / Fuel"
    return None  # site-wide: no specific resource dependency


sitewide_configs_of = {}
for r in SSMR:
    sid = r[SSMH.index("Scenario ID")]
    sgid = r[SSMH.index("Signal ID")]
    if normalized_class(sig_class_text_of.get(sgid)) is None and sid not in sitewide_configs_of:
        sitewide_configs_of[sid] = r[SSMH.index("Applicable Configurations")]

rows = [
    [r[sr_ix[c]] for c in cols]
    + [
        rank_of[r[sr_ix["Scenario ID"]]],
        scenario_basis_of[r[sr_ix["Scenario ID"]]],
        sitewide_configs_of.get(r[sr_ix["Scenario ID"]]),
    ]
    for r in SRR
]
LOAD["scenarios"] = (names + ["transition_rank", "signal_basis", "sitewide_signal_configs"], rows)

DDL.append(
    "-- Junction form of scenarios.sitewide_signal_configs, parsed once at load time (same pattern as\n"
    "-- scenario_patterns / scenario_timers) so v_signal_configs can join it directly instead of parsing text.\n"
    "CREATE TABLE scenario_sitewide_configs (\n"
    "  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),\n"
    "  config_id   TEXT NOT NULL REFERENCES configurations(config_id),\n"
    "  PRIMARY KEY (scenario_id, config_id)\n);"
)
LOAD["scenario_sitewide_configs"] = (
    ["scenario_id", "config_id"],
    [[sid, c.strip()] for sid, v in sitewide_configs_of.items() if v for c in v.split(",")],
)

add_map(
    "Scenario Signal Matrix", "Scenario Basis", "moved to scenario level", "scenarios.signal_basis",
    "constant per scenario; not a copy of any Scenario Register column",
)
add_map(
    "Scenario Signal Matrix", "Applicable Configurations", "moved to scenario level (site-wide signals only)",
    "scenarios.sitewide_signal_configs",
    "confirmed scenario-constant for non-DER signals; DER-class signals remain fully computed via v_signal_configs",
)
for c, n in zip(cols, names):
    add_map("Scenario Register", c, "stored", f"scenarios.{n}")
add_map(
    "State Transition Matrix", "Rank", "moved to scenario level", "scenarios.transition_rank",
    "constant within every scenario",
)

# --- the rest of the Scenario Register's columns, grouped by topic
for table, doc in [
    ("scenario_logic", "Logic/response detail per scenario."),
    ("scenario_state_info", "State-machine attributes that are decisions, not derivations."),
    ("scenario_resources", "Which resources a scenario requires/controls. Drives applicable configurations."),
    ("scenario_substitution", "Resource substitution responses."),
    ("scenario_hmi", "HMI / alarm attributes."),
    ("scenario_testing", "Test-case identifiers."),
    ("scenario_placement", "BTM / FTM placement attributes."),
]:
    # scenario_state_info gets three extra override columns: the 20 BMS scenarios have no
    # S0-S9 path (their machine is the S10-S18 overlay, described as branching text), so
    # their Active State Path / length / fallback flag cannot be computed the normal way.
    extra = (
        ["  state_path_override TEXT", "  state_path_length_override TEXT", "  uses_fallback_override TEXT"]
        if table == "scenario_state_info"
        else []
    )
    cols, names = sr_table(table, doc, extra_cols=extra)
    rows = [[r[sr_ix["Scenario ID"]]] + [r[sr_ix[c]] for c in cols] for r in SRR]
    if table == "scenario_state_info":
        SMDH_, SMDR_ = T("State Machine Detail")
        has_main_path = {
            r[SMDH_.index("Scenario ID")] for r in SMDR_ if int(r[SMDH_.index("State ID")][1:]) <= 9
        }
        rows = [
            row
            + (
                [r[sr_ix["Active State Path"]], str(r[sr_ix["State Path Length"]]), r[sr_ix["Uses Fallback State?"]]]
                if r[sr_ix["Scenario ID"]] not in has_main_path
                else [None, None, None]
            )
            for row, r in zip(rows, SRR)
        ]
        names = names + ["state_path_override", "state_path_length_override", "uses_fallback_override"]
    LOAD[table] = (["scenario_id"] + names, rows)
    for c, n in zip(cols, names):
        add_map("Scenario Register", c, "stored", f"{table}.{n}")

# --- scenario_bms: stored only for the BMS-applicable scenarios; everyone else shares one
# default row (was: 577 rows of identical "not applicable" boilerplate x 24 columns)
cols = SR_GROUPS["scenario_bms"]
names = uniq_slugs(cols)
nonbms = [r for r in SRR if r[sr_ix["BMS Applicable?"]] == "No"]
bms = [r for r in SRR if r[sr_ix["BMS Applicable?"]] != "No"]
bms_defaults_uniform = all(len({r[sr_ix[c]] for r in nonbms}) == 1 for c in cols)
DDL.append(
    "-- BMS attributes. Stored ONLY for the BMS-applicable scenarios; every other scenario takes the\n"
    "-- single row in bms_defaults (was: repeated identical 'not applicable' boilerplate).\n"
    "CREATE TABLE scenario_bms (\n  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id),\n"
    + ",\n".join(col_ddl(n) for n in names)
    + "\n);\n"
    "CREATE TABLE bms_defaults (\n  id INTEGER PRIMARY KEY CHECK (id=1),\n"
    + ",\n".join(col_ddl(n) for n in names)
    + "\n);"
)
LOAD["scenario_bms"] = (
    ["scenario_id"] + names,
    [[r[sr_ix["Scenario ID"]]] + [r[sr_ix[c]] for c in cols] for r in (bms if bms_defaults_uniform else SRR)],
)
LOAD["bms_defaults"] = (["id"] + names, [[1] + [nonbms[0][sr_ix[c]] for c in cols]])
for c, n in zip(cols, names):
    add_map(
        "Scenario Register", c, "stored (BMS scenarios only) + default", f"scenario_bms.{n}",
        "uniform boilerplate for non-BMS scenarios" if bms_defaults_uniform else "NOT uniform -- check before relying on bms_defaults",
    )
for h, note in SR_DERIVED.items():
    add_map("Scenario Register", h, "derived", note.split(":")[0], note)
for h, note in SR_DUPLICATE.items():
    add_map("Scenario Register", h, "duplicate (dropped)", "scenario_logic.detection_trigger", note)
add_map("Scenario Register", "Logic Pattern IDs", "linked", "scenario_patterns", SR_LINKED["Logic Pattern IDs"])

# ------------------------------------------------------------------ link tables: patterns, timers
pattern_rows = []
timer_rows = []
key_timers_col = sr_find("Key Timers") if False else [h for h in SR_H if h and h.startswith("Key Timers")][0]
for r in SRR:
    sid = r[sr_ix["Scenario ID"]]
    lead = r[sr_ix["Lead Pattern ID"]]
    for pos, p in enumerate(
        [x.strip() for x in re.split(r"[;,]\s*", str(r[sr_ix["Logic Pattern IDs"]])) if x.strip()], 1
    ):
        pattern_rows.append([sid, p, pos, 1 if p == lead else 0])
    seen = []
    for t in re.findall(r"TS-\d{3}", str(r[sr_ix[key_timers_col]])):
        if t not in seen:
            seen.append(t)
    for pos, t in enumerate(seen, 1):
        timer_rows.append([sid, t, pos])

DDL.append(
    "-- Which logic patterns a scenario uses, in order (was: semicolon/comma-delimited text).\n"
    "CREATE TABLE scenario_patterns (\n  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),\n"
    "  pattern_id  TEXT NOT NULL REFERENCES logic_patterns(pattern_id),\n  position    INTEGER NOT NULL,\n"
    "  is_lead     INTEGER NOT NULL CHECK (is_lead IN (0,1)),\n  PRIMARY KEY (scenario_id, pattern_id)\n);"
)
LOAD["scenario_patterns"] = (["scenario_id", "pattern_id", "position", "is_lead"], pattern_rows)

DDL.append(
    "-- Which timers/setpoints a scenario references (parsed from the Key Timers text; text kept in scenario_logic).\n"
    "CREATE TABLE scenario_timers (\n  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),\n"
    "  param_id    TEXT NOT NULL REFERENCES timers_setpoints(param_id),\n  position    INTEGER NOT NULL,\n"
    "  PRIMARY KEY (scenario_id, param_id)\n);"
)
LOAD["scenario_timers"] = (["scenario_id", "param_id", "position"], timer_rows)

# ------------------------------------------------------------------ scenario_signals
# The ONLY thing stored from the old 52,000+-row Scenario Signal Matrix: which signals
# each scenario uses. Every other column is a lookup (signal or scenario level) or computed.
DDL.append(
    "-- Which signals each scenario uses. This pair is the ENTIRE information content of the old\n"
    "-- Scenario Signal Matrix; all other columns are looked up (signal or scenario) or computed.\n"
    "CREATE TABLE scenario_signals (\n  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),\n"
    "  signal_id   TEXT NOT NULL REFERENCES signals(signal_id),\n  PRIMARY KEY (scenario_id, signal_id)\n);"
)
LOAD["scenario_signals"] = (
    ["scenario_id", "signal_id"],
    [[r[SSMH.index("Scenario ID")], r[SSMH.index("Signal ID")]] for r in SSMR],
)
for h in SSMH:
    if h in ("Scenario ID", "Signal ID"):
        add_map("Scenario Signal Matrix", h, "stored", "scenario_signals." + slug(h))
    elif h in ("Signal Role", "Required?", "Scenario Basis", "Update Rate"):
        pass  # mapped explicitly above
    elif h in SSM_SCENARIO:
        add_map(
            "Scenario Signal Matrix", h, "derived (lookup)", "scenarios / signals",
            "scenario-level; identical to the Scenario Register column",
        )
    elif h in SSM_SIGNAL:
        add_map("Scenario Signal Matrix", h, "derived (lookup)", "signals." + slug(h), "signal-level")
    else:
        add_map(
            "Scenario Signal Matrix", h, "derived (computed or moved)", "view v_signal_configs / scenarios.sitewide_signal_configs",
            "DER-class signals: computed from install flags. Site-wide signals: see scenarios.sitewide_signal_configs above.",
        )

# ------------------------------------------------------------------ scenario_states
SMDH, SMDR = T("State Machine Detail")
drop = set(SMD_DERIVED) | {"Scenario ID", "State ID"}
keep = [(i, h) for i, h in enumerate(SMDH) if h and h not in drop]
names = uniq_slugs([h for _, h in keep])
DDL.append(
    "-- One row per (scenario, state) actually used (was: State Machine Detail). Title, state name and the\n"
    "-- four DER command flags are looked up; the active state path is computed from these rows, in\n"
    "-- path_position order (the real state sequence is not always numeric -- e.g. emergency routes go\n"
    "-- S7 before S5 -- so row order at load time is preserved explicitly rather than inferred from the ID).\n"
    "CREATE TABLE scenario_states (\n  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),\n"
    "  state_id    TEXT NOT NULL REFERENCES states(state_id),\n  path_position INTEGER NOT NULL,\n"
    + ",\n".join(col_ddl(n) for n in names)
    + ",\n  PRIMARY KEY (scenario_id, state_id)\n);"
)
position_counter = defaultdict(int)
state_rows = []
for r in SMDR:
    sid = r[SMDH.index("Scenario ID")]
    position_counter[sid] += 1
    state_rows.append([sid, r[SMDH.index("State ID")], position_counter[sid]] + [r[i] for i, _ in keep])
LOAD["scenario_states"] = (["scenario_id", "state_id", "path_position"] + names, state_rows)
for h in SMDH:
    if not h:
        continue
    if h in ("Scenario ID", "State ID"):
        add_map("State Machine Detail", h, "stored", "scenario_states." + slug(h))
    elif h in SMD_DERIVED:
        add_map(
            "State Machine Detail", h, "derived (lookup)", "scenarios / states / scenario_resources",
            "pure copy; DER command flags equal the Required flags",
        )
    else:
        add_map("State Machine Detail", h, "stored", "scenario_states." + slug(h))

# ------------------------------------------------------------------ transitions
drop = set(STM_DERIVED) | {"Scenario ID", "From State ID", "To State ID", "Rank"}
keep = [(i, h) for i, h in enumerate(STMH) if h and h not in drop]
names = uniq_slugs([h for _, h in keep])
DDL.append(
    "-- One row per allowed state transition (was: State Transition Matrix). State names/title looked up.\n"
    "CREATE TABLE transitions (\n  scenario_id   TEXT NOT NULL REFERENCES scenarios(scenario_id),\n"
    "  from_state_id TEXT NOT NULL REFERENCES states(state_id),\n"
    "  to_state_id   TEXT NOT NULL REFERENCES states(state_id),\n"
    + ",\n".join(col_ddl(n) for n in names)
    + ",\n  PRIMARY KEY (scenario_id, from_state_id, to_state_id)\n);"
)
LOAD["transitions"] = (
    ["scenario_id", "from_state_id", "to_state_id"] + names,
    [
        [r[STMH.index("Scenario ID")], r[STMH.index("From State ID")], r[STMH.index("To State ID")]]
        + [r[i] for i, _ in keep]
        for r in STMR
    ],
)
for h in STMH:
    if not h:
        continue
    if h in ("Scenario ID", "From State ID", "To State ID"):
        add_map("State Transition Matrix", h, "stored", "transitions." + slug(h))
    elif h == "Rank":
        pass  # mapped to scenarios.transition_rank above
    elif h in STM_DERIVED:
        add_map("State Transition Matrix", h, "derived (lookup)", "scenarios / states", "")
    else:
        add_map("State Transition Matrix", h, "stored", "transitions." + slug(h))

# ------------------------------------------------------------------ verification
VMH, VMR = T("Verification Matrix")
cfgH, cfgR = T("Configuration Master")
config_name_to_id = {r[cfgH.index("Config Name")]: r[cfgH.index("Config ID")] for r in cfgR}
VM_DUPLICATE_COLS = ["Owner", "Commissioning Applicable?", "BMS Test Required?"]
spec_cols = [h for h in VMH if h and h not in VM_KEYLIKE and h not in VM_DUPLICATE_COLS]
names = uniq_slugs(spec_cols)

by_scenario = OrderedDict()
for r in VMR:
    by_scenario.setdefault(r[VMH.index("Scenario ID")], []).append(r)


def g(r, c):
    return r[VMH.index(c)]


spec_rows = []
anomalies = []  # scenarios whose rows don't cleanly reduce to one spec row -- worth a look
for sid, rs in by_scenario.items():
    r0 = rs[0]

    def config_code(r):
        return config_name_to_id[g(r, "Configuration Name")][-2:]

    from collections import Counter as _Counter

    verif_prefixes = _Counter(
        g(r, "Verification ID")[: -len(f"-CFG-{config_code(r)}")]
        for r in rs
        if g(r, "Verification ID").endswith(f"-CFG-{config_code(r)}")
    )
    testcase_prefixes = _Counter(
        g(r, "Test Case ID")[: -len(f"-CFG-{config_code(r)}")]
        for r in rs
        if g(r, "Test Case ID").endswith(f"-CFG-{config_code(r)}")
    )
    # Use the most common prefix per scenario. A handful of scenarios (check build_notes.json
    # after running) use a different ID scheme and will show up here as more than one prefix --
    # those rows will not round-trip through v_verification_rows and are worth a manual look.
    verif_prefix = {verif_prefixes.most_common(1)[0][0]} if verif_prefixes else set()
    testcase_prefix = {testcase_prefixes.most_common(1)[0][0]} if testcase_prefixes else set()
    if len(verif_prefixes) > 1 or len(testcase_prefixes) > 1:
        anomalies.append((sid, len(verif_prefixes), len(testcase_prefixes), 1))

    precondition_templates = _Counter(
        g(r, "Preconditions").replace(config_name_to_id[g(r, "Configuration Name")], "{CFG}") for r in rs
    )
    if len(precondition_templates) != 1:
        anomalies.append((sid, "PRECONDITIONS", len(precondition_templates), 0))

    bms_rows = [r for r in rs if re.match(r"TC-BMS-\d{3}-CFG-\d\d$", str(g(r, "BMS Test Case ID")))]
    bms_testcase_prefix = None
    bms_precondition_template = None
    if bms_rows:
        rb = bms_rows[0]
        bms_testcase_prefix = g(rb, "BMS Test Case ID")[: -len("-CFG-" + config_code(rb))]
        bms_precondition_template = g(rb, "BMS Precondition").replace(
            config_name_to_id[g(rb, "Configuration Name")], "{CFG}"
        )

    spec_rows.append(
        [
            sid,
            precondition_templates.most_common(1)[0][0],
            bms_precondition_template,
        ]
        + [g(r0, c) for c in spec_cols]
    )

DDL.append(
    "-- One row per scenario of test-specification text (was: columns repeated on every verification row).\n"
    "-- Per-configuration rows are GENERATED by v_verification_rows.\n"
    "CREATE TABLE verification_specs (\n  scenario_id TEXT PRIMARY KEY REFERENCES scenarios(scenario_id),\n"
    "  precondition_template  TEXT,\n  bms_precondition_template TEXT,\n"
    + ",\n".join(col_ddl(n) for n in names)
    + "\n);\n"
    "-- Text used for scenarios with no BMS test (uniform across all non-BMS scenarios).\n"
    "CREATE TABLE verification_defaults (\n  id INTEGER PRIMARY KEY CHECK (id=1),\n"
    "  bms_test_case_id TEXT,\n  bms_precondition TEXT\n);"
)
LOAD["verification_specs"] = (["scenario_id", "precondition_template", "bms_precondition_template"] + names, spec_rows)

non_bms_rows = [r for r in VMR if not re.match(r"TC-BMS", str(g(r, "BMS Test Case ID")))]
LOAD["verification_defaults"] = (
    ["id", "bms_test_case_id", "bms_precondition"],
    [[1, g(non_bms_rows[0], "BMS Test Case ID"), g(non_bms_rows[0], "BMS Precondition")]],
)
verification_defaults_uniform = (
    len({g(r, "BMS Test Case ID") for r in non_bms_rows}) == 1
    and len({g(r, "BMS Precondition") for r in non_bms_rows}) == 1
)

for h in VMH:
    if not h:
        continue
    if h in VM_DUPLICATE_COLS:
        add_map("Verification Matrix", h, "duplicate (dropped)", "scenarios / scenario_testing", "exact copy of a Scenario Register column")
    elif h == "Scenario ID":
        add_map("Verification Matrix", h, "stored", "verification_specs.scenario_id")
    elif h in ("Scenario Title", "Configuration Name"):
        add_map("Verification Matrix", h, "derived (lookup)", "scenarios / configurations", "")
    elif h in ("Verification ID", "Test Case ID", "Preconditions", "BMS Test Case ID", "BMS Precondition"):
        add_map("Verification Matrix", h, "derived (template)", "view v_verification_rows", "prefix / template + config id")
    else:
        add_map("Verification Matrix", h, "stored (once per scenario)", "verification_specs." + slug(h), "was repeated on every config row")

# Verification IDs that do not follow the standard pattern. A faithful migration of the v13.0 workbook
# finds 500 of them (MG-SCN-501 to 528 and 539 to 558) and stores them here, one row per (scenario,
# configuration). The live master database had this table emptied in release v14.2 (those IDs were
# standardized), so a rebuild from the old workbook would bring the 500 back.
verification_overrides = []
for r in VMR:
    _sid = g(r, "Scenario ID")
    _cid = config_name_to_id[g(r, "Configuration Name")]
    _std_v = f"VER-MG-{_sid[7:]}-CFG-{_cid[4:]}"
    _std_t = f"TC-MG-{_sid[7:]}-CFG-{_cid[4:]}"
    if g(r, "Verification ID") != _std_v or g(r, "Test Case ID") != _std_t:
        verification_overrides.append([_sid, _cid, g(r, "Verification ID"), g(r, "Test Case ID")])
DDL.append(
    "-- Exact Verification ID / Test Case ID for rows whose IDs do not follow the standard pattern\n"
    "-- VER-MG-<n>-CFG-<nn> (the v13.0 workbook has 500 rows of the form VER-MG-SCN-<n>-CFG-<nn>; emptied in v14.2). v_verification_rows\n"
    "-- uses these where present and generates the standard ID everywhere else.\n"
    "CREATE TABLE verification_id_overrides (\n  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),\n"
    "  config_id   TEXT NOT NULL REFERENCES configurations(config_id),\n  verification_id TEXT NOT NULL,\n"
    "  test_case_id    TEXT NOT NULL,\n  PRIMARY KEY (scenario_id, config_id)\n);"
)
LOAD["verification_id_overrides"] = (["scenario_id", "config_id", "verification_id", "test_case_id"], verification_overrides)

DDL.append(
    "-- Test outcomes: the ONE thing a verification row can legitimately hold that is not derivable.\n"
    "-- Empty until your team starts recording results; this is what turns the register into a working\n"
    "-- test tracker rather than just a specification.\n"
    "CREATE TABLE verification_results (\n  scenario_id TEXT NOT NULL REFERENCES scenarios(scenario_id),\n"
    "  config_id   TEXT NOT NULL REFERENCES configurations(config_id),\n"
    "  result      TEXT CHECK (result IN ('Not run','Pass','Fail','Blocked')),\n"
    "  evidence    TEXT,\n  tested_by   TEXT,\n  tested_on   TEXT,\n  notes       TEXT,\n"
    "  PRIMARY KEY (scenario_id, config_id)\n);"
)

# ------------------------------------------------------------------ standards links
STDH, STDR = T("Standards Crosswalk")
sr_ids_all = [r[0] for r in SRR]


def expand_scope(text, valid_ids):
    t = str(text)
    out = set()
    if t.strip() == "All":
        return set(valid_ids)
    for a, b in re.findall(r"MG-SCN-(\d{3})\s*(?:through|to|[\u2013-])\s*MG-SCN-(\d{3})", t):
        out |= {f"MG-SCN-{i:03d}" for i in range(int(a), int(b) + 1)}
    stripped = re.sub(r"MG-SCN-\d{3}\s*(?:through|to|[\u2013-])\s*MG-SCN-\d{3}", "", t)
    out |= set(re.findall(r"MG-SCN-\d{3}", stripped))
    return {x for x in out if x in valid_ids}


standard_links = []
unresolved_scope = []
for r in STDR:
    crosswalk_id = r[STDH.index("Crosswalk ID")]
    scope_text = r[STDH.index("MMS Scenario ID")]
    scenarios_in_scope = expand_scope(scope_text, set(sr_ids_all))
    if not scenarios_in_scope:
        unresolved_scope.append((crosswalk_id, str(scope_text)[:60]))
    for sid in sorted(scenarios_in_scope):
        standard_links.append([crosswalk_id, sid])

DDL.append(
    "-- Explicit standard <-> scenario links (was: prose such as 'All' or 'MG-SCN-303 through MG-SCN-375').\n"
    "CREATE TABLE standard_scenario_links (\n  crosswalk_id TEXT NOT NULL REFERENCES standards_crosswalk(crosswalk_id),\n"
    "  scenario_id  TEXT NOT NULL REFERENCES scenarios(scenario_id),\n  PRIMARY KEY (crosswalk_id, scenario_id)\n);"
)
LOAD["standard_scenario_links"] = (["crosswalk_id", "scenario_id"], standard_links)
add_map(
    "Standards Crosswalk", "MMS Scenario ID", "stored (text) + linked",
    "standards_crosswalk.mms_scenario_id / standard_scenario_links",
    "some rows use prose scope instead of an explicit scenario list or range",
)

# ------------------------------------------------------------------ build notes
json.dump(
    {
        "verification_id_anomalies": anomalies,
        "unresolved_standard_scope": unresolved_scope,
        "bms_defaults_uniform": bms_defaults_uniform,
        "verification_defaults_uniform": verification_defaults_uniform,
        "verification_id_overrides": len(verification_overrides),
        "non_bms_scenario_count": len(nonbms),
        "bms_scenario_count": len(bms),
    },
    open(config.BUILD_NOTES_PATH, "w", encoding="utf-8"),
    indent=1,
)

if __name__ == "__main__":
    print("tables built:", len(LOAD))
    print("verification ID anomalies (scenario, n verif prefixes, n test-case prefixes, n precondition templates):")
    for a in anomalies:
        print("  ", a)
    print("unresolved standards crosswalk scope:", unresolved_scope)
    print("BMS defaults uniform across non-BMS scenarios:", bms_defaults_uniform)
    print("Verification defaults uniform across non-BMS scenarios:", verification_defaults_uniform)
