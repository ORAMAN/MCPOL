@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title WEB Search MCP - Install
cd /d "%~dp0"

REM Предпочтительный Python на рабочем компьютере ORAMAN.
set "BASE_PYTHON=C:\Program Files\Python\python.exe"
set "PYTHON_RUN="
if exist "%BASE_PYTHON%" set PYTHON_RUN="%BASE_PYTHON%"

REM Если заданный путь отсутствует, пробуем Python Launcher.
if not defined PYTHON_RUN (
    where py >nul 2>&1
    if not errorlevel 1 (
        py -3.13 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
        if not errorlevel 1 set "PYTHON_RUN=py -3.13"
    )
)
if not defined PYTHON_RUN (
    where py >nul 2>&1
    if not errorlevel 1 (
        py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
        if not errorlevel 1 set "PYTHON_RUN=py -3"
    )
)
if not defined PYTHON_RUN (
    where python >nul 2>&1
    if not errorlevel 1 (
        python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
        if not errorlevel 1 set "PYTHON_RUN=python"
    )
)

if not defined PYTHON_RUN (
    echo [ERROR] Не найден Python 3.11 или новее.
    echo Установи Python или измени BASE_PYTHON в install.bat.
    goto :error
)

echo.
echo ============================================================
echo WEB_Search_MCP - установка окружения
echo ============================================================
echo [INFO] Python: %PYTHON_RUN%
%PYTHON_RUN% -c "import sys; print(sys.version.split()[0]); raise SystemExit(0 if sys.version_info >= (3,11) else 1)"
if errorlevel 1 (
    echo [ERROR] Требуется Python 3.11 или новее.
    goto :error
)

if not exist ".venv\Scripts\python.exe" (
    echo [STEP] Создание виртуального окружения...
    %PYTHON_RUN% -m venv .venv
    if errorlevel 1 goto :error
) else (
    echo [INFO] Используется существующее окружение .venv.
)

echo [STEP] Обновление pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error

echo [STEP] Установка зависимостей...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo [STEP] Установка пакета в editable-режиме...
".venv\Scripts\python.exe" -m pip install --no-deps -e .
if errorlevel 1 goto :error

echo [STEP] Загрузка Chromium для JavaScript-рендеринга...
".venv\Scripts\python.exe" -m playwright install chromium
if errorlevel 1 (
    echo [ERROR] Не удалось установить Chromium для JavaScript-рендеринга.
    echo Проверь доступ к интернету и повтори запуск install.bat.
    goto :error
)

echo.
echo [OK] Установка завершена.
echo [NEXT] Для HTTP MCP-сервера запусти start_http.bat.
echo [NEXT] Для локального stdio-подключения используй start_stdio.bat.
goto :success

:error
echo.
echo [ERROR] Установка не завершена. Проверь Python и доступ к PyPI.
goto :finish_error

:success
echo.
echo ============================================================
echo [OK] Готово.
echo ============================================================
pause
exit /b 0

:finish_error
echo ============================================================
pause
exit /b 1
