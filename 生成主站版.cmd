@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
set "BUILD_PY=python"
if exist "%USERPROFILE%\anaconda3\python.exe" set "BUILD_PY=%USERPROFILE%\anaconda3\python.exe"
if exist ".venv\Scripts\python.exe" set "BUILD_PY=%CD%\.venv\Scripts\python.exe"
"%BUILD_PY%" windows\build.py --prompt
if errorlevel 1 (
 echo Build failed. Do not distribute files from an earlier build.
 pause
 exit /b 1
)
echo Build completed. Share the new EXE only. Send the invite separately.
pause
