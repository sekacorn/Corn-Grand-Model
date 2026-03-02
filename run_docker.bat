@echo off
setlocal EnableExtensions
REM Docker run script for Corn-Grand-Model (Windows)

echo =========================================
echo Corn-Grand-Model - Docker Run
echo =========================================
echo.

REM Check if Docker is installed
docker --version >nul 2>&1
if errorlevel 1 (
    echo Error: Docker is not installed.
    echo Please install Docker Desktop from https://www.docker.com/get-started
    exit /b 1
)

REM Prefer docker-compose; fall back to docker compose plugin.
docker-compose version >nul 2>&1
if %errorlevel% equ 0 (
    set "COMPOSE_CMD=docker-compose"
) else (
    docker compose version >nul 2>&1
    if %errorlevel% neq 0 (
        echo Error: Neither docker-compose nor docker compose is available.
        exit /b 1
    )
    set "COMPOSE_CMD=docker compose"
)

REM Check if .env exists
if not exist ".env" (
    echo [1/4] Creating .env from .env.example...
    copy .env.example .env
    echo Please edit .env file with your configuration if needed.
) else (
    echo [1/4] .env file found.
)
echo.

REM Create data directory
echo [2/4] Ensuring data directory exists...
if not exist "data" mkdir data
echo.

REM Build Docker image
echo [3/4] Building Docker image...
%COMPOSE_CMD% build
echo.

REM Start containers
echo [4/4] Starting containers...
%COMPOSE_CMD% up -d
echo.

echo =========================================
echo Corn-Grand-Model is running!
echo =========================================
echo.
echo Access the UI at: http://localhost:8501
echo API documentation: http://localhost:8000/docs
echo.
echo Useful commands:
echo   View logs (all):    %COMPOSE_CMD% logs -f
echo   View logs (API):    %COMPOSE_CMD% logs -f corn-grand-model-api
echo   View logs (UI):     %COMPOSE_CMD% logs -f corn-grand-model-ui
echo   Stop:               %COMPOSE_CMD% down
echo   Restart (API):      %COMPOSE_CMD% restart corn-grand-model-api
echo   Restart (UI):       %COMPOSE_CMD% restart corn-grand-model-ui
echo   Status:             %COMPOSE_CMD% ps
echo.
endlocal
