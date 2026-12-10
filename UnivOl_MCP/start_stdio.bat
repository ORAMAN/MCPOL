@echo off
setlocal EnableExtensions
chcp 65001 >nul
title WEB Search MCP - stdio
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Сначала запусти install.bat.
    pause
    exit /b 1
)

set "MCP_TRANSPORT=stdio"
set "WEB_SEARCH_REGION=ru-ru"
set "MCP_LOG_LEVEL=INFO"
".venv\Scripts\python.exe" -m web_search_mcp
exit /b %ERRORLEVEL%
