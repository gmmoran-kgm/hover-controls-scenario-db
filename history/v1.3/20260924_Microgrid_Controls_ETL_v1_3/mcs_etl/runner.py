from __future__ import annotations
from pathlib import Path
import json, shutil
from .workbook import WorkbookSource
from .extract import extract_source_truth
from .normalize import normalize
from .semantic import semantic_normalize
from .audit import audit
from .report import write_run_report
from .issues import Issues
from .util import write_json

def run(input_path: Path, config_path: Path, output_dir: Path) -> int:
    cfg=json.loads(Path(config_path).read_text(encoding="utf-8"))
    output_dir=Path(output_dir)
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)

    issues=Issues()
    src=WorkbookSource(Path(input_path))

    expected_hash=cfg.get("source_workbook_expected_sha256")
    if expected_hash and src.sha256.lower() != expected_hash.lower():
        issues.add("ERROR","SOURCE_WORKBOOK_HASH_MISMATCH",
                   f"Input workbook SHA-256 {src.sha256} does not match audited v12.7 SHA-256 {expected_hash}.")
        write_json(output_dir/"fatal.json",{
            "reason":"SOURCE_WORKBOOK_HASH_MISMATCH",
            "actual_sha256":src.sha256,
            "expected_sha256":expected_hash,
        })
        return 2

    expected_name=cfg.get("source_workbook_expected_basename")
    if expected_name and Path(input_path).name != expected_name:
        issues.add("WARNING","SOURCE_WORKBOOK_FILENAME_DIFFERS",
                   f"Input filename {Path(input_path).name} differs from audited filename {expected_name}; SHA-256 matches, so processing may continue.")

    missing=src.require_sheets(cfg["required_sheets"])
    if missing:
        for sheet in missing:
            issues.add("ERROR","MISSING_REQUIRED_SHEET",f"Required sheet is missing: {sheet}")
        # Create minimal report and fail immediately.
        write_json(output_dir/"fatal.json",{"missing_sheets":missing})
        return 2

    expected_sha = cfg.get("source_workbook_expected_sha256", "")
    if expected_sha and src.sha256.lower() != expected_sha.lower():
        issues.add("ERROR","SOURCE_WORKBOOK_HASH_MISMATCH",
                   f"Expected SHA-256 {expected_sha} but received {src.sha256}.")
        write_json(output_dir/"fatal.json",{
            "reason":"SOURCE_WORKBOOK_HASH_MISMATCH",
            "expected_sha256":expected_sha,
            "actual_sha256":src.sha256
        })
        return 2

    metadata={
        "etl_version":"1.3.0",
        "source_workbook":Path(input_path).name,
        "source_sha256":src.sha256,
        "source_sha256_verified": bool(expected_sha),
        "config_file":Path(config_path).name,
    }
    write_json(output_dir/"run_metadata.json",metadata)

    extracted=extract_source_truth(src,cfg,output_dir,issues)
    normalized_counts=normalize(output_dir,src.sha256,issues)
    semantic_counts=semantic_normalize(output_dir,src.sha256,issues)
    normalized_counts.update(semantic_counts)
    acceptance=audit(output_dir,cfg,extracted["counts"],issues)

    # v1.1.1 reporting fix: source-model gaps are detected during audit,
    # so update the run metrics only after audit has completed.
    normalized_counts["source_model_gap_count"] = acceptance["source_model_gaps"]

    write_run_report(output_dir,Path(input_path),src.sha256,extracted["counts"],
                     normalized_counts,acceptance,issues)

    return 0 if acceptance["acceptance_status"]=="PASS" else 2
