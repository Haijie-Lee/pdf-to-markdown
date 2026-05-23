@echo off
REM Auto-activate venv and run pdf2md CLI
REM Usage: pdf2md.bat convert input.pdf [options...]

set "VENV_DIR=%~dp0venv"
set "VENV_SCRIPTS=%VENV_DIR%\Scripts"

if not exist "%VENV_SCRIPTS%\python.exe" (
    echo [ERROR] Virtual environment not found at %VENV_DIR%
    echo Run: python -m venv venv ^&^& venv\Scripts\pip install -e .
    exit /b 1
)

REM Add venv Scripts to PATH so marker_single can be found
set "PATH=%VENV_SCRIPTS%;%PATH%"

REM Run pdf2md via venv python (avoids needing 'activate')
"%VENV_SCRIPTS%\python.exe" -m pdf2md.cli %*
