# Development Validation

Before packaging, ETL v1.1 was smoke-tested against the exact audited workbook:

`20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx`

Audited SHA-256:

`af5ed2b27720b1611417102a2d950f1db81b9ff0c4dfd650e1451821cf479667`

Result: **PASS**

The smoke test verified the configured 30-scenario acceptance counts and explicit CFG/LRP/SIG/TS reference resolution. It reported 8 source-model state-reference gaps and 0 ETL errors. The local run performed by the user remains the authoritative execution record.
