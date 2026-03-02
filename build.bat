@echo off
setlocal EnableExtensions
REM Build script for Corn-Grand-Model (Windows)

echo =========================================
echo Corn-Grand-Model Build Script
echo =========================================
echo.

REM Ensure a writable temp directory for ensurepip/venv.
REM Use a fresh per-run path under user temp to avoid stale ACL-locked folders.
set "PY_TEMP=%LOCALAPPDATA%\Temp\corn-grand-model-pytemp-%RANDOM%%RANDOM%"
if not exist "%PY_TEMP%" mkdir "%PY_TEMP%"
set "TMPDIR=%PY_TEMP%"
set "TEMP=%PY_TEMP%"
set "TMP=%PY_TEMP%"

REM Resolve Python command (prefer explicit 3.12 install if present).
set "PY_CMD="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PY_CMD=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
) else (
    where py >nul 2>&1
    if %errorlevel% equ 0 (
        set "PY_CMD=py -3"
    ) else (
        set "PY_CMD=python"
    )
)

REM Check Python version (3.12+ required).
echo [1/4] Checking Python version...
%PY_CMD% -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1
if errorlevel 1 (
    echo Error: Python 3.12 or higher is required.
    exit /b 1
)
echo Python version check - OK
echo.

REM Create or repair virtual environment if it doesn't exist.
if not exist "venv\Scripts\python.exe" (
    echo [2/4] Creating virtual environment...
    %PY_CMD% -m venv venv
    if errorlevel 1 (
        echo Error: Failed to create virtual environment.
        exit /b 1
    )
    echo Virtual environment created.
) else (
    echo [2/4] Virtual environment already exists.
)
echo.

REM Resolve virtual environment interpreter directly.
echo [3/4] Resolving virtual environment interpreter...
set "VENV_PY=venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo Error: Could not find venv\Scripts\python.exe
    exit /b 1
)

REM Ensure pip exists in the venv.
%VENV_PY% -m pip --version >nul 2>&1
if errorlevel 1 (
    %VENV_PY% -m ensurepip --upgrade
    if errorlevel 1 (
        echo Error: Failed to bootstrap pip in virtual environment.
        exit /b 1
    )
)

echo Using interpreter: %VENV_PY%
echo.

REM Install dependencies
echo [4/4] Installing dependencies...
%VENV_PY% -m pip install --upgrade pip
if errorlevel 1 exit /b 1

%VENV_PY% -m pip install -e .
if errorlevel 1 (
    echo Standard editable install failed, retrying offline-compatible mode...
    %VENV_PY% -m pip install -e . --no-build-isolation --no-deps
    if errorlevel 1 exit /b 1
)

echo Dependencies installed successfully.
echo.

echo =========================================
echo Build completed successfully!
echo =========================================
echo.
echo Next steps:
echo   1. Copy .env.example to .env and configure
echo   2. Run: run_local.bat
echo.
endlocal
