@echo off
REM CareerCast one-click launcher for Windows: just double-click this file.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 start.py %*
) else (
  python start.py %*
)
if errorlevel 1 (
  echo.
  echo Something went wrong. Make sure Python 3.10+ is installed from https://www.python.org/downloads/
  echo and that "Add python.exe to PATH" was ticked during installation.
)
pause
