from pathlib import Path

def test_gap_metric_updated_after_audit():
    source=Path("mcs_etl/runner.py").read_text(encoding="utf-8")
    assert 'normalized_counts["source_model_gap_count"] = acceptance["source_model_gaps"]' in source

def test_hash_check_is_enforced():
    source=Path("mcs_etl/runner.py").read_text(encoding="utf-8")
    assert "SOURCE_WORKBOOK_HASH_MISMATCH" in source

    pilot_cfg=Path("config/pilot_30_v1_3_regression.json").read_text(encoding="utf-8")
    full_cfg=Path("config/full_register_v1_3.json").read_text(encoding="utf-8")

    assert "source_workbook_expected_sha256" in pilot_cfg
    assert "source_workbook_expected_sha256" in full_cfg
