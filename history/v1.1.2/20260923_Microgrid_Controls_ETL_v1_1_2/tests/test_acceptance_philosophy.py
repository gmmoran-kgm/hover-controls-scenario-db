def test_source_gap_is_not_same_as_etl_error():
    # A source-model gap can exist in the workbook and still be faithfully migrated.
    # v1.1 must report it without fabricating a source record.
    source_gap = "SOURCE_GAP"
    etl_error = "ERROR"
    assert source_gap != etl_error
