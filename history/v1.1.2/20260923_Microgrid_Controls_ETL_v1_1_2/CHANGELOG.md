# Changelog

## 1.1.2
- Fixed Windows batch config filename typo from v1.1.1.
- Added explicit `.venv`, workbook-path, and config-file checks.
- Batch runner now stops instead of falling through to system Python after activation failure.
- Setup script now accepts an available Python 3 interpreter rather than requiring exactly Python 3.11.
- Retains v1.1.1 source-model gap reporting fix.
- Retains hard audited-workbook SHA-256 enforcement.
- No ETL transformation rules changed.

## 1.1.1
- Fixed Run Report source-model gap count timing bug.
- Added hard SHA-256 validation of the audited v12.7 workbook.
- Added regression tests for both fixes.
