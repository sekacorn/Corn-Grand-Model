@echo off
setlocal EnableExtensions EnableDelayedExpansion
REM Stop script for Corn-Grand-Model (Windows)

echo =========================================
echo Corn-Grand-Model - Stop Application
echo =========================================
echo.

echo [1/2] Stopping listeners on app ports (8000 and 8501)...
set "KILLED=0"
for %%P in (8000 8501) do (
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R /C:":%%P .*LISTENING"') do (
        taskkill /F /PID %%a >nul 2>&1
        if !errorlevel! equ 0 (
            echo Stopped PID %%a on port %%P.
            set "KILLED=1"
        )
    )
)

echo [2/2] Stopping stray streamlit processes (if any)...
taskkill /F /IM streamlit.exe >nul 2>&1
if %KILLED% equ 0 (
    echo No active app listeners were found.
)

echo.
echo =========================================
echo Application stopped successfully!
echo =========================================
echo.
endlocal
