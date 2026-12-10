@echo off
setlocal EnableExtensions
chcp 65001 >nul
title WEB Search MCP - Remove Firewall Rule

net session >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Запусти этот BAT-файл от имени администратора.
    pause
    exit /b 1
)

netsh advfirewall firewall delete rule name="WEB_Search_MCP_Streamable_HTTP"
if errorlevel 1 (
    echo [WARN] Правило не найдено или не удалось удалить.
    pause
    exit /b 1
)

echo [OK] Правило WEB_Search_MCP удалено.
pause
exit /b 0
