@echo off
setlocal

echo Checking for Python...

where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    py -3 --version >nul 2>nul
    if %ERRORLEVEL% EQU 0 (
        set PYTHON_CMD=py -3
        goto :createvenv
    )
)

where python >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    set PYTHON_CMD=python
    goto :createvenv
)

echo ERROR: Python 3 was not found.
echo Install Python 3.11 or newer, then run setup_windows.bat again.
exit /b 2

:createvenv
echo Using:
%PYTHON_CMD% --version

if exist .venv (
    echo Existing .venv found. Reusing it.
) else (
    echo Creating virtual environment...
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 (
        echo ERROR: Could not create .venv.
        exit /b 2
    )
)

call .venv\Scripts\activate.bat
if errorlevel 1 (
    echo ERROR: Could not activate .venv.
    exit /b 2
)

python -m pip install --upgrade pip
if errorlevel 1 exit /b 2

python -m pip install -r requirements.txt
if errorlevel 1 exit /b 2

echo Running ETL package self-tests...
python -m pytest
if errorlevel 1 (
    echo ERROR: ETL package self-tests failed.
    exit /b 2
)

echo.
echo Setup complete.
echo You can now run run_pilot_windows.bat with the workbook path.
exit /b 0
