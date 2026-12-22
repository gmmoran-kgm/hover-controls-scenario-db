# Migration code

This folder holds the code that originally built the database from the v13.0 Excel workbook.
You do not need it for normal work. It is kept for recovery and as a runnable record of how
every original workbook column was mapped.

## It cannot overwrite your master database

Every script here switches, before it does anything else, to read and write only in a folder
called `migration_out\` (created next to `out\`). Your master database is `mms_register.db`.
The migration code never touches it, and `make_db.py` refuses to write there.

## What is here

| File | What it does |
|---|---|
| `run_all.py` | Runs the four steps below in order. |
| `extract_tabs.py` | Reads every data tab of the workbook named in `config.py` and saves it as `migration_out\tabs.pkl`. |
| `build_db.py` | Decides, column by column, what is stored, what is computed, and builds the table definitions and rows in memory. |
| `make_db.py` | Creates `migration_out\mms_register.db`, loads every row with foreign keys enforced, creates the views from `..\views.sql`, and writes the schema and column map. |
| `validate.py` | Compares the rebuilt database with the workbook it was built from and prints match counts. |

## Recovery: rebuild a database from an exported workbook

Use this only if the master database and its backups are lost.

1. Close any program that has a database open.
2. In `config.py`, set `WORKBOOK_PATH` to the workbook to rebuild from. Any workbook that
   `export_excel.py` produced works; use the newest one.
3. From the main toolkit folder (the one that contains `config.py`), run:

   ```
   python .\migration\run_all.py
   ```

4. Check the result:

   ```
   python .\check_integrity.py migration_out\mms_register.db
   ```

   It should end with `Clean`.
5. Run `python .\backup_db.py` and confirm the current master is committed in git.  Then copy
   `migration_out\mms_register.db` to `mms_register.db`. This step is the only one that replaces the master, and you do it by hand.

A rebuild produces the content as it was in the workbook. Test result: a database rebuilt from
the v14.2 workbook matched the v14.3 master in all 31 tables. Anything added to the master
after that workbook was exported is not in the workbook and would be lost, which is why you
export a fresh workbook after every batch of changes and keep backups.

## Running a single step

Each script can be run on its own from the main toolkit folder, for example
`python .\migration\make_db.py`. All of them write only to `migration_out\`.
