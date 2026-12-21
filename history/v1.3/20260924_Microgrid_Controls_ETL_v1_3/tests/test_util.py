from mcs_etl.util import expand_ids, explicit_ids, stable_uuid

def test_expand_cfg_range_long_dash():
    assert expand_ids("CFG-01–CFG-03, CFG-09", "CFG-", 2) == {"CFG-01","CFG-02","CFG-03","CFG-09"}

def test_expand_cfg_range_single_prefix():
    assert expand_ids("CFG-28-30", "CFG-", 2) == {"CFG-28","CFG-29","CFG-30"}

def test_explicit_ids():
    assert explicit_ids("Uses SIG-001 and SIG-162.", r"SIG-\d+") == {"SIG-001","SIG-162"}

def test_stable_uuid():
    assert stable_uuid("a","b") == stable_uuid("a","b")
    assert stable_uuid("a","b") != stable_uuid("a","c")
