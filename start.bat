@echo off
title GeoSim Launcher
color 0A

set "ROOT=%~dp0"
set "ROOT=%ROOT:~0,-1%"

echo ================================================
echo  GeoSim - Geopolitical Intelligence System
echo ================================================
echo.

set "NODEJS=C:\Program Files\nodejs"
set "NPM=%NODEJS%\npm.cmd"
set "NODE=%NODEJS%\node.exe"
set "PYTHON=%ROOT%\fish\Scripts\python.exe"

REM ── Check setup has been run ────────────────────────────────
if not exist "%PYTHON%" (
    echo [ERROR] Python environment not found.
    echo.
    echo  Run setup.bat first to install all dependencies.
    echo.
    pause
    exit /b 1
)

if not exist "%NODE%" (
    echo [ERROR] Node.js not found.
    echo  Install from https://nodejs.org then re-run setup.bat
    pause
    exit /b 1
)

if not exist "%ROOT%\frontend\node_modules" (
    echo [ERROR] Frontend dependencies not installed.
    echo.
    echo  Run setup.bat first.
    echo.
    pause
    exit /b 1
)

REM ── Check .env exists and has a real API key ────────────────
if not exist "%ROOT%\.env" (
    echo [ERROR] .env file not found.
    echo.
    echo  Run setup.bat first — it will create .env from .env.example.
    echo  Then add your Grok API key to .env
    echo  Get a key at: https://console.x.ai
    echo.
    pause
    exit /b 1
)

findstr /C:"your-grok-api-key-here" "%ROOT%\.env" > nul 2>&1
if %errorlevel% equ 0 (
    echo [ERROR] API key not set.
    echo.
    echo  Open %ROOT%\.env in a text editor.
    echo  Replace:  LLM_API_KEY=your-grok-api-key-here
    echo  With:     LLM_API_KEY=xai-your-real-key-here
    echo.
    echo  Get a key at: https://console.x.ai
    echo.
    pause
    exit /b 1
)

REM ── Launch backend ───────────────────────────────────────────
echo [1/2] Starting backend (GeoSim Python server)...
start "GeoSim Backend" cmd /k "cd /d "%ROOT%\backend" && "%PYTHON%" run.py"

REM Wait for backend to initialise before starting frontend
timeout /t 3 /nobreak >nul

REM ── Launch frontend ──────────────────────────────────────────
echo [2/2] Starting frontend (Vite dev server)...
start "GeoSim Frontend" cmd /k "cd /d "%ROOT%\frontend" && "%NPM%" run dev"

echo.
echo ================================================
echo  Both servers starting in separate windows.
echo.
echo  Open your browser to: http://localhost:3000
echo  Backend API running at: http://localhost:5001
echo.
echo  First predictions appear after ~5 minutes.
echo  Stock picks appear after ~10 minutes.
echo ================================================
echo.
echo Close this window or press any key to exit launcher.
pause >nul
