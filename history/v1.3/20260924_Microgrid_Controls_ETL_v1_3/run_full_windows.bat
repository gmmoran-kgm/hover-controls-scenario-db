@echo off
setlocal

if "%~1"=="" (
  echo Usage: run_full_windows.bat "C:\path\to\20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx"
  exit /b 2
)

if not exist ".venv\Scripts\activate.bat" (
  echo ERROR: .venv was not found in this ETL folder.
  echo Run setup_windows.bat first, then rerun this command.
  exit /b 2
)

if not exist "%~1" (
  echo ERROR: Input workbook does not exist:
  echo %~1
  exit /b 2
)

if not exist "config\full_register_v1_3.json" (
  echo ERROR: ETL config file is missing:
  echo config\full_register_v1_3.json
  exit /b 2
)

call .venv\Scripts\activate.bat
if errorlevel 1 (
  echo ERROR: Failed to activate .venv.
  exit /b 2
)

python run_etl.py --input "%~1" --config "config\full_register_v1_3.json" --output "output\full_register_v1_3"
set RC=%ERRORLEVEL%

echo.
if %RC% EQU 0 (
  echo ETL PASS. Open output\full_register_v1_3\RUN_REPORT.md
) else (
  echo ETL FAIL.
  if exist "output\full_register_v1_3\RUN_REPORT.md" echo Review output\full_register_v1_3\RUN_REPORT.md
  if exist "output\full_register_v1_3\03_audit\issues.csv" echo Review output\full_register_v1_3\03_audit\issues.csv
)
exit /b %RC%
