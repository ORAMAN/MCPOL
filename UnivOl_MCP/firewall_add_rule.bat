@echo off
setlocal EnableExtensions
chcp 65001 >nul
title WEB Search MCP - Add Firewall Rule

echo.
echo Добавление правила Windows Firewall для WEB_Search_MCP.
echo TCP порт: 8765
echo Профиль: Private
echo Источник: LocalSubnet
echo.

net session >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Запусти этот BAT-файл от имени администратора.
    pause
    exit /b 1
)

netsh advfirewall firewall delete rule name="WEB_Search_MCP_Streamable_HTTP" >nul 2>&1
netsh advfirewall firewall add rule name="WEB_Search_MCP_Streamable_HTTP" dir=in action=allow protocol=TCP localport=8765 profile=private remoteip=localsubnet
if errorlevel 1 (
    echo [ERROR] Не удалось добавить правило Firewall.
    pause
    exit /b 1
)

echo.
echo [OK] Разрешены входящие подключения TCP/8765 из локальной подсети
echo только для профиля Private.
echo.
pause
exit /b 0
