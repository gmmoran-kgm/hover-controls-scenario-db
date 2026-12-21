@echo off
setlocal
if "%~1"=="" (
  echo Usage: run_pilot_regression_windows.bat "C:\path\to\20260923_v12_7_Microgrid_Controls_Scenario_Register.xlsx"
  exit /b 2
)
if not exist ".venv\Scripts\activate.bat" (
  echo ERROR: .venv was not found. Run setup_windows.bat first.
  exit /b 2
)
call .venv\Scripts\activate.bat
if errorlevel 1 exit /b 2
python run_etl.py --input "%~1" --config "config\pilot_30_v1_2_regression.json" --output "output\pilot_30_v1_2_regression"
exit /b %ERRORLEVEL%
