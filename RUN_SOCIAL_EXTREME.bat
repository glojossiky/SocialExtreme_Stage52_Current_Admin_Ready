@echo off
setlocal
cd /d "%~dp0"
title Social Extreme - Local Development
python run.py
if errorlevel 1 (
  echo.
  echo Social Extreme stopped because startup reported an error.
  echo Read the message above, fix the stated issue, then run this file again.
  pause
)
endlocal
