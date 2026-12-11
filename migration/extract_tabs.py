"""
Step 1 of 4. Reads every data tab from the workbook named in config.py and pickles
it as {tab_name: {'headers': [...], 'rows': [[...], ...]}}. Every other script in
this pipeline reads that pickle instead of touching the workbook again, so this is
the only file that needs openpyxl.

Run on its own with: python extract_tabs.py
(run_all.py calls this automatically as its first step)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # the main toolkit folder
import config

config.use_migration_output()  # everything below reads and writes migration_out\, never out\
import os
import pickle
import openpyxl
import config


def extract():
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    wb = openpyxl.load_workbook(config.WORKBOOK_PATH, data_only=False)

    print("Formula census (sanity check -- only Dashboard should have any):")
    for name in wb.sheetnames:
        ws = wb[name]
        n = sum(
            1
            for row in ws.iter_rows()
            for c in row
            if isinstance(c.value, str) and c.value.startswith("=")
        )
        if n:
            print(f"  {name}: {n} formula cells")

    data = {}
    for name, header_row in config.TAB_HEADER_ROWS.items():
        ws = wb[name]
        headers = [ws.cell(row=header_row, column=c).value for c in range(1, ws.max_column + 1)]
        last = max(i for i, h in enumerate(headers) if h is not None)
        headers = headers[: last + 1]
        rows = []
        for r in range(header_row + 1, ws.max_row + 1):
            vals = [ws.cell(row=r, column=c).value for c in range(1, len(headers) + 1)]
            if all(v is None for v in vals):
                continue
            rows.append(vals)
        data[name] = {"headers": headers, "rows": rows}
        print(f"{name}: {len(headers)} cols, {len(rows)} rows")

    pickle.dump(data, open(config.TABS_PICKLE, "wb"))
    print(f"\nWrote {config.TABS_PICKLE}")
    return data


if __name__ == "__main__":
    extract()
