from __future__ import annotations
from pathlib import Path
from .util import write_csv, write_json
from .issues import Issues

def write_run_report(output_dir: Path, workbook_path: Path, workbook_sha: str,
                     source_counts: dict, normalized_counts: dict,
                     acceptance: dict, issues: Issues) -> None:
    audit_dir=output_dir/"03_audit"
    write_csv(audit_dir/"issues.csv", issues.rows(),
              ["severity","code","message","source_sheet","source_row","source_key","status"])
    summary = f"""# Microgrid Controls ETL v1.1 Run Report

## Source
- Workbook: `{workbook_path.name}`
- SHA-256: `{workbook_sha}`

## Acceptance
**{acceptance['acceptance_status']}**

A PASS means:
- required source counts matched the configured v12.7 pilot baseline;
- the exact 30 pilot Scenario IDs were found;
- all explicitly referenced CFG/LRP/SIG/TS IDs resolved to source master records;
- no Error-level ETL issue was raised.

Source-model gaps (such as an S7 transition target without an S7 ScenarioState source row) do **not** cause failure when they are preserved explicitly and no record is invented.

## Source counts
"""
    for k,v in source_counts.items():
        summary += f"- {k}: **{v}**\n"
    summary += "\n## Normalized counts\n"
    for k,v in normalized_counts.items():
        summary += f"- {k}: **{v}**\n"
    summary += "\n## Issue counts\n"
    for sev in ["ERROR","WARNING","SOURCE_GAP","INFO"]:
        n=sum(1 for x in issues.items if x.severity==sev)
        summary += f"- {sev}: **{n}**\n"
    summary += """
## Interpretation
`01_source_truth` is the authoritative extraction from the workbook for this run.

`02_normalized` contains only source-backed records or relationships derived from explicit IDs present in source cells.

`03_audit` contains the acceptance tests, hashes, issues, and source-model gap reports.

Do not load a run into Dataverse/PostgreSQL when Acceptance is FAIL.
"""
    (output_dir/"RUN_REPORT.md").write_text(summary,encoding="utf-8")
