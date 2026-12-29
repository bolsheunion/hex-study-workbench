@echo off
setlocal
cd /d "%~dp0"
if exist "runtime\python.exe" (
  "runtime\python.exe" -B -X utf8 run.py --app-window
  goto :finish
)
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -X utf8 run.py --app-window
  goto :finish
)
py -3 -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>nul
if not errorlevel 1 (
  py -3 -X utf8 run.py --app-window
  goto :finish
)
python -X utf8 run.py --app-window
:finish
if errorlevel 1 (
  echo See README.md. Python 3.10 or newer is required.
  pause
)
endlocal
