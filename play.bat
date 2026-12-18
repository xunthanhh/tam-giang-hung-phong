@echo off
setlocal
cd /d "%~dp0"
title Tam Giang Hung Phong
set "GAME_PY=%~dp0.venv\Scripts\python.exe"
if not exist "%GAME_PY%" set "GAME_PY=%~dp0..\mediapipe-hand\.venv\Scripts\python.exe"
if not exist "%GAME_PY%" (
  echo Chua tim thay moi truong Python 3.11. Xem muc Cach chay trong README.md.
  pause
  exit /b 1
)
if /I "%~1"=="legacy" (
  "%GAME_PY%" game\main.py
) else (
  "%GAME_PY%" game\play_campaign.py %*
)
set "GAME_EXIT=%ERRORLEVEL%"
pause
exit /b %GAME_EXIT%
