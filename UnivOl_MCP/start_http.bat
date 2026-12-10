@echo off
setlocal EnableExtensions
chcp 65001 >nul
title WEB Search MCP - Streamable HTTP (LAN)
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Сначала запусти install.bat.
    pause
    exit /b 1
)

REM Слушаем все интерфейсы, чтобы сервер был доступен другим устройствам LAN.
REM Host allowlist ограничен LAN IP этого компьютера и localhost.
set "MCP_TRANSPORT=streamable-http"
set "MCP_HOST=0.0.0.0"
set "MCP_PORT=8765"
set "MCP_ALLOWED_HOSTS=127.0.0.1:*,localhost:*,[::1]:*,192.168.1.140:*"
set "MCP_ALLOWED_ORIGINS=chrome-extension://jfgfiigpkhlkbnfnbobbkinehhfdhndo"
set "WEB_SEARCH_REGION=ru-ru"
set "MCP_LOG_LEVEL=INFO"

echo.
echo ============================================================
echo WEB_Search_MCP - Streamable HTTP
echo ============================================================
echo Listen address: 0.0.0.0:%MCP_PORT%
echo LAN MCP endpoint: http://192.168.1.140:%MCP_PORT%/mcp
echo Local endpoint:   http://127.0.0.1:%MCP_PORT%/mcp
echo Allowed Host:     192.168.1.140:*
echo.
echo ВАЖНО:
echo 1. Для первого запуска выполни firewall_add_rule.bat от имени администратора.
echo 2. IP 192.168.1.140 должен быть назначен этому компьютеру.
echo 3. Если IP изменился, исправь MCP_ALLOWED_HOSTS в этом BAT-файле.
echo 4. Не публикуй сервер напрямую в интернет.
echo.
echo Для остановки нажми Ctrl+C.
echo ============================================================
echo.
".venv\Scripts\python.exe" -m web_search_mcp
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" echo [ERROR] MCP-сервер завершился с кодом %RC%.
pause
exit /b %RC%
