"""
Step 5 (optional, run after the database pipeline). Reads mms_register.db plus
the pre-captured visual design in templates/style_template.pkl and writes a
fresh .xlsx that reproduces the source workbook: same tabs in the same order,
same column layout, same visual design (including the Dashboard chart and the
Scenario Register comment), but with every value that should be computed
(likelihood tier, applicable configurations, the full Verification Matrix, and
so on) regenerated fresh from the database rather than carried over as old text.

Needs only mms_register.db (run run_all.py first) and the bundled template --
NOT the original .xlsx, and NOT a run of capture_template.py. Only re-run
capture_template.py if the workbook's visual design itself changes; see that
script's docstring.

Run with: python export_excel.py
"""
import sqlite3
import pickle
import re
from collections import defaultdict, OrderedDict

import openpyxl
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.dimensions import ColumnDimension
from openpyxl.comments import Comment
import copy
from openpyxl.utils import range_boundaries
from openpyxl.worksheet.cell_range import MultiCellRange

import config
from mapping import slug, SR_GROUPS, sr_target, SR_H  # reuse the same column->table logic build_db.py used

con = sqlite3.connect(config.DB_PATH)
con.row_factory = sqlite3.Row
try:
    template = pickle.load(open(config.STYLE_TEMPLATE_PATH, "rb"))
except Exception as e:  # missing file, or a pickle written by a different openpyxl version
    raise SystemExit(f"Could not read the workbook design template {config.STYLE_TEMPLATE_PATH}: {e}\n"
                     "Set WORKBOOK_PATH in config.py to the original v13.0 workbook and run  python .\\capture_template.py")
if template.get("version") != 2:
    raise SystemExit("The workbook design template is an older format. Set WORKBOOK_PATH in config.py to the original "
                     "v13.0 workbook and run  python .\\capture_template.py  to create a current one.")


def q(sql):
    return con.execute(sql).fetchall()


def uniq_slugs(headers):
    seen = {}
    out = []
    for h in headers:
        s = slug(h)
        n = seen.get(s, 0)
        seen[s] = n + 1
        out.append(s if n == 0 else f"{s}_{n + 1}")
    return out


# =====================================================================================
# Per-tab row reconstruction. Each function returns (headers_in_order, list_of_row_tuples).
# Headers come from the style template (the authoritative original column order); row
# data is assembled from the database, re-deriving anything the schema treats as computed.
# =====================================================================================


def headers_for(tab):
    return [(c["header"], c["full_header"]) for c in template["data_tabs"][tab]["columns"]]


def coerce_numeric(value):
    """SQLite's TEXT affinity (used uniformly across this schema) returns every value as
    a Python str, even the handful of columns that were genuinely numeric in the source
    workbook (Likelihood Score, Priority Rank, and so on). Excel displays "8" and 8
    identically, but they are different types to openpyxl and to any formula or sort
    a user applies afterward, so a handful of known-numeric columns are coerced back on
    the way out. Only called for those specific columns (see NUMERIC_COLUMNS below) --
    never applied blindly, since plenty of genuinely-text values (IDs, mixed value/unit
    strings like "1.20 pu / 0.16") would be corrupted by an unconditional int()/float()."""
    if value is None or isinstance(value, (int, float)):
        return value  # already a real number (e.g. the REAL-affinity likelihood_score column) -- do not touch it
    try:
        return int(value)
    except (TypeError, ValueError):
        pass
    try:
        return float(value)
    except (TypeError, ValueError):
        return value


# tab -> set of headers that should be coerced back to a number on write.
NUMERIC_COLUMNS = {
    "Scenario Register": {"Likelihood Score", "MMS Involvement Level", "State Path Length"},
    "Signal & Interface Register": {"Required Scenario Count"},
    "Arbitration Rules": {"Priority Rank"},
    "Timers & Setpoints": {"Default Value"},  # mixed column: most rows are numeric, some are "1.20 pu / 0.16" style text -- coerce_numeric() leaves the latter alone
    # NOTE: State Transition Matrix "Rank" is NOT included here on purpose. It is
    # inconsistently typed in the SOURCE workbook itself (4,341 rows stored as text,
    # 441 as real numbers -- not a pattern, just inconsistent hand entry over the
    # years), and the schema's uniform TEXT storage cannot recover which cells were
    # originally which. Coercing every row to a number would create 4,341 new
    # mismatches against the source; leaving every row as text creates only 441.
    # Left as text, matching the majority of the original.
}


def simple_tab(tab, table):
    """For the eight reference tabs that map 1:1 onto one database table with no
    derived columns: Configuration Master, Logic Pattern Library, State Definitions,
    Timers & Setpoints, Arbitration Rules, Recovery Criteria, Assumptions & Open
    Items, Standards Crosswalk."""
    headers = headers_for(tab)
    cols = [slug(h) for h, _ in headers]
    numeric = NUMERIC_COLUMNS.get(tab, set())
    rows = q(f"SELECT {','.join(cols)} FROM {table} ORDER BY rowid")
    out = []
    for r in rows:
        out.append(tuple(coerce_numeric(v) if h in numeric else v for h, v in zip([h for h, _ in headers], r)))
    return headers, out


def export_configuration_master():
    return simple_tab("Configuration Master", "configurations")


def export_logic_pattern_library():
    return simple_tab("Logic Pattern Library", "logic_patterns")


def export_state_definitions():
    return simple_tab("State Definitions", "states")


def export_timers_setpoints():
    return simple_tab("Timers & Setpoints", "timers_setpoints")


def export_arbitration_rules():
    return simple_tab("Arbitration Rules", "arbitration_rules")


def export_recovery_criteria():
    return simple_tab("Recovery Criteria", "recovery_criteria")


def export_assumptions_open_items():
    return simple_tab("Assumptions & Open Items", "assumptions_open_items")


def export_standards_crosswalk():
    return simple_tab("Standards Crosswalk", "standards_crosswalk")


def export_scenario_register():
    headers = headers_for("Scenario Register")
    scenario_ids = [r[0] for r in q("SELECT scenario_id FROM scenarios ORDER BY rowid")]

    # One dict per source table/view, keyed by scenario_id, built once and reused for
    # every column that lives there -- avoids re-querying per column.
    def by_scenario(sql):
        return {r["scenario_id"]: r for r in q(sql)}

    sources = {
        "scenarios": by_scenario("SELECT * FROM scenarios"),
        "scenario_logic": by_scenario("SELECT * FROM scenario_logic"),
        "scenario_state_info": by_scenario("SELECT * FROM scenario_state_info"),
        "scenario_resources": by_scenario("SELECT * FROM scenario_resources"),
        "scenario_substitution": by_scenario("SELECT * FROM scenario_substitution"),
        "scenario_hmi": by_scenario("SELECT * FROM scenario_hmi"),
        "scenario_testing": by_scenario("SELECT * FROM scenario_testing"),
        "scenario_placement": by_scenario("SELECT * FROM scenario_placement"),
        "v_scenarios": by_scenario("SELECT * FROM v_scenarios"),
        "v_scenario_state_path": by_scenario("SELECT * FROM v_scenario_state_path"),
    }
    bms_rows = by_scenario("SELECT * FROM scenario_bms")
    bms_default = q("SELECT * FROM bms_defaults")[0]

    def bms_value(sid, col):
        r = bms_rows.get(sid)
        return r[col] if r is not None else bms_default[col]

    logic_pattern_ids = defaultdict(list)
    for r in q("SELECT scenario_id, pattern_id FROM scenario_patterns ORDER BY scenario_id, position"):
        logic_pattern_ids[r["scenario_id"]].append(r["pattern_id"])

    applicable_configs = defaultdict(list)
    for r in q("SELECT scenario_id, config_id FROM v_scenario_configs ORDER BY scenario_id, config_id"):
        applicable_configs[r["scenario_id"]].append(r["config_id"])

    numeric = NUMERIC_COLUMNS["Scenario Register"]
    rows = []
    for sid in scenario_ids:
        row = []
        for header, _ in headers:
            treatment, target_table = sr_target(header)
            if header == "Logic Pattern IDs":
                value = "; ".join(logic_pattern_ids[sid])
            elif header == "Applicable Configurations":
                value = ", ".join(applicable_configs[sid])
            elif header == "Likelihood Tier":
                value = sources["v_scenarios"][sid]["likelihood_tier"]
            elif header == "Active State Path":
                value = sources["v_scenario_state_path"][sid]["active_state_path"]
            elif header == "State Path Length":
                value = sources["v_scenario_state_path"][sid]["state_path_length"]
            elif header == "Uses Fallback State?":
                value = sources["v_scenario_state_path"][sid]["uses_fallback_state"]
            elif header == "HMI Message":
                value = f"{sid}: {sources['scenarios'][sid]['scenario_title']}"
            elif header == "Trigger Condition":
                value = sources["scenario_logic"][sid]["detection_trigger"]
            elif target_table == "scenario_bms":
                value = bms_value(sid, slug(header))
            elif treatment == "stored" and target_table in sources:
                value = sources[target_table][sid][slug(header)]
            else:
                raise ValueError(f"Scenario Register column not handled: {header!r} ({treatment}, {target_table})")
            row.append(coerce_numeric(value) if header in numeric else value)
        rows.append(tuple(row))
    return headers, rows


def export_scenario_signal_matrix():
    headers = headers_for("Scenario Signal Matrix")
    scenarios = {r["scenario_id"]: r for r in q("SELECT * FROM scenarios")}
    signals = {r["signal_id"]: r for r in q("SELECT * FROM signals")}
    pair_configs = defaultdict(list)
    for r in q("SELECT scenario_id, signal_id, config_id FROM v_signal_configs ORDER BY scenario_id, signal_id, config_id"):
        pair_configs[(r["scenario_id"], r["signal_id"])].append(r["config_id"])

    col_source = {
        "Scenario Title": ("scn", "scenario_title"), "Scenario Group": ("scn", "resource_system_area"),
        "Scenario Category": ("scn", "scenario_category"), "Scenario Basis": ("scn", "signal_basis"),
        "Signal Name": ("sig", "signal_name"), "Signal Role": ("sig", "signal_role"),
        "Required?": ("sig", "required_condition"), "Required Resource / Interface": ("sig", "resource_class"),
        "Source System": ("sig", "source_system"), "Destination System": ("sig", "destination_system"),
        "Hardware / Software Type": ("sig", "hardware_software_type"), "Interface Type": ("sig", "interface_type"),
        "Update Rate": ("sig", "operational_update_rate"), "Failure Behavior": ("sig", "failure_behavior"),
        "HMI / Alarm Required?": ("sig", "hmi_alarm_required"),
    }
    rows = []
    for r in q("SELECT scenario_id, signal_id FROM scenario_signals ORDER BY rowid"):
        sid, sgid = r["scenario_id"], r["signal_id"]
        row = []
        for header, _ in headers:
            if header == "Scenario ID":
                row.append(sid)
            elif header == "Signal ID":
                row.append(sgid)
            elif header == "Applicable Configurations":
                row.append(", ".join(pair_configs[(sid, sgid)]))
            else:
                src, col = col_source[header]
                row.append((scenarios[sid] if src == "scn" else signals[sgid])[col])
        rows.append(tuple(row))
    return headers, rows


def export_signal_interface_register():
    headers = headers_for("Signal & Interface Register")
    summary = {r["signal_id"]: r for r in q("SELECT * FROM v_signal_summary")}
    # "Applicable Configuration IDs" has no dedicated view (it was already a stale,
    # hand-maintained summary in the source workbook, same as the other two columns
    # here) -- computed fresh the same way, straight from v_signal_configs.
    config_ids_by_signal = defaultdict(list)
    for r in q("SELECT DISTINCT signal_id, config_id FROM v_signal_configs ORDER BY signal_id, config_id"):
        config_ids_by_signal[r["signal_id"]].append(r["config_id"])
    signals = {r["signal_id"]: r for r in q("SELECT * FROM signals ORDER BY rowid")}
    rows = []
    for sid, sig in signals.items():
        row = []
        for header, _ in headers:
            if header == "Applicable Scenario IDs":
                row.append(summary[sid]["applicable_scenario_ids"] or "")
            elif header == "Required Scenario Count":
                row.append(summary[sid]["required_scenario_count"])  # already a real int from COUNT()
            elif header == "Applicable Configuration IDs":
                row.append(", ".join(config_ids_by_signal[sid]))
            else:
                row.append(sig[slug(header)])
        rows.append(tuple(row))
    return headers, rows


def export_state_machine_detail():
    headers = headers_for("State Machine Detail")
    scenarios = {r["scenario_id"]: r for r in q("SELECT * FROM scenarios")}
    states = {r["state_id"]: r for r in q("SELECT * FROM states")}
    resources = {r["scenario_id"]: r for r in q("SELECT * FROM scenario_resources")}
    DER_FLAG = {
        "Wind Command?": "wind_required", "PV Command?": "pv_required",
        "BESS Command?": "bess_required", "Genset Command?": "genset_required",
    }
    # rowid preserves the real original row order. Do NOT sort by scenario_id: it is
    # zero-padded and usually sorts the same as the original order, but not always --
    # some scenarios' rows are not positioned where a strict numeric sequence would
    # put them (a side effect of the workbook's edit history), and re-sorting
    # alphabetically silently scrambles those scenarios' rows relative to everything
    # around them.
    rows = []
    for r in q("SELECT * FROM scenario_states ORDER BY rowid"):
        sid, stid = r["scenario_id"], r["state_id"]
        row = []
        for header, _ in headers:
            if header == "Scenario Title":
                row.append(scenarios[sid]["scenario_title"])
            elif header == "State Name":
                row.append(states[stid]["state_name"])
            elif header in DER_FLAG:
                row.append(resources[sid][DER_FLAG[header]])
            elif header in ("Scenario ID", "State ID"):
                row.append(r[slug(header)])
            else:
                row.append(r[slug(header)])
        rows.append(tuple(row))
    return headers, rows


def export_state_transition_matrix():
    headers = headers_for("State Transition Matrix")
    numeric = NUMERIC_COLUMNS.get("State Transition Matrix", set())
    scenarios = {r["scenario_id"]: r for r in q("SELECT * FROM scenarios")}
    states = {r["state_id"]: r for r in q("SELECT * FROM states")}
    rows = []
    for r in q("SELECT * FROM transitions ORDER BY rowid"):
        sid = r["scenario_id"]
        row = []
        for header, _ in headers:
            if header == "Scenario Title":
                value = scenarios[sid]["scenario_title"]
            elif header == "From State":
                value = states[r["from_state_id"]]["state_name"]
            elif header == "To State":
                value = states[r["to_state_id"]]["state_name"]
            elif header == "Rank":
                value = scenarios[sid]["transition_rank"]
            else:
                value = r[slug(header)]
            row.append(coerce_numeric(value) if header in numeric else value)
        rows.append(tuple(row))
    return headers, rows


def export_verification_matrix():
    headers = headers_for("Verification Matrix")
    # Order by verification_specs' own rowid, NOT scenarios' rowid: each original tab
    # can have its own scenario ordering quirks (Verification Matrix's are not the same
    # as State Machine Detail's -- in VM, MG-SCN-045 sits right next to 464 and 594,
    # reflecting the "wrong-template cluster" those scenarios were literally copy-pasted
    # from during the register's history; Scenario Register's own order is strictly
    # numeric throughout and does not show this at all). Configurations order by their
    # own rowid too (CFG-01..CFG-30, which happens to also be ascending CFG id order).
    cur = con.execute(
        "SELECT v.*, t.commissioning_applicable AS _comm, s.owner AS _owner, s.bms_applicable AS _bms "
        "FROM v_verification_rows v "
        "JOIN scenario_testing t ON t.scenario_id = v.scenario_id "
        "JOIN scenarios s ON s.scenario_id = v.scenario_id "
        "JOIN verification_specs vs2 ON vs2.scenario_id = v.scenario_id "
        "JOIN configurations c ON c.config_name = v.config_name "
        "ORDER BY vs2.rowid, c.rowid"
    )
    colnames = [d[0] for d in cur.description]
    db_rows = [dict(zip(colnames, row)) for row in cur.fetchall()]
    ALIAS = {
        "Verification ID": "verification_id", "Test Case ID": "test_case_id", "Scenario Title": "scenario_title",
        "Preconditions": "preconditions", "Commissioning Applicable?": "_comm", "Owner": "_owner",
        "BMS Test Required?": "_bms", "BMS Test Case ID": "bms_test_case_id", "BMS Precondition": "bms_precondition",
        "Scenario ID": "scenario_id", "Configuration Name": "config_name",
    }
    rows = []
    for d in db_rows:
        row = []
        for header, _ in headers:
            col = ALIAS.get(header, slug(header))
            row.append(d[col])
        rows.append(tuple(row))
    return headers, rows


EXPORTERS = {
    "Scenario Register": export_scenario_register,
    "Configuration Master": export_configuration_master,
    "Logic Pattern Library": export_logic_pattern_library,
    "State Machine Detail": export_state_machine_detail,
    "State Transition Matrix": export_state_transition_matrix,
    "State Definitions": export_state_definitions,
    "Scenario Signal Matrix": export_scenario_signal_matrix,
    "Signal & Interface Register": export_signal_interface_register,
    "Verification Matrix": export_verification_matrix,
    "Timers & Setpoints": export_timers_setpoints,
    "Arbitration Rules": export_arbitration_rules,
    "Recovery Criteria": export_recovery_criteria,
    "Assumptions & Open Items": export_assumptions_open_items,
    "Standards Crosswalk": export_standards_crosswalk,
}

# =====================================================================================
# Writing: apply the captured style template to the reconstructed data, and copy the
# static tabs through verbatim.
# =====================================================================================


def style_cell(cell, b):
    """Apply a captured style (exact copies of the original's style objects) to a cell."""
    cell.font = copy.copy(b["font"])
    cell.fill = copy.copy(b["fill"])
    cell.border = copy.copy(b["border"])
    cell.alignment = copy.copy(b["alignment"])
    cell.protection = copy.copy(b["protection"])
    cell.number_format = b["number_format"]


def apply_column_dimensions(ws, dims):
    """Recreate the original's column definitions exactly: widths, grouped ranges, outline
    levels (the collapsible column groups), and hidden state."""
    for d in dims:
        kwargs = dict(min=d["min"], max=d["max"], hidden=d["hidden"], outlineLevel=d["outlineLevel"],
                      collapsed=d["collapsed"], bestFit=d["bestFit"])
        if d["width"] is not None:
            kwargs["width"] = d["width"]
        letter = get_column_letter(d["min"])
        ws.column_dimensions[letter] = ColumnDimension(ws, index=letter, **kwargs)


def extend_ranges(ref, header_row, last_row):
    """The original's dropdown, color-rule and filter ranges stop short of its own last rows
    (for example Severity dropdown to row 501 and color rules to row 594 on a sheet that runs to
    row 599). Stretch any range that runs down the data so it covers every row."""
    parts = []
    for part in str(ref).split():
        c1, r1, c2, r2 = range_boundaries(part)
        if last_row and r2 is not None and r2 > header_row + 1:
            r2 = last_row
        parts.append(f"{get_column_letter(c1)}{r1}:{get_column_letter(c2)}{r2}")
    return " ".join(parts)


def apply_features(ws, f, header_row=None, last_row=None, last_col=None):
    """Sheet-level settings that are not cell values: zoom, page setup, outline settings, filter,
    dropdown lists, conditional formatting, freeze panes, tab color."""
    if f["zoomScale"] is not None:
        ws.sheet_view.zoomScale = f["zoomScale"]
    if f["zoomScaleNormal"] is not None:
        ws.sheet_view.zoomScaleNormal = f["zoomScaleNormal"]
    ws.sheet_view.showGridLines = f["show_gridlines"]
    if f["freeze_panes"]:
        ws.freeze_panes = f["freeze_panes"]
    if f["tab_color"]:
        ws.sheet_properties.tabColor = f["tab_color"]
    if f["pageSetUpPr"] is not None:
        ws.sheet_properties.pageSetUpPr = copy.copy(f["pageSetUpPr"])
    if f["outlinePr"] is not None:
        ws.sheet_properties.outlinePr = copy.copy(f["outlinePr"])
    for attr in ("orientation", "paperSize", "scale", "fitToWidth", "fitToHeight"):
        if f[attr] is not None:
            setattr(ws.page_setup, attr, f[attr])
    for attr in ("defaultRowHeight", "baseColWidth", "defaultColWidth"):
        if f[attr] is not None:
            setattr(ws.sheet_format, attr, f[attr])
    for dv in f["data_validations"]:
        dv2 = copy.copy(dv)
        dv2.sqref = MultiCellRange(extend_ranges(dv.sqref, header_row, last_row) if header_row else str(dv.sqref))
        ws.add_data_validation(dv2)
    for sqref, rules in f["conditional_formats"]:
        ref = extend_ranges(sqref, header_row, last_row) if header_row else sqref
        for rule in rules:
            ws.conditional_formatting.add(ref, copy.copy(rule))
    af = f["autofilter"]
    if af:
        end_row = last_row if (header_row and last_row) else af["max_row"]
        end_col = max(af["max_col"], last_col or 0)  # a filter spans every header column, including any added later
        ws.auto_filter.ref = f"{get_column_letter(af['min_col'])}{af['min_row']}:{get_column_letter(end_col)}{end_row}"


def write_data_tab(wb, name):
    spec = template["data_tabs"][name]
    headers, rows = EXPORTERS[name]()
    ws = wb.create_sheet(name)
    hr, max_col = spec["header_row"], spec["max_col"]
    h = spec["heights"]
    apply_column_dimensions(ws, spec["col_dims"])

    # group-label row (Scenario Register only): values, styles, then the merges
    if spec["group_row"]:
        for c, g in spec["group_row"].items():
            cell = ws.cell(row=1, column=c)
            if g["value"] is not None:
                cell.value = g["value"]
            style_cell(cell, g["style"])
        for m in spec["group_merges"]:
            ws.merge_cells(m)
        if h["group_row_height"]:
            ws.row_dimensions[1].height = h["group_row_height"]

    # header row: every column, including the narrow blank spacer columns, in its own style
    full_header = {c["index"]: fh for c, (_, fh) in zip(spec["columns"], headers)}
    for c in range(1, max_col + 1):
        cell = ws.cell(row=hr, column=c)
        if c in full_header:
            cell.value = full_header[c]
        style_cell(cell, spec["header_cells"][c]["style"])
    if h["header_row_height"]:
        ws.row_dimensions[hr].height = h["header_row_height"]

    # data rows
    names = [n for n, _ in headers]
    key_pos = [names.index(k) for k in h["key_headers"]]
    grp_pos = [names.index(k) for k in h["group_headers"]]
    col_index = [c["index"] for c in spec["columns"]]
    proto = {}  # column -> style of the first data row, copied to every later row (fast and exact)
    row_by_key = {}
    first = hr + 1
    for i, values in enumerate(rows):
        r = first + i
        row_by_key[values[0]] = r
        vals = dict(zip(col_index, values))
        for c in range(1, max_col + 1):
            cell = ws.cell(row=r, column=c)
            if c in vals:
                cell.value = vals[c]
            if c in spec["data_styles"]:
                if c not in proto:
                    style_cell(cell, spec["data_styles"][c])
                    proto[c] = copy.copy(cell._style)
                else:
                    cell._style = copy.copy(proto[c])
        # row height: the row's own remembered height, else its group's usual height, else the tab's usual
        height = h["default"]
        if not h["uniform"]:
            height = h["by_key"].get(tuple(values[p] for p in key_pos))
            if height is None and grp_pos:
                height = h["by_group"].get(tuple(values[p] for p in grp_pos))
            if height is None:
                height = h["default"]
        if height:
            ws.row_dimensions[r].height = height

    # re-attach cell comments by row identifier
    letter_by_header = {c["header"]: c["index"] for c in spec["columns"]}
    for cm in spec.get("comments", []):
        r = row_by_key.get(cm["row_key"])
        col = letter_by_header.get(cm["column"])
        if r is None or col is None:
            print(f"  WARNING: could not place comment for {name}!{cm['row_key']}/{cm['column']} (row or column no longer exists)")
            continue
        ws.cell(row=r, column=col).comment = Comment(cm["text"], cm["author"])

    apply_features(ws, spec["features"], header_row=hr, last_row=hr + len(rows), last_col=spec["columns"][-1]["index"])
    print(f"wrote {name}: {len(rows)} rows x {len(headers)} columns")


def write_static_tab(wb, name):
    spec = template["static_tabs"][name]
    ws = wb.create_sheet(name)
    apply_column_dimensions(ws, spec["col_dims"])
    for (r, c), d in spec["cells"].items():
        cell = ws.cell(row=r, column=c)
        if d["value"] is not None:
            cell.value = d["value"]
        style_cell(cell, d["style"])
        if "comment" in d:
            cell.comment = Comment(d["comment"]["text"], d["comment"]["author"])
    for r, height in spec["row_heights"].items():
        ws.row_dimensions[r].height = height
    for m in spec["merges"]:
        ws.merge_cells(m)
    for chart_entry in spec.get("charts", []):
        ws.add_chart(chart_entry["chart"])  # the chart object carries its own original anchor
    apply_features(ws, spec["features"])
    note = f", {len(spec['charts'])} chart(s)" if spec.get("charts") else ""
    print(f"wrote {name}: verbatim ({len(spec['cells'])} cells{note})")


def build_workbook(output_path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # created automatically; we add sheets explicitly in order below
    for name in template["sheet_order"]:
        if name in template["data_tabs"]:
            write_data_tab(wb, name)
        else:
            write_static_tab(wb, name)
    if template.get("workbook", {}).get("creator"):
        wb.properties.creator = template["workbook"]["creator"]
    wb.active = 0  # the workbook opens on the README & Navigation tab
    wb.save(output_path)
    print(f"\nSaved {output_path}")


if __name__ == "__main__":
    import os
    import sys

    # Optional: python export_excel.py out\\my_name.xlsx  (default: out/regenerated_register.xlsx)
    out_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(config.OUTPUT_DIR, "regenerated_register.xlsx")
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    build_workbook(out_path)
