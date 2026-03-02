@echo off
setlocal EnableExtensions
REM Local run script for Corn-Grand-Model (Windows)

echo =========================================
echo Corn-Grand-Model - Local Run
echo =========================================
echo.

REM Check if virtual environment exists
if not exist "venv" (
    echo Error: Virtual environment not found.
    echo Please run build.bat first.
    exit /b 1
)

REM Resolve virtual environment interpreter directly.
echo [1/5] Resolving virtual environment interpreter...
set "VENV_PY=venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    echo Error: Could not find %VENV_PY%
    exit /b 1
)
set "PATH=%CD%\venv\Scripts;%PATH%"
echo.

REM Resolve CLI command name (new + legacy alias).
set "CLI_CMD=corn-grand-model"
where %CLI_CMD% >nul 2>&1
if errorlevel 1 (
    set "CLI_CMD=sem-osc"
)

REM Check if .env exists
if not exist ".env" (
    echo [2/5] Creating .env from .env.example...
    copy .env.example .env
    echo Please edit .env file with your configuration.
) else (
    echo [2/5] .env file found.
)
echo.

REM Create data directory if it doesn't exist
echo [3/5] Checking data directory...
if not exist "data" mkdir data
echo Data directory ready.
echo.

REM Initialize database if it doesn't exist
if not exist "data\patterns.duckdb" (
    echo [4/5] Initializing database...
    %CLI_CMD% init-db
    echo Database initialized.
) else (
    echo [4/5] Database already exists.
)
echo.

REM Start the API (in a separate window)
echo [5/5] Starting API and Streamlit UI...
set "API_PORT=8000"
netstat -ano | findstr /R /C:":8000 .*LISTENING" >nul 2>&1
if errorlevel 1 (
    start "corn-grand-model-api" /min %VENV_PY% -m uvicorn sem_osc.api:app --host 127.0.0.1 --port %API_PORT%
) else (
    echo Warning: Port 8000 is in use. API will not be started by this script.
)

REM Start the UI
set "UI_PORT=8501"
netstat -ano | findstr /R /C:":8501 .*LISTENING" >nul 2>&1
if not errorlevel 1 (
    set "UI_PORT=8502"
    echo Warning: Port 8501 is in use. Falling back to port 8502.
)
REM Optional API check: UI starts even when API is down, but data actions need API.
powershell -NoProfile -Command "try { (Invoke-WebRequest -Uri 'http://127.0.0.1:8000/health' -UseBasicParsing -TimeoutSec 2) | Out-Null; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    echo Warning: API on http://127.0.0.1:8000 is not responding.
    echo The UI will still open, but ingest/features/state actions may fail until API is started.
    echo.
)
echo.
echo =========================================
echo Application starting...
echo Access the UI at: http://localhost:%UI_PORT%
echo Press Ctrl+C to stop
echo =========================================
echo.

if %UI_PORT%==8501 (
    %CLI_CMD% ui
) else (
    %VENV_PY% -m streamlit run ui/streamlit_app.py --server.address 127.0.0.1 --server.port %UI_PORT% --server.headless true
)
endlocal
