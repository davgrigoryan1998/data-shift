@echo off
rem Double-click this file to start Data Shift. Close this window to stop the game.
title Data Shift
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo First start: setting up Data Shift. This takes a minute...
  python -m venv .venv || goto :nopython
)

rem Install the libraries again whenever requirements.txt changes (for example after an update with new levels).
fc /b requirements.txt ".venv\installed-requirements.txt" >nul 2>&1
if errorlevel 1 (
  echo Installing the libraries Data Shift needs. This takes a minute...
  ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto :failed
  copy /y requirements.txt ".venv\installed-requirements.txt" >nul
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
