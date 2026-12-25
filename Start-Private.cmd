@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\.runtime"
set "PYTHONUTF8=1"
set "LIAN_PY=python"
if exist "%USERPROFILE%\anaconda3\python.exe" set "LIAN_PY=%USERPROFILE%\anaconda3\python.exe"
if exist ".venv\Scripts\python.exe" set "LIAN_PY=%CD%\.venv\Scripts\python.exe"
set "LIAN_ORIGIN=http://127.0.0.1:8818"
set "LIAN_BIND=127.0.0.1"
set "LIAN_DATA=data"
echo LianChat BETA - Local private instance. Invitation appears below. Ctrl+C to stop.
"%LIAN_PY%" server.py --open
if errorlevel 1 pause
