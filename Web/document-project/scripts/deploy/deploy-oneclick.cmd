@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "PS1=%SCRIPT_DIR%deploy-oneclick.ps1"
set "ACTION=%~1"
set "ARG2=%~2"
set "PAUSE_ON_EXIT=0"
set "FORCE_NO_PAUSE=0"
set "RC=0"

if /I "%ACTION%"=="" (
  set "ACTION=deploy"
  set "PAUSE_ON_EXIT=1"
)

if /I "%ACTION%"=="--no-pause" (
  set "ACTION=deploy"
  set "FORCE_NO_PAUSE=1"
  set "PAUSE_ON_EXIT=0"
)
if /I "%ARG2%"=="--no-pause" (
  set "FORCE_NO_PAUSE=1"
  set "PAUSE_ON_EXIT=0"
)

if not exist "%PS1%" (
  echo [ERROR] Missing script: "%PS1%"
  set "RC=1"
  goto :end
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -Action "%ACTION%"
set "RC=%ERRORLEVEL%"

:end
if not "%RC%"=="0" (
  if not "%FORCE_NO_PAUSE%"=="1" set "PAUSE_ON_EXIT=1"
)
if "%PAUSE_ON_EXIT%"=="1" pause
exit /b %RC%
