"""
Captures the look and feel of the original workbook into templates/style_template.pkl so
export_excel.py can reproduce it. A template captured from the v13.0 workbook already ships in
templates/, so you do NOT need to run this script for normal use. Run it only if the workbook's
design itself changes and you want the exporter to pick up the new design: point WORKBOOK_PATH in
config.py at the reference workbook and run  python .\\capture_template.py  (it overwrites the template).
This script needs only the reference workbook, not the database.

What is captured (everything that is not a data value):
  * Data tabs: the style of every header cell (they differ by column), the style of every data
    column (the most common style found down that column, so a few inconsistently formatted rows
    in the original do not spread), the group-label row and merges on Scenario Register, row
    heights (remembered per row key, with a fallback for new rows), column widths, column groups
    (outline levels) and hidden state, autofilter, dropdown lists (data validation), conditional
    formatting, zoom, page setup, freeze panes, tab color, and any cell comments.
  * Static tabs (README, Dashboard, Design Basis, the divider tabs, Likelihood Methodology): every
    cell's value, formula and exact style, merges, row heights, column definitions, the Dashboard
    chart, and the same sheet-level settings. They are reproduced verbatim.
"""
import copy
import os
import pickle
from collections import Counter

import openpyxl
from openpyxl.utils import get_column_letter, range_boundaries

import config

TEMPLATE_VERSION = 2

STATIC_TABS = [
    "README & Navigation", "Dashboard", "Design Basis", "Main Details ->",
    "Supporting Info ->", "Reference Info ->", "Likelihood Methodology",
]
# Columns that identify a row, used to remember each row's height by identity.
HEIGHT_KEYS = {
    "Scenario Register": ["Scenario ID"], "Configuration Master": ["Config ID"], "Logic Pattern Library": ["Pattern ID"],
    "State Machine Detail": ["Scenario ID", "State ID"], "State Transition Matrix": ["Scenario ID", "From State ID", "To State ID"],
    "State Definitions": ["State ID"], "Scenario Signal Matrix": ["Scenario ID", "Signal ID"], "Signal & Interface Register": ["Signal ID"],
    "Verification Matrix": ["Scenario ID", "Configuration Name"], "Timers & Setpoints": ["Param ID"], "Arbitration Rules": ["Priority Rank"],
    "Recovery Criteria": ["Recovery Family"], "Assumptions & Open Items": ["Item ID"], "Standards Crosswalk": ["Crosswalk ID"],
}
# For tabs where many rows share the same text per state or signal, a new row takes the height
# that rows with the same state or signal have.
GROUP_KEYS = {
    "State Machine Detail": ["State ID"], "State Transition Matrix": ["From State ID", "To State ID"],
    "Scenario Signal Matrix": ["Signal ID"],
}


def bundle(cell):
    """Exact style of a cell as copies of openpyxl's style objects."""
    return {
        "font": copy.copy(cell.font), "fill": copy.copy(cell.fill), "border": copy.copy(cell.border),
        "alignment": copy.copy(cell.alignment), "protection": copy.copy(cell.protection),
        "number_format": cell.number_format,
    }


def mode(values):
    values = [v for v in values if v is not None]
    return Counter(values).most_common(1)[0][0] if values else None


def col_dims(ws):
    out = []
    for key, d in ws.column_dimensions.items():
        out.append({
            "min": d.min or openpyxl.utils.column_index_from_string(key), "max": d.max or openpyxl.utils.column_index_from_string(key),
            "width": d.width, "outlineLevel": d.outlineLevel, "hidden": d.hidden, "collapsed": d.collapsed, "bestFit": d.bestFit,
        })
    return out


def sheet_features(ws, header_row=None):
    f = {
        "zoomScale": ws.sheet_view.zoomScale, "zoomScaleNormal": ws.sheet_view.zoomScaleNormal,
        "show_gridlines": ws.sheet_view.showGridLines, "freeze_panes": ws.freeze_panes,
        "tab_color": ws.sheet_properties.tabColor.rgb if ws.sheet_properties.tabColor else None,
        "orientation": ws.page_setup.orientation, "paperSize": ws.page_setup.paperSize, "scale": ws.page_setup.scale,
        "fitToWidth": ws.page_setup.fitToWidth, "fitToHeight": ws.page_setup.fitToHeight,
        "pageSetUpPr": copy.copy(ws.sheet_properties.pageSetUpPr), "outlinePr": copy.copy(ws.sheet_properties.outlinePr),
        "defaultRowHeight": ws.sheet_format.defaultRowHeight, "baseColWidth": ws.sheet_format.baseColWidth,
        "defaultColWidth": ws.sheet_format.defaultColWidth,
        "data_validations": [copy.copy(d) for d in ws.data_validations.dataValidation] if ws.data_validations else [],
        "conditional_formats": [(str(cf.sqref), [copy.copy(r) for r in cf.rules]) for cf in ws.conditional_formatting],
        "autofilter": None,
    }
    if ws.auto_filter.ref:
        c1, r1, c2, r2 = range_boundaries(ws.auto_filter.ref)
        f["autofilter"] = {"min_col": c1, "max_col": c2, "min_row": r1, "max_row": r2}
    return f


def capture_data_tab(ws, header_row):
    max_col = ws.max_column
    named = []
    header_cells = {}
    for c in range(1, max_col + 1):
        cell = ws.cell(row=header_row, column=c)
        header_cells[c] = {"style": bundle(cell)}
        if cell.value is not None:
            named.append({"index": c, "letter": get_column_letter(c), "header": str(cell.value).split("\n")[0], "full_header": str(cell.value)})
    group_row = None
    group_merges = []
    if header_row == 2:  # Scenario Register has a merged group-label row above its headers
        group_row = {c: {"value": ws.cell(row=1, column=c).value, "style": bundle(ws.cell(row=1, column=c))} for c in range(1, max_col + 1)}
        group_merges = [str(m) for m in ws.merged_cells.ranges if m.min_row == 1]
    # data column styles: the most common style down each column
    data_styles = {}
    for c in range(1, max_col + 1):
        counts = Counter()
        rep = {}
        for r in range(header_row + 1, ws.max_row + 1):
            cell = ws.cell(row=r, column=c)
            k = tuple(cell._style) if getattr(cell, "_style", None) is not None else ()   # () = never styled = default style
            counts[k] += 1
            rep.setdefault(k, cell)
        if counts:
            data_styles[c] = bundle(rep[counts.most_common(1)[0][0]])
    # row heights
    hdr_ix = {n["header"]: n["index"] for n in named}
    key_cols = [hdr_ix[k] for k in HEIGHT_KEYS[ws.title]]
    grp_cols = [hdr_ix[k] for k in GROUP_KEYS.get(ws.title, [])]
    by_key, by_group_lists, all_heights = {}, {}, []
    for r in range(header_row + 1, ws.max_row + 1):
        key = tuple(ws.cell(row=r, column=c).value for c in key_cols)
        if key[0] is None:
            continue
        h = ws.row_dimensions[r].height
        by_key[key] = h
        all_heights.append(h)
        if grp_cols:
            g = tuple(ws.cell(row=r, column=c).value for c in grp_cols)
            by_group_lists.setdefault(g, []).append(h)
    by_group = {g: mode(v) for g, v in by_group_lists.items()}
    default = mode(all_heights)

    def usual(key):  # the height a row with no stored height of its own would get
        if grp_cols:
            g = tuple(key[key_cols.index(c)] for c in grp_cols) if all(c in key_cols for c in grp_cols) else None
            if g is not None and by_group.get(g) is not None:
                return by_group[g]
        return default

    # keep a height per row only where it differs from what the row would get anyway
    exceptions = {}
    for r in range(header_row + 1, ws.max_row + 1):
        key = tuple(ws.cell(row=r, column=c).value for c in key_cols)
        if key[0] is None:
            continue
        if grp_cols and not all(c in key_cols for c in grp_cols):
            g = tuple(ws.cell(row=r, column=c).value for c in grp_cols)
            expected = by_group.get(g, default)
        else:
            expected = usual(key)
        if by_key[key] != expected:
            exceptions[key] = by_key[key]
    heights = {
        "uniform": len(set(all_heights)) == 1, "default": default, "by_key": exceptions, "by_group": by_group,
        "key_headers": HEIGHT_KEYS[ws.title], "group_headers": GROUP_KEYS.get(ws.title, []),
        "header_row_height": ws.row_dimensions[header_row].height,
        "group_row_height": ws.row_dimensions[1].height if header_row == 2 else None,
    }
    # comments, tied to a row's own identifier (column A) so they follow the row wherever it lands
    comments = []
    letter_header = {n["letter"]: n["header"] for n in named}
    for row in ws.iter_rows(min_row=header_row + 1):
        for cell in row:
            if cell.comment:
                comments.append({"row_key": ws.cell(row=cell.row, column=1).value, "column": letter_header.get(get_column_letter(cell.column)),
                                 "text": cell.comment.text, "author": cell.comment.author})
    return {
        "header_row": header_row, "max_col": max_col, "columns": named, "header_cells": header_cells,
        "group_row": group_row, "group_merges": group_merges, "data_styles": data_styles, "heights": heights,
        "col_dims": col_dims(ws), "features": sheet_features(ws, header_row), "comments": comments,
    }


def capture_static_tab(ws):
    cells = {}
    for row in ws.iter_rows():
        for c in row:
            if c.value is None and not c.has_style and not c.comment:
                continue
            entry = {"value": c.value, "style": bundle(c)}
            if c.comment:
                entry["comment"] = {"text": c.comment.text, "author": c.comment.author}
            cells[(c.row, c.column)] = entry
    return {
        "max_row": ws.max_row, "max_col": ws.max_column, "cells": cells,
        "merges": [str(m) for m in ws.merged_cells.ranges],
        "row_heights": {r: ws.row_dimensions[r].height for r in range(1, ws.max_row + 1) if ws.row_dimensions[r].height},
        "col_dims": col_dims(ws), "features": sheet_features(ws),
        "charts": [{"chart": ch} for ch in getattr(ws, "_charts", [])],
    }


def capture():
    wb = openpyxl.load_workbook(config.WORKBOOK_PATH, data_only=False)
    template = {
        "version": TEMPLATE_VERSION, "sheet_order": wb.sheetnames, "data_tabs": {}, "static_tabs": {},
        "workbook": {"creator": wb.properties.creator, "title": wb.properties.title},
    }
    for name, header_row in config.TAB_HEADER_ROWS.items():
        d = template["data_tabs"][name] = capture_data_tab(wb[name], header_row)
        f = d["features"]
        notes = [f"{len(d['columns'])} columns", f"{len(f['data_validations'])} dropdown(s)", f"{sum(len(r) for _, r in f['conditional_formats'])} color rule(s)",
                 "filter" if f["autofilter"] else "no filter", f"zoom {f['zoomScale']}", f"{len(d['comments'])} comment(s)"]
        print(f"captured data tab: {name} ({', '.join(notes)})")
    for name in STATIC_TABS:
        s = template["static_tabs"][name] = capture_static_tab(wb[name])
        print(f"captured static tab verbatim: {name} ({len(s['cells'])} cells, {len(s['charts'])} chart(s))")
    os.makedirs(os.path.dirname(config.STYLE_TEMPLATE_PATH), exist_ok=True)
    pickle.dump(template, open(config.STYLE_TEMPLATE_PATH, "wb"))
    print(f"\nWrote {config.STYLE_TEMPLATE_PATH}")


if __name__ == "__main__":
    capture()
