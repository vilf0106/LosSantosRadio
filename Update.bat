@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run Start.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install --upgrade --require-hashes --only-binary=:all: -r requirements.txt
if errorlevel 1 (
  pause
  exit /b 1
)
echo Installed the verified dependencies for this release. Reopen Start.bat.
pause
