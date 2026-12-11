"""
Add new scenarios (and, if needed, new signals) directly to the database.

You describe what is new in a CSV file (it opens in Excel); this script builds every
database row a scenario needs, the same way the 13 gearbox scenarios were built:

  * You name an existing scenario to use as the base ("clone_from"). Everything not
    listed in your CSV (the state machine, transitions, placement text, verification
    template, signal list, logic patterns, and so on) is copied from that base scenario
    and renumbered for the new one.
  * Everything computed (applicable configurations, state path, likelihood tier, the
    verification rows for every applicable configuration, the Dashboard counts) works
    itself out from the database views. Nothing is typed twice.
  * New signals can be created the same way, by cloning an existing signal.

SAFETY. By default this is a DRY RUN: it builds the new content in a throwaway copy of the
database, runs check_integrity on that copy, prints a full report, and changes nothing.
Only `--apply` changes your real database, and then only if the integrity check on the copy
came back clean. Before replacing the real file it saves a timestamped backup in
out/backups/, and it appends a line per new scenario to out/change_log.txt.

Usage:
    python add_scenarios.py                 dry run, reads inputs/new_scenarios.csv
                                            and inputs/new_signals.csv
    python add_scenarios.py --apply         same, then actually update the database
    python add_scenarios.py --scenarios my_scenarios.csv --signals my_signals.csv

Close DB Browser for SQLite before using --apply (Windows will not let this script replace
a database file that another program has open).

See UPDATING_GUIDE.md for the column-by-column explanation and worked examples.
"""
import argparse
import csv
import datetime
import os
import re
import shutil
import sqlite3
import sys

import config
import check_integrity

ONE_TO_ONE = [
    "scenario_logic", "scenario_state_info", "scenario_resources", "scenario_substitution",
    "scenario_hmi", "scenario_testing", "scenario_placement", "verification_specs",
]

# CSV column -> the (table, column) cells it fills in. Several cells can come from one CSV
# column because the same fact is stored in more than one place in the register
# (for example the detection inputs also appear in the verification test stimulus).
FIELD_MAP = {
    "trigger": [("scenarios", "scenario_description_trigger")],
    "likelihood_score": [("scenarios", "likelihood_score")],
    "severity": [("scenarios", "potential_severity")],
    "involvement_level": [("scenarios", "mms_involvement_level")],
    "decision_area": [("scenarios", "mms_logic_decision_area")],
    "response_objective": [("scenarios", "typical_mms_response_objective")],
    "detection_inputs": [
        ("scenarios", "primary_detection_inputs"), ("scenario_logic", "detection_trigger"),
        ("scenario_hmi", "historian_tags_signals"), ("verification_specs", "inputs_stimulus"),
    ],
    "initial_mms_action": [("scenario_logic", "initial_mms_action"), ("verification_specs", "expected_mms_response")],
    "dispatch_action": [("scenario_logic", "dispatch_control_action")],
    "protection_action": [("scenario_logic", "protection_safety_action")],
    "alarm_text": [("scenario_logic", "alarm_notification"), ("verification_specs", "expected_hmi_alarm")],
    "fallback_action": [("scenario_logic", "fallback_action")],
    "key_timers_text": [("scenario_logic", "@key_timers")],  # resolved to the real column name at run time
    "alarm_priority": [("scenario_hmi", "alarm_priority")],
}
REQUIRED = ["clone_from", "title", "trigger", "likelihood_score", "severity", "involvement_level"]
ALLOWED = set(REQUIRED) | set(FIELD_MAP) | {"extra_signals"}
SIGNAL_REQUIRED = ["clone_from", "signal_name"]


class ToolError(Exception):
    pass


def norm_header(h):
    return re.sub(r"\s+", "_", (h or "").strip().lower())


def read_csv(path):
    """Read a CSV saved from Excel. Handles both 'CSV UTF-8' and plain 'CSV' (Windows cp1252)."""
    for enc in ("utf-8-sig", "cp1252"):
        try:
            with open(path, newline="", encoding=enc) as f:
                rows = list(csv.reader(f))
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ToolError(f"Could not read {path}: unrecognized text encoding. Save it from Excel as CSV UTF-8.")
    if not rows:
        return []
    header = [norm_header(h) for h in rows[0]]
    out = []
    for n, r in enumerate(rows[1:], start=2):
        if not any((c or "").strip() for c in r):
            continue
        d = {header[i]: (r[i].strip() if i < len(r) else "") for i in range(len(header)) if header[i]}
        d["_line"] = n
        out.append(d)
    return out


def table_columns(con, table):
    return [r[1] for r in con.execute(f"PRAGMA table_info({table})")]


def key_timers_col(con):
    cols = [c for c in table_columns(con, "scenario_logic") if c.startswith("key_timers")]
    if len(cols) != 1:
        raise ToolError(f"Could not identify the Key Timers column in scenario_logic: {cols}")
    return cols[0]


def insert_row(con, table, row):
    cols = list(row)
    con.execute(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [row[c] for c in cols])


def next_number(con, table, col, prefix):
    n = con.execute(f"SELECT MAX(CAST(substr({col}, {len(prefix) + 1}) AS INTEGER)) FROM {table}").fetchone()[0]
    return (n or 0) + 1


# ---------------------------------------------------------------------------------------------
# Validation (collects every problem, so you can fix the whole CSV in one pass)
# ---------------------------------------------------------------------------------------------
def check_headers(rows, required, allowed, label, errors):
    if not rows:
        return
    present = {k for k in rows[0] if not k.startswith("_")}
    missing = [c for c in required if c not in present]
    unknown = sorted(present - allowed)
    if missing:
        errors.append(f"{label}: missing required column(s): {', '.join(missing)}")
    if unknown:
        errors.append(f"{label}: unrecognized column(s): {', '.join(unknown)}. Allowed: {', '.join(sorted(allowed))}")


def validate_signals(con, rows, errors):
    sig_cols = set(table_columns(con, "signals")) - {"signal_id"}
    check_headers(rows, SIGNAL_REQUIRED, sig_cols | {"clone_from"}, "new_signals.csv", errors)
    if errors:
        return
    classes = {r[0] for r in con.execute("SELECT resource_class FROM resource_classes")}
    existing = {r[0].lower() for r in con.execute("SELECT signal_name FROM signals")}
    seen = set()
    for r in rows:
        where = f"new_signals.csv line {r['_line']}"
        for c in SIGNAL_REQUIRED:
            if not r.get(c):
                errors.append(f"{where}: '{c}' is blank")
        if r.get("clone_from") and not con.execute("SELECT 1 FROM signals WHERE signal_id=?", (r["clone_from"],)).fetchone():
            errors.append(f"{where}: clone_from {r['clone_from']!r} is not an existing signal ID")
        name = r.get("signal_name", "").lower()
        if name in existing or name in seen:
            errors.append(f"{where}: a signal named {r['signal_name']!r} already exists")
        seen.add(name)
        if r.get("resource_class") and r["resource_class"] not in classes:
            errors.append(f"{where}: resource_class {r['resource_class']!r} is not one of: {', '.join(sorted(classes))}")


def validate_scenarios(con, rows, new_signal_names, errors):
    check_headers(rows, REQUIRED, ALLOWED, "new_scenarios.csv", errors)
    if errors:
        return
    existing_titles = {r[0].lower() for r in con.execute("SELECT scenario_title FROM scenarios")}
    severities = {r[0] for r in con.execute("SELECT DISTINCT potential_severity FROM scenarios")}
    sig_lookup = {r[0].lower(): r[1] for r in con.execute("SELECT signal_name, signal_id FROM signals")}
    sig_ids = {r[0] for r in con.execute("SELECT signal_id FROM signals")}
    seen_titles = set()
    for r in rows:
        where = f"new_scenarios.csv line {r['_line']}"
        for c in REQUIRED:
            if not r.get(c):
                errors.append(f"{where}: '{c}' is blank")
        tid = r.get("clone_from", "")
        if tid:
            try:
                check_template(con, tid)
            except ToolError as e:
                errors.append(f"{where}: {e}")
        t = r.get("title", "").lower()
        if t and (t in existing_titles or t in seen_titles):
            errors.append(f"{where}: a scenario titled {r['title']!r} already exists")
        seen_titles.add(t)
        try:
            ls = float(r.get("likelihood_score", ""))
            if not 0 <= ls <= 100:
                errors.append(f"{where}: likelihood_score must be between 0 and 100")
        except ValueError:
            errors.append(f"{where}: likelihood_score {r.get('likelihood_score')!r} is not a number")
        if r.get("involvement_level") not in ("1", "2", "3"):
            errors.append(f"{where}: involvement_level must be 1, 2 or 3 (got {r.get('involvement_level')!r})")
        if r.get("severity") and r["severity"] not in severities:
            errors.append(f"{where}: severity {r['severity']!r} is not used anywhere in the register. Existing values: {', '.join(sorted(severities))}")
        for item in [x.strip() for x in r.get("extra_signals", "").split(";") if x.strip()]:
            if item not in sig_ids and item.lower() not in sig_lookup and item.lower() not in new_signal_names:
                errors.append(f"{where}: extra_signals entry {item!r} matches no signal ID or signal name")
        kt = r.get("key_timers_text", "")
        for ts in re.findall(r"TS-\d{3}", kt):
            if not con.execute("SELECT 1 FROM timers_setpoints WHERE param_id=?", (ts,)).fetchone():
                errors.append(f"{where}: key_timers_text mentions {ts}, which is not in Timers & Setpoints")


def check_template(con, tid):
    """A base scenario must use the standard ID scheme, because new IDs are generated by
    renumbering the base scenario's IDs. A few groups use different schemes."""
    s = con.execute("SELECT * FROM scenarios WHERE scenario_id=?", (tid,)).fetchone()
    if not s:
        raise ToolError(f"clone_from {tid!r} is not an existing scenario ID")
    cols = table_columns(con, "scenarios")
    if dict(zip(cols, s))["bms_applicable"] != "No":
        raise ToolError(f"{tid} is a BMS scenario, which has extra tables and a different state machine. "
                        "Pick a non-BMS scenario as the base.")
    num = tid.split("-")[-1]
    t = con.execute("SELECT test_case_id, state_machine_test_case_id FROM scenario_testing WHERE scenario_id=?", (tid,)).fetchone()
    a = con.execute("SELECT alarm_id FROM scenario_hmi WHERE scenario_id=?", (tid,)).fetchone()
    if not t or not a or (t[0], t[1], a[0]) != (f"TC-MG-{num}", f"SM-MG-{num}", f"ALM-MG-{num}"):
        raise ToolError(f"{tid} does not use the standard TC-MG / SM-MG / ALM-MG ID scheme (MG-SCN-501 to 528 and the "
                        "BMS group do not). Pick a different base scenario, for example MG-SCN-166.")
    for (sid,) in con.execute("SELECT state_test_step_id FROM scenario_states WHERE scenario_id=?", (tid,)):
        if not re.fullmatch(rf"(STEP|SM)-MG-{num}-S\d+", sid or ""):
            raise ToolError(f"{tid} has a state test step ID ({sid!r}) outside the standard scheme. Pick a different base scenario.")
    for (sid,) in con.execute("SELECT state_machine_test_case_id FROM transitions WHERE scenario_id=?", (tid,)):
        if not re.fullmatch(rf"TR-MG-{num}-S\d+-S\d+", sid or ""):
            raise ToolError(f"{tid} has a transition test ID ({sid!r}) outside the standard scheme. Pick a different base scenario.")


# ---------------------------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------------------------
def build(db_path, sig_rows, scen_rows):
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    con.row_factory = sqlite3.Row
    kt_col = key_timers_col(con)
    report = {"signals": [], "scenarios": []}

    # ---- signals first, so scenarios can refer to them by name
    for r in sig_rows:
        base = dict(con.execute("SELECT * FROM signals WHERE signal_id=?", (r["clone_from"],)).fetchone())
        n = next_number(con, "signals", "signal_id", "SIG-")
        base.update({k: v for k, v in r.items() if k in base and k not in ("signal_id", "clone_from") and v != ""})
        base["signal_id"] = f"SIG-{n:03d}"
        base["status"] = "Active"
        insert_row(con, "signals", base)
        report["signals"].append((base["signal_id"], base["signal_name"], base["resource_class"], r["clone_from"]))

    name_to_id = {}
    for sid, name in con.execute("SELECT signal_id, signal_name FROM signals"):
        name_to_id.setdefault(name.lower(), sid)

    # ---- scenarios
    for r in scen_rows:
        tid = r["clone_from"]
        old_num = tid.split("-")[-1]
        n = next_number(con, "scenarios", "scenario_id", "MG-SCN-")
        new_num = f"{n:03d}"
        sid = f"MG-SCN-{new_num}"

        over = {}  # (table, column) -> value
        for csv_col, targets in FIELD_MAP.items():
            if r.get(csv_col, "") != "":
                val = float(r[csv_col]) if csv_col == "likelihood_score" else (int(r[csv_col]) if csv_col == "involvement_level" else r[csv_col])
                for table, col in targets:
                    over[(table, kt_col if col == "@key_timers" else col)] = val
        over[("scenarios", "scenario_title")] = r["title"]

        tmpl_scn = dict(con.execute("SELECT * FROM scenarios WHERE scenario_id=?", (tid,)).fetchone())
        tmpl_title = tmpl_scn["scenario_title"]

        # scenarios
        row = dict(tmpl_scn)
        row["scenario_id"] = sid
        row["transition_rank"] = str(n)
        for (t, c), v in over.items():
            if t == "scenarios":
                row[c] = v
        if "detection_inputs" in r and r["detection_inputs"] and tmpl_scn["signal_basis"]:
            tmpl_det = tmpl_scn["primary_detection_inputs"] or ""
            if tmpl_scn["signal_basis"].startswith(tmpl_det):
                row["signal_basis"] = r["detection_inputs"] + tmpl_scn["signal_basis"][len(tmpl_det):]
        insert_row(con, "scenarios", row)

        # one-to-one tables
        for table in ONE_TO_ONE:
            row = dict(con.execute(f"SELECT * FROM {table} WHERE scenario_id=?", (tid,)).fetchone())
            row["scenario_id"] = sid
            for (t, c), v in over.items():
                if t == table:
                    row[c] = v
            if table == "scenario_hmi":
                row["alarm_id"] = f"ALM-MG-{new_num}"
            if table == "scenario_testing":
                row["test_case_id"] = f"TC-MG-{new_num}"
                row["state_machine_test_case_id"] = f"SM-MG-{new_num}"
            insert_row(con, table, row)

        # state machine
        for st in con.execute("SELECT * FROM scenario_states WHERE scenario_id=? ORDER BY path_position", (tid,)).fetchall():
            row = dict(st)
            row["scenario_id"] = sid
            row["state_test_step_id"] = row["state_test_step_id"].replace(f"-MG-{old_num}-", f"-MG-{new_num}-")
            for c in ("entry_action_mms_evaluation", "mms_action_output"):
                if row.get(c) and tmpl_title in row[c]:
                    row[c] = row[c].replace(tmpl_title, r["title"])
            insert_row(con, "scenario_states", row)
        for tr in con.execute("SELECT * FROM transitions WHERE scenario_id=? ORDER BY rowid", (tid,)).fetchall():
            row = dict(tr)
            row["scenario_id"] = sid
            row["state_machine_test_case_id"] = row["state_machine_test_case_id"].replace(f"-MG-{old_num}-", f"-MG-{new_num}-")
            insert_row(con, "transitions", row)

        # signals: base scenario's list plus any extras
        sigs = [x[0] for x in con.execute("SELECT signal_id FROM scenario_signals WHERE scenario_id=? ORDER BY rowid", (tid,))]
        added = []
        for item in [x.strip() for x in r.get("extra_signals", "").split(";") if x.strip()]:
            sg = item if con.execute("SELECT 1 FROM signals WHERE signal_id=?", (item,)).fetchone() else name_to_id[item.lower()]
            if sg not in sigs:
                sigs.append(sg)
                added.append(sg)
        for sg in sigs:
            con.execute("INSERT INTO scenario_signals (scenario_id, signal_id) VALUES (?,?)", (sid, sg))

        # patterns, site-wide configuration list
        for p in con.execute("SELECT * FROM scenario_patterns WHERE scenario_id=?", (tid,)).fetchall():
            row = dict(p)
            row["scenario_id"] = sid
            insert_row(con, "scenario_patterns", row)
        for c in con.execute("SELECT config_id FROM scenario_sitewide_configs WHERE scenario_id=?", (tid,)).fetchall():
            con.execute("INSERT INTO scenario_sitewide_configs (scenario_id, config_id) VALUES (?,?)", (sid, c[0]))

        # Standards Crosswalk rows whose scope is "All" apply to every scenario, so link this one too
        for (cw,) in con.execute("SELECT crosswalk_id FROM standards_crosswalk WHERE trim(mms_scenario_id) = 'All'").fetchall():
            con.execute("INSERT INTO standard_scenario_links (crosswalk_id, scenario_id) VALUES (?,?)", (cw, sid))

        # timers referenced in the (possibly new) Key Timers text
        kt_text = con.execute(f"SELECT {kt_col} FROM scenario_logic WHERE scenario_id=?", (sid,)).fetchone()[0] or ""
        seen = []
        for ts in re.findall(r"TS-\d{3}", kt_text):
            if ts not in seen:
                seen.append(ts)
        for pos, ts in enumerate(seen, 1):
            con.execute("INSERT INTO scenario_timers (scenario_id, param_id, position) VALUES (?,?,?)", (sid, ts, pos))

        # Primary Fallback Path mirrors this scenario's own S6 text (same rule as the v13.0 fix)
        s6 = con.execute("SELECT mms_action_output FROM scenario_states WHERE scenario_id=? AND state_id='S6'", (sid,)).fetchone()
        has_s7 = con.execute("SELECT 1 FROM scenario_states WHERE scenario_id=? AND state_id='S7'", (sid,)).fetchone()
        if s6:
            fp = s6[0]
        elif has_s7:
            fp = "Fault routes directly to S7 emergency/safe-state lockout; S6 is not traversed."
        else:
            fp = "No fallback/degraded-mode state applies to this scenario; resolution proceeds within the normal state path (S0 to S5, S8, S9)."
        con.execute("UPDATE scenario_state_info SET primary_fallback_path=? WHERE scenario_id=?", (fp, sid))

        report["scenarios"].append({"id": sid, "title": r["title"], "base": tid, "base_title": tmpl_title,
                                    "over": over, "added_signals": added, "kt_col": kt_col})
    con.commit()
    con.close()
    return report


def describe(db_path, report):
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    print("\nWHAT WOULD BE ADDED" if report.get("dry") else "\nWHAT WAS ADDED")
    for sid, name, rc, base in report["signals"]:
        print(f"  signal {sid}  {name}  [{rc}]  (cloned from {base})")
    for s in report["scenarios"]:
        sid = s["id"]
        q = lambda sql: con.execute(sql, (sid,)).fetchone()[0]
        print(f"\n  {sid}  {s['title']}")
        print(f"      base scenario: {s['base']} ({s['base_title']})")
        print(f"      applicable configurations: {q('SELECT COUNT(*) FROM v_scenario_configs WHERE scenario_id=?')}"
              f" | states: {q('SELECT COUNT(*) FROM scenario_states WHERE scenario_id=?')}"
              f" | signals: {q('SELECT COUNT(*) FROM scenario_signals WHERE scenario_id=?')}"
              f" (+{len(s['added_signals'])} beyond the base)"
              f" | verification rows: {q('SELECT COUNT(*) FROM v_verification_rows WHERE scenario_id=?')}")
        # Review list: which narrative fields were typed by you and which were inherited
        fields = [("scenarios", "mms_logic_decision_area"), ("scenarios", "typical_mms_response_objective"),
                  ("scenario_logic", "initial_mms_action"), ("scenario_logic", "dispatch_control_action"),
                  ("scenario_logic", "protection_safety_action"), ("scenario_logic", "alarm_notification"),
                  ("scenario_logic", "fallback_action"), ("scenario_logic", s["kt_col"])]
        inherited_hits = []
        for t, c in fields:
            val = con.execute(f"SELECT {c} FROM {t} WHERE scenario_id=?", (sid,)).fetchone()[0] or ""
            src = "new" if (t, c) in s["over"] else f"inherited from {s['base']}"
            if src != "new" and s["base_title"].lower() in val.lower():
                inherited_hits.append(c)
            print(f"      {c:34s} [{src}] {val[:70]}{'...' if len(val) > 70 else ''}")
        if inherited_hits:
            print(f"      WARNING: inherited text mentions the base scenario's title ({s['base_title']!r}) in: "
                  f"{', '.join(inherited_hits)}. Supply new text for those columns.")
    con.close()


def main():
    ap = argparse.ArgumentParser(description="Add scenarios and signals to the database from CSV files.")
    ap.add_argument("--scenarios", default=os.path.join(config.INPUTS_DIR, "new_scenarios.csv"))
    ap.add_argument("--signals", default=os.path.join(config.INPUTS_DIR, "new_signals.csv"))
    ap.add_argument("--apply", action="store_true", help="actually update the database (default is a dry run)")
    args = ap.parse_args()

    live = config.DB_PATH
    if not os.path.exists(live):
        sys.exit(f"Database not found: {live}\nPut the current database at that path first (see README.md).")
    sig_rows = read_csv(args.signals) if os.path.exists(args.signals) else []
    scen_rows = read_csv(args.scenarios) if os.path.exists(args.scenarios) else []
    if not sig_rows and not scen_rows:
        print(f"Nothing to do: no data rows in {args.scenarios} or {args.signals}.")
        return

    con = sqlite3.connect(live)
    errors = []
    validate_signals(con, sig_rows, errors)
    new_names = {r.get("signal_name", "").lower() for r in sig_rows}
    validate_scenarios(con, scen_rows, new_names, errors)
    con.close()
    if errors:
        print("Nothing was changed. Fix these problems in your CSV files and run again:\n")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    work = live + ".work"
    shutil.copy(live, work)
    try:
        try:
            report = build(work, sig_rows, scen_rows)
        except (sqlite3.Error, ToolError, KeyError) as e:
            print(f"Nothing was changed. Building the new content failed: {type(e).__name__}: {e}")
            sys.exit(1)
        problems = check_integrity.run_checks(work, verbose=False)
        report["dry"] = not args.apply
        describe(work, report)
        print()
        if problems:
            print("Integrity check on the new content FOUND PROBLEMS, so nothing was applied:")
            for p in problems:
                print(f"  - {p}")
            sys.exit(1)
        print("Integrity check on the new content: clean.")
        if not args.apply:
            print("\nDRY RUN ONLY. Nothing in your database was changed.")
            print("Review the report above, then run again with --apply to update the database.")
            return
        os.makedirs(config.BACKUP_DIR, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = os.path.join(config.BACKUP_DIR, f"mms_register_{stamp}_before_add.db")
        shutil.copy(live, backup)
        try:
            os.replace(work, live)
        except PermissionError:
            sys.exit("Could not replace the database: another program has it open. Close DB Browser for SQLite and run again. "
                     "Nothing was changed.")
        with open(config.CHANGE_LOG_PATH, "a", encoding="utf-8") as log:
            for sid, name, rc, base in report["signals"]:
                log.write(f"{stamp}\tADDED SIGNAL\t{sid}\t{name}\n")
            for s in report["scenarios"]:
                log.write(f"{stamp}\tADDED SCENARIO\t{s['id']}\t{s['title']}\t(base {s['base']})\n")
        print(f"\nApplied. Backup of the previous database: {backup}")
        print(f"Logged to {config.CHANGE_LOG_PATH}")
        print("Next: python check_integrity.py, then python export_excel.py for an updated workbook.")
    finally:
        if os.path.exists(work):
            os.remove(work)


if __name__ == "__main__":
    main()
