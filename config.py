"""
Single place to point the pipeline at a workbook and an output location.
Edit WORKBOOK_PATH (and OUTPUT_DIR if you want a different output location),
then run: python run_all.py
"""
import os

# The Excel workbook to build the database from.
WORKBOOK_PATH = r"C:\Users\garre\Hover Energy\Hover - Engineering\25. Controls\20260930_v13_0_Microgrid_Controls_Scenario_Register.xlsx"

# Where everything this pipeline produces gets written.
OUTPUT_DIR = "out"

# The database is the document of truth and lives at the repository root, tracked
# in git. It is deliberately NOT under OUTPUT_DIR: out/ is gitignored because it
# holds derived artifacts, and the database is not derived from anything.
DB_PATH = "mms_register.db"

# Derived paths. No need to edit these.
TABS_PICKLE = os.path.join(OUTPUT_DIR, "tabs.pkl")
SCHEMA_PATH = os.path.join(OUTPUT_DIR, "mms_register_schema.sql")
COLUMN_MAP_PATH = os.path.join(OUTPUT_DIR, "column_map.csv")
BUILD_NOTES_PATH = os.path.join(OUTPUT_DIR, "build_notes.json")
VALIDATION_PATH = os.path.join(OUTPUT_DIR, "validation.json")

# The workbook's visual design (column widths, colors, the README/Dashboard/Design Basis
# content, the Dashboard chart). Ships pre-captured in templates/style_template.pkl, so
# export_excel.py works without needing the original .xlsx or a run of capture_template.py.
# Only re-run capture_template.py (which overwrites this file) if the workbook's visual
# design itself changes and the exporter should pick up the new look.
STYLE_TEMPLATE_PATH = os.path.join("templates", "style_template.pkl")

# The one-time migration scripts (folder migration\) call this first. It points every path they
# use at migration_out\ instead of out\, including DB_PATH, so they can never overwrite the
# master database at the repository root.
def use_migration_output(out_dir="migration_out"):
    global OUTPUT_DIR, TABS_PICKLE, DB_PATH, SCHEMA_PATH, COLUMN_MAP_PATH, BUILD_NOTES_PATH, VALIDATION_PATH
    OUTPUT_DIR = out_dir
    TABS_PICKLE = os.path.join(out_dir, "tabs.pkl")
    DB_PATH = os.path.join(out_dir, "mms_register.db")
    SCHEMA_PATH = os.path.join(out_dir, "mms_register_schema.sql")
    COLUMN_MAP_PATH = os.path.join(out_dir, "column_map.csv")
    BUILD_NOTES_PATH = os.path.join(out_dir, "build_notes.json")
    VALIDATION_PATH = os.path.join(out_dir, "validation.json")

# Scenario Register column headers, shipped with the package so export_excel.py does not
# need out/tabs.pkl (which only exists after a run_all.py migration run).
SR_HEADERS_PATH = os.path.join("templates", "scenario_register_headers.json")

# Tools for editing the database directly (add_scenarios.py).
INPUTS_DIR = "inputs"
BACKUP_DIR = os.path.join(OUTPUT_DIR, "backups")
CHANGE_LOG_PATH = os.path.join(OUTPUT_DIR, "change_log.txt")

# Row 2 is the header row in Scenario Register (it has a merged group-label row above it);
# every other data tab has its header in row 1.
TAB_HEADER_ROWS = {
    "Scenario Register": 2,
    "Configuration Master": 1,
    "Logic Pattern Library": 1,
    "State Machine Detail": 1,
    "State Transition Matrix": 1,
    "State Definitions": 1,
    "Scenario Signal Matrix": 1,
    "Signal & Interface Register": 1,
    "Verification Matrix": 1,
    "Timers & Setpoints": 1,
    "Arbitration Rules": 1,
    "Recovery Criteria": 1,
    "Assumptions & Open Items": 1,
    "Standards Crosswalk": 1,
}
