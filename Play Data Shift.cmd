@echo off
rem Double-click this file to start Data Shift. Close this window to stop the game.
title Data Shift
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo First start: setting up Data Shift. This takes a minute...
  python -m venv .venv || goto :nopython
  ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto :failed
)

".venv\Scripts\python.exe" -m datashift
if errorlevel 1 goto :failed
exit /b 0

:nopython
echo.
echo Python was not found. Install Python 3.10 or newer from python.org, then try again.
pause
exit /b 1

:failed
echo.
echo Data Shift stopped with an error. Read the message above.
pause
exit /b 1
