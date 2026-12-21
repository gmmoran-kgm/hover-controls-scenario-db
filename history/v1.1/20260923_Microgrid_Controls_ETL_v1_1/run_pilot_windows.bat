@echo off
setlocal
if "%~1"=="" (
  echo Usage: run_pilot_windows.bat "C:\path\to\20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx"
  exit /b 2
)
call .venv\Scripts\activate.bat
python run_etl.py --input "%~1" --config config\pilot_30_v1_1.json --output output\pilot_30_v1_1
set RC=%ERRORLEVEL%
echo.
if %RC% EQU 0 (
  echo ETL PASS. Open output\pilot_30_v1_1\RUN_REPORT.md
) else (
  echo ETL FAIL. Review output\pilot_30_v1_1\RUN_REPORT.md and output\pilot_30_v1_1\03_audit\issues.csv
)
exit /b %RC%
