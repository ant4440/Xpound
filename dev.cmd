@echo off
REM Starts Xpound (Python desktop UI).
REM Run from anywhere by double-clicking, or: dev.cmd

setlocal

if not exist "%~dp0backend\.venv\Scripts\activate.bat" (
    echo Backend virtualenv missing. Create it first:
    echo   cd backend ^&^& python -m venv .venv ^&^& .venv\Scripts\pip install -e ".[dev]" ^&^& .venv\Scripts\pip install -r ..\desktop\requirements.txt
    exit /b 1
)

if "%AI_API_KEY%"=="" (
    echo WARNING: AI_API_KEY is not set, so drafts will be placeholders.
    echo Set it once with: setx AI_API_KEY "your-key"  then open a new terminal.
    echo.
)

echo Starting Xpound...
cd /d "%~dp0"
call backend\.venv\Scripts\python.exe desktop\main.py

endlocal
