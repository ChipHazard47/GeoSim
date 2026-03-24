@echo off
title GeoSim Setup
color 0B
setlocal enabledelayedexpansion

echo.
echo ============================================================
echo   GeoSim Setup — Installing all dependencies
echo ============================================================
echo.

set "ROOT=%~dp0"
set "ROOT=%ROOT:~0,-1%"
set "PYTHON_EXE="
set "NPM_EXE=C:\Program Files\nodejs\npm.cmd"
set "NODE_EXE=C:\Program Files\nodejs\node.exe"

REM ── Create .env from .env.example if it doesn't exist ────────
if not exist "%ROOT%\.env" (
    if exist "%ROOT%\.env.example" (
        echo  No .env found — creating from .env.example...
        copy /y "%ROOT%\.env.example" "%ROOT%\.env" > nul
        echo  Created .env  ^(you still need to add your API key^)
        echo.
    ) else (
        echo  WARNING: Neither .env nor .env.example found.
        echo  Create a .env file manually before running start.bat
        echo.
    )
) else (
    echo  .env already exists — skipping creation.
    echo.
)

REM ── Check Node.js ────────────────────────────────────────────
echo [1/5] Checking Node.js...
if not exist "%NODE_EXE%" (
    echo.
    echo  ERROR: Node.js not found at "%NODE_EXE%"
    echo  Please install Node.js from https://nodejs.org ^(LTS version^)
    echo  Then re-run this setup.
    echo.
    pause
    exit /b 1
)
"%NODE_EXE%" --version > nul 2>&1
if %errorlevel% neq 0 (
    echo  ERROR: Node.js is installed but not working correctly.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('"%NODE_EXE%" --version 2^>nul') do echo  Node.js %%v found.

REM ── Find Python ──────────────────────────────────────────────
echo.
echo [2/5] Checking Python...

REM Try py launcher first (most reliable on Windows)
py -3.12 --version > nul 2>&1
if %errorlevel% equ 0 (
    set "PYTHON_EXE=py -3.12"
    for /f "tokens=*" %%v in ('py -3.12 --version 2^>nul') do echo  %%v found via py launcher.
    goto :found_python
)

py -3.11 --version > nul 2>&1
if %errorlevel% equ 0 (
    set "PYTHON_EXE=py -3.11"
    for /f "tokens=*" %%v in ('py -3.11 --version 2^>nul') do echo  %%v found via py launcher.
    goto :found_python
)

REM Try direct python command
python --version > nul 2>&1
if %errorlevel% equ 0 (
    set "PYTHON_EXE=python"
    for /f "tokens=*" %%v in ('python --version 2^>nul') do echo  %%v found.
    goto :found_python
)

echo.
echo  ERROR: Python 3.11 or 3.12 not found.
echo  Please install Python from https://python.org
echo  Make sure to check "Add Python to PATH" during install.
echo.
pause
exit /b 1

:found_python

REM ── Create Python venv ────────────────────────────────────────
echo.
echo [3/5] Creating Python virtual environment (fish)...
if exist "%ROOT%\fish\Scripts\python.exe" (
    echo  Virtual environment already exists, skipping creation.
) else (
    %PYTHON_EXE% -m venv "%ROOT%\fish" --system-site-packages
    if %errorlevel% neq 0 (
        echo  ERROR: Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo  Virtual environment created at %ROOT%\fish
)

REM ── Upgrade pip ──────────────────────────────────────────────
echo.
echo [4/5] Installing Python dependencies...
echo  This may take several minutes on first run.
echo  PyTorch CPU and the RoBERTa sentiment model (~300MB) will be
echo  downloaded once and cached automatically.
echo.

"%ROOT%\fish\Scripts\python.exe" -m pip install --upgrade pip --quiet

REM Install requirements
"%ROOT%\fish\Scripts\pip.exe" install -r "%ROOT%\backend\requirements.txt"
if %errorlevel% neq 0 (
    echo.
    echo  ERROR: Python dependency installation failed.
    echo  Check the error above, then re-run setup.bat
    pause
    exit /b 1
)
echo.
echo  Python dependencies installed successfully.

REM ── Install Node.js dependencies ─────────────────────────────
echo.
echo [5/5] Installing frontend dependencies (Vue 3, Three.js, Vite)...
cd /d "%ROOT%\frontend"
"%NPM_EXE%" install
if %errorlevel% neq 0 (
    echo.
    echo  ERROR: npm install failed.
    echo  Check the error above, then re-run setup.bat
    pause
    exit /b 1
)
cd /d "%ROOT%"

REM ── Check .env ────────────────────────────────────────────────
echo.
echo ============================================================
echo   Setup complete!
echo ============================================================
echo.

REM Check if API key looks like a placeholder
findstr /C:"your-grok-api-key-here" "%ROOT%\.env" > nul 2>&1
if %errorlevel% equ 0 (
    echo  NEXT STEP: Set your Grok API key.
    echo.
    echo  Open the file:  %ROOT%\.env
    echo  Find the line:  LLM_API_KEY=your-grok-api-key-here
    echo  Replace with:   LLM_API_KEY=xai-xxxxxxxxxxxxxxxxxxxx
    echo.
    echo  Get a key at:   https://console.x.ai
    echo.
) else (
    findstr /C:"LLM_API_KEY=xai" "%ROOT%\.env" > nul 2>&1
    if %errorlevel% equ 0 (
        echo  API key appears to be set.
    ) else (
        echo  NOTE: Double-check that LLM_API_KEY is set in .env
    )
)

echo  To start GeoSim, double-click:  start.bat
echo  Then open your browser to:      http://localhost:3000
echo.
pause
