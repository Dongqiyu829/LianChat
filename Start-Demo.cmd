@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\.runtime"
set "PYTHONUTF8=1"
set "LIAN_PY=python"
if exist "%USERPROFILE%\anaconda3\python.exe" set "LIAN_PY=%USERPROFILE%\anaconda3\python.exe"
if exist ".venv\Scripts\python.exe" set "LIAN_PY=%CD%\.venv\Scripts\python.exe"
echo LianChat BETA - Local simulation only. Keep this window open. Press Ctrl+C to stop.
"%LIAN_PY%" server.py --demo --open
if errorlevel 1 pause
