import json
from pathlib import Path

def test_full_scope_config():
    cfg=json.loads(Path("config/full_register_v1_3.json").read_text(encoding="utf-8"))
    assert cfg["scope"]["mode"]=="all_scenarios"
    assert cfg["expected_counts"]["all_scenarios"]==597
    assert cfg["expected_counts"]["source_transitions"]==4782
    assert cfg["expected_counts"]["verification_rows"]==11672
    assert cfg["expected_counts"]["source_model_state_reference_gaps"]==391

def test_known_gap_shape():
    cfg=json.loads(Path("config/full_register_v1_3.json").read_text(encoding="utf-8"))
    shape=cfg["expected_source_gap_shape"]
    assert shape=={"state_id":"S7","role":"TO","unique_scenarios":391}

def test_hash_enforced():
    cfg=json.loads(Path("config/full_register_v1_3.json").read_text(encoding="utf-8"))
    assert cfg["source_workbook_expected_sha256"]=="af5ed2b27720b1611417102a2d950f1db81b9ff0c4dfd650e1451821cf479667"


def test_audit_uses_full_scenario_metric():
    source=Path("mcs_etl/audit.py").read_text(encoding="utf-8")
    assert '"all_scenarios" if scope_mode == "all_scenarios" else "pilot_scenarios"' in source
