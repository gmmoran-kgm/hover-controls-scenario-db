# hover-controls-scenario-db

The toolkit that builds, checks and exports the MMS Controls Scenario Register for
Hover Energy's HE4.5 rooftop VAWT microgrid platform. This repository holds code
only.

The database (`out/mms_register.db`) and the Excel workbook stay on SharePoint, in
the `25. Controls` folder. `out/` is gitignored, so a data fix lives in the
database and its backups, never in git.

## Ground rules

- Work from the live database, never a rebuilt one. Never run
  `migration/run_all.py` against a working folder: it rebuilds the database from a
  workbook and erases content that exists only in the database.
- Run `python backup_db.py` before any change to the live database, and
  `python check_integrity.py` after it. A clean run ends with "Clean: N scenarios,
  no structural problems found."
- `check_integrity.py` does not check that the state-level configuration lists
  match the computed view `v_scenario_configs`. Verify that separately after any
  change to scenario applicability.
- `views.sql` and `reference/mms_register_schema.sql` carry the same view
  definitions and must change together. A change to one without the other leaves
  a rebuilt database different from the live one.
- `export_excel.py` takes exactly one argument, the output path. The database path
  comes from `config.py`.
- Never trust a keyword or heuristic flag. Verify every hit by hand before fixing
  it, and report what each fix touched.
- Record every design decision in `DATABASE_GUIDE.md` and in the assumptions
  register, with its date and the reason.
- Keep S&C GridMaster content out of this repository. It is covered by a mutual
  NDA and stays internal to Hover.
- Start from the committed toolkit files, not from a regenerated copy.

## Structure

- `config.py`, `mapping.py`: paths, column mapping and shared settings.
- `backup_db.py`, `check_integrity.py`, `export_excel.py`: the routine tools.
- `add_scenarios.py`, `capture_template.py`, `inputs/`, `templates/`: adding
  scenarios and signals from CSV, and the Excel style template.
- `views.sql`, `reference/`: the computed views, the schema and the column map.
- `migration/`: the one-time rebuild from a workbook. Rarely needed.
- `README.md`, `UPDATING_GUIDE.md`, `DATABASE_GUIDE.md`: the human guides.

## Things that are easy to get wrong

- There are 30 configurations. CFG-01 to 15 are the base DER combinations (W wind,
  P PV, B BESS, G genset: 01 WPBG, 02 WPB, 03 WPG, 04 WP, 05 PBG, 06 PB, 07 PG,
  08 P, 09 WBG, 10 WB, 11 WG, 12 W, 13 BG, 14 B, 15 G). CFG-16 to 30 repeat the
  same 15 with BMS integration (base plus 15).
- Configuration lists exist in three forms: comma-separated strings over the 15
  base configurations (`scenario_states`), rows over all 30
  (`scenario_sitewide_configs`), and the computed view `v_scenario_configs`.
  Change them together.
- `scenario_resources.required_any_of` means at least one listed resource must be
  installed. The Yes flags still mean every flagged resource is required.
- MMS involvement level: 1 no involvement, 2 notification only, 3 active command.
  The ownership rule depends on it.
- The command columns (`pcc_switchgear_command`, `load_command`,
  `operator_hmi_action`) mean the MMS could issue that command or raise that
  action. They do not state authority. Authority comes from the involvement level.
- S7 is the emergency safe-state lockout, S8 a stable hold, S9 closeout. BMS
  substates S10 to S18 are a reference menu, not a path every BMS scenario takes.
- SQLite reporting "disk I/O error" on commit in a desktop session means file
  deletion permission has lapsed. Re-approve it and rerun the same script.

## Committing

The repository holds no workbook, so there is no open-in-Excel step.

- The tag is the toolkit version and nothing else (`v17`). Commit messages for a
  release read `vN: what changed`.
- Update `DATABASE_GUIDE.md` in the same commit as any behavior change.
- Run `python check_integrity.py` on the live database before committing a change
  to `views.sql` or the schema.
- Push `master` and the tag separately: `git push origin master` then
  `git push origin vN`.
