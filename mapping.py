"""
Shared by export_excel.py and the migration code (migration\build_db.py and migration\validate.py). Not run on its own (though doing so runs a
self-check that every Scenario Register column has been assigned a treatment).

Defines, for each source tab, which columns are:
  - stored        -> copied into a normalized table as-is
  - derived       -> recomputed by a view, not stored
  - moved         -> constant at a different grain than the source row (e.g. a
                     column in a 52,000-row matrix that is actually one fact per
                     scenario, not one fact per row) and stored at that grain instead
  - duplicate     -> an exact copy of another column, dropped
  - linked        -> turned into a proper link/junction table
This file only declares WHICH columns get which treatment; build_db.py does the
actual extraction, using this file plus the pickled tab data.
"""
import re
import pickle
import config

import json
import os

if os.path.exists(config.TABS_PICKLE):
    data = pickle.load(open(config.TABS_PICKLE, "rb"))
else:
    # No tabs.pkl (normal once the database is the master and run_all.py is no longer used).
    # export_excel.py only needs the Scenario Register header list, so a bundled copy is
    # enough. Scripts that need real workbook rows (build_db.py, validate.py) check for the
    # missing data themselves and stop with a clear message.
    data = {"Scenario Register": {"headers": json.load(open(config.SR_HEADERS_PATH)), "rows": []}}
    TABS_PKL_MISSING = True


def slug(h):
    return re.sub(r"[^0-9a-zA-Z]+", "_", str(h).split("\n")[0]).strip("_").lower()


def hdr(tab):
    return data[tab]["headers"]


def first(h):
    return str(h).split("\n")[0] if h else None


# ---------- Scenario Register: column -> target table ----------
SR_H = [first(h) for h in hdr("Scenario Register")]


def sr_find(prefix):
    m = [h for h in SR_H if h and h.startswith(prefix)]
    assert len(m) == 1, (prefix, m)
    return m[0]


SR_GROUPS = {
    "scenarios": [
        "Scenario ID", "Scenario Title", "Resource / System Area", "Scenario Category",
        "Scenario Description / Trigger", "Operating Mode", "Likelihood Score", "Potential Severity",
        "Primary Detection Inputs", "MMS Logic / Decision Area", "Typical MMS Response Objective",
        "Primary Controller Interface", "MMS Involvement Level", "Owner", "Logic Development Status",
        "BMS Applicable?",
    ],
    "scenario_logic": [
        "Lead Pattern ID", "Command Priority", "Detection Trigger", "Required MMS Inputs",
        "Validation Logic", "Initial MMS Action", "Dispatch / Control Action", "Protection / Safety Action",
        "Primary Controller Command", "Confirmation Feedback", "Alarm / Notification", "Fallback Action",
        "Recovery Criteria", "Data Logging Requirement", "Human Approval Required?", "Implementation Notes",
        sr_find("Key Timers"),
    ],
    "scenario_state_info": [
        "Terminal State", "Uses Safety / Protection Escalation?", "Primary Fallback Path",
        "S8 Re-Route Options", "S8 Behavior Note", "Configuration-Specific State Modifier",
        "Automatic Recovery Allowed", "Human Reset Required",
    ],
    "scenario_resources": [
        "Wind Required", "PV Required", "BESS Required", "Genset Required", "Optional Resources",
        "Applicability Basis", "Topology Commissioning Check", "Required Resources", "Controlled Resources",
    ],
    "scenario_substitution": [
        sr_find("Substitute Response if Resource Missin"), "Resource Not Installed Response",
        "Resource Installed but Unavailable Response", "Resource Installed but Locked Out Response",
        "Resource Installed but Failed Response",
    ],
    "scenario_hmi": [
        "HMI / Alarm Required?", "Alarm Priority", "Operator Action Required?", "Alarm ID",
        "Reset / Clear Condition", "Latching?", "Shelving Allowed?", "Historian Tags / Signals",
        "Related Primary Controller", "Status", "Notes",
    ],
    "scenario_testing": ["Test Case ID", "Commissioning Applicable?", "State Machine Test Case ID"],
}
_i0 = SR_H.index("Placement Applicability")
_i1 = SR_H.index("Placement-Specific Response Modifier")
SR_GROUPS["scenario_placement"] = [h for h in SR_H[_i0 : _i1 + 1] if h]
_b0 = SR_H.index("BMS Role")
_b1 = SR_H.index("BMS Alarm Notes")
SR_GROUPS["scenario_bms"] = [h for h in SR_H[_b0 : _b1 + 1] if h]

# Source column -> what regenerates it, for documentation in column_map.csv.
SR_DERIVED = {
    "Likelihood Tier": "view v_scenarios: tier = f(likelihood_score) using methodology thresholds",
    "Applicable Configurations": "view v_scenario_configs: configs having every Required resource installed (+BMS rule)",
    "Active State Path": "view v_scenario_state_path: ordered scenario_states",
    "State Path Length": "view v_scenario_state_path: count(scenario_states)",
    "Uses Fallback State?": "view v_scenario_state_path: S6 present",
    "HMI Message": "derived: scenario_id || ': ' || scenario_title",
}
SR_DUPLICATE = {"Trigger Condition": "exact duplicate of Detection Trigger"}
SR_LINKED = {"Logic Pattern IDs": "link table scenario_patterns (mixed comma/semicolon delimiters removed)"}


def sr_target(h):
    for t, cols in SR_GROUPS.items():
        if h in cols:
            return ("stored", t)
    if h in SR_DERIVED:
        return ("derived", None)
    if h in SR_DUPLICATE:
        return ("duplicate", None)
    if h in SR_LINKED:
        return ("linked", "scenario_patterns")
    return None


# ---------- other tabs: columns handled outside the generic SR_GROUPS pattern ----------
# Signal & Interface Register's own hand-maintained summary columns (replaced by a view).
SIR_DERIVED = ["Applicable Scenario IDs", "Applicable Configuration IDs", "Required Scenario Count"]

# State Machine Detail / State Transition Matrix columns that are pure copies of a
# master record (Scenario Register title, State Definitions name, or the Required flags).
SMD_DERIVED = ["Scenario Title", "State Name", "Wind Command?", "PV Command?", "BESS Command?", "Genset Command?"]
STM_DERIVED = ["Scenario Title", "From State", "To State"]

# Scenario Signal Matrix columns that are constant at the SCENARIO grain, not the (scenario,
# signal) pair grain the matrix is nominally at.
SSM_SCENARIO = ["Scenario Title", "Scenario Group", "Scenario Category", "Scenario Basis"]
# ... and columns constant at the SIGNAL grain.
SSM_SIGNAL = [
    "Signal Name", "Signal Role", "Required?", "Required Resource / Interface", "Source System",
    "Destination System", "Hardware / Software Type", "Interface Type", "Update Rate",
    "Failure Behavior", "HMI / Alarm Required?",
]
# "Applicable Configurations" is the one Scenario Signal Matrix column with no single
# grain: it is computed for DER-class signals, and a real scenario-level fact for
# site-wide-class signals. build_db.py handles the two cases separately.

VM_KEYLIKE = [
    "Verification ID", "Test Case ID", "Scenario ID", "Scenario Title", "Configuration Name",
    "Preconditions", "BMS Test Case ID", "BMS Precondition",
]

if __name__ == "__main__":
    unassigned = [h for h in SR_H if h and sr_target(h) is None]
    print("SR named columns:", len([h for h in SR_H if h]), "| unassigned:", unassigned)
    from collections import Counter

    print(Counter(sr_target(h)[0] + ":" + str(sr_target(h)[1]) for h in SR_H if h))
