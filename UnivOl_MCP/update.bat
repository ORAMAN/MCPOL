@echo off
chcp 65001 >nul
setlocal EnableExtensions
for %%I in ("%~dp0..") do set "REPO_ROOT=%%~fI"
if not exist "%REPO_ROOT%\update.bat" (
  echo [ERROR] Не найден корневой update.bat MCPOL.
  pause
  exit /b 1
)
call "%REPO_ROOT%\update.bat"
exit /b %ERRORLEVEL%
