@echo off
setlocal

for /f "tokens=2 delims=:." %%i in ('chcp') do set "OLD_CP=%%i"
set "OLD_CP=%OLD_CP: =%"
chcp 65001 >nul

cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start-Deploy.ps1" %*
set "RC=%ERRORLEVEL%"

if defined OLD_CP chcp %OLD_CP% >nul

if not "%RC%"=="0" (
  echo [ERROR] Start-Deploy failed with exit code %RC%
  pause
)
exit /b %RC%
