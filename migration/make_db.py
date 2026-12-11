"""
Step 3 of 4. Takes the DDL and LOAD dict that build_db.py assembled in memory and
actually creates the SQLite file: runs every CREATE TABLE, inserts every row with
foreign keys enforced, then runs the views in views.sql. Also writes out the
standalone schema.sql (DDL + seed data + views) that can rebuild an empty database
from scratch with no Python at all.

Run on its own with: python make_db.py
(run_all.py calls this automatically as its third step; requires build_db.py's
module-level code to have already populated DDL/LOAD, which happens on import)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # the main toolkit folder
import config

config.use_migration_output()  # everything below reads and writes migration_out\, never out\
import sqlite3
import os
import csv

import build_db as B
import config

# Table load order: every table after the first few references an earlier one via
# a foreign key, so this list must respect that dependency order.
LOAD_ORDER = [
    "resource_classes", "configurations", "states", "logic_patterns", "timers_setpoints",
    "recovery_criteria", "arbitration_rules", "assumptions_open_items", "standards_crosswalk",
    "signals", "scenarios", "scenario_logic", "scenario_state_info", "scenario_resources",
    "scenario_substitution", "scenario_hmi", "scenario_testing", "scenario_placement",
    "scenario_bms", "bms_defaults", "scenario_patterns", "scenario_timers", "scenario_signals",
    "scenario_states", "transitions", "verification_specs", "verification_defaults",
    "standard_scenario_links", "scenario_sitewide_configs", "verification_id_overrides",
]


def build():
    if os.path.normpath(config.DB_PATH) == os.path.normpath(os.path.join("out", "mms_register.db")):
        raise SystemExit("Refusing to write to the master database out\\mms_register.db.")
    if os.path.exists(config.DB_PATH):
        os.remove(config.DB_PATH)

    schema = "PRAGMA foreign_keys = ON;\n\n" + "\n\n".join(B.DDL)
    views = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "views.sql"), encoding="utf-8").read()

    # Seed data for resource_classes is inserted via LOAD below when building the live
    # database, but the standalone schema.sql needs it spelled out as literal INSERTs
    # so it can build a usable empty database with no Python involved.
    seed_lines = "\n".join(
        f"INSERT INTO resource_classes VALUES ({value!r},{('NULL' if flag is None else repr(flag))});"
        for value, flag in B.RC
    )
    seed_sql = f"\n-- Seed: controlled vocabulary\n{seed_lines}\n"
    open(config.SCHEMA_PATH, "w", encoding="utf-8").write(schema + "\n\n" + seed_sql + "\n" + views)

    con = sqlite3.connect(config.DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(schema)

    errors = {}
    for table in LOAD_ORDER:
        cols, rows = B.LOAD[table]
        q = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
        try:
            con.executemany(q, rows)
        except Exception as e:
            errors[table] = str(e)
    con.commit()

    con.executescript(views)
    con.commit()

    print("load errors:", errors if errors else "none")
    for table in LOAD_ORDER + ["verification_results"]:
        n = con.execute(f"select count(*) from {table}").fetchone()[0]
        print(f"  {table:28s} {n:>7d}")

    fk_violations = con.execute("PRAGMA foreign_key_check").fetchall()
    print("foreign_key_check violations:", len(fk_violations))
    if fk_violations:
        for v in fk_violations[:10]:
            print("  ", v)
    print("integrity_check:", con.execute("PRAGMA integrity_check").fetchone()[0])

    con.close()

    write_column_map()
    return errors, fk_violations


def write_column_map():
    seen = set()
    rows = []
    for row in B.COLMAP:
        if row in seen:
            continue
        seen.add(row)
        rows.append(row)
    with open(config.COLUMN_MAP_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source_tab", "source_column", "treatment", "target", "note"])
        w.writerows(rows)
    print(f"wrote {config.COLUMN_MAP_PATH} ({len(rows)} rows)")


if __name__ == "__main__":
    build()
