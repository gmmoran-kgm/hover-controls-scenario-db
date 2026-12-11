"""
Runs the whole pipeline in order: extract the workbook, build the schema in
memory, write the SQLite file and schema.sql, then validate the result against
the workbook. Edit config.py first (at minimum, WORKBOOK_PATH) then run:

    python run_all.py

Each step can also be run on its own (python extract_tabs.py, etc.) -- useful if
you only want to re-run validation after poking at the database by hand, for
example. Running this script is equivalent to running each of those four in order.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # the main toolkit folder
import config

config.use_migration_output()  # everything below reads and writes migration_out\, never out\
print("Migration pipeline: reads the workbook named in config.py and writes ONLY to migration_out\\.")
print("It does not touch the master database at out\\mms_register.db.\n")

import extract_tabs

extract_tabs.extract()

# build_db's module-level code does the actual schema-building work on import,
# so importing it here is the "run step 2" step.
import build_db  # noqa: F401,E402

import make_db  # noqa: E402

make_db.build()

import validate  # noqa: F401,E402

print("\nDone. See the 'migration_out' directory for:")
print("  mms_register.db       - the database")
print("  mms_register_schema.sql - standalone schema, builds an empty database from scratch")
print("  column_map.csv        - every source column and what happened to it")
print("  build_notes.json      - anomalies found while building (verification ID scheme, etc.)")
print("  validation.json       - the round-trip check results printed above")
