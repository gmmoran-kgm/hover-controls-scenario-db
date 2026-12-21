import json
from pathlib import Path

def test_semantic_config_counts_present():
    cfg=json.loads(Path("config/full_register_v1_3.json").read_text(encoding="utf-8"))
    counts=cfg["expected_semantic_counts"]
    assert counts["scenario_state_configuration"]==78420
    assert counts["scenario_signal_configuration"]==898880
    assert counts["verification_case"]==11672
    assert counts["design_basis_item"]==20

def test_semantic_observations_locked():
    cfg=json.loads(Path("config/full_register_v1_3.json").read_text(encoding="utf-8"))
    obs=cfg["expected_semantic_observations"]
    assert obs["scenario_signal_resource_interface_overrides"]==164
    assert obs["transition_identifier_families"]=={"TR_MMS":4573,"TC_STM":145,"TR_MG_SCN":64}
    assert obs["transition_metadata_gap_rows"]==145

def test_semantic_layer_invoked():
    source=Path("mcs_etl/runner.py").read_text(encoding="utf-8")
    assert "semantic_normalize" in source
    audit=Path("mcs_etl/audit.py").read_text(encoding="utf-8")
    assert "audit_semantic" in audit
