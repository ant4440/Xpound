@echo off
REM Starts both halves of Xpound: the FastAPI backend and the Tauri desktop window.
REM Run from anywhere by double-clicking, or: dev.cmd

setlocal

if not exist "%~dp0backend\.venv\Scripts\activate.bat" (
    echo Backend virtualenv missing. Create it first:
    echo   cd backend ^&^& python -m venv .venv ^&^& .venv\Scripts\pip install -e ".[dev]"
    exit /b 1
)

if "%AI_API_KEY%"=="" (
    echo WARNING: AI_API_KEY is not set, so drafts will be placeholders.
    echo Set it once with: setx AI_API_KEY "your-key"  then open a new terminal.
    echo.
)

echo Starting Xpound API in a new window...
start "Xpound API" /D "%~dp0backend" cmd /k ".venv\Scripts\activate.bat && uvicorn app.main:app --reload"

REM Rust is often installed for the user only, so a fresh shell may not have it on PATH.
where cargo >nul 2>nul
if errorlevel 1 set "PATH=%USERPROFILE%\.cargo\bin;%PATH%"

echo Starting the desktop app...
cd /d "%~dp0desktop"
call npm run tauri dev

endlocal
