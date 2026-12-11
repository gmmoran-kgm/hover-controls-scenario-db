"""
Save a timestamped copy of the current database in out/backups/. Run this before any manual edit
(for example in DB Browser for SQLite). add_scenarios.py --apply makes its own backup automatically.

Run with: python backup_db.py
To undo a mistake later, close any program that has the database open, then copy the backup file
over out/mms_register.db.
"""
import datetime
import os
import shutil

import config

if not os.path.exists(config.DB_PATH):
    raise SystemExit(f"Database not found: {config.DB_PATH}")
os.makedirs(config.BACKUP_DIR, exist_ok=True)
stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
dest = os.path.join(config.BACKUP_DIR, f"mms_register_{stamp}_manual.db")
shutil.copy(config.DB_PATH, dest)
print(f"Backed up to {dest}")
