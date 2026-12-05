@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run Start.bat once and close the app first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install --only-binary=:all: pyinstaller==6.22.3
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --windowed --name LosSantosRadio --collect-all yt_dlp --collect-all yt_dlp_ejs --collect-all imageio_ffmpeg --add-binary ".venv\Scripts\deno.exe;." app.pyw
if errorlevel 1 (
  pause
  exit /b 1
)
echo Finished: dist\LosSantosRadio\LosSantosRadio.exe. Keep the whole folder together.
pause
